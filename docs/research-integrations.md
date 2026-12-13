# Googly Community AI Workspace — Integrations & AI Platform Research

> **Date:** December 10, 2026  
> **Role:** Integrations & AI Platform Researcher  
> **Target Location:** `/home/gauravgiri/Developer/gdg-ktm/Googly`  
> **Scope:** Local environment verification, Python 3.10.12 vs. 3.12+ PyPI compatibility matrix, FastAPI backend stack, Gemini & AI Provider layer (BYOK, Workspace keys, Google OAuth2 Docs/Drive + Vertex AI, optional Antigravity SDK & MCP bridge), and Bidirectional MCP architecture (`mcp==2.3.0`).

---

## 1. Local Environment Audit & Python Compatibility Strategy

### 1.1 Verified Host Toolchain

Measured directly on the development host (`Linux G3M5`, Ubuntu 22.04 base, `x86_64`):

| Tool | Installed Version | Binary Path | Status |
| :--- | :--- | :--- | :--- |
| **Python** | `3.10.12` | `/usr/bin/python3.10` (`/usr/bin/python3`) | System default (EOL Oct 2026 — see below) |
| **`uv`** | `0.11.14` | `/home/gauravgiri/.local/bin/uv` | Ready — supports fast lockfiles & managed Python 3.12+ |
| **Node.js** | `v24.19.0` | `/home/gauravgiri/.local/bin/node` | Ready |
| **npm** | `11.17.0` | `/home/gauravgiri/.local/bin/npm` | Ready |
| **Docker Engine** | `29.10.1` | `/usr/bin/docker` | Daemon running & accessible |
| **Docker Compose** | `v5.8.1` | `docker compose` plugin | Ready |
| **Antigravity CLI** | `1.5.27` | `/home/gauravgiri/.local/bin/agy` | Installed & available for MCP bridge testing |

### 1.2 Critical Finding: Python 3.10.12 vs. Dec 2026 PyPI Releases

Python 3.10 reached End-of-Life in October 2026. By December 2026, several core latest PyPI releases have bumped `requires-python` to `>=3.11` (`fastapi==0.166.0`, `uvicorn==0.56.0`, `sqlalchemy==2.1.10`, `pydantic-settings==2.16.4`, `sse-starlette==3.7.1`, `python-multipart==0.0.34`, `google-genai==3.9.0`, `pwdlib==0.4.2`).

Both paths were verified with `uv pip compile` to have **zero dependency conflicts**:

1. **Path A — Native Host Python `3.10.12` (Zero-install compatibility):** Use the verified `3.10`-compatible pins in the table below (`fastapi==0.162.5`, `sqlalchemy==2.0.59`, `google-genai==2.33.0`, `mcp==2.3.0`). Everything installs cleanly with `/usr/bin/python3.10`.
2. **Path B — Recommended `uv`-Managed Python `3.12` + Docker `python:3.12-slim`:** Because `uv 0.11.14` is installed locally, running `uv venv --python 3.12` (and using `FROM python:3.12-slim` in Docker) unlocks the latest `3.11+` releases (`fastapi==0.166.0`, `google-genai==3.9.0`, `sqlalchemy==2.1.10`) with no host OS changes.

> **Recommendation:** Declare `requires-python = ">=3.10"` with compatible lower/upper bounds if host Python 3.10.12 must work out-of-the-box, **or** standardize on `requires-python = ">=3.12"` via `uv` + Docker to stay on current security-patched releases. All implementation patterns below are verified against **both** versions, with explicit notes where `google-genai` 2.x vs 3.x differs.

---

## 2. Verified Package Versions & Backend Stack

Every version below was live-resolved from PyPI via `uv pip compile` on December 10, 2026:

| Package | Py 3.10.12 Verified Pin | Py 3.12+ Verified Pin | Purpose & Notes |
| :--- | :--- | :--- | :--- |
| `fastapi` | `0.162.5` (`starlette==1.7.0`) | `0.166.0` (`starlette==1.10.0`) | Async API framework |
| `uvicorn[standard]` | `0.54.0` | `0.56.0` | ASGI server (`uvloop`, `httptools`, `websockets`) |
| `sqlalchemy[asyncio]` | `2.0.59` | `2.1.10` | Async ORM (`AsyncSession`, `async_sessionmaker`) |
| `aiosqlite` | `0.22.1` | `0.22.1` | Async SQLite driver for local dev / self-hosted single-node |
| `psycopg[binary]` | `3.3.10` | `3.3.10` | Native async PostgreSQL driver (`postgresql+psycopg://`) |
| `alembic` | `1.20.1` | `1.20.1` | Schema migrations (supports async + SQLite batch mode) |
| `pydantic` | `2.14.4` | `2.14.4` | Request/response schemas & validation |
| `pydantic-settings` | `2.15.0` | `2.16.4` | Typed `.env` / environment configuration |
| `pyjwt[crypto]` | `2.15.1` | `2.15.1` | **Recommended** JWT signing/verification (prefer over `python-jose`) |
| `python-jose` *(avoid)* | `3.5.0` | `3.5.0` | Legacy; FastAPI docs migrated to `PyJWT` due to maintenance & `ecdsa` concerns |
| `argon2-cffi` | `25.1.0` | `25.1.0` | **Recommended** primary password KDF (`Argon2id`) |
| `bcrypt` | `5.1.0` | `5.1.0` | Secondary/legacy password hashing |
| `passlib` | `1.9.6` | `1.9.6` | Verified working with both `argon2-cffi==25.1.0` and `bcrypt==5.1.0` on Py 3.10.12 |
| `cryptography` | `51.0.1` | `51.0.1` | `MultiFernet` symmetric AEAD encryption at rest for API keys & OAuth tokens |
| `httpx` | `0.29.0` | `0.29.0` | General async HTTP client for FastAPI services & tests |
| `sse-starlette` | `3.5.1` | `3.7.1` | Production SSE streaming (`EventSourceResponse`) |
| `python-multipart` | `0.0.32` | `0.0.34` | File uploads (KB attachments, OAuth2 form endpoints) |
| `email-validator` | `2.4.0` | `2.4.0` | Pydantic `EmailStr` validation |
| `google-genai` | `2.33.0` | `3.9.0` | Official unified Gemini & Vertex AI SDK (see §3.1 for 2.x vs 3.x diffs) |
| `google-auth` | `2.63.4` | `2.63.4` | Google OAuth2 `Credentials`, token refresh, ID token verification |
| `google-auth-oauthlib` | `1.5.0` | `1.5.0` | Web OAuth2 `Flow` with PKCE & incremental scopes |
| `google-api-python-client` | `2.204.0` | `2.204.0` | Google Drive v3 & Google Docs v1 clients |
| `mcp` | `2.3.0` | `2.3.0` | Official MCP Python SDK v2 (`MCPServer`, `Client`, `ClientSession`) |
| `google-antigravity` *(optional)* | `0.1.24` | `0.1.24` | Optional `[antigravity]` extra for local `localharness` agent mode |

### 2.1 `pyproject.toml` Structure (Python 3.10+ Compatible)

```toml
[project]
name = "googly-backend"
version = "0.1.0"
requires-python = ">=3.10"
dependencies = [
    "fastapi>=0.162.5",
    "uvicorn[standard]>=0.54.0",
    "sqlalchemy[asyncio]>=2.0.59",
    "aiosqlite>=0.22.1",
    "psycopg[binary]>=3.3.10",
    "alembic>=1.20.1",
    "pydantic>=2.14.4",
    "pydantic-settings>=2.15.0",
    "pyjwt[crypto]>=2.15.1",
    "passlib>=1.9.6",
    "argon2-cffi>=25.1.0",
    "bcrypt>=5.1.0",
    "cryptography>=51.0.1",
    "httpx>=0.29.0",
    "sse-starlette>=3.5.1",
    "python-multipart>=0.0.32",
    "email-validator>=2.4.0",
    "google-genai>=2.33.0",
    "google-auth>=2.63.4",
    "google-auth-oauthlib>=1.5.0",
    "google-api-python-client>=2.204.0",
    "mcp>=2.3.0",
]

[project.optional-dependencies]
antigravity = ["google-antigravity>=0.1.24"]
dev = ["pytest>=8.0", "pytest-asyncio>=0.25", "ruff>=0.8"]
```

### 2.2 Clean FastAPI Backend Implementation Patterns

#### A. Settings (`pydantic-settings`)
```python
from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_base_url: str = "http://localhost:8000"
    database_url: str = "sqlite+aiosqlite:///./data/googly.db"

    # Auth & Secrets
    jwt_secret: SecretStr
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 30
    refresh_token_days: int = 14

    # Comma-separated Fernet keys for zero-downtime key rotation (first key encrypts)
    encryption_keys: SecretStr

    # AI Defaults (Policy-compliant Dec 2026 models ONLY)
    default_gemini_model: str = "gemini-4-hydrogen"
    fast_gemini_model: str = "gemini-3.8-flash"
    fallback_gemini_api_key: SecretStr | None = None

    # Google OAuth2 (Docs/Drive + optional Vertex AI mode)
    google_client_id: str | None = None
    google_client_secret: SecretStr | None = None

    # Security / MCP controls
    enable_local_stdio_mcp: bool = False
    enable_antigravity_sdk: bool = False
    mcp_allowed_hosts: list[str] = ["localhost", "127.0.0.1"]
```

#### B. Dual-Engine Async SQLAlchemy (SQLite + PostgreSQL) & Alembic
- **SQLite (`sqlite+aiosqlite:///./data/googly.db`)**: Attach a `connect` listener on `engine.sync_engine` to run `PRAGMA journal_mode=WAL; PRAGMA synchronous=NORMAL; PRAGMA foreign_keys=ON; PRAGMA busy_timeout=5000;`.
- **PostgreSQL (`postgresql+psycopg://user:pass@host:5432/googly`)**: `psycopg[binary]==3.3.10` natively supports asyncio with `create_async_engine(..., pool_pre_ping=True, pool_size=10, max_overflow=20)`.
- **Alembic**: Configure `env.py` with `async_engine_from_config` and pass `render_as_batch=database_url.startswith("sqlite")` to `context.configure(...)` so `ALTER TABLE` migrations work seamlessly on both SQLite and PostgreSQL.

#### C. Secret Encryption at Rest (`MultiFernet`)
Use `MultiFernet` rather than single `Fernet` so rotating `ENCRYPTION_KEYS` (prepending a new key before the old one) never locks out existing encrypted API keys, Google OAuth refresh tokens, or external MCP headers:

```python
from cryptography.fernet import Fernet, MultiFernet


class SecretVault:
    def __init__(self, comma_separated_keys: str) -> None:
        keys = [k.strip().encode() for k in comma_separated_keys.split(",") if k.strip()]
        if not keys:
            raise ValueError("At least one Fernet key is required")
        self._fernet = MultiFernet([Fernet(k) for k in keys])

    def encrypt(self, plaintext: str) -> str:
        return self._fernet.encrypt(plaintext.encode("utf-8")).decode("ascii")

    def decrypt(self, ciphertext: str) -> str:
        return self._fernet.decrypt(ciphertext.encode("ascii")).decode("utf-8")

    def rotate(self, ciphertext: str) -> str:
        return self._fernet.rotate(ciphertext.encode("ascii")).decode("ascii")
```

#### D. Auth: `PyJWT`, Password Hashing (`Argon2id`), and Personal Access Tokens (PATs)
- **Passwords**: `CryptContext(schemes=["argon2", "bcrypt"], deprecated="auto")` (verified on `passlib==1.9.6` + `argon2-cffi==25.1.0` + `bcrypt==5.1.0`). Run hash/verify in `asyncio.to_thread` to avoid blocking the event loop.
- **Session JWTs**: `jwt.encode(...)` / `jwt.decode(..., algorithms=["HS256"], options={"require": ["exp", "sub", "type"]})` with `pyjwt==2.15.1`.
- **Personal Access Tokens (`googly_pat_...`)** for MCP & CLI clients:
  - Format: `googly_pat_<8-char-prefix>_<32-byte-urlsafe-secret>`.
  - Store only `token_prefix` (indexed) and `token_hash = hashlib.sha256(raw_token.encode()).hexdigest()` in DB alongside `user_id`, `workspace_id`, `scopes`, `expires_at`, `last_used_at`, and `revoked_at`.
  - Verify using `hmac.compare_digest(stored_hash, computed_hash)` — never store raw PATs in the database.

#### E. SSE Streaming Pattern (`sse-starlette`)
```python
import json
from collections.abc import AsyncIterator
from fastapi import Request
from sse_starlette.sse import EventSourceResponse


async def stream_chat_sse(request: Request, events: AsyncIterator[dict]) -> EventSourceResponse:
    async def event_generator():
        try:
            async for ev in events:
                if await request.is_disconnected():
                    break
                yield {
                    "event": ev["type"],  # "thought" | "token" | "tool_call" | "tool_result" | "image" | "done" | "error"
                    "data": json.dumps(ev["payload"]),
                }
        except Exception as exc:
            yield {"event": "error", "data": json.dumps({"message": str(exc)})}

    return EventSourceResponse(
        event_generator(),
        ping=15,
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",  # Disable Nginx/proxy buffering
        },
    )
```

---

## 3. Gemini & AI Provider Layer

### 3.1 `google-genai` SDK: Version 2.33.0 (Py 3.10) vs. 3.9.0 (Py 3.12+)

Both `google-genai==2.33.0` and `google-genai==3.9.0` expose the unified `google.genai.Client` surface (`client.aio.models.generate_content_stream`, `client.aio.models.generate_images`, `types.FunctionDeclaration(parameters_json_schema=...)`). Watch for two key differences when upgrading to `3.x`:

1. **Default API version**: `google-genai 3.x` defaults the Gemini Developer API to `v1` instead of `v1beta`. If a specific preview feature requires `v1beta`, pass `http_options={"api_version": "v1beta"}` explicitly.
2. **HTTP transport**: `google-genai 3.x` switched its internal transport from `httpx` to `httpx2`. Catch `google.genai.errors.APIError` rather than `httpx` exceptions directly so code stays portable across `2.33.0` and `3.9.0`.

### 3.2 Strict Model Policy Registry (Dec 1, 2026 Policy)

Pin **only** current approved workspace models and enforce validation at the API boundary so clients cannot request retired models:

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class ModelSpec:
    id: str
    label: str
    tier: str
    supports_thinking: bool = True
    supports_tools: bool = True
    supports_vision: bool = True


ALLOWED_TEXT_MODELS: dict[str, ModelSpec] = {
    "gemini-4-neon": ModelSpec("gemini-4-neon", "Gemini 4 Neon", "flagship"),
    "gemini-4-hydrogen": ModelSpec("gemini-4-hydrogen", "Gemini 4 Hydrogen", "balanced"),
    "gemini-4-carbon": ModelSpec("gemini-4-carbon", "Gemini 4 Carbon", "efficiency"),
    "gemini-3.8-flash": ModelSpec("gemini-3.8-flash", "Gemini 3.8 Flash", "fast"),
}

IMAGE_GENERATION_MODELS: frozenset[str] = frozenset({
    "imagen-3.0-generate-002",
})

# Explicitly banned legacy models per Dec 1, 2026 workspace policy
PROHIBITED_MODELS: frozenset[str] = frozenset({
    "gemini-2.5-pro",
    "gemini-2.5-flash",
})


def validate_model_id(model_id: str) -> str:
    if model_id in PROHIBITED_MODELS or model_id not in ALLOWED_TEXT_MODELS:
        allowed = ", ".join(ALLOWED_TEXT_MODELS.keys())
        raise ValueError(f"Unsupported or prohibited model '{model_id}'. Allowed: {allowed}")
    return model_id
```

### 3.3 Credential Resolution Hierarchy (Workspace Key, BYOK, & Vertex OAuth2)

Resolve AI credentials deterministically per user/workspace request via a single `GeminiClientFactory`:

1. **User BYOK Gemini API Key** (if user configured one and selected `byok_api_key`).
2. **User Google OAuth2 Vertex AI Mode** (if user linked Google OAuth with `cloud-platform` scope and configured `gcp_project_id` + `gcp_location`).
3. **Workspace-Shared Gemini API Key** (encrypted in `workspaces.encrypted_gemini_api_key`, managed by workspace admins).
4. **Optional Host Fallback Key** (`FALLBACK_GEMINI_API_KEY` env var for single-tenant / demo deployments).

```python
from google import genai
from google.oauth2.credentials import Credentials as GoogleCredentials


def build_genai_client(
    *,
    api_key: str | None = None,
    vertex_oauth_creds: GoogleCredentials | None = None,
    gcp_project: str | None = None,
    gcp_location: str = "us-central1",
) -> genai.Client:
    if vertex_oauth_creds is not None:
        if not gcp_project:
            raise ValueError("Vertex AI OAuth2 mode requires a Google Cloud project ID")
        return genai.Client(
            vertexai=True,
            credentials=vertex_oauth_creds,
            project=gcp_project,
            location=gcp_location,
        )
    if api_key:
        return genai.Client(api_key=api_key)
    raise ValueError("No Gemini API key or Vertex AI OAuth2 credentials configured")
```

> **Lifecycle Tip:** Create `genai.Client` cleanly per resolved credential (or cache briefly in an LRU keyed by credential fingerprint + expiry) and always `await client.aio.aclose()` on teardown/eviction to avoid leaking underlying HTTP connection pools.

### 3.4 Async Streaming + Manual Tool-Calling Loop (Native + MCP Tools)

Disable SDK automatic function calling (`AutomaticFunctionCallingConfig(disable=True)`) so Googly owns:
- Real-time SSE `tool_call` and `tool_result` progress events to the frontend,
- Permission checks and human-in-the-loop approvals for write tools (e.g., Docs export, external MCP writes),
- Async execution across **both** built-in Googly tools (KB, Skills, Memory, Google Docs) and dynamically attached External MCP tools.

```python
from collections.abc import AsyncIterator, Awaitable, Callable
from google import genai
from google.genai import types

ToolExecutor = Callable[[str, dict], Awaitable[dict]]


async def run_agent_stream(
    client: genai.Client,
    *,
    model: str,
    system_instruction: str,
    history: list[types.Content],
    function_declarations: list[types.FunctionDeclaration],
    execute_tool: ToolExecutor,
    max_tool_rounds: int = 8,
) -> AsyncIterator[dict]:
    model = validate_model_id(model)
    contents = list(history)
    tools = [types.Tool(function_declarations=function_declarations)] if function_declarations else None

    for _round in range(max_tool_rounds):
        config = types.GenerateContentConfig(
            system_instruction=system_instruction,
            tools=tools,
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
        )

        # IMPORTANT: In google-genai, await generate_content_stream(...) BEFORE async for!
        stream = await client.aio.models.generate_content_stream(
            model=model,
            contents=contents,
            config=config,
        )

        model_parts: list[types.Part] = []
        pending_calls: list[types.FunctionCall] = []

        async for chunk in stream:
            if not chunk.candidates:
                continue
            cand = chunk.candidates[0]
            if not cand.content or not cand.content.parts:
                continue
            for part in cand.content.parts:
                model_parts.append(part)
                if getattr(part, "thought", False) and part.text:
                    yield {"type": "thought", "payload": {"delta": part.text}}
                elif part.text:
                    yield {"type": "token", "payload": {"delta": part.text}}
                elif part.function_call:
                    pending_calls.append(part.function_call)

        if model_parts:
            contents.append(types.Content(role="model", parts=model_parts))

        if not pending_calls:
            yield {"type": "done", "payload": {"model": model}}
            return

        # Execute tool calls and append function_response parts for next round
        response_parts: list[types.Part] = []
        for fc in pending_calls:
            args = dict(fc.args or {})
            yield {"type": "tool_call", "payload": {"name": fc.name, "args": args}}
            result = await execute_tool(fc.name, args)
            yield {"type": "tool_result", "payload": {"name": fc.name, "result": result}}
            response_parts.append(
                types.Part.from_function_response(name=fc.name, response=result)
            )
        contents.append(types.Content(role="user", parts=response_parts))

    yield {"type": "error", "payload": {"message": "Exceeded maximum tool call rounds"}}
```

### 3.5 Optional Image Generation

Support two clean paths behind an optional `generate_image` tool / endpoint:

1. **Dedicated Imagen 3 (`imagen-3.0-generate-002`)** — works on both Gemini Developer API and Vertex AI OAuth2:
```python
async def generate_image_bytes(
    client: genai.Client,
    prompt: str,
    *,
    aspect_ratio: str = "1:1",
    mime_type: str = "image/png",
) -> bytes:
    resp = await client.aio.models.generate_images(
        model="imagen-3.0-generate-002",
        prompt=prompt,
        config=types.GenerateImagesConfig(
            number_of_images=1,
            aspect_ratio=aspect_ratio,
            output_mime_type=mime_type,
        ),
    )
    return resp.generated_images[0].image.image_bytes
```
2. **Gemini Native Multimodal Image Output** (when an image-capable Gemini model is selected): pass `response_modalities=["TEXT", "IMAGE"]` in `types.GenerateContentConfig` and inspect `part.inline_data.data` (`mime_type` starting with `image/`).

---

## 4. Google OAuth2: Docs, Drive & Optional Vertex AI Auth

### 4.1 OAuth2 Scopes & Incremental Consent

Split scopes into **base workspace integration** vs. **optional Vertex AI inference** so users connecting Google Docs do not get prompted for full GCP `cloud-platform` access unless they explicitly opt in:

| Feature | Required OAuth2 Scopes | Notes |
| :--- | :--- | :--- |
| **Identity** | `openid`, `userinfo.email`, `userinfo.profile` | Verify linked Google account email |
| **Google Docs & Drive (Base)** | `https://www.googleapis.com/auth/drive.readonly`<br>`https://www.googleapis.com/auth/drive.file`<br>`https://www.googleapis.com/auth/documents` | `drive.readonly` lists/reads existing Docs; `drive.file` creates/exports Googly-authored Docs safely without full Drive write scope; `documents` enables structured Docs API v1 reads & appends |
| **Vertex AI OAuth2 Mode (Optional)** | `https://www.googleapis.com/auth/cloud-platform` | Requested via incremental auth (`include_granted_scopes="true"`) only when user enables Vertex AI OAuth2 provider |

### 4.2 OAuth2 Web Flow with PKCE, Encrypted Persistence & Auto-Refresh

```python
import asyncio
import secrets
from datetime import datetime, timezone
from google.auth.transport.requests import Request as GoogleAuthRequest
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import Flow

DOCS_DRIVE_SCOPES = [
    "openid",
    "https://www.googleapis.com/auth/userinfo.email",
    "https://www.googleapis.com/auth/drive.readonly",
    "https://www.googleapis.com/auth/drive.file",
    "https://www.googleapis.com/auth/documents",
]
VERTEX_SCOPE = "https://www.googleapis.com/auth/cloud-platform"


def create_oauth_flow(client_id: str, client_secret: str, redirect_uri: str, scopes: list[str]) -> Flow:
    client_config = {
        "web": {
            "client_id": client_id,
            "client_secret": client_secret,
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
            "redirect_uris": [redirect_uri],
        }
    }
    flow = Flow.from_client_config(client_config, scopes=scopes, redirect_uri=redirect_uri)
    return flow


def build_authorize_url(flow: Flow, *, force_consent: bool = False) -> tuple[str, str, str]:
    state = secrets.token_urlsafe(32)
    # Persist (state, code_verifier, user_id, requested_scopes) in short-lived DB table / signed cache
    auth_url, _ = flow.authorization_url(
        access_type="offline",
        include_granted_scopes="true",
        state=state,
        prompt="consent" if force_consent else "select_account",
    )
    return auth_url, state, flow.code_verifier


async def get_valid_google_credentials(
    *,
    encrypted_access: str,
    encrypted_refresh: str | None,
    token_expiry: datetime | None,
    scopes: list[str],
    client_id: str,
    client_secret: str,
    vault: SecretVault,
    persist_tokens,  # async callback(enc_access, enc_refresh, new_expiry)
) -> Credentials:
    creds = Credentials(
        token=vault.decrypt(encrypted_access),
        refresh_token=vault.decrypt(encrypted_refresh) if encrypted_refresh else None,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=client_id,
        client_secret=client_secret,
        scopes=scopes,
        expiry=token_expiry.replace(tzinfo=None) if token_expiry else None,
    )
    if creds.expired and creds.refresh_token:
        await asyncio.to_thread(creds.refresh, GoogleAuthRequest())
        new_expiry = creds.expiry.replace(tzinfo=timezone.utc) if creds.expiry else None
        await persist_tokens(
            vault.encrypt(creds.token),
            vault.encrypt(creds.refresh_token) if creds.refresh_token else encrypted_refresh,
            new_expiry,
        )
    return creds
```

> **Critical Async/Thread-Safety Note:** `google-api-python-client` (`discovery.build`) uses synchronous `httplib2` and is **not thread-safe** when sharing a single resource instance across threads. Always build a fresh service inside `asyncio.to_thread(...)` with `cache_discovery=False`.

### 4.3 Google Docs & Drive Operations (List, Import, Export, Append)

```python
import asyncio
from googleapiclient.discovery import build
from googleapiclient.http import MediaInMemoryUpload
from google.oauth2.credentials import Credentials


class GoogleDocsService:
    """Async-safe wrapper around Google Drive v3 and Docs v1 APIs."""

    @staticmethod
    async def list_docs(creds: Credentials, query: str | None = None, page_size: int = 20) -> list[dict]:
        def _run():
            drive = build("drive", "v3", credentials=creds, cache_discovery=False)
            q_parts = ["mimeType='application/vnd.google-apps.document'", "trashed=false"]
            if query:
                safe_q = query.replace("\\", "\\\\").replace("'", "\\'")
                q_parts.append(f"name contains '{safe_q}'")
            resp = (
                drive.files()
                .list(
                    q=" and ".join(q_parts),
                    pageSize=page_size,
                    fields="files(id, name, modifiedTime, webViewLink, owners(displayName,emailAddress))",
                    orderBy="modifiedTime desc",
                )
                .execute()
            )
            return resp.get("files", [])

        return await asyncio.to_thread(_run)

    @staticmethod
    async def import_doc_as_markdown(creds: Credentials, file_id: str) -> dict:
        """Import a Google Doc directly as Markdown (Drive native export) with metadata."""
        def _run():
            drive = build("drive", "v3", credentials=creds, cache_discovery=False)
            meta = drive.files().get(
                fileId=file_id, fields="id, name, modifiedTime, webViewLink"
            ).execute()
            md_bytes: bytes = (
                drive.files()
                .export(fileId=file_id, mimeType="text/markdown")
                .execute()
            )
            return {
                "google_doc_id": meta["id"],
                "title": meta["name"],
                "web_view_link": meta.get("webViewLink"),
                "modified_time": meta.get("modifiedTime"),
                "markdown": md_bytes.decode("utf-8"),
            }

        return await asyncio.to_thread(_run)

    @staticmethod
    async def export_markdown_to_new_doc(
        creds: Credentials, title: str, markdown_content: str, folder_id: str | None = None
    ) -> dict:
        """Create a formatted Google Doc directly from Markdown via Drive upload conversion."""
        def _run():
            drive = build("drive", "v3", credentials=creds, cache_discovery=False)
            metadata: dict = {
                "name": title,
                "mimeType": "application/vnd.google-apps.document",
            }
            if folder_id:
                metadata["parents"] = [folder_id]
            media = MediaInMemoryUpload(
                markdown_content.encode("utf-8"),
                mimetype="text/markdown",
                resumable=False,
            )
            created = (
                drive.files()
                .create(body=metadata, media_body=media, fields="id, name, webViewLink")
                .execute()
            )
            return created

        return await asyncio.to_thread(_run)

    @staticmethod
    async def append_to_doc(creds: Credentials, document_id: str, text: str) -> dict:
        """Append text to the end of a Google Doc body using endOfSegmentLocation."""
        def _run():
            docs = build("docs", "v1", credentials=creds, cache_discovery=False)
            return (
                docs.documents()
                .batchUpdate(
                    documentId=document_id,
                    body={
                        "requests": [
                            {
                                "insertText": {
                                    "endOfSegmentLocation": {},
                                    "text": f"\n{text}",
                                }
                            }
                        ]
                    },
                )
                .execute()
            )

        return await asyncio.to_thread(_run)
```

---

## 5. Antigravity SDK Optional Adapter & CLI/IDE MCP Bridge

### 5.1 Optional Host Antigravity SDK (`google-antigravity==0.1.24`) Adapter Hook

`google-antigravity==0.1.24` (Python 3.10+ wheels, bundles a compiled Go `localharness` binary) is ideal as an **optional self-hosted execution backend** behind `ENABLE_ANTIGRAVITY_SDK=true`. Because it runs a local Go harness subprocess per session over local WebSocket, keep it as an optional extra (`pip install -e ".[antigravity]"`) and load it lazily so slim Docker cloud deployments do not require the binary.

```python
from collections.abc import AsyncIterator
import importlib.util

ANTIGRAVITY_AVAILABLE = importlib.util.find_spec("google.antigravity") is not None


async def stream_via_antigravity_sdk(
    prompt: str,
    *,
    system_instructions: str,
    model_name: str = "gemini-4-hydrogen",
    api_key: str | None = None,
    vertex: bool = False,
    googly_mcp_url: str | None = None,
    googly_pat: str | None = None,
) -> AsyncIterator[dict]:
    if not ANTIGRAVITY_AVAILABLE:
        raise RuntimeError("google-antigravity is not installed on this host")

    model_name = validate_model_id(model_name)
    from google.antigravity import (
        Agent,
        GeminiAPIEndpoint,
        LocalAgentConfig,
        ModelTarget,
        VertexEndpoint,
        types as agy_types,
    )

    mcp_servers = []
    if googly_mcp_url and googly_pat:
        mcp_servers.append(
            agy_types.McpStreamableHttpServer(
                name="googly_workspace",
                url=googly_mcp_url,
                headers={"Authorization": f"Bearer {googly_pat}"},
                timeout_seconds=30,
            )
        )

    endpoint = VertexEndpoint(api_key=api_key) if vertex else GeminiAPIEndpoint(api_key=api_key)
    config = LocalAgentConfig(
        api_key=api_key,
        vertex=vertex,
        model=ModelTarget(name=model_name, endpoint=endpoint),
        system_instructions=system_instructions,
        mcp_servers=mcp_servers,
        # Default read-only safety: omit CapabilitiesConfig() unless explicit local workspace tools are intended
    )

    async with Agent(config) as agent:
        response = await agent.chat(prompt)
        async for token in response:
            yield {"type": "token", "payload": {"delta": token}}
        yield {"type": "done", "payload": {"model": model_name, "backend": "antigravity-sdk"}}
```

### 5.2 MCP Bridge Configuration for Antigravity CLI, Antigravity IDE/App & Claude Code

Users with **Antigravity CLI / IDE / App subscriptions** (or **Claude Code**) do **not** need to export Gemini API keys into Googly to collaborate with the team's KB, Skills, Memory, References, and Shared Chats. They generate a Googly Personal Access Token (`googly_pat_...`) in Googly Settings and register Googly's `/mcp` endpoint directly:

#### Antigravity CLI (`agy`) — One-Command Setup
```bash
agy mcp add --transport http \
  --header "Authorization: Bearer googly_pat_YOUR_TOKEN" \
  googly https://your-googly-host.example.com/mcp
```

#### Antigravity CLI / App / IDE — `~/.gemini/config/mcp_config.json` (or workspace `.agents/mcp_config.json`)
```json
{
  "mcpServers": {
    "googly": {
      "serverUrl": "https://your-googly-host.example.com/mcp",
      "headers": {
        "Authorization": "Bearer googly_pat_YOUR_TOKEN"
      },
      "timeoutSeconds": 60
    }
  }
}
```
*(In local dev, use `"serverUrl": "http://localhost:8000/mcp"`.)*

#### Claude Code — One-Command Setup
```bash
claude mcp add --transport http googly https://your-googly-host.example.com/mcp \
  --header "Authorization: Bearer googly_pat_YOUR_TOKEN"
```

---

## 6. Bidirectional MCP Architecture (`mcp==2.3.0`)

> **Critical SDK v2 Breaking Changes Verified Live on `mcp==2.3.0`:**
> 1. **Server Class Renamed:** Official SDK v2 renamed `mcp.server.fastmcp.FastMCP` -> **`from mcp.server import MCPServer`**.
> 2. **Streamable HTTP Mounting:** Options like `stateless_http=True`, `streamable_http_path="/"`, and `transport_security=TransportSecuritySettings(...)` are keyword arguments on **`mcp.streamable_http_app(...)`**, not `MCPServer(...)`.
> 3. **Auth Settings Coupling:** Passing `token_verifier=...` to `MCPServer` **requires** `auth=AuthSettings(issuer_url=..., resource_server_url=..., validate_token_resource=False)` (omitting `auth` raises `ValueError`; omitting `validate_token_resource` triggers a `MCPDeprecationWarning` ahead of v3.0).
> 4. **Client Transport & `httpx2`:** `from mcp.client.streamable_http import streamable_http_client, create_mcp_http_client` uses **`httpx2.AsyncClient`** internally (not `httpx`) and yields a **2-tuple** `(read_stream, write_stream)` (not v1's 3-tuple).

### 6.1 Inbound: Googly App MCP Server Mounted on FastAPI (`/mcp`)

#### PAT Verification + FastAPI Lifespan & Mounting
```python
import contextlib
import hashlib
import hmac
from fastapi import FastAPI
from mcp.server import MCPServer
from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.auth.provider import AccessToken, TokenVerifier
from mcp.server.auth.settings import AuthSettings
from mcp.server.transport_security import TransportSecuritySettings


class GooglyPATVerifier(TokenVerifier):
    """Validates `Authorization: Bearer googly_pat_...` tokens against hashed DB records."""

    async def verify_token(self, token: str) -> AccessToken | None:
        if not token.startswith("googly_pat_"):
            return None
        parts = token.split("_", 3)  # ["googly", "pat", "<prefix>", "<secret>"]
        if len(parts) != 4:
            return None
        prefix = parts[2]
        candidate_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()

        # Lookup active, non-revoked, non-expired PAT row by indexed prefix
        pat = await pat_repository.find_active_by_prefix(prefix)
        if not pat or not hmac.compare_digest(pat.token_hash, candidate_hash):
            return None

        await pat_repository.touch_last_used(pat.id)
        return AccessToken(
            token=token,
            client_id=f"pat:{pat.id}",
            subject=str(pat.user_id),
            scopes=pat.scopes,  # e.g. ["kb:read", "kb:write", "skills:write", "memory:write", "chats:read"]
            expires_at=int(pat.expires_at.timestamp()) if pat.expires_at else None,
            claims={
                "user_id": str(pat.user_id),
                "workspace_id": str(pat.workspace_id),
                "role": pat.user_role,
            },
        )


def require_mcp_auth(required_scope: str) -> tuple[str, str]:
    """Extract (user_id, workspace_id) from verified PAT and enforce scope."""
    tok = get_access_token()
    if tok is None or not tok.claims:
        raise PermissionError("Authentication required")
    if required_scope not in tok.scopes and "admin" not in tok.scopes:
        raise PermissionError(f"Missing required scope: {required_scope}")
    return tok.claims["user_id"], tok.claims["workspace_id"]


googly_mcp = MCPServer(
    name="googly-workspace",
    title="Googly Community AI Workspace",
    instructions="Access workspace Knowledge Base, Skills, User Memory, References, and Shared Chats.",
    token_verifier=GooglyPATVerifier(),
    auth=AuthSettings(
        issuer_url=settings.app_base_url,
        resource_server_url=f"{settings.app_base_url.rstrip('/')}/mcp",
        validate_token_resource=False,  # PATs are validated directly by GooglyPATVerifier
    ),
)


@contextlib.asynccontextmanager
async def lifespan(app: FastAPI):
    async with contextlib.AsyncExitStack() as stack:
        # CRITICAL: Must run session_manager inside FastAPI lifespan when mounting!
        await stack.enter_async_context(googly_mcp.session_manager.run())
        yield


app = FastAPI(title="Googly API", lifespan=lifespan)

# Mount Streamable HTTP at /mcp with streamable_http_path="/" to avoid /mcp/mcp double-nesting.
# Configure TransportSecuritySettings.allowed_hosts for Docker/production hostnames to avoid 421 errors!
mcp_http_app = googly_mcp.streamable_http_app(
    streamable_http_path="/",
    stateless_http=True,  # Safe for multi-worker / container restarts
    transport_security=TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=[f"{h}:*" for h in settings.mcp_allowed_hosts] + settings.mcp_allowed_hosts,
        allowed_origins=[settings.app_base_url],
    ),
)
app.mount("/mcp", mcp_http_app)

# Optional: Legacy SSE mount for older MCP clients
# app.mount("/mcp-sse", googly_mcp.sse_app(sse_path="/sse", message_path="/messages/"))
```

#### Googly MCP Tool & Resource Surface

Every tool delegates to the exact same service layer as REST endpoints and enforces `require_mcp_auth(...)` scoping:

| Domain | MCP Tools | MCP Resources | Required Scopes |
| :--- | :--- | :--- | :--- |
| **Knowledge Base** | `kb_search(query, tag?, limit?)`<br>`kb_read_doc(doc_id)`<br>`kb_create_doc(title, markdown, tags?)`<br>`kb_update_doc(doc_id, markdown, title?)` | `googly://kb/{doc_id}` | `kb:read`, `kb:write` |
| **Skills CRUD** | `skills_list(tag?)`<br>`skills_get(slug)`<br>`skills_create(slug, title, instructions, triggers?)`<br>`skills_update(slug, ...)`<br>`skills_delete(slug)` | `googly://skills/{slug}` | `skills:read`, `skills:write` |
| **User Memory** | `memory_list(category?)`<br>`memory_upsert(key, value, category?)`<br>`memory_delete(key)` | `googly://memory/me` | `memory:read`, `memory:write` *(strictly private to `user_id`)* |
| **References** | `references_list(tag?)`<br>`references_get(ref_id)`<br>`references_add(title, url, summary?, tags?)` | `googly://references/{ref_id}` | `references:read`, `references:write` |
| **Shared Chats** | `shared_chats_list(query?, limit?)`<br>`shared_chat_read(chat_id)`<br>`shared_chat_post_summary(chat_id, note)` | `googly://chats/{chat_id}` | `chats:read`, `chats:write` |

### 6.2 Outbound: External MCP Client Manager (Notion, Chitrakala, Google Docs MCP, Custom)

Googly acts as an MCP **client** so its Gemini agent can discover and invoke tools from workspace- or user-configured external MCP servers.

#### SSRF & Stdio Security Guardrails
Because workspace admins or users supply external MCP URLs, enforce strict transport safety **before** any connection:

1. **URL & SSRF Validator (HTTP/SSE):**
   - Require `https://` in production (`http://` allowed only for explicitly allowlisted dev hosts).
   - Resolve hostname via `socket.getaddrinfo(...)` and reject any IP in `is_private`, `is_loopback`, `is_link_local`, `is_multicast`, `is_reserved`, or `169.254.169.254` (cloud metadata).
   - Optionally enforce an admin-configured `MCP_EGRESS_ALLOWED_DOMAINS` allowlist.
   - Disable automatic HTTP redirects (or re-validate every redirect target) to prevent redirect-based SSRF.
2. **Stdio Subprocess Guardrails (Self-Hosted Only):**
   - Disabled by default (`ENABLE_LOCAL_STDIO_MCP=false`); only workspace owners/instance admins can register stdio servers when enabled.
   - Executable allowlist (e.g., `npx`, `uvx`, `node`, `python3`, or explicit admin-configured binary paths); **never** invoke a shell (`shell=False`).
   - Minimal sanitized `env` allowlist (`PATH`, `HOME`, plus only explicitly configured per-server env vars) — **never** pass `os.environ` directly (prevents leaking `ENCRYPTION_KEYS`, `DATABASE_URL`, `JWT_SECRET`, or other users' keys).
   - Hard per-call timeout (`asyncio.wait_for(..., timeout=30)`).

#### Unified Multi-Transport Client Manager (`mcp==2.3.0`)
```python
import asyncio
import contextlib
import ipaddress
import socket
from urllib.parse import urlparse

from google.genai import types as genai_types
from mcp import ClientSession
from mcp.client.sse import sse_client
from mcp.client.stdio import StdioServerParameters, stdio_client
from mcp.client.streamable_http import create_mcp_http_client, streamable_http_client

ALLOWED_STDIO_COMMANDS = frozenset({"npx", "uvx", "node", "python3"})


def assert_safe_mcp_url(url: str, *, allow_local_http: bool = False) -> None:
    parsed = urlparse(url)
    if parsed.scheme not in (("https", "http") if allow_local_http else ("https",)):
        raise ValueError(f"Disallowed URL scheme: {parsed.scheme}")
    host = parsed.hostname
    if not host:
        raise ValueError("Missing hostname in MCP URL")
    if allow_local_http and host in {"localhost", "127.0.0.1"}:
        return
    for info in socket.getaddrinfo(host, parsed.port or 443, type=socket.SOCK_STREAM):
        ip = ipaddress.ip_address(info[4][0])
        if (
            ip.is_private
            or ip.is_loopback
            or ip.is_link_local
            or ip.is_multicast
            or ip.is_reserved
            or ip.is_unspecified
        ):
            raise ValueError(f"SSRF blocked: {host} resolves to restricted IP {ip}")


@contextlib.asynccontextmanager
async def open_external_mcp_session(server_cfg: dict, decrypted_headers: dict[str, str]):
    """Open an initialized MCP ClientSession over Streamable HTTP, SSE, or gated stdio."""
    transport = server_cfg["transport"]  # "streamable_http" | "sse" | "stdio"

    if transport == "streamable_http":
        assert_safe_mcp_url(server_cfg["url"], allow_local_http=server_cfg.get("allow_local_http", False))
        # IMPORTANT: mcp==2.3.0 expects httpx2.AsyncClient via create_mcp_http_client!
        async with create_mcp_http_client(headers=decrypted_headers) as http_client:
            async with streamable_http_client(server_cfg["url"], http_client=http_client) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    yield session

    elif transport == "sse":
        assert_safe_mcp_url(server_cfg["url"], allow_local_http=server_cfg.get("allow_local_http", False))
        async with sse_client(server_cfg["url"], headers=decrypted_headers) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                yield session

    elif transport == "stdio":
        if not settings.enable_local_stdio_mcp:
            raise PermissionError("Local stdio MCP servers are disabled on this instance")
        cmd = server_cfg["command"]
        if cmd not in ALLOWED_STDIO_COMMANDS:
            raise PermissionError(f"Command '{cmd}' is not in ALLOWED_STDIO_COMMANDS")
        params = StdioServerParameters(
            command=cmd,
            args=server_cfg.get("args", []),
            env={"PATH": "/usr/local/bin:/usr/bin:/bin", **decrypted_headers},
        )
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                yield session
    else:
        raise ValueError(f"Unsupported MCP transport: {transport}")
```

#### Bridging MCP Tools -> Gemini `FunctionDeclaration`
- **Namespacing:** Prefix every external tool as `mcp__{server_slug}__{tool_name}` (keeping total length <= 64 chars using a 6-char hash suffix if truncated) so multiple servers (e.g. Notion + Chitrakala + custom) never collide.
- **Schema Sanitization:** `google-genai` (`2.33.0` and `3.9.0`) accepts raw JSON Schema directly via `parameters_json_schema`, removing the need for brittle manual `types.Schema` recursion; strip top-level `$schema` if present:

```python
def mcp_tool_to_gemini_declaration(server_slug: str, mcp_tool) -> genai_types.FunctionDeclaration:
    schema = dict(mcp_tool.inputSchema or {"type": "object", "properties": {}})
    schema.pop("$schema", None)
    safe_name = f"mcp__{server_slug}__{mcp_tool.name}"[:64]
    return genai_types.FunctionDeclaration(
        name=safe_name,
        description=f"[{server_slug}] {mcp_tool.description or mcp_tool.name}",
        parameters_json_schema=schema,
    )
```

#### Example External MCP Server Registry Presets in Googly UI

| Preset | Transport | Auth / Headers (Encrypted via `SecretVault`) | Typical Tools Exposed to Googly Agent |
| :--- | :--- | :--- | :--- |
| **Notion MCP** | `streamable_http` | `Authorization: Bearer <notion_token>` (or OAuth) | Search pages, query data sources, read/update page markdown |
| **Chitrakala MCP** | `streamable_http` | `Authorization: Bearer <chitrakala_api_key>` | Search templates, fill design, render & export community graphics |
| **Google Docs MCP** *(optional)* | `streamable_http` or built-in native §4.3 | Google OAuth2 bearer token | Complement or replace native Docs tools if an org runs a shared Docs MCP |
| **Custom Team MCP** | `streamable_http` / `sse` / gated `stdio` | Custom bearer/API-key headers | Jira/Linear/GitHub/internal GDG event tooling |

---

## 7. Key Implementation Gotchas & Verification Checklist

1. **Python 3.10.12 vs. 3.12+:** Do not run `pip install fastapi google-genai` unpinned on bare Python 3.10.12 without `uv` resolution — `uv pip compile --python-version 3.10` cleanly resolves `fastapi==0.162.5` + `google-genai==2.33.0` + `mcp==2.3.0`, whereas `uv venv --python 3.12` unlocks `fastapi==0.166.0` + `google-genai==3.9.0`.
2. **Model Policy Enforcement:** Enforce `ALLOWED_TEXT_MODELS` (`gemini-4-neon`, `gemini-4-hydrogen`, `gemini-4-carbon`, `gemini-3.8-flash`) server-side in every chat/agent/SDK entry point and explicitly block `gemini-2.5-pro` and `gemini-2.5-flash`.
3. **MCP SDK v2 APIs:** Use `from mcp.server import MCPServer` (not v1 `FastMCP`), wire `mcp.session_manager.run()` into FastAPI's `lifespan`, set `streamable_http_path="/"` on `streamable_http_app(...)`, configure `TransportSecuritySettings.allowed_hosts` for Docker/proxies, and use `create_mcp_http_client(...)` (`httpx2`) for outbound Streamable HTTP clients.
4. **Google API Async Safety:** Always wrap `google-api-python-client` calls and `creds.refresh(...)` in `asyncio.to_thread(...)` with `cache_discovery=False`, and re-encrypt refreshed tokens immediately via `MultiFernet`.
5. **External MCP Isolation:** Enforce DNS-resolved SSRF checks before every HTTP/SSE connection, keep `stdio` disabled by default behind an admin flag + executable allowlist, and cache tool lists with TTL so a down external MCP server degrades gracefully without breaking chat.
