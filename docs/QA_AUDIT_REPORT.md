# Googly — Principal QA & Security Audit Report

**Audit Date:** 2026-12-10  
**Scope:** `/home/gauravgiri/Developer/gdg-ktm/Googly/backend/` and `/home/gauravgiri/Developer/gdg-ktm/Googly/frontend/`  
**Non-Modification Guarantee:** `/home/gauravgiri/Developer/gdg-ktm/devfest-nepal-2026` was NOT modified.  
**Final Verdict:** **PASS — All contract mismatches, security findings, and build checks verified and resolved.**

---

## 1. Executive Summary

A full end-to-end contract alignment, security policy, and build verification audit was conducted across all FastAPI routers, Pydantic schemas, SQLAlchemy models, services, Next.js App Router pages, React components, and the typed API/SSE client (`frontend/src/lib/api.ts`).

- **Backend Test Suite:** `16 passed, 0 failed` (`backend/.venv/bin/pytest -v`), including 6 newly added security & contract regression tests in `backend/tests/test_security_and_contracts.py`.
- **Frontend Type & Production Build:** `npx tsc --noEmit && npm run build` passed cleanly with **0 TypeScript errors, 0 ESLint errors, and 16/16 routes built** (Next.js 15.5.29).
- **Critical & High Findings Fixed:** 6 security/privacy issues and 10 frontend↔backend contract/UI bugs were identified and fixed.

---

## 2. Frontend ↔ Backend API Contract Matrix

Every URL path, HTTP method, query parameter, request body, response payload, and SSE frame type was cross-checked between `frontend/src/lib/api.ts`, `frontend/src/lib/types.ts`, React components, `backend/app/routers/*.py`, and `backend/app/schemas/*.py`.

| Domain | Endpoints Verified | Status | Notes / Fixes Applied |
| :--- | :--- | :--- | :--- |
| **Health** | `GET /health`, `GET /api/v1/health` | **PASS** | Matches `HealthOut` (`status`, `version`, `database`, `default_model`, `antigravity_available`). |
| **Auth** | `POST /api/v1/auth/register`, `POST /api/v1/auth/login`, `GET/PATCH /api/v1/auth/me`, `GET/PATCH /api/v1/auth/profile` | **FIXED & PASS** | Added `byok_gemini_key_masked` to frontend `UserOut`, guarded `vertex_enabled` OAuth update against null decryption, and added `/auth/profile` aliases. |
| **Invites** | `GET/POST /api/v1/invites`, `GET /api/v1/invites/{token}/verify`, `GET /api/v1/invites/{token}`, `POST /api/v1/invites/{token}/accept`, `DELETE /api/v1/invites/{id}` | **FIXED & PASS** | Added missing `invited_by_name` to backend `InviteVerifyOut` (used by `invite/[token]/page.tsx`) plus `GET /{token}` and `POST /{token}/accept` routes. |
| **Team & Settings** | `GET /api/v1/team/members` (`/team`), `PATCH /api/v1/team/members/{id}`, `GET /api/v1/settings/models`, `GET/PATCH /api/v1/settings/workspace` (`/settings`), `PUT /api/v1/settings/me/ai`, `POST /api/v1/settings/ai/test` | **FIXED & PASS** | Aligned `test_ai_connection` credential resolution order (`byok → vertex_oauth → workspace_key → env_fallback`), enforced `cloud-platform` scope check when enabling Vertex, and masked/hid other members' private BYOK metadata in `/team/members`. |
| **Knowledge Base** | `GET/POST /api/v1/kb`, `GET/PATCH/DELETE /api/v1/kb/{id_or_slug}`, `GET /api/v1/kb/{id}/revisions`, `POST /api/v1/kb/{id}/approve`, `POST /api/v1/kb/{id}/reject` | **PASS** | Search/filter params (`q`, `category`, `evidence_tag`, `status`, `tag`), RBAC (`pending_review` for non-admins), and revision snapshots fully aligned. |
| **Skills** | `GET/POST /api/v1/skills`, `GET/PATCH/DELETE /api/v1/skills/{id_or_slug}`, `GET /api/v1/skills/{id_or_slug}/export`, `POST /api/v1/skills/import` | **FIXED & PASS** | Added typed `api.skills.exportMarkdown()` and `api.skills.importMarkdown()` wrappers to `frontend/src/lib/api.ts`. |
| **References** | `GET/POST /api/v1/references`, `GET/PATCH/DELETE /api/v1/references/{id}`, `POST /api/v1/references/{id}/promote` | **FIXED & PASS** | Added strict `validate_reference_url()` (scheme + SSRF checks) across REST, MCP, and built-in chat tool, plus frontend safe-URL rendering guard. |
| **Memories** | `GET/POST /api/v1/memories`, `PATCH/DELETE /api/v1/memories/{id}`, `POST /api/v1/memories/{id}/promote` | **FIXED & PASS** | Added `api.memories.promote()` in `api.ts`, wired `MemoryPanel.tsx` to call `/promote`, and validated `source_chat_id` FK existence in `memories.py`. |
| **Chats & SSE** | `GET/POST /api/v1/chats`, `GET /api/v1/chats/shared`, `GET/PATCH/DELETE /api/v1/chats/{id}`, `POST /api/v1/chats/{id}/stream` (`/messages`), `PATCH /api/v1/chats/{id}/share`, `POST/DELETE /api/v1/chats/{id}/collaborators`, `POST /api/v1/chats/{id}/fork`, `GET /api/v1/shared/{slug}`, `POST /api/v1/shared/{slug}/fork`, `promote-kb`, `save-memory` | **FIXED & PASS** | All 9 SSE event types (`user_message`, `status`, `citations`, `tool_call`, `tool_result`, `thought`, `token`, `done`, `error`) and payload keys verified. Added missing typed wrappers in `api.ts`, constrained `evidence_tag`/`scope` literals, fixed BM25 citation score display in `ContextInspector.tsx`, and fixed streaming cleanup on error in `shared/[slug]/page.tsx`. |
| **Google Docs OAuth2** | `GET /status`, `POST /authorize`, `GET /callback`, `DELETE /disconnect`, `GET /docs`, `GET /docs/{id}`, `POST /docs/{id}/import`, `POST /docs/export`, `POST /docs/{id}/append` | **FIXED & PASS** | Added `?google=error&error=...` OAuth failure toast handling in `frontend/src/app/(workspace)/integrations/page.tsx`. |
| **External MCP** | `GET/POST/PATCH/DELETE /api/v1/integrations/mcp-servers*` (& `/mcp-servers*`), `POST .../test`, `POST .../call-tool` | **FIXED & PASS** | Added typed `api.mcp.callTool()` to `api.ts`; SSRF and `stdio` guards verified on create, update, test, and runtime tool calls. |
| **App MCP Server & PATs** | `GET/POST/DELETE /api/v1/integrations/mcp-tokens*` (& `/mcp-tokens*`), `GET .../client-configs`, `POST /mcp`, `GET /mcp/info` | **FIXED & PASS** | Added typed `api.mcp.getClientConfigs()` to `api.ts`. All 12 MCP tools + 3 resources verified with PAT scope & isolation checks. |
| **Social Studio** | `GET/POST/PATCH/DELETE /api/v1/social-designs*` (& `/social/designs*`), `GET /social/presets` (`/templates`), `GET /social/assets`, `GET /social/assets/{filename}`, `POST /social-designs/generate` (`/social/generate`) | **FIXED & PASS** | Added `/social/templates` & `/social-designs/templates` + `/social/designs/{id}` aliases, added `getPresets()`/`listAssets()` in `api.ts`, and fixed `SocialCanvas.tsx` to resolve backend-relative `/api/...` image URLs against `API_BASE_URL`. |
| **Global Search** | `GET /api/v1/search?q=&scope=` | **FIXED & PASS** | Added `memories` scope to frontend `SearchScope`, `SearchResultsOut`, and `CommandPalette.tsx` (`mem:` filter chip + result rendering). |

---

## 3. Security & Policy Audit Checklist

| Security Control | Status | Verification Details |
| :--- | :--- | :--- |
| **Encryption at Rest (`MultiFernet`) & Secret Non-Disclosure** | **PASS (Hardened)** | Confirmed `User.byok_gemini_key_enc`, `User.google_oauth_tokens_enc`, `WorkspaceSettings.workspace_gemini_key_enc`, `WorkspaceSettings.google_client_secret_enc`, and `McpServer.headers_enc` use `SecretVault` (`MultiFernet` with key rotation). No plaintext secrets are ever returned after creation. Hardened `team.py`/`serializers.py` to omit other users' `byok_gemini_key_masked` and `google_email` in `/team/members`, and added `scrub_secret_from_text()` to scrub decrypted API keys from exception strings in `settings.py`, `agent_orchestrator.py`, and `social_ai.py`. |
| **Strict Gemini Model Allowlist (Dec 1, 2026 Policy)** | **PASS** | Confirmed `validate_gemini_model()` restricts models strictly to `gemini-4-neon`, `gemini-4-hydrogen`, `gemini-4-carbon`, `gemini-4-argon`, and `gemini-3.8-flash` and rejects `gemini-2.5-*` with HTTP `422` (`code: "PROHIBITED_MODEL"`) across Settings, Chat create/update/stream, and Social Studio generate. |
| **User Memory Isolation (REST & `/mcp`)** | **PASS** | Confirmed User A (including workspace admins) cannot read, edit, delete, or promote User B's `scope="user"` memories via REST (`/api/v1/memories*`, `/api/v1/search`) or MCP (`list_memories`, `googly://memory/me`). |
| **Chat Privacy & Share Mode Immutability** | **FIXED & PASS** | **Fixed Critical IDOR:** Removed `user.is_admin` bypass from `_compute_access()` (`chats.py`) and `_can_user_read_chat()` (`app_mcp.py`). Private chats are now strictly inaccessible (HTTP `403` / MCP `isError: true`) to all non-collaborators, including admins. Verified `workspace_view` and `link_view` chats cannot be mutated or streamed by non-collaborators. |
| **SSRF & Stored XSS Protections** | **FIXED & PASS** | **Fixed High SSRF Bypass:** In `security.py` `validate_outbound_url()`, fixed `is_explicitly_allowed_local` so `MCP_ALLOW_LOCAL_HOSTS=true` ONLY allows explicit local hostnames (`localhost`, `127.0.0.1`, `::1`, `host.docker.internal`) and **always** blocks cloud metadata hosts (`169.254.169.254`, `fd00:ec2::254`, `metadata.google.internal`, `metadata.goog`) and IPv4-mapped IPv6 addresses (`::ffff:127.0.0.1`, `::ffff:169.254.169.254`). Added `validate_reference_url()` across `references.py`, `app_mcp.py`, and `agent_orchestrator.py` + frontend `isSafeHttpUrl()` guard in `ReferencesPanel.tsx` to block `javascript:`, `data:`, `file://`, and private/metadata IPs. |
| **No Hardcoded Secrets & Zero PII CSV Seeding** | **PASS** | Static scan confirmed zero hardcoded API keys or credentials. Inspected `seed.py` and `backend/data/googly.db`: strictly seeds 15 curated Markdown KB docs, 6 built-in skills, 26 global memories, 24 official references, and 2 starter social designs — zero `.csv` or `.xlsx` files from `devfest-nepal-2026`. |
| **CORS Policy** | **PASS** | Verified `CORSMiddleware` allows `http://localhost:3000` (and `http://127.0.0.1:3000`) cleanly via automated `OPTIONS /api/v1/health` preflight test. |

---

## 4. Bugs Fixed Summary

### Security & Privacy Fixes
1. **Private Chat & View-Only Access Control Hardening (`backend/app/routers/chats.py`, `backend/app/services/app_mcp.py`)**: Removed `is_admin` read/edit bypass on private and view-only chats so private threads are isolated from all non-collaborators across REST and `/mcp`, and `workspace_view`/`link_view` chats cannot be mutated by non-collaborators.
2. **SSRF Metadata Bypass & IPv4-Mapped IPv6 Fix (`backend/app/security.py`)**: Prevented `MCP_ALLOW_LOCAL_HOSTS=true` from allowing `169.254.169.254` / `metadata.google.internal`, unwrapped `IPv6Address.ipv4_mapped`, and checked `not ip.is_global`.
3. **Reference URL XSS & SSRF Validation (`backend/app/security.py`, `backend/app/routers/references.py`, `backend/app/services/app_mcp.py`, `backend/app/services/agent_orchestrator.py`, `frontend/src/components/memory/ReferencesPanel.tsx`)**: Enforced `http://`/`https://` scheme and blocked private/loopback/metadata hosts on save, with frontend `isSafeHttpUrl` defense-in-depth on `<a>` rendering.
4. **Team Roster Private Field Isolation (`backend/app/schemas/serializers.py`, `backend/app/routers/team.py`)**: Scoped `byok_gemini_key_masked`, `has_byok_key`, `google_connected`, `google_email`, and `vertex_enabled` to the authenticated user's own profile in `/api/v1/team/members`.
5. **Exception Secret Scrubbing (`backend/app/security.py`, `backend/app/routers/settings.py`, `backend/app/services/agent_orchestrator.py`, `backend/app/services/social_ai.py`)**: Scrubbed decrypted Gemini API keys from error messages returned by test/chat/social endpoints.
6. **Vertex AI Scope & Credential Precedence Alignment (`backend/app/routers/settings.py`, `backend/app/routers/auth.py`)**: Enforced `cloud-platform` OAuth scope check before enabling `vertex_enabled`, aligned `/settings/ai/test` credential precedence with `ai_provider.py`, and guarded `auth.py` against null OAuth decryption.

### Contract & UI Alignment Fixes
7. **Invite Verifier Payload & Aliases (`backend/app/schemas/auth.py`, `backend/app/routers/invites.py`)**: Populated `invited_by_name` on `InviteVerifyOut` and added `GET /api/v1/invites/{token}` and `POST /api/v1/invites/{token}/accept` endpoints.
8. **Route Aliases & Input Literals (`backend/app/routers/auth.py`, `backend/app/routers/team.py`, `backend/app/routers/settings.py`, `backend/app/routers/social_designs.py`, `backend/app/routers/chats.py`, `backend/app/routers/memories.py`)**: Added `/auth/profile`, `/team`, `/settings`, `/social/templates`, `/social-designs/templates`, and `/social/designs/{id}` aliases; enforced `EvidenceTagLiteral`/`MemoryScopeLiteral` on chat message actions; validated `source_chat_id` FK in `memories.py`.
9. **Frontend API Client & Type Completeness (`frontend/src/lib/types.ts`, `frontend/src/lib/api.ts`, `frontend/src/components/memory/MemoryPanel.tsx`, `frontend/src/components/settings/AiAuthPanel.tsx`, `frontend/src/components/layout/CommandPalette.tsx`)**: Added missing client wrappers (`skills.exportMarkdown/importMarkdown`, `memories.promote`, `chats.listShared/fork/promoteMessageToKb/saveMessageAsMemory`, `mcp.callTool/getClientConfigs`, `socialDesigns.getPresets/listAssets`), wired `MemoryPanel` to `api.memories.promote()`, surfaced `byok_gemini_key_masked` in `AiAuthPanel`, and added `memories` results to `CommandPalette`.
10. **Runtime UI Bug Fixes (`frontend/src/components/studio/SocialCanvas.tsx`, `frontend/src/components/chat/ContextInspector.tsx`, `frontend/src/app/(workspace)/integrations/page.tsx`, `frontend/src/app/shared/[slug]/page.tsx`)**: Resolved backend-relative `/api/...` social asset URLs against `API_BASE_URL` on canvas render, fixed BM25 citation score formatting (`score 10.0` instead of `1000%`), surfaced Google OAuth callback `?google=error` toasts, and cleared stale streaming bubbles on error/close in shared collaborative chat.

---

## 5. Verification Commands & Outputs

```bash
# Backend unit, integration, contract, and security audit tests
cd /home/gauravgiri/Developer/gdg-ktm/Googly/backend && .venv/bin/pytest -v
# Result: 16 passed in 3.76s

# Frontend TypeScript check + Next.js production build
cd /home/gauravgiri/Developer/gdg-ktm/Googly/frontend && npx tsc --noEmit && npm run build
# Result: Compiled successfully, Linting & type check passed, 16/16 pages built cleanly
```
