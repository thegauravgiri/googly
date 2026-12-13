from __future__ import annotations

import asyncio
import base64
import hashlib
import hmac
import ipaddress
import json
import secrets
import socket
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any
from urllib.parse import urlparse

import jwt
from cryptography.fernet import Fernet, InvalidToken, MultiFernet
from passlib.context import CryptContext

from app.config import settings


class GooglyError(Exception):
    """Application-level HTTP error producing exact `{detail, code}` JSON envelope."""

    def __init__(
        self,
        status_code: int,
        detail: str,
        code: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail
        self.code = code
        self.headers = headers or {}


# ---------------------------------------------------------------------------
# Strict Gemini Model Allowlist (Dec 1, 2026 Policy)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ModelSpec:
    id: str
    label: str
    tier: str
    description: str
    supports_thinking: bool = True
    supports_tools: bool = True
    supports_vision: bool = True


ALLOWED_GEMINI_MODELS: dict[str, ModelSpec] = {
    "gemini-4-neon": ModelSpec(
        id="gemini-4-neon",
        label="Gemini 4 Neon",
        tier="flagship",
        description="Flagship reasoning & multi-step planning",
    ),
    "gemini-4-hydrogen": ModelSpec(
        id="gemini-4-hydrogen",
        label="Gemini 4 Hydrogen",
        tier="balanced",
        description="Balanced speed & deep technical accuracy (Default)",
    ),
    "gemini-4-carbon": ModelSpec(
        id="gemini-4-carbon",
        label="Gemini 4 Carbon",
        tier="efficiency",
        description="High-throughput structured drafting & studio copy",
    ),
    "gemini-4-argon": ModelSpec(
        id="gemini-4-argon",
        label="Gemini 4 Argon",
        tier="deep",
        description="Deep analysis & long-context KB audits",
    ),
    "gemini-3.8-flash": ModelSpec(
        id="gemini-3.8-flash",
        label="Gemini 3.8 Flash",
        tier="fast",
        description="Ultra-fast Q&A, lookups & lightweight edits",
    ),
}

PROHIBITED_MODEL_PREFIXES: tuple[str, ...] = ("gemini-2.5",)
ALLOWED_MODEL_IDS: tuple[str, ...] = tuple(ALLOWED_GEMINI_MODELS.keys())


def validate_gemini_model(model_id: str) -> str:
    """Strictly validate model IDs against the Dec 1, 2026 allowlist.

    Raises GooglyError (HTTP 422, code='PROHIBITED_MODEL') for gemini-2.5-*
    or any unsupported model.
    """
    cleaned = (model_id or "").strip()
    allowed_csv = ", ".join(ALLOWED_MODEL_IDS)
    if any(cleaned.lower().startswith(prefix) for prefix in PROHIBITED_MODEL_PREFIXES):
        raise GooglyError(
            status_code=422,
            detail=(
                f"Model '{cleaned}' is prohibited under Dec 1, 2026 policy. "
                f"Allowed models: {allowed_csv}."
            ),
            code="PROHIBITED_MODEL",
        )
    if cleaned not in ALLOWED_GEMINI_MODELS:
        raise GooglyError(
            status_code=422,
            detail=(
                f"Model '{cleaned}' is not in the approved workspace allowlist. "
                f"Allowed models: {allowed_csv}."
            ),
            code="PROHIBITED_MODEL",
        )
    return cleaned


# ---------------------------------------------------------------------------
# MultiFernet Secret Encryption (derived from GOOGLY_SECRET_KEY)
# ---------------------------------------------------------------------------


def _derive_fernet_key(secret_token: str) -> bytes:
    raw = secret_token.strip()
    if len(raw) == 44:
        try:
            candidate = raw.encode("ascii")
            Fernet(candidate)
            return candidate
        except Exception:
            pass
    digest = hashlib.sha256(raw.encode("utf-8")).digest()
    return base64.urlsafe_b64encode(digest)


class SecretVault:
    """MultiFernet symmetric AEAD encryption supporting zero-downtime key rotation."""

    def __init__(self, comma_separated_secrets: str | None = None) -> None:
        raw = comma_separated_secrets if comma_separated_secrets is not None else settings.googly_secret_key
        tokens = [t.strip() for t in raw.split(",") if t.strip()]
        if not tokens:
            raise ValueError("GOOGLY_SECRET_KEY must contain at least one secret")
        self._primary_secret = tokens[0]
        self._fernet = MultiFernet([Fernet(_derive_fernet_key(tok)) for tok in tokens])

    @property
    def jwt_signing_key(self) -> str:
        return hashlib.sha256(f"{self._primary_secret}:jwt".encode("utf-8")).hexdigest()

    def encrypt(self, plaintext: str) -> str:
        return self._fernet.encrypt(plaintext.encode("utf-8")).decode("ascii")

    def decrypt(self, ciphertext: str) -> str:
        try:
            return self._fernet.decrypt(ciphertext.encode("ascii")).decode("utf-8")
        except InvalidToken as exc:
            raise GooglyError(
                status_code=500,
                detail="Failed to decrypt stored secret with configured GOOGLY_SECRET_KEY",
                code="SECRET_DECRYPTION_FAILED",
            ) from exc

    def rotate(self, ciphertext: str) -> str:
        return self._fernet.rotate(ciphertext.encode("ascii")).decode("ascii")

    def encrypt_json(self, payload: dict[str, Any]) -> str:
        return self.encrypt(json.dumps(payload, separators=(",", ":")))

    def decrypt_json(self, ciphertext: str) -> dict[str, Any]:
        return json.loads(self.decrypt(ciphertext))

    def create_oauth_state(self, payload: dict[str, Any], ttl_seconds: int = 600) -> str:
        envelope = dict(payload)
        envelope["exp"] = int(time.time()) + ttl_seconds
        return self.encrypt_json(envelope)

    def verify_oauth_state(self, state_token: str) -> dict[str, Any]:
        try:
            data = self.decrypt_json(state_token)
        except Exception as exc:
            raise GooglyError(
                status_code=400,
                detail="Invalid OAuth state token",
                code="INVALID_OAUTH_STATE",
            ) from exc
        if int(data.get("exp", 0)) < int(time.time()):
            raise GooglyError(
                status_code=400,
                detail="OAuth state token has expired; please restart authorization",
                code="EXPIRED_OAUTH_STATE",
            )
        return data


secret_vault = SecretVault()


def mask_secret(plaintext: str | None) -> str | None:
    if not plaintext:
        return None
    val = plaintext.strip()
    if len(val) < 10:
        return "••••"
    return f"{val[:4]}••••{val[-4:]}"


def scrub_secret_from_text(text: str, secret: str | None) -> str:
    """Ensure a decrypted secret never leaks inside exception or diagnostic text."""
    if not text or not secret:
        return text
    cleaned = secret.strip()
    if len(cleaned) < 6:
        return text
    return text.replace(cleaned, "[REDACTED]")


# ---------------------------------------------------------------------------
# Password Hashing (Argon2id with bcrypt fallback)
# ---------------------------------------------------------------------------

_pwd_context = CryptContext(schemes=["argon2", "bcrypt"], deprecated="auto")


def hash_password(password: str) -> str:
    return _pwd_context.hash(password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    try:
        return _pwd_context.verify(plain_password, password_hash)
    except Exception:
        return False


async def hash_password_async(password: str) -> str:
    return await asyncio.to_thread(hash_password, password)


async def verify_password_async(plain_password: str, password_hash: str) -> bool:
    return await asyncio.to_thread(verify_password, plain_password, password_hash)


# ---------------------------------------------------------------------------
# JWT Access Tokens (PyJWT HS256)
# ---------------------------------------------------------------------------

JWT_ALGORITHM = "HS256"


def create_access_token(
    *,
    user_id: str,
    email: str,
    is_admin: bool = False,
    expires_minutes: int | None = None,
) -> str:
    ttl = expires_minutes if expires_minutes is not None else settings.jwt_access_token_minutes
    now = datetime.now(timezone.utc)
    payload = {
        "sub": user_id,
        "email": email,
        "is_admin": is_admin,
        "type": "access",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=ttl)).timestamp()),
    }
    return jwt.encode(payload, secret_vault.jwt_signing_key, algorithm=JWT_ALGORITHM)


def decode_access_token(token: str) -> dict[str, Any]:
    try:
        payload = jwt.decode(
            token,
            secret_vault.jwt_signing_key,
            algorithms=[JWT_ALGORITHM],
            options={"require": ["exp", "sub", "type"]},
        )
    except jwt.ExpiredSignatureError as exc:
        raise GooglyError(
            status_code=401,
            detail="Access token has expired",
            code="TOKEN_EXPIRED",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc
    except jwt.InvalidTokenError as exc:
        raise GooglyError(
            status_code=401,
            detail="Invalid authentication credentials",
            code="INVALID_TOKEN",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc
    if payload.get("type") != "access":
        raise GooglyError(
            status_code=401,
            detail="Invalid token type",
            code="INVALID_TOKEN",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return payload


# ---------------------------------------------------------------------------
# Personal Access Tokens (PATs) for /mcp
# ---------------------------------------------------------------------------

PAT_PREFIX_LITERAL = "googly_pat_"

DEFAULT_MCP_SCOPES: list[str] = [
    "kb:read",
    "kb:write",
    "skills:read",
    "skills:write",
    "memory:read",
    "memory:write",
    "references:read",
    "references:write",
    "chats:read",
]


def generate_pat() -> tuple[str, str, str]:
    """Generate a Googly PAT.

    Returns (raw_token, token_prefix, sha256_token_hash).
    Format: googly_pat_<8-hex-prefix>_<32-byte-urlsafe-secret>
    """
    prefix = secrets.token_hex(4)  # 8 hex chars
    secret_part = secrets.token_urlsafe(32)
    raw_token = f"{PAT_PREFIX_LITERAL}{prefix}_{secret_part}"
    token_hash = hash_pat(raw_token)
    return raw_token, prefix, token_hash


def hash_pat(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def parse_pat_prefix(raw_token: str) -> str | None:
    if not raw_token or not raw_token.startswith(PAT_PREFIX_LITERAL):
        return None
    parts = raw_token.split("_", 3)  # ["googly", "pat", "<prefix>", "<secret>"]
    if len(parts) != 4 or not parts[2] or not parts[3]:
        return None
    return parts[2]


def verify_pat_hash(raw_token: str, stored_hash: str) -> bool:
    candidate = hash_pat(raw_token)
    return hmac.compare_digest(stored_hash, candidate)


# ---------------------------------------------------------------------------
# SSRF & External MCP Transport Validation
# ---------------------------------------------------------------------------

ALLOWED_STDIO_EXECUTABLES: frozenset[str] = frozenset({"npx", "uvx", "node", "python3"})


ALWAYS_FORBIDDEN_HOSTS: frozenset[str] = frozenset(
    {
        "169.254.169.254",
        "fd00:ec2::254",
        "metadata.google.internal",
        "metadata.goog",
        "metadata",
    }
)


def _is_forbidden_ip(ip_str: str) -> bool:
    try:
        ip = ipaddress.ip_address(ip_str)
    except ValueError:
        return True
    # Unwrap IPv4-mapped IPv6 addresses (e.g. ::ffff:127.0.0.1, ::ffff:169.254.169.254)
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped
    if str(ip) in ALWAYS_FORBIDDEN_HOSTS:
        return True
    return bool(
        not ip.is_global
        or ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    )


def validate_reference_url(url: str) -> str:
    """Validate a saved Reference URL against XSS schemes and obvious SSRF targets.

    - Strictly requires http:// or https:// scheme (blocks javascript:, data:, file:, etc.).
    - Blocks cloud metadata endpoints, localhost/internal hostnames, and private/loopback IP literals.
    """
    cleaned = (url or "").strip()
    parsed = urlparse(cleaned)
    scheme = (parsed.scheme or "").lower()
    hostname = (parsed.hostname or "").lower().strip("[]").rstrip(".")

    if scheme not in {"http", "https"} or not hostname:
        raise GooglyError(
            status_code=422,
            detail="Reference URL must use http:// or https:// with a valid hostname.",
            code="INVALID_URL",
        )

    if (
        hostname in ALWAYS_FORBIDDEN_HOSTS
        or hostname in {"localhost", "host.docker.internal"}
        or hostname.endswith(".local")
        or hostname.endswith(".internal")
    ):
        raise GooglyError(
            status_code=422,
            detail=f"Reference host '{hostname}' is not permitted (restricted/internal host).",
            code="SSRF_BLOCKED",
        )

    try:
        ipaddress.ip_address(hostname)
        if _is_forbidden_ip(hostname):
            raise GooglyError(
                status_code=422,
                detail=f"Reference host '{hostname}' targets a restricted/private IP address.",
                code="SSRF_BLOCKED",
            )
    except ValueError:
        pass

    return cleaned


def validate_outbound_url(
    url: str,
    *,
    allow_local_hosts: set[str] | bool | None = None,
) -> str:
    """Validate an external HTTP(S) URL against SSRF attacks.

    - Requires https scheme unless hostname is explicitly allowed via MCP_ALLOW_LOCAL_HOSTS.
    - Always blocks cloud metadata hosts/IPs (169.254.169.254, metadata.google.internal, etc.).
    - Resolves DNS records via socket.getaddrinfo and blocks private/loopback/link-local/
      multicast/reserved/unspecified/cloud-metadata IPs unless explicitly opted in.
    """
    cleaned = (url or "").strip()
    parsed = urlparse(cleaned)
    if not parsed.scheme or not parsed.hostname:
        raise GooglyError(
            status_code=422,
            detail="URL must include a valid scheme and hostname",
            code="INVALID_URL",
        )

    scheme = parsed.scheme.lower()
    hostname = parsed.hostname.lower().strip("[]").rstrip(".")

    # Never permit cloud metadata endpoints even if MCP_ALLOW_LOCAL_HOSTS is configured
    if hostname in ALWAYS_FORBIDDEN_HOSTS:
        raise GooglyError(
            status_code=422,
            detail=f"Target host '{hostname}' is a restricted cloud metadata endpoint.",
            code="SSRF_BLOCKED",
        )

    if allow_local_hosts is None:
        allowed_hosts = settings.mcp_allow_local_hosts_set
    elif isinstance(allow_local_hosts, bool):
        allowed_hosts = (
            {"localhost", "127.0.0.1", "::1", "host.docker.internal"}
            if allow_local_hosts
            else set()
        )
    else:
        allowed_hosts = {h.lower() for h in allow_local_hosts}
        if "*" in allowed_hosts:
            allowed_hosts = {"localhost", "127.0.0.1", "::1", "host.docker.internal"}

    is_explicitly_allowed_local = hostname in allowed_hosts

    if scheme == "https":
        pass
    elif scheme == "http" and is_explicitly_allowed_local:
        pass
    else:
        raise GooglyError(
            status_code=422,
            detail=(
                "Only HTTPS URLs are permitted for external endpoints "
                "(HTTP is allowed only for hosts in MCP_ALLOW_LOCAL_HOSTS)."
            ),
            code="SSRF_BLOCKED",
        )

    if is_explicitly_allowed_local:
        return cleaned

    # Reject raw IP literals pointing to forbidden ranges immediately
    try:
        ipaddress.ip_address(hostname)
        if _is_forbidden_ip(hostname):
            raise GooglyError(
                status_code=422,
                detail=f"Target host '{hostname}' resolves to a restricted/private IP address.",
                code="SSRF_BLOCKED",
            )
        return cleaned
    except ValueError:
        pass

    port = parsed.port or (443 if scheme == "https" else 80)
    try:
        addrinfo = socket.getaddrinfo(hostname, port, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise GooglyError(
            status_code=422,
            detail=f"Could not resolve hostname '{hostname}': {exc}",
            code="DNS_RESOLUTION_FAILED",
        ) from exc

    if not addrinfo:
        raise GooglyError(
            status_code=422,
            detail=f"No DNS records found for hostname '{hostname}'.",
            code="DNS_RESOLUTION_FAILED",
        )

    for _family, _socktype, _proto, _canonname, sockaddr in addrinfo:
        ip_str = sockaddr[0]
        if _is_forbidden_ip(ip_str):
            raise GooglyError(
                status_code=422,
                detail=(
                    f"Target host '{hostname}' resolved to restricted IP '{ip_str}'. "
                    "Configure MCP_ALLOW_LOCAL_HOSTS to explicitly permit local hosts."
                ),
                code="SSRF_BLOCKED",
            )

    return cleaned


def validate_stdio_command(command_config: dict[str, Any] | None, *, is_admin: bool) -> dict[str, Any]:
    """Validate stdio MCP server configuration per security policy."""
    if not settings.enable_local_stdio_mcp:
        raise GooglyError(
            status_code=403,
            detail="Local stdio MCP transport is disabled (set ENABLE_LOCAL_STDIO_MCP=true to enable).",
            code="STDIO_MCP_DISABLED",
        )
    if not is_admin:
        raise GooglyError(
            status_code=403,
            detail="Only workspace admins may configure stdio MCP servers.",
            code="ADMIN_REQUIRED",
        )
    if not isinstance(command_config, dict) or not command_config.get("command"):
        raise GooglyError(
            status_code=422,
            detail="stdio transport requires command object: {\"command\": \"npx\", \"args\": [...]}",
            code="INVALID_STDIO_COMMAND",
        )
    executable = str(command_config["command"]).strip()
    if executable not in ALLOWED_STDIO_EXECUTABLES:
        allowed = ", ".join(sorted(ALLOWED_STDIO_EXECUTABLES))
        raise GooglyError(
            status_code=422,
            detail=f"Executable '{executable}' is not allowed for stdio MCP. Allowed: {allowed}.",
            code="FORBIDDEN_STDIO_EXECUTABLE",
        )
    args = command_config.get("args", [])
    if not isinstance(args, list) or not all(isinstance(a, str) for a in args):
        raise GooglyError(
            status_code=422,
            detail="stdio command args must be a list of strings.",
            code="INVALID_STDIO_COMMAND",
        )
    return {"command": executable, "args": args}
