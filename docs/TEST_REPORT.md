# Googly — Test & E2E Verification Report

**Date:** 2026-12-10  
**Scope:** Backend Pytest Suite, Frontend TypeScript & Production Build, and Live Full-Stack E2E Smoke Verification (`127.0.0.1:8000` + `127.0.0.1:3000`).  
**Overall Verdict:** **PASS (100% pass rate — 30/30 backend pytest tests, 20/20 live E2E HTTP/SSR checks, 0 TypeScript/build errors)**

---

## 1. Backend Pytest Suite Summary

**Command:**
```bash
cd /home/gauravgiri/Developer/gdg-ktm/Googly/backend && /home/gauravgiri/Developer/gdg-ktm/Googly/backend/.venv/bin/pytest -v
```

**Result:** **30 passed, 0 failed** (1 third-party OpenTelemetry deprecation warning) in `9.01s`.

### Fixture Architecture (`backend/tests/conftest.py`)
- Uses isolated temporary SQLite databases under pytest `tmp_path` so the default seeded database (`backend/data/googly.db`) is never modified.
- `test_session_factory` + `client`: runs `init_db(test_engine)` + `run_seed()` and exposes an `httpx.AsyncClient` via `httpx.ASGITransport(app=app)`.
- `unseeded_session_factory` + `unseeded_client`: runs `init_db(test_engine)` with zero pre-seeded users to verify first-admin bootstrap via `POST /api/v1/auth/register`.

### Test Module Breakdown

| Test File | Tests | Coverage | Status |
| --- | :---: | --- | :---: |
| `tests/test_auth_team_invites.py` | 2 | Bootstrap first admin on empty DB, login, `/api/v1/auth/me`, invite create/verify/accept, email mismatch (403), used-invite (410), RBAC enforcement (settings, invites, KB approval, team roles) | PASS |
| `tests/test_seed_and_kb.py` | 2 | DevFest Nepal 2026 seed counts (15 KB docs, 6 skills, 24 references, 26 global memories [10 guardrails / 6 open / 10 resolved], 2 starter social designs), zero PII CSV/XLSX data, `seed_database` idempotency (all 0 inserts on re-run), KB search, revision history (v1–v3), non-admin `pending_review` -> admin `published` approval | PASS |
| `tests/test_skills_refs_memory.py` | 3 | Skills CRUD, role tag filter, built-in delete protection, `SKILL.md` export; References CRUD & promote to Global KB; strict User A vs User B memory isolation + promote admin user memory -> Global Memory | PASS |
| `tests/test_security_and_models.py` | 3 | Strict Gemini model allowlist (`gemini-4-neon`, `gemini-3.8-flash`, `gemini-4-hydrogen` accepted; `gemini-2.5-pro` & `gemini-2.5-flash` return 422 `PROHIBITED_MODEL` across settings/chat/stream/social); direct SQLite verification that `WorkspaceSettings.workspace_gemini_key_enc` & `User.byok_gemini_key_enc` store ciphertext `!= plaintext` and never leak in API responses; SSRF blocking (`422 SSRF_BLOCKED`) on `http://169.254.169.254/latest/meta-data`, `http://127.0.0.1:9999`, private/metadata IPs | PASS |
| `tests/test_chats_and_sharing.py` | 1 | Chat create, share modes (`private` blocked for User B, `workspace_view` read-only, `link_view` public via `/api/v1/shared/{slug}`, `workspace_collab` editable), fork shared chat, promote message to KB (RBAC), save message to memory, graceful actionable `AI_KEY_NOT_CONFIGURED` SSE error event | PASS |
| `tests/test_mcp_server.py` | 1 | PAT creation (`googly_pat_...`), `GET /mcp/info`, `POST /mcp` JSON-RPC 2.0 `initialize`, `tools/list` (all 12 tools), `tools/call` (`search_knowledge_base`, `list_skills`, `save_memory`, `list_memories`, `add_reference`, `upsert_kb_document` RBAC), 401 on missing/invalid/revoked PAT, `/api/v1/mcp-tokens/client-configs` (Antigravity CLI, Claude Code, Cursor) | PASS |
| `tests/test_google_and_social.py` | 2 | Google Docs integration status & PKCE OAuth2 URL validation; Social Studio templates/presets (6 templates, 2 themes, 5 aspect ratios), DevFest speaker assets listing + image serving + path traversal protection, full CRUD for social designs | PASS |
| `tests/test_core_platform.py` | 7 | Core platform unit & integration suite (health, SecretVault rotation, PAT hashing, allowlist, SSRF, auth/settings, KB/skills/refs/memories/search) | PASS |
| `tests/test_ai_mcp_social_google.py` | 3 | End-to-end AI chat, all 12 MCP tools + MCP resources, external MCP stdio guard, Google OAuth, Social Studio | PASS |
| `tests/test_security_and_contracts.py` | 6 | SSRF IPv4-mapped IPv6/metadata hardening, Reference XSS/SSRF blocking, secret scrubbing, private chat isolation, team secret privacy, CORS & contract aliases | PASS |

---

## 2. Frontend TypeScript & Production Build Verification

| Check | Command | Result |
| --- | --- | --- |
| TypeScript Check | `cd /home/gauravgiri/Developer/gdg-ktm/Googly/frontend && npx tsc --noEmit` | **PASS** (exit 0, 0 errors) |
| Production Build | `cd /home/gauravgiri/Developer/gdg-ktm/Googly/frontend && npm run build` | **PASS** (exit 0, 16/16 static pages generated, 0 lint/type errors) |

---

## 3. Live Full-Stack E2E Smoke Verification

Executed against real running Uvicorn (`127.0.0.1:8000` with an isolated temporary SQLite database) and Next.js production server (`npm run start -- -p 3000 -H 127.0.0.1`). Both child process groups were cleanly terminated via `try/finally` and the temporary database was deleted automatically.

**Result:** **20/20 passed, 0 failed** (0 background processes remaining on ports 8000 or 3000; default `backend/data/googly.db` untouched).

### Live Backend HTTP & MCP Checks (8/8 Passed)

| Endpoint / Action | HTTP Status | Verification Detail | Result |
| --- | :---: | --- | :---: |
| `GET /api/v1/health` | 200 | `status="ok"`, `database="sqlite"`, `default_model="gemini-4-hydrogen"` | PASS |
| `POST /api/v1/auth/register` | 201 | Registered `e2e.smoke@gdgkathmandu.org` and issued JWT | PASS |
| `GET /api/v1/kb` | 200 | `total=15` seeded DevFest Nepal 2026 KB documents | PASS |
| `GET /api/v1/skills` | 200 | `total=6` seeded built-in GDG skills | PASS |
| `GET /api/v1/social/designs` | 200 | `total=2` seeded starter social designs | PASS |
| `POST /mcp` (`initialize`) | 200 | Valid JSON-RPC 2.0 response, `protocolVersion="2025-03-26"`, `googly-workspace` | PASS |
| `POST /mcp` (`tools/list`) | 200 | Returned all `12` workspace MCP tools | PASS |
| `POST /mcp` (`tools/call` `search_knowledge_base`) | 200 | `isError=false`, `hits=8` for query `"Siman Giri"` | PASS |

### Live Frontend Production SSR Page Checks (12/12 Passed)

| Route | HTTP Status | SSR / Runtime Error Check | Result |
| --- | :---: | --- | :---: |
| `/login` | 200 | Valid HTML, 0 SSR error markers | PASS |
| `/register` | 200 | Valid HTML, 0 SSR error markers | PASS |
| `/chat` | 200 | Valid HTML, 0 SSR error markers | PASS |
| `/kb` | 200 | Valid HTML, 0 SSR error markers | PASS |
| `/knowledge` | 200 | Valid HTML, 0 SSR error markers | PASS |
| `/skills` | 200 | Valid HTML, 0 SSR error markers | PASS |
| `/references` | 200 | Valid HTML, 0 SSR error markers | PASS |
| `/memory` | 200 | Valid HTML, 0 SSR error markers | PASS |
| `/studio` | 200 | Valid HTML, 0 SSR error markers | PASS |
| `/integrations` | 200 | Valid HTML, 0 SSR error markers | PASS |
| `/team` | 200 | Valid HTML, 0 SSR error markers | PASS |
| `/settings` | 200 | Valid HTML, 0 SSR error markers | PASS |

---

## 4. Environment Cleanliness Verification

- `ss -tlnp | grep -E ':(3000|8000)\b'` confirmed **zero** remaining listeners on ports 3000 and 8000.
- Temporary E2E SQLite database created under `/tmp/googly_live_e2e_*` was automatically removed; `backend/data/googly.db` remains intact and unpolluted.
