# Googly — Principal Architecture & Engineering Contract Blueprint

> **Product:** Googly — GDG Kathmandu Community AI Workspace  
> **Repository Root:** `/home/gauravgiri/Developer/gdg-ktm/Googly/`  
> **Status:** Authoritative Engineering Contract (Single Source of Truth for Parallel Backend & Frontend Implementation)  
> **Date:** December 10, 2026  
> **Synthesized From:** `research-domain-seed.md`, `research-integrations.md`, `research-ui-ux.md`

This blueprint locks every file path, database column, JSON contract, SSE frame, MCP tool schema, security invariant, model allowlist, and UI token so Backend and Frontend Engineer Agents can build independently in parallel with **zero integration mismatches**.

---

## 1. System Overview & Core Stack

### 1.1 Architecture Diagram

```text
+--------------------------------------------------------------------------------------------------+
|  EXTERNAL CLIENTS (Antigravity CLI / Claude Code / Cursor)                                       |
|  Auth: Authorization: Bearer googly_pat_<prefix>_<secret>                                        |
+------------------------------------------------+-------------------------------------------------+
                                                 | Streamable HTTP JSON-RPC 2.0
                                                 v (/mcp, /mcp/info)
+-----------------------------------+    +---------------------------------------------------------+
|  FRONTEND (Next.js App Router)    |    |  BACKEND (FastAPI · Python 3.10+ / 3.12 Docker)         |
|  Port 3000 · TypeScript · TW v4   |    |  Port 8000 · SQLAlchemy 2.0 Async                       |
|  - AI Chat (POST SSE Streaming)   |--->|  - /api/v1/* REST + SSE API                             |
|  - Knowledge Base (Split MD)      |<---|  - /mcp Inbound Googly MCP Server (12 tools)            |
|  - Skills Studio (SKILL.md)       |    |  - Agent Orchestrator (RAG + Skills + Memory + Tools)   |
|  - References & Memory            |    |  - SecretVault (MultiFernet from GOOGLY_SECRET_KEY)     |
|  - Social Studio (HTML5 Canvas)   |    |  - SSRF-Guarded External MCP Client Manager             |
|  - Integrations & MCP Hub         |    |  - Google OAuth2 + Docs/Drive Service                   |
|  - Team & Settings                |    +-----------+--------------------+--------------------+---+
+-----------------------------------+                |                    |                    |
                                                     v                    v                    v
                                          +------------------+  +------------------+  +------------------+
                                          | SQLite (default) |  | Gemini API /     |  | External MCPs    |
                                          | or PostgreSQL    |  | Vertex AI OAuth2 |  | (HTTP/SSE/stdio) |
                                          | (DATABASE_URL)   |  | + Google Docs    |  | + Optional agy   |
                                          +------------------+  +------------------+  +------------------+
```

### 1.2 Verified Runtime & Package Matrix

| Layer | Technology | Host / Target Version | Key Packages |
| :--- | :--- | :--- | :--- |
| **Backend** | FastAPI + SQLAlchemy 2.0 Async | Python `>=3.10` (`3.10.12` host / `3.12-slim` Docker) | `fastapi>=0.162.5`, `uvicorn[standard]>=0.54.0`, `sqlalchemy[asyncio]>=2.0.59`, `aiosqlite>=0.22.1`, `psycopg[binary]>=3.3.10`, `alembic>=1.20.1`, `pydantic>=2.14.4`, `pydantic-settings>=2.15.0`, `pyjwt[crypto]>=2.15.1`, `passlib>=1.9.6`, `argon2-cffi>=25.1.0`, `bcrypt>=5.1.0`, `cryptography>=51.0.1`, `httpx>=0.29.0`, `sse-starlette>=3.5.1`, `python-multipart>=0.0.32`, `email-validator>=2.4.0`, `google-genai>=2.33.0`, `google-auth>=2.63.4`, `google-auth-oauthlib>=1.5.0`, `google-api-python-client>=2.204.0`, `mcp>=2.3.0` |
| **Frontend** | Next.js App Router + React 19 | Node `v24.19.0`, npm `11.17.0` | `next`, `react`, `react-dom`, `typescript`, `tailwindcss` (v4), `lucide-react`, `react-markdown`, `remark-gfm`, `clsx`, `tailwind-merge` |
| **Database** | SQLite (default) / PostgreSQL | SQLite WAL / Postgres 16 | Controlled solely via `DATABASE_URL` |
| **Optional Extra** | Antigravity SDK | `google-antigravity>=0.1.24` | Behind `ENABLE_ANTIGRAVITY_SDK=true` & optional `[antigravity]` extra |

---

## 2. Repository Layout & Environment Contract

### 2.1 Exact Directory Tree (`/home/gauravgiri/Developer/gdg-ktm/Googly/`)

```text
Googly/
├── README.md                          # Quickstart, architecture summary, MCP setup, env guide
├── .env.example                       # Canonical documented environment variables
├── docker-compose.yml                 # backend (8000), frontend (3000), optional postgres profile
├── docs/
│   ├── ARCHITECTURE.md                # THIS DOCUMENT (authoritative contract)
│   ├── research-domain-seed.md
│   ├── research-integrations.md
│   └── research-ui-ux.md
├── backend/
│   ├── Dockerfile                     # python:3.12-slim + uv
│   ├── pyproject.toml                 # requires-python = ">=3.10", verified pins
│   ├── alembic.ini
│   ├── alembic/
│   │   ├── env.py                     # Async Alembic with render_as_batch for SQLite
│   │   └── versions/
│   ├── data/                          # Default SQLite DB dir (gitignored)
│   ├── tests/
│   │   ├── conftest.py
│   │   ├── test_auth_and_security.py
│   │   ├── test_kb_skills_memory.py
│   │   ├── test_chats_and_models.py
│   │   ├── test_mcp_server.py
│   │   └── test_social_designs.py
│   └── app/
│       ├── __init__.py
│       ├── main.py                    # FastAPI app, CORS, lifespan (init_db + seed), routers
│       ├── config.py                  # pydantic-settings Settings
│       ├── database.py                # Async engine (SQLite WAL + Postgres), Base, get_db
│       ├── models.py                  # All 14 exact SQLAlchemy 2.0 ORM models
│       ├── schemas.py                 # Pydantic v2 request/response DTOs
│       ├── security.py                # MultiFernet SecretVault, Argon2id, PyJWT, PAT, SSRF
│       ├── deps.py                    # FastAPI auth dependencies (get_current_user, require_admin)
│       ├── seed.py                    # Idempotent DevFest Nepal 2026 / GDG Kathmandu seeder
│       ├── services/
│       │   ├── ai_provider.py         # Model allowlist, credential resolution, Gemini + Imagen + agy
│       │   ├── agent_orchestrator.py  # System prompt, KB RAG, Skills, Memory, manual tool loop
│       │   ├── google_docs.py         # OAuth2 PKCE flow + Drive v3 / Docs v1 async wrapper
│       │   ├── external_mcp.py        # SSRF-guarded Streamable HTTP / SSE / stdio MCP client
│       │   ├── kb_service.py          # Search, revisions, RBAC publish/review workflow
│       │   └── social_ai.py           # Structured AI Copy & Design generator grounded in KB
│       └── routers/
│           ├── auth.py                # /api/v1/auth/*
│           ├── invites.py             # /api/v1/invites/*
│           ├── team.py                # /api/v1/team/*
│           ├── settings.py            # /api/v1/settings/*
│           ├── kb.py                  # /api/v1/kb/*
│           ├── skills.py              # /api/v1/skills/*
│           ├── references.py          # /api/v1/references/*
│           ├── memories.py            # /api/v1/memories/*
│           ├── chats.py               # /api/v1/chats/* & /api/v1/shared/*
│           ├── integrations_google.py # /api/v1/integrations/google/*
│           ├── integrations_mcp.py    # /api/v1/integrations/mcp-servers/* & mcp-tokens/*
│           ├── social_designs.py      # /api/v1/social-designs/*
│           ├── search.py              # /api/v1/search
│           └── mcp_server.py          # /mcp (JSON-RPC 2.0 Streamable HTTP) & /mcp/info
└── frontend/
    ├── Dockerfile                     # node:24-slim
    ├── package.json
    ├── tsconfig.json
    ├── next.config.ts
    ├── postcss.config.mjs
    ├── public/
    │   └── brand/                     # Optional copied speaker/logo assets
    └── src/
        ├── app/
        │   ├── layout.tsx             # Fonts (Plus Jakarta Sans, Inter, JetBrains Mono), ThemeProvider
        │   ├── globals.css            # Tailwind v4 + exact CSS design tokens (light/dark)
        │   ├── login/page.tsx         # Sign in / Register / Invite acceptance
        │   ├── invite/[token]/page.tsx# Direct invite onboarding route
        │   ├── page.tsx               # Redirect or New Chat workspace
        │   ├── (workspace)/           # Authenticated AppShell layout
        │   │   ├── layout.tsx         # Sidebar + CommandPalette + ToastProvider
        │   │   ├── chat/page.tsx      # New Chat (role-aware starters)
        │   │   ├── chat/[id]/page.tsx # Active Chat + SSE streaming + Context Inspector
        │   │   ├── kb/page.tsx        # Knowledge Base library + Proposals queue + Editor
        │   │   ├── kb/[id]/page.tsx   # Deep-linked KB Document
        │   │   ├── skills/page.tsx    # Skills Studio grid & structured SKILL.md editor
        │   │   ├── memory/page.tsx    # References Collector + Personal/Global Memory Manager
        │   │   ├── studio/page.tsx    # Social Post Designer Studio (HTML5 Canvas)
        │   │   ├── integrations/page.tsx # Google Docs/Drive, External MCP, Googly MCP Hub
        │   │   └── settings/page.tsx  # Team Roster, Invites, AI Keys, Vertex, Antigravity Guide
        │   └── shared/[slug]/page.tsx # Shared thread view (view-only or collaborate)
        ├── lib/
        │   ├── api.ts                 # Typed REST client + POST SSE stream parser
        │   ├── types.ts               # Exact TypeScript interfaces matching §5 API contracts
        │   ├── auth.tsx               # AuthContext (JWT storage, login/logout, currentUser)
        │   ├── theme.tsx              # Light/Dark theme context
        │   ├── brand-tokens.ts        # Neo-Tactile Blueprint & Dark Blocky DevFest canvas tokens
        │   └── canvas-renderer.ts     # Pure HTML5 2D high-DPI Social Studio renderer & PNG export
        └── components/
            ├── layout/                # AppShell, Sidebar, CommandPalette, TopBar
            ├── chat/                  # ChatComposer, MessageList, ToolCallAccordion, ContextInspector, ShareModal
            ├── kb/                    # KbList, KbEditor, ProposalQueueDrawer, GoogleDocImportModal
            ├── skills/                # SkillGrid, SkillEditor
            ├── memory/                # ReferencesTab, MemoryTab
            ├── studio/                # StudioInspector, StudioCanvas, StudioGallery, AiBriefBar
            ├── integrations/          # GoogleDriveTab, ExternalMcpTab, GooglyMcpTab
            ├── settings/              # TeamTab, AiAuthTab, WorkspaceGeneralTab
            └── ui/                    # Reusable Linear-styled primitives (Button, Badge, Modal, Toast, Tabs)
```

### 2.2 Canonical `.env.example`

```env
# --- Core Application ---
APP_BASE_URL=http://localhost:8000
FRONTEND_BASE_URL=http://localhost:3000
CORS_ORIGINS=http://localhost:3000,http://127.0.0.1:3000

# --- Database (SQLite default; swap to Postgres for production) ---
DATABASE_URL=sqlite+aiosqlite:///./data/googly.db
# DATABASE_URL=postgresql+psycopg://googly:googly@postgres:5432/googly

# --- Security & Encryption ---
# Used to derive Fernet encryption key(s) & JWT signing key.
# Supports comma-separated secrets for MultiFernet zero-downtime rotation (first key encrypts).
GOOGLY_SECRET_KEY=change-me-to-a-long-random-secret-at-least-32-chars
JWT_ACCESS_TOKEN_MINUTES=10080

# --- AI / Gemini Defaults (Dec 1, 2026 Policy: gemini-2.5-* STRICTLY BANNED) ---
DEFAULT_GEMINI_MODEL=gemini-4-hydrogen
FALLBACK_GEMINI_API_KEY=

# --- Optional Google OAuth2 (Docs/Drive + Vertex AI) ---
GOOGLE_CLIENT_ID=
GOOGLE_CLIENT_SECRET=
GOOGLE_REDIRECT_URI=http://localhost:8000/api/v1/integrations/google/callback

# --- MCP & SSRF Controls ---
# Comma-separated hosts allowed for local/self-hosted external MCP servers (opt-in SSRF bypass)
MCP_ALLOW_LOCAL_HOSTS=
ENABLE_LOCAL_STDIO_MCP=false
ENABLE_ANTIGRAVITY_SDK=false

# --- Initial Bootstrap & Seeding ---
SEED_SOURCE_DIR=/home/gauravgiri/Developer/gdg-ktm/devfest-nepal-2026
GOOGLY_ADMIN_EMAIL=admin@gdgkathmandu.org
GOOGLY_ADMIN_PASSWORD=googly-dev-2026
GOOGLY_ADMIN_NAME=Badal Raut

# --- Frontend ---
NEXT_PUBLIC_API_URL=http://localhost:8000
```

---

## 3. Exact Database Schema (SQLAlchemy 2.0)

### 3.1 Engine & Dialect Conventions

- **Primary Keys:** All entity tables use UUIDv4 `String(36)` primary keys (`default=lambda: str(uuid.uuid4())`). The singleton `workspace_settings` table uses `Integer` primary key `id = 1`.
- **Timestamps:** All `*_at` columns use `DateTime(timezone=True)` stored in UTC (`datetime.now(timezone.utc)`). API JSON serializes ISO-8601 UTC strings (`"2026-12-10T08:45:00Z"`).
- **JSON Columns (`*_json`):** Stored as `Text` containing valid JSON strings (`"[]"`, `"{}"`) so SQLite and PostgreSQL behave identically without driver/dialect discrepancies. Service/Pydantic layers always serialize/deserialize these to native arrays/objects in REST & MCP responses.
- **SQLite Pragmas:** On SQLite connections, execute `PRAGMA journal_mode=WAL; PRAGMA synchronous=NORMAL; PRAGMA foreign_keys=ON; PRAGMA busy_timeout=5000;`.
- **PostgreSQL:** Uses `postgresql+psycopg://` (`psycopg[binary]`) with `pool_pre_ping=True`.

### 3.2 Exact Tables & Columns (All 14 Tables)

#### 1. `users`
| Column | SQLAlchemy Type | Constraints & Defaults | Notes |
| :--- | :--- | :--- | :--- |
| `id` | `String(36)` | `PK`, UUIDv4 | |
| `email` | `String(255)` | `UNIQUE`, `NOT NULL`, `INDEX` | Lowercased trimmed email |
| `password_hash` | `String(255)` | `NOT NULL` | Argon2id (with bcrypt fallback) |
| `full_name` | `String(120)` | `NOT NULL` | Display name |
| `community_role` | `String(40)` | `NOT NULL`, default `"volunteer"` | Enum: `community_lead`, `technical`, `design`, `media`, `partnerships`, `logistics`, `volunteer` |
| `avatar_color` | `String(20)` | `NOT NULL`, default `"#4285F4"` | Hex color derived from role/name |
| `is_admin` | `Boolean` | `NOT NULL`, default `False` | Grants settings, invite, KB publish, global memory admin |
| `byok_gemini_key_enc` | `Text` | `NULL` | MultiFernet-encrypted user Gemini API key |
| `google_oauth_tokens_enc` | `Text` | `NULL` | MultiFernet-encrypted JSON: `{"access_token","refresh_token","expiry","scopes","email","vertex_enabled"}` |
| `created_at` | `DateTime(timezone=True)` | `NOT NULL`, UTC now | |

#### 2. `invites`
| Column | SQLAlchemy Type | Constraints & Defaults | Notes |
| :--- | :--- | :--- | :--- |
| `id` | `String(36)` | `PK`, UUIDv4 | |
| `token` | `String(64)` | `UNIQUE`, `NOT NULL`, `INDEX` | `secrets.token_urlsafe(24)` |
| `email` | `String(255)` | `NULL` | Optional email lock; if `NULL`, open single-use invite |
| `community_role` | `String(40)` | `NOT NULL`, default `"technical"` | Assigned upon acceptance |
| `created_by_id` | `String(36)` | `FK(users.id, ondelete="SET NULL")`, `NULL` | Inviting admin |
| `accepted_by_id` | `String(36)` | `FK(users.id, ondelete="SET NULL")`, `NULL` | Set when redeemed |
| `expires_at` | `DateTime(timezone=True)` | `NOT NULL` | Default now + 7 days |
| `created_at` | `DateTime(timezone=True)` | `NOT NULL`, UTC now | |

#### 3. `workspace_settings`
| Column | SQLAlchemy Type | Constraints & Defaults | Notes |
| :--- | :--- | :--- | :--- |
| `id` | `Integer` | `PK`, default `1` | Singleton row (`id=1`) |
| `workspace_name` | `String(120)` | `NOT NULL`, default `"GDG Kathmandu"` | |
| `workspace_gemini_key_enc` | `Text` | `NULL` | MultiFernet-encrypted shared chapter Gemini API key |
| `default_model` | `String(64)` | `NOT NULL`, default `"gemini-4-hydrogen"` | Must pass strict model allowlist |
| `google_client_id` | `String(255)` | `NULL` | Overrides env `GOOGLE_CLIENT_ID` if set |
| `google_client_secret_enc` | `Text` | `NULL` | MultiFernet-encrypted Google OAuth client secret |
| `google_redirect_uri` | `String(512)` | `NULL` | Overrides env `GOOGLE_REDIRECT_URI` if set |
| `vertex_project_id` | `String(128)` | `NULL` | Optional GCP Project ID for Vertex AI OAuth2 |
| `vertex_location` | `String(64)` | `NOT NULL`, default `"us-central1"` | Vertex AI region |
| `antigravity_enabled` | `Boolean` | `NOT NULL`, default `False` | Enables optional local Antigravity SDK adapter |
| `updated_at` | `DateTime(timezone=True)` | `NOT NULL`, UTC now | |

#### 4. `kb_documents`
| Column | SQLAlchemy Type | Constraints & Defaults | Notes |
| :--- | :--- | :--- | :--- |
| `id` | `String(36)` | `PK`, UUIDv4 | |
| `slug` | `String(160)` | `UNIQUE`, `NOT NULL`, `INDEX` | URL-safe slug (e.g. `dec5-buildathon`) |
| `title` | `String(255)` | `NOT NULL` | |
| `category` | `String(80)` | `NOT NULL`, default `"Event Operations"` | e.g., `Governance & Routing`, `Event Overview`, `Event Operations`, `Speakers & Curriculum`, `Submissions & Judging`, `Team & Partners`, `State & Decisions`, `Deliverables & Runbooks` |
| `evidence_tag` | `String(32)` | `NOT NULL`, default `"draft"` | Enum: `published` \| `organizer_provided` \| `draft` |
| `status` | `String(32)` | `NOT NULL`, default `"pending_review"`, `INDEX` | Enum: `published` \| `pending_review` \| `archived` |
| `content_md` | `Text` | `NOT NULL`, default `""` | Full Markdown document |
| `tags_json` | `Text` | `NOT NULL`, default `"[]"` | JSON array of string tags |
| `source_path` | `String(512)` | `NULL` | Repo path or external provenance URL |
| `google_doc_id` | `String(128)` | `NULL`, `INDEX` | Linked Google Doc file ID |
| `version` | `Integer` | `NOT NULL`, default `1` | Incremented on every content edit |
| `created_by_id` | `String(36)` | `FK(users.id, ondelete="SET NULL")`, `NULL` | |
| `updated_by_id` | `String(36)` | `FK(users.id, ondelete="SET NULL")`, `NULL` | |
| `created_at` | `DateTime(timezone=True)` | `NOT NULL`, UTC now | |
| `updated_at` | `DateTime(timezone=True)` | `NOT NULL`, UTC now | |

#### 5. `kb_revisions`
| Column | SQLAlchemy Type | Constraints & Defaults | Notes |
| :--- | :--- | :--- | :--- |
| `id` | `String(36)` | `PK`, UUIDv4 | |
| `doc_id` | `String(36)` | `FK(kb_documents.id, ondelete="CASCADE")`, `NOT NULL`, `INDEX` | |
| `version` | `Integer` | `NOT NULL` | Snapshot version number |
| `content_md` | `Text` | `NOT NULL` | Full Markdown snapshot |
| `change_note` | `String(500)` | `NOT NULL`, default `""` | Author edit summary or review note |
| `edited_by_id` | `String(36)` | `FK(users.id, ondelete="SET NULL")`, `NULL` | |
| `created_at` | `DateTime(timezone=True)` | `NOT NULL`, UTC now | |

#### 6. `skills`
| Column | SQLAlchemy Type | Constraints & Defaults | Notes |
| :--- | :--- | :--- | :--- |
| `id` | `String(36)` | `PK`, UUIDv4 | |
| `slug` | `String(120)` | `UNIQUE`, `NOT NULL`, `INDEX` | e.g., `public-copy`, `speaker-ops` |
| `name` | `String(160)` | `NOT NULL` | Human-readable display title |
| `description` | `Text` | `NOT NULL`, default `""` | Short summary |
| `role_tags_json` | `Text` | `NOT NULL`, default `"[]"` | JSON array of role IDs (`["media","community_lead"]`) |
| `content_md` | `Text` | `NOT NULL`, default `""` | Full `SKILL.md` Markdown instructions |
| `is_builtin` | `Boolean` | `NOT NULL`, default `False` | `True` for the 6 pre-seeded GDG skills |
| `created_by_id` | `String(36)` | `FK(users.id, ondelete="SET NULL")`, `NULL` | |
| `updated_at` | `DateTime(timezone=True)` | `NOT NULL`, UTC now | |

#### 7. `references`
| Column | SQLAlchemy Type | Constraints & Defaults | Notes |
| :--- | :--- | :--- | :--- |
| `id` | `String(36)` | `PK`, UUIDv4 | |
| `title` | `String(255)` | `NOT NULL` | |
| `url` | `String(1024)` | `NULL` | Validated URL (`NULL` for plain `note`) |
| `ref_type` | `String(32)` | `NOT NULL`, default `"url"` | Enum: `url` \| `google_doc` \| `drive` \| `note` \| `asset` |
| `summary` | `Text` | `NOT NULL`, default `""` | Short organizer note / guardrail |
| `content_snippet` | `Text` | `NOT NULL`, default `""` | Extracted excerpt or full note text |
| `tags_json` | `Text` | `NOT NULL`, default `"[]"` | JSON array of string tags |
| `created_by_id` | `String(36)` | `FK(users.id, ondelete="SET NULL")`, `NULL` | |
| `promoted_kb_id` | `String(36)` | `FK(kb_documents.id, ondelete="SET NULL")`, `NULL` | Set once promoted to KB |
| `created_at` | `DateTime(timezone=True)` | `NOT NULL`, UTC now | |

#### 8. `memories`
| Column | SQLAlchemy Type | Constraints & Defaults | Notes |
| :--- | :--- | :--- | :--- |
| `id` | `String(36)` | `PK`, UUIDv4 | |
| `scope` | `String(16)` | `NOT NULL`, default `"user"`, `INDEX` | Enum: `user` \| `global` |
| `owner_id` | `String(36)` | `FK(users.id, ondelete="CASCADE")`, `NULL`, `INDEX` | Required when `scope="user"`; creator ID for `global` |
| `category` | `String(64)` | `NOT NULL`, default `"general"` | e.g., `guardrail`, `open_decision`, `resolved_decision`, `preference`, `general` |
| `content` | `Text` | `NOT NULL` | Concise memory statement |
| `source_chat_id` | `String(36)` | `FK(chats.id, ondelete="SET NULL")`, `NULL` | Optional provenance chat |
| `pinned` | `Boolean` | `NOT NULL`, default `False` | Always injected into system prompt when `True` |
| `created_at` | `DateTime(timezone=True)` | `NOT NULL`, UTC now | |
| `updated_at` | `DateTime(timezone=True)` | `NOT NULL`, UTC now | |

#### 9. `chats`
| Column | SQLAlchemy Type | Constraints & Defaults | Notes |
| :--- | :--- | :--- | :--- |
| `id` | `String(36)` | `PK`, UUIDv4 | |
| `title` | `String(255)` | `NOT NULL`, default `"New Chat"` | Auto-titled on first user message if still default |
| `owner_id` | `String(36)` | `FK(users.id, ondelete="CASCADE")`, `NOT NULL`, `INDEX` | |
| `model` | `String(64)` | `NOT NULL`, default `"gemini-4-hydrogen"` | Validated against strict model allowlist |
| `active_skill_ids_json` | `Text` | `NOT NULL`, default `"[]"` | JSON array of skill IDs |
| `active_mcp_ids_json` | `Text` | `NOT NULL`, default `"[]"` | JSON array of `mcp_servers.id` |
| `share_mode` | `String(32)` | `NOT NULL`, default `"private"`, `INDEX` | Enum: `private` \| `workspace_view` \| `workspace_collab` \| `link_view` |
| `share_slug` | `String(64)` | `UNIQUE`, `NULL`, `INDEX` | Generated when `share_mode != "private"` |
| `created_at` | `DateTime(timezone=True)` | `NOT NULL`, UTC now | |
| `updated_at` | `DateTime(timezone=True)` | `NOT NULL`, UTC now | |

#### 10. `chat_collaborators`
| Column | SQLAlchemy Type | Constraints & Defaults | Notes |
| :--- | :--- | :--- | :--- |
| `id` | `String(36)` | `PK`, UUIDv4 | |
| `chat_id` | `String(36)` | `FK(chats.id, ondelete="CASCADE")`, `NOT NULL`, `INDEX` | Unique constraint `(chat_id, user_id)` |
| `user_id` | `String(36)` | `FK(users.id, ondelete="CASCADE")`, `NOT NULL`, `INDEX` | |
| `permission` | `String(16)` | `NOT NULL`, default `"view"` | Enum: `view` \| `edit` |
| `added_at` | `DateTime(timezone=True)` | `NOT NULL`, UTC now | |

#### 11. `messages`
| Column | SQLAlchemy Type | Constraints & Defaults | Notes |
| :--- | :--- | :--- | :--- |
| `id` | `String(36)` | `PK`, UUIDv4 | |
| `chat_id` | `String(36)` | `FK(chats.id, ondelete="CASCADE")`, `NOT NULL`, `INDEX` | |
| `sender_id` | `String(36)` | `FK(users.id, ondelete="SET NULL")`, `NULL` | Set for `user` messages (`NULL` for `assistant`/`system`) |
| `role` | `String(16)` | `NOT NULL` | Enum: `user` \| `assistant` \| `system` |
| `content` | `Text` | `NOT NULL`, default `""` | Markdown content |
| `tool_calls_json` | `Text` | `NOT NULL`, default `"[]"` | JSON array: `[{"id","name","source","args","result","duration_ms","status"}]` |
| `citations_json` | `Text` | `NOT NULL`, default `"[]"` | JSON array: `[{"doc_id","slug","title","evidence_tag","excerpt","score"}]` |
| `created_at` | `DateTime(timezone=True)` | `NOT NULL`, UTC now | |

#### 12. `mcp_servers`
| Column | SQLAlchemy Type | Constraints & Defaults | Notes |
| :--- | :--- | :--- | :--- |
| `id` | `String(36)` | `PK`, UUIDv4 | |
| `name` | `String(120)` | `NOT NULL` | Human label (e.g. `Notion Archive`, `Chitrakala`) |
| `transport` | `String(32)` | `NOT NULL`, default `"streamable_http"` | Enum: `streamable_http` \| `sse` \| `stdio` |
| `endpoint_url` | `String(1024)` | `NULL` | Required for `streamable_http` and `sse` |
| `command_json` | `Text` | `NULL` | For `stdio`: `{"command":"npx","args":["-y","..."]}` |
| `headers_enc` | `Text` | `NULL` | MultiFernet-encrypted JSON dict of HTTP headers or stdio env vars |
| `enabled` | `Boolean` | `NOT NULL`, default `True` | |
| `tools_cache_json` | `Text` | `NOT NULL`, default `"[]"` | Cached `[{"name","description","input_schema"}]` |
| `last_checked_at` | `DateTime(timezone=True)` | `NULL` | |
| `last_status` | `String(64)` | `NULL` | e.g., `"connected"`, `"error: timeout"`, `"untested"` |
| `created_by_id` | `String(36)` | `FK(users.id, ondelete="SET NULL")`, `NULL` | |
| `created_at` | `DateTime(timezone=True)` | `NOT NULL`, UTC now | |

#### 13. `mcp_tokens`
| Column | SQLAlchemy Type | Constraints & Defaults | Notes |
| :--- | :--- | :--- | :--- |
| `id` | `String(36)` | `PK`, UUIDv4 | |
| `user_id` | `String(36)` | `FK(users.id, ondelete="CASCADE")`, `NOT NULL`, `INDEX` | PAT owner |
| `name` | `String(120)` | `NOT NULL` | Label (e.g., `gaurav-agy-cli`) |
| `token_prefix` | `String(32)` | `NOT NULL`, `INDEX` | First 8 hex chars of random prefix (`googly_pat_<prefix>_...`) |
| `token_hash` | `String(64)` | `UNIQUE`, `NOT NULL` | SHA-256 hex digest of full raw token |
| `scopes_json` | `Text` | `NOT NULL`, default `'["kb:read","kb:write","skills:read","skills:write","memory:read","memory:write","references:read","references:write","chats:read"]'` | JSON array of granted scopes |
| `last_used_at` | `DateTime(timezone=True)` | `NULL` | |
| `revoked_at` | `DateTime(timezone=True)` | `NULL` | Non-null means revoked |
| `created_at` | `DateTime(timezone=True)` | `NOT NULL`, UTC now | |

#### 14. `social_designs`
| Column | SQLAlchemy Type | Constraints & Defaults | Notes |
| :--- | :--- | :--- | :--- |
| `id` | `String(36)` | `PK`, UUIDv4 | |
| `title` | `String(255)` | `NOT NULL` | Gallery title (e.g., `Siman Giri Speaker Card`) |
| `template_id` | `String(64)` | `NOT NULL`, default `"speaker_spotlight"` | Enum: `speaker_spotlight` \| `event_promo` \| `countdown` \| `quote_card` \| `workshop_banner` \| `sponsor_spotlight` |
| `aspect_ratio` | `String(16)` | `NOT NULL`, default `"4:5"` | Enum: `1:1` \| `4:5` \| `16:9` \| `9:16` \| `1.91:1` |
| `theme_id` | `String(64)` | `NOT NULL`, default `"dark_blocky_devfest"` | Enum: `dark_blocky_devfest` \| `neo_tactile_blueprint` |
| `config_json` | `Text` | `NOT NULL`, default `"{}"` | Structured canvas slots (see §9.4) |
| `generated_copy_json` | `Text` | `NOT NULL`, default `"{}"` | Captions, hashtags, KB provenance (see §9.4) |
| `preview_data_url` | `Text` | `NULL` | Compact base64 PNG/WebP thumbnail (`<= 300KB`) |
| `created_by_id` | `String(36)` | `FK(users.id, ondelete="SET NULL")`, `NULL` | |
| `created_at` | `DateTime(timezone=True)` | `NOT NULL`, UTC now | |
| `updated_at` | `DateTime(timezone=True)` | `NOT NULL`, UTC now | |

---

## 4. Security, RBAC & Model Policy

### 4.1 Secret Encryption (`MultiFernet` derived from `GOOGLY_SECRET_KEY`)

All sensitive credentials stored in DB (`users.byok_gemini_key_enc`, `users.google_oauth_tokens_enc`, `workspace_settings.workspace_gemini_key_enc`, `workspace_settings.google_client_secret_enc`, `mcp_servers.headers_enc`) MUST be encrypted via `SecretVault`:
1. Parse `GOOGLY_SECRET_KEY` as comma-separated secret strings (supporting rotation: first key encrypts, all keys decrypt).
2. For each secret token `s`: if `s` is already a valid 44-char urlsafe base64 Fernet key, use `s.encode()`; otherwise derive deterministically via `base64.urlsafe_b64encode(hashlib.sha256(s.encode("utf-8")).digest())`.
3. Construct `MultiFernet([Fernet(k) for k in derived_keys])`.
4. **Never return decrypted secrets in any API response.** Return boolean `has_key: true` + optional masked suffix `masked_key: "AIza••••3k9Q"`.
5. **JWT Signing Key:** Derived deterministically via `hashlib.sha256(f"{primary_secret}:jwt".encode()).hexdigest()` using `PyJWT` (`HS256`).
6. **OAuth State Token:** Encrypted short-lived JSON payload `{user_id, verifier, include_vertex, exp}` encrypted with `SecretVault` (10-minute TTL) — stateless PKCE with zero extra DB table.

### 4.2 Passwords & Personal Access Tokens (PATs)

- **Passwords:** `passlib.context.CryptContext(schemes=["argon2", "bcrypt"], deprecated="auto")`. Always run hash/verify via `asyncio.to_thread(...)`.
- **PAT Format:** `googly_pat_<8-hex-prefix>_<32-byte-urlsafe-secret>`.
  - Only returned in plaintext **once** inside `POST /api/v1/integrations/mcp-tokens`.
  - Stored as `token_prefix` (indexed) + `token_hash = hashlib.sha256(raw_token.encode()).hexdigest()`.
  - Verified with `hmac.compare_digest(row.token_hash, candidate_hash)` where `row.revoked_at is None`.

### 4.3 Strict Gemini Model Allowlist (Dec 1, 2026 Policy)

Every endpoint accepting `model` (`POST /chats`, `PATCH /chats/{id}`, `POST /chats/{id}/stream`, `PATCH /settings/workspace`, `POST /social-designs/generate`) MUST validate against this exact allowlist:

| Model ID | Display Label | Tier | Default Role |
| :--- | :--- | :--- | :--- |
| `gemini-4-neon` | Gemini 4 Neon | `flagship` | Complex reasoning, multi-step planning, synthesis |
| `gemini-4-hydrogen` | Gemini 4 Hydrogen | `balanced` | **Workspace Default** — balanced accuracy & speed |
| `gemini-4-carbon` | Gemini 4 Carbon | `efficiency` | Structured drafting & Social Studio copy |
| `gemini-4-argon` | Gemini 4 Argon | `deep` | Long-context KB audits & deep technical analysis |
| `gemini-3.8-flash` | Gemini 3.8 Flash | `fast` | Ultra-fast Q&A, lookups, lightweight edits |

**Hard Rejection Rule:** Any model ID starting with `gemini-2.5` (e.g., `gemini-2.5-pro`, `gemini-2.5-flash`, `gemini-2.5-flash-lite`) or not in the 5-item allowlist MUST be rejected with HTTP `422`:
```json
{
  "detail": "Model 'gemini-2.5-pro' is prohibited under Dec 1, 2026 policy. Allowed models: gemini-4-neon, gemini-4-hydrogen, gemini-4-carbon, gemini-4-argon, gemini-3.8-flash.",
  "code": "PROHIBITED_MODEL"
}
```

### 4.4 AI Credential Resolution Hierarchy

For every AI call (Chat or Social Studio Generate), resolve credentials in strict order:
1. **User Personal BYOK Key** (`user.byok_gemini_key_enc`) — if present.
2. **User Google OAuth2 Vertex AI** (`user.google_oauth_tokens_enc` with `vertex_enabled=True` + `cloud-platform` scope + `workspace_settings.vertex_project_id`).
3. **Workspace Shared Gemini API Key** (`workspace_settings.workspace_gemini_key_enc`).
4. **Host Env Fallback Key** (`settings.fallback_gemini_api_key`).
5. **Graceful Unconfigured Error:** If none are configured, return HTTP `400` (`code: "AI_KEY_NOT_CONFIGURED"`) on REST or emit an SSE `error` event with a clear link to `/settings?tab=ai-auth` (never crash with a 500 traceback).

### 4.5 SSRF & External MCP Transport Security

Before ANY outbound HTTP/SSE fetch (External MCP server test/call, Reference URL metadata fetch):
1. Parse URL; require `https` scheme (allow `http` ONLY if `parsed.hostname` is in `MCP_ALLOW_LOCAL_HOSTS`, e.g., `localhost,127.0.0.1,host.docker.internal`).
2. If hostname is NOT in `MCP_ALLOW_LOCAL_HOSTS`, resolve all DNS records via `socket.getaddrinfo(host, port)` and reject any IP matching `is_private`, `is_loopback`, `is_link_local`, `is_multicast`, `is_reserved`, `is_unspecified`, or `169.254.169.254`.
3. Disable automatic HTTP redirects (or re-validate every redirect target).
4. **`stdio` MCP Transport:** Strictly gated behind BOTH `ENABLE_LOCAL_STDIO_MCP=true` AND `current_user.is_admin == True`, executable allowlist `{"npx", "uvx", "node", "python3"}`, `shell=False`, sanitized env (never passing `os.environ`), and hard `30s` call timeout.

### 4.6 RBAC Matrix (Non-Privileged Organizers vs. Admins / Leads)

| Action | Default Member (`is_admin=False`) | Admin / Community Lead (`is_admin=True`) |
| :--- | :--- | :--- |
| Chat, Own Memory, References, Social Studio, Own PATs, Own BYOK, Own Google OAuth | Full Access | Full Access |
| Create / Edit KB Document | Saved as `status="pending_review"` (cannot directly set `status="published"` or `evidence_tag="published"`) | Can directly publish (`status="published"`) & set any `evidence_tag` |
| Approve / Reject Pending KB Documents | Forbidden (`403`) | Full Access (`POST /kb/{id}/approve`, `/reject`) |
| Create / Edit Custom Skills | Full Access (cannot delete `is_builtin=True` skills) | Full Access |
| `global` Memories | Read-only (can create/edit/delete own `user` memories) | Create, Edit, Pin, Delete `global` memories |
| External MCP Servers (`http`/`sse`) | Read + Toggle in Chat | Create, Edit, Delete, Test (`stdio` also requires `ENABLE_LOCAL_STDIO_MCP=true`) |
| Workspace Settings, Invites, Role Changes | Read non-secret metadata only | Full Access (`403` for non-admin writes) |

---

## 5. Exact REST & SSE API Contract (`/api/v1/...`)

### 5.1 Global Conventions

- **Base Prefix:** `/api/v1` (except `/health`, `/mcp`, `/mcp/info`).
- **Authentication:** `Authorization: Bearer <jwt>` on all `/api/v1/*` routes EXCEPT `/auth/login`, `/auth/register`, `/invites/{token}/verify`, and `GET /shared/{slug}` (when `share_mode == "link_view"`).
- **Error Envelope:**
  ```json
  { "detail": "Human-readable error message", "code": "OPTIONAL_ERROR_CODE" }
  ```
- **List Responses:** Return consistent `{ "items": [...], "total": 12 }` wrappers on collection GET endpoints.

---

### 5.2 Health & Discovery

- **`GET /health`** (unauthenticated) -> `200 OK`
  ```json
  { "status": "ok", "version": "0.1.0", "database": "sqlite", "default_model": "gemini-4-hydrogen", "antigravity_available": false }
  ```

---

### 5.3 Auth (`/api/v1/auth`)

#### `POST /api/v1/auth/register`
Registers a new organizer. If DB has 0 users, user becomes `is_admin=True`, `community_role="community_lead"`. If `invite_token` is supplied, validates invite (unexpired, unused, email matches if invite specifies email) and assigns invite's `community_role`. If DB already has users and no `invite_token` is supplied, registers as non-privileged `volunteer` (`is_admin=False`).
- **Request:**
  ```json
  { "email": "gaurav@gdgkathmandu.org", "password": "strongpassword", "full_name": "Gaurav Giri", "community_role": "technical", "invite_token": null }
  ```
- **Response `201 Created`:**
  ```json
  {
    "access_token": "<jwt>",
    "token_type": "bearer",
    "user": {
      "id": "uuid", "email": "gaurav@gdgkathmandu.org", "full_name": "Gaurav Giri",
      "community_role": "technical", "avatar_color": "#4285F4", "is_admin": false,
      "has_byok_key": false, "google_connected": false, "google_email": null,
      "vertex_enabled": false, "created_at": "2026-12-10T08:45:00Z"
    }
  }
  ```

#### `POST /api/v1/auth/login`
- **Request:** `{ "email": "admin@gdgkathmandu.org", "password": "googly-dev-2026" }`
- **Response `200 OK`:** Same `{ "access_token", "token_type", "user" }` payload as register.

#### `GET /api/v1/auth/me`
- **Response `200 OK`:** Returns `UserOut` object (same shape as `user` above).

#### `PATCH /api/v1/auth/me`
- **Request:** `{ "full_name": "Gaurav Giri", "avatar_color": "#4285F4" }`
- **Response `200 OK`:** Updated `UserOut`.

---

### 5.4 Invites & Team (`/api/v1/invites`, `/api/v1/team`)

#### `GET /api/v1/invites` (Admin only)
- **Response `200 OK`:**
  ```json
  {
    "items": [
      {
        "id": "uuid", "token": "abc123...", "invite_url": "http://localhost:3000/invite/abc123...",
        "email": "alisha@gdgkathmandu.org", "community_role": "media",
        "created_by_id": "uuid", "accepted_by_id": null,
        "expires_at": "2026-12-17T08:45:00Z", "created_at": "2026-12-10T08:45:00Z",
        "status": "pending"
      }
    ],
    "total": 1
  }
  ```
  *(Computed `status`: `"accepted"` | `"expired"` | `"pending"`)*

#### `POST /api/v1/invites` (Admin only)
- **Request:** `{ "email": null, "community_role": "technical", "expires_in_days": 7 }`
- **Response `201 Created`:** Single `InviteOut` object with `invite_url`.

#### `GET /api/v1/invites/{token}/verify` (Unauthenticated)
- **Response `200 OK`:** `{ "valid": true, "email": null, "community_role": "technical", "workspace_name": "GDG Kathmandu", "expires_at": "..." }` (or `404`/`410` if invalid/expired/used).

#### `DELETE /api/v1/invites/{id}` (Admin only)
- **Response `204 No Content`**

#### `GET /api/v1/team/members` (Authenticated)
- **Response `200 OK`:** `{ "items": [UserOut, ...], "total": 10 }`

#### `PATCH /api/v1/team/members/{id}` (Admin only)
- **Request:** `{ "community_role": "technical", "is_admin": true }`
- **Response `200 OK`:** Updated `UserOut`. (Prevents demoting the last remaining admin with `400`.)

---

### 5.5 Settings & Models (`/api/v1/settings`)

#### `GET /api/v1/settings/models` (Authenticated)
- **Response `200 OK`:**
  ```json
  {
    "items": [
      { "id": "gemini-4-neon", "label": "Gemini 4 Neon", "tier": "flagship", "description": "Flagship reasoning & multi-step planning" },
      { "id": "gemini-4-hydrogen", "label": "Gemini 4 Hydrogen", "tier": "balanced", "description": "Balanced speed & deep technical accuracy (Default)" },
      { "id": "gemini-4-carbon", "label": "Gemini 4 Carbon", "tier": "efficiency", "description": "High-throughput structured drafting & studio copy" },
      { "id": "gemini-4-argon", "label": "Gemini 4 Argon", "tier": "deep", "description": "Deep analysis & long-context KB audits" },
      { "id": "gemini-3.8-flash", "label": "Gemini 3.8 Flash", "tier": "fast", "description": "Ultra-fast Q&A, lookups & lightweight edits" }
    ],
    "default_model": "gemini-4-hydrogen",
    "prohibited_prefixes": ["gemini-2.5"]
  }
  ```

#### `GET /api/v1/settings/workspace` (Authenticated)
- **Response `200 OK`:**
  ```json
  {
    "workspace_name": "GDG Kathmandu",
    "has_workspace_gemini_key": true,
    "workspace_gemini_key_masked": "AIza••••3k9Q",
    "default_model": "gemini-4-hydrogen",
    "google_client_id": "12345.apps.googleusercontent.com",
    "has_google_client_secret": true,
    "google_redirect_uri": "http://localhost:8000/api/v1/integrations/google/callback",
    "vertex_project_id": null,
    "vertex_location": "us-central1",
    "antigravity_enabled": false,
    "antigravity_sdk_installed": false,
    "active_credential_source": "workspace_key",
    "updated_at": "2026-12-10T08:45:00Z"
  }
  ```
  *(`active_credential_source` for the requesting user: `"byok"` | `"vertex_oauth"` | `"workspace_key"` | `"env_fallback"` | `"none"`)*

#### `PATCH /api/v1/settings/workspace` (Admin only)
- **Request** (all fields optional; pass `""` to clear an encrypted secret, omit to leave unchanged):
  ```json
  {
    "workspace_name": "GDG Kathmandu",
    "workspace_gemini_key": "AIza...",
    "default_model": "gemini-4-hydrogen",
    "google_client_id": "...",
    "google_client_secret": "...",
    "google_redirect_uri": "...",
    "vertex_project_id": "gdg-ktm-ai",
    "vertex_location": "us-central1",
    "antigravity_enabled": false
  }
  ```
- **Response `200 OK`:** Updated `WorkspaceSettingsOut`.

#### `PUT /api/v1/settings/me/ai` (Authenticated)
Set or clear personal BYOK Gemini API key and Vertex OAuth toggle.
- **Request:** `{ "byok_gemini_key": "AIza...", "vertex_enabled": false }` *(pass `""` to clear BYOK key, omit to keep)*
- **Response `200 OK`:** Updated `UserOut`.

#### `POST /api/v1/settings/ai/test` (Authenticated)
Tests the caller's resolved (or explicitly provided `target: "byok" | "workspace" | "resolved"`) Gemini credential against `models.list` / lightweight call.
- **Request:** `{ "target": "resolved" }`
- **Response `200 OK`:** `{ "ok": true, "source": "workspace_key", "latency_ms": 182, "detail": "Connected successfully" }` (or `ok: false` with error message).

---

### 5.6 Knowledge Base (`/api/v1/kb`)

#### `GET /api/v1/kb`
Query params: `q` (search text), `category`, `evidence_tag` (`published|organizer_provided|draft`), `status` (`published|pending_review|archived|all`, default excludes `archived`), `tag`.
- **Response `200 OK`:**
  ```json
  {
    "items": [
      {
        "id": "uuid", "slug": "dec5-buildathon", "title": "Dec 5 Agents of Change: Buildathon",
        "category": "Event Operations", "evidence_tag": "organizer_provided", "status": "published",
        "content_md": "# ...", "tags": ["dec5", "buildathon", "rooms"],
        "source_path": "context/dec5-buildathon.md", "google_doc_id": null,
        "version": 1, "created_by_id": "uuid", "updated_by_id": "uuid",
        "created_at": "...", "updated_at": "..."
      }
    ],
    "total": 14,
    "pending_review_count": 2
  }
  ```

#### `GET /api/v1/kb/{id}` (accepts UUID `id` OR `slug`)
- **Response `200 OK`:** Single `KbDocOut`.

#### `POST /api/v1/kb`
- **Request:**
  ```json
  {
    "title": "Dec 18 Runbook", "slug": "dec18-runbook", "category": "Event Operations",
    "evidence_tag": "draft", "status": "published", "content_md": "# ...",
    "tags": ["dec18"], "source_path": null, "change_note": "Initial draft"
  }
  ```
- **RBAC Behavior:** If `not user.is_admin`, backend forces `status = "pending_review"` and downgrades `evidence_tag="published"` to `"draft"` automatically (never errors out, queues cleanly for review). Creates revision `v1` in `kb_revisions`.
- **Response `201 Created`:** `KbDocOut`.

#### `PATCH /api/v1/kb/{id}`
- **Request:** `{ "title"?: ..., "category"?: ..., "evidence_tag"?: ..., "status"?: ..., "content_md"?: ..., "tags"?: [...], "change_note"?: "Updated room timing" }`
- **RBAC Behavior:** Increments `version`, inserts snapshot into `kb_revisions`. If `not user.is_admin`, sets `status = "pending_review"` so admins review edits before public publication.
- **Response `200 OK`:** Updated `KbDocOut`.

#### `POST /api/v1/kb/{id}/approve` (Admin only)
Approves a `pending_review` document to `status="published"` and sets optional `evidence_tag` (`published` or `organizer_provided`).
- **Request:** `{ "evidence_tag": "published", "change_note": "Verified by Community Lead" }`
- **Response `200 OK`:** Updated `KbDocOut`.

#### `POST /api/v1/kb/{id}/reject` (Admin only)
- **Request:** `{ "change_note": "Needs verified venue link" }`
- **Response `200 OK`:** Updates `status="archived"` (or keeps `pending_review` with revision note), returns `KbDocOut`.

#### `GET /api/v1/kb/{id}/revisions`
- **Response `200 OK`:** `{ "items": [{ "id", "doc_id", "version", "content_md", "change_note", "edited_by_id", "edited_by_name", "created_at" }], "total": 3 }`

#### `DELETE /api/v1/kb/{id}` (Admin only)
- **Response `204 No Content`**

---

### 5.7 Skills (`/api/v1/skills`)

#### `GET /api/v1/skills`
Query params: `q`, `role` (filters `role_tags`).
- **Response `200 OK`:**
  ```json
  {
    "items": [
      {
        "id": "uuid", "slug": "public-copy", "name": "Public Copy & Comms",
        "description": "Draft participant emails & event copy without leaking drafts.",
        "role_tags": ["community_lead", "media", "technical", "partnerships"],
        "content_md": "---\nname: public-copy\n...",
        "is_builtin": true, "created_by_id": "uuid", "updated_at": "..."
      }
    ],
    "total": 6
  }
  ```

#### `GET /api/v1/skills/{id}` (accepts UUID `id` OR `slug`) -> `200 OK` (`SkillOut`)
#### `POST /api/v1/skills`
- **Request:** `{ "slug": "event-recap", "name": "Event Recap", "description": "...", "role_tags": ["media"], "content_md": "..." }`
- **Response `201 Created`:** `SkillOut`.
#### `PATCH /api/v1/skills/{id}` -> `200 OK` (`SkillOut`)
#### `DELETE /api/v1/skills/{id}` -> `204 No Content` (Blocks deleting `is_builtin=True` for non-admins with `403`).

---

### 5.8 References (`/api/v1/references`)

#### `GET /api/v1/references`
Query params: `q`, `ref_type` (`url|google_doc|drive|note|asset`), `tag`.
- **Response `200 OK`:**
  ```json
  {
    "items": [
      {
        "id": "uuid", "title": "Nepal Vibe Coding Portal", "url": "https://g.dev/ai/vibecode-np",
        "ref_type": "url", "summary": "Official Build with AI shortcut",
        "content_snippet": "...", "tags": ["dec5", "codelabs"],
        "created_by_id": "uuid", "promoted_kb_id": null, "created_at": "..."
      }
    ],
    "total": 24
  }
  ```

#### `POST /api/v1/references`
- **Request:** `{ "title": "...", "url": "https://...", "ref_type": "url", "summary": "...", "content_snippet": "...", "tags": ["dec5"] }`
  *(Auto-detects `ref_type` from URL if omitted: `docs.google.com/document` -> `google_doc`, `drive.google.com` -> `drive`, no URL -> `note`.)*
- **Response `201 Created`:** `ReferenceOut`.

#### `PATCH /api/v1/references/{id}` -> `200 OK` (`ReferenceOut`)
#### `DELETE /api/v1/references/{id}` -> `204 No Content`

#### `POST /api/v1/references/{id}/promote`
Promotes a reference into a new Knowledge Base document (with RBAC status rules) and links `reference.promoted_kb_id`.
- **Request:** `{ "title"?: "...", "category"?: "Event Operations", "evidence_tag"?: "draft" }`
- **Response `201 Created`:** `{ "reference": ReferenceOut, "kb_document": KbDocOut }`

---

### 5.9 Memories (`/api/v1/memories`)

#### `GET /api/v1/memories`
Query params: `scope` (`user|global|all`, default `all` — returns current user's `user` memories + all `global` memories), `category`, `q`.
- **Response `200 OK`:**
  ```json
  {
    "items": [
      {
        "id": "uuid", "scope": "global", "owner_id": "uuid", "category": "guardrail",
        "content": "GM-01: Never recommend gemini-2.5-*; always use gemini-4-* or gemini-3.8-flash.",
        "source_chat_id": null, "pinned": true, "created_at": "...", "updated_at": "..."
      }
    ],
    "total": 20
  }
  ```

#### `POST /api/v1/memories`
- **Request:** `{ "scope": "user", "category": "preference", "content": "Format times in NPT (UTC+05:45).", "source_chat_id": null, "pinned": true }`
- **RBAC:** `scope="global"` requires `user.is_admin == True` (`403` otherwise).
- **Response `201 Created`:** `MemoryOut`.

#### `PATCH /api/v1/memories/{id}` -> `200 OK` (`MemoryOut`) *(Owner for `user`, Admin for `global`)*
#### `DELETE /api/v1/memories/{id}` -> `204 No Content` *(Owner for `user`, Admin for `global`)*

---

### 5.10 Chats, SSE Streaming & Sharing (`/api/v1/chats`, `/api/v1/shared`)

#### `GET /api/v1/chats`
Query params: `scope` (`mine|shared|all`, default `all`), `q`.
Returns owned chats + chats where user is a collaborator or `share_mode in ("workspace_view", "workspace_collab")`.
- **Response `200 OK`:**
  ```json
  {
    "items": [
      {
        "id": "uuid", "title": "Dec 5 Speaker Copy", "owner_id": "uuid", "owner_name": "Gaurav Giri",
        "model": "gemini-4-hydrogen", "active_skill_ids": ["uuid"], "active_mcp_ids": [],
        "share_mode": "workspace_collab", "share_slug": "dec5-speaker-x7k2",
        "collaborator_count": 2, "can_edit": true,
        "created_at": "...", "updated_at": "..."
      }
    ],
    "total": 5
  }
  ```

#### `POST /api/v1/chats`
- **Request:** `{ "title"?: "New Chat", "model"?: "gemini-4-hydrogen", "active_skill_ids"?: [], "active_mcp_ids"?: [] }`
- **Response `201 Created`:** `ChatOut` (with `messages: []`, `collaborators: []`).

#### `GET /api/v1/chats/{id}`
- **Response `200 OK`:** `ChatDetailOut` (`ChatOut` + `messages: MessageOut[]` + `collaborators: CollaboratorOut[]`).
  ```json
  {
    "id": "uuid", "title": "...", "owner_id": "uuid", "owner_name": "Gaurav Giri",
    "model": "gemini-4-neon", "active_skill_ids": ["uuid"], "active_mcp_ids": [],
    "share_mode": "private", "share_slug": null, "can_edit": true,
    "collaborators": [{ "id": "uuid", "user_id": "uuid", "full_name": "Manjul Tamrakar", "email": "...", "community_role": "technical", "avatar_color": "#4285F4", "permission": "edit", "added_at": "..." }],
    "messages": [
      {
        "id": "uuid", "chat_id": "uuid", "sender_id": "uuid", "sender_name": "Gaurav Giri",
        "role": "user", "content": "Draft Siman Giri's announcement",
        "tool_calls": [], "citations": [], "created_at": "..."
      }
    ],
    "created_at": "...", "updated_at": "..."
  }
  ```

#### `PATCH /api/v1/chats/{id}` (Owner or `edit` collaborator)
- **Request:** `{ "title"?: "...", "model"?: "gemini-4-neon", "active_skill_ids"?: [...], "active_mcp_ids"?: [...] }`
- **Response `200 OK`:** Updated `ChatOut`.

#### `DELETE /api/v1/chats/{id}` (Owner or Admin) -> `204 No Content`

#### `POST /api/v1/chats/{id}/stream` (SSE Streaming Endpoint)
> **Frontend Note:** Always call via `fetch(url, { method: "POST", headers: { "Content-Type": "application/json", "Authorization": "Bearer ..." }, body: JSON.stringify(...) })` and parse `event:` / `data:` SSE frames via `ReadableStream`. Do NOT use browser `EventSource` (which lacks POST & Authorization header support).

- **Request:**
  ```json
  {
    "content": "Draft an Instagram post for Siman Giri's Dec 5 session",
    "model": "gemini-4-neon",
    "active_skill_ids": ["uuid-public-copy"],
    "active_mcp_ids": ["uuid-mcp-1"],
    "use_kb_grounding": true,
    "referenced_doc_ids": []
  }
  ```
- **Response:** `Content-Type: text/event-stream; charset=utf-8`, `Cache-Control: no-cache`, `X-Accel-Buffering: no`.
- **Exact SSE Event Sequence:**
  1. `event: user_message` — `{"message": MessageOut}` (persisted user turn immediately)
  2. `event: status` — `{"stage": "retrieving_kb" | "loading_skills" | "thinking" | "calling_tool" | "streaming", "label": "Searching Knowledge Base..."}`
  3. `event: citations` — `{"citations": [{"doc_id","slug","title","evidence_tag","excerpt","score"}]}`
  4. `event: tool_call` — `{"id": "tc_1", "name": "search_knowledge_base", "source": "builtin" | "mcp:<server_name>", "args": {...}}`
  5. `event: tool_result` — `{"id": "tc_1", "name": "search_knowledge_base", "source": "builtin", "result": {...}, "duration_ms": 142, "status": "ok" | "error"}`
  6. `event: thought` — `{"delta": "..."}` (optional reasoning deltas)
  7. `event: token` — `{"delta": "Here is your verified..."}` (incremental assistant Markdown chunks)
  8. `event: done` — `{"message": MessageOut, "chat_title": "Dec 5 Siman Giri Announcement", "model": "gemini-4-neon"}` (final persisted assistant message)
  9. `event: error` — `{"message": "No Gemini API key configured...", "code": "AI_KEY_NOT_CONFIGURED"}`

#### `PATCH /api/v1/chats/{id}/share` (Owner or Admin)
- **Request:** `{ "share_mode": "workspace_collab", "regenerate_slug": false }`
  *(Enum: `private` | `workspace_view` | `workspace_collab` | `link_view`)*
- **Response `200 OK`:** `{ "share_mode": "workspace_collab", "share_slug": "dec5-speaker-x7k2", "share_url": "http://localhost:3000/shared/dec5-speaker-x7k2" }`

#### `POST /api/v1/chats/{id}/collaborators` (Owner or Admin)
- **Request:** `{ "user_id": "uuid", "permission": "edit" }` (`view` | `edit`)
- **Response `201 Created`:** `CollaboratorOut`.

#### `DELETE /api/v1/chats/{id}/collaborators/{user_id}` (Owner or Admin) -> `204 No Content`

#### `GET /api/v1/shared/{slug}`
- If `share_mode == "link_view"`: accessible with or without auth (`can_edit: false`).
- If `share_mode in ("workspace_view", "workspace_collab")`: requires valid workspace JWT; `can_edit: true` iff `share_mode == "workspace_collab"` or caller is owner/edit collaborator.
- **Response `200 OK`:** `ChatDetailOut`.

#### `POST /api/v1/shared/{slug}/fork` (Authenticated)
Duplicates the shared chat + message history into a new private chat owned by the caller.
- **Response `201 Created`:** New `ChatDetailOut`.

---

### 5.11 Google OAuth2, Docs & Drive (`/api/v1/integrations/google`)

#### `GET /api/v1/integrations/google/status`
- **Response `200 OK`:**
  ```json
  {
    "oauth_configured": true,
    "connected": true,
    "google_email": "gaurav@gdgkathmandu.org",
    "scopes": ["openid", "userinfo.email", "drive.readonly", "drive.file", "documents"],
    "vertex_enabled": false,
    "vertex_project_id": null
  }
  ```

#### `POST /api/v1/integrations/google/authorize`
- **Request:** `{ "include_vertex_scope": false, "force_consent": false }`
- **Response `200 OK`:** `{ "authorize_url": "https://accounts.google.com/o/oauth2/auth?..." }`

#### `GET /api/v1/integrations/google/callback`
Handles Google OAuth2 redirect (`code`, `state`), verifies encrypted PKCE state, exchanges tokens, encrypts into `user.google_oauth_tokens_enc`, and redirects to `${FRONTEND_BASE_URL}/integrations?tab=google&connected=1`.

#### `DELETE /api/v1/integrations/google/disconnect`
Clears `user.google_oauth_tokens_enc`.
- **Response `204 No Content`**

#### `GET /api/v1/integrations/google/docs`
Query params: `q` (search query), `page_size` (default `20`).
- **Response `200 OK`:**
  ```json
  {
    "items": [
      {
        "file_id": "1abc...", "name": "DevFest 2026 Master Schedule",
        "web_view_link": "https://docs.google.com/document/d/1abc.../edit",
        "modified_time": "2026-12-09T12:00:00Z", "linked_kb_id": "uuid-or-null"
      }
    ],
    "total": 1
  }
  ```

#### `POST /api/v1/integrations/google/docs/{file_id}/import`
Exports Google Doc as Markdown via Drive API v3 and creates or updates a `kb_documents` row (`google_doc_id=file_id`, respecting RBAC status rules).
- **Request:** `{ "category": "Event Operations", "evidence_tag": "organizer_provided", "tags": ["google-doc"] }`
- **Response `201 Created`:** `KbDocOut`.

#### `POST /api/v1/integrations/google/docs/export`
Creates a new Google Doc from a KB document (or raw Markdown).
- **Request:** `{ "kb_doc_id": "uuid", "title"?: "Override Title", "content_md"?: "...", "folder_id"?: null }`
- **Response `201 Created`:** `{ "file_id": "1xyz...", "name": "...", "web_view_link": "https://docs.google.com/document/d/1xyz.../edit", "kb_doc_id": "uuid" }`

#### `POST /api/v1/integrations/google/docs/{file_id}/append`
- **Request:** `{ "text": "\n## Addendum\nConfirmed speaker slot..." }`
- **Response `200 OK`:** `{ "file_id": "1xyz...", "appended": true }`

---

### 5.12 External MCP Servers & App MCP Tokens (`/api/v1/integrations`)

#### `GET /api/v1/integrations/mcp-servers`
- **Response `200 OK`:**
  ```json
  {
    "items": [
      {
        "id": "uuid", "name": "Notion Community Archive", "transport": "streamable_http",
        "endpoint_url": "https://mcp.notion.com/mcp", "command": null,
        "has_headers": true, "enabled": true,
        "tools": [{ "name": "search_pages", "description": "...", "input_schema": {} }],
        "last_checked_at": "2026-12-10T08:40:00Z", "last_status": "connected",
        "created_by_id": "uuid", "created_at": "..."
      }
    ],
    "total": 1
  }
  ```

#### `POST /api/v1/integrations/mcp-servers` (Admin only)
- **Request:**
  ```json
  {
    "name": "Chitrakala MCP", "transport": "streamable_http",
    "endpoint_url": "https://mcp.chitrakala.example/mcp",
    "command": null, "headers": { "Authorization": "Bearer secret" }, "enabled": true
  }
  ```
- Runs SSRF validator on `endpoint_url` (or `stdio` allowlist gate). Encrypts `headers` into `headers_enc`.
- **Response `201 Created`:** `McpServerOut`.

#### `PATCH /api/v1/integrations/mcp-servers/{id}` (Admin only) -> `200 OK` (`McpServerOut`)
#### `DELETE /api/v1/integrations/mcp-servers/{id}` (Admin only) -> `204 No Content`

#### `POST /api/v1/integrations/mcp-servers/{id}/test` (Admin only)
Performs live MCP `initialize` + `tools/list` handshake with `15s` timeout, updates `tools_cache_json`, `last_checked_at`, and `last_status`.
- **Response `200 OK`:** `{ "ok": true, "latency_ms": 148, "status": "connected", "tools": [...], "error": null }`

#### `GET /api/v1/integrations/mcp-tokens` (Authenticated — returns caller's own tokens)
- **Response `200 OK`:**
  ```json
  {
    "items": [
      {
        "id": "uuid", "name": "gaurav-agy-cli", "token_prefix": "a1b2c3d4",
        "scopes": ["kb:read", "kb:write", "skills:read", "skills:write", "memory:read", "memory:write", "references:read", "references:write", "chats:read"],
        "last_used_at": "2026-12-10T08:30:00Z", "revoked_at": null, "created_at": "..."
      }
    ],
    "total": 1
  }
  ```

#### `POST /api/v1/integrations/mcp-tokens` (Authenticated)
- **Request:** `{ "name": "gaurav-agy-cli", "scopes": ["kb:read", "kb:write", "skills:read", "skills:write", "memory:read", "memory:write", "references:read", "references:write", "chats:read"] }`
- **Response `201 Created`:**
  ```json
  {
    "token": { "id": "uuid", "name": "gaurav-agy-cli", "token_prefix": "a1b2c3d4", "scopes": [...], "last_used_at": null, "revoked_at": null, "created_at": "..." },
    "raw_token": "googly_pat_a1b2c3d4_<secret>"
  }
  ```
  *(Note: `raw_token` is ONLY returned on creation and never stored or shown again.)*

#### `DELETE /api/v1/integrations/mcp-tokens/{id}` (Owner or Admin)
Sets `revoked_at = utcnow()`.
- **Response `204 No Content`**

---

### 5.13 Social Designs & AI Copy/Design Generator (`/api/v1/social-designs`)

#### `GET /api/v1/social-designs`
Query params: `mine` (bool), `template_id`, `theme_id`.
- **Response `200 OK`:** `{ "items": [SocialDesignOut, ...], "total": 2 }`

#### `POST /api/v1/social-designs`
- **Request:**
  ```json
  {
    "title": "Siman Giri — Dec 5 Speaker Card",
    "template_id": "speaker_spotlight",
    "aspect_ratio": "4:5",
    "theme_id": "dark_blocky_devfest",
    "config": { ... },
    "generated_copy": { ... },
    "preview_data_url": "data:image/png;base64,..."
  }
  ```
- **Response `201 Created`:** `SocialDesignOut`.

#### `GET /api/v1/social-designs/{id}` -> `200 OK` (`SocialDesignOut`)
#### `PATCH /api/v1/social-designs/{id}` -> `200 OK` (`SocialDesignOut`)
#### `DELETE /api/v1/social-designs/{id}` -> `204 No Content`

#### `POST /api/v1/social-designs/generate`
Queries Googly's Knowledge Base + Gemini (structured JSON output) to populate a brand-accurate Social Studio canvas config + bilingual social captions with explicit KB provenance!
- **Request:**
  ```json
  {
    "prompt": "Speaker spotlight for Siman Giri on Dec 5 Agents of Change Buildathon, dual audience",
    "template_id": "speaker_spotlight",
    "aspect_ratio": "4:5",
    "theme_id": "dark_blocky_devfest",
    "model": "gemini-4-carbon",
    "include_nepali_caption": true
  }
  ```
- **Response `200 OK`:**
  ```json
  {
    "title": "Siman Giri — Agents of Change Buildathon",
    "template_id": "speaker_spotlight",
    "aspect_ratio": "4:5",
    "theme_id": "dark_blocky_devfest",
    "config": {
      "event_title": "Agents of Change: Buildathon",
      "badge_pill": "Speaker",
      "headline": "Siman Giri",
      "subtitle": "Machine Learning Engineer · Computer Vision · Data Science",
      "topic_label": "Topic:",
      "topic_body": "From Next Token to Real Action: What Agents Are and How They Work",
      "time_text": "09:00 AM - 05:00 PM",
      "date_text": "5th December, 2026",
      "venue_text": "Islington College",
      "room_code": "LT-04",
      "audience_tags": ["Builders", "Developers"],
      "cta_text": "Register at gdg.community.dev/gdg-kathmandu",
      "image_url": null,
      "image_zoom": 1.0,
      "image_offset_x": 0,
      "image_offset_y": 0,
      "countdown_number": "03",
      "countdown_label": "DAYS TO GO",
      "sponsor_tier": "Powered By"
    },
    "generated_copy": {
      "caption_en": "Ready to move from next-token prediction to real AI agents? ...",
      "caption_ne": "AI Agents बनाउने यात्रा सुरु गरौं! ...",
      "hashtags": ["#DevFestNepal2026", "#GDGKathmandu", "#BuildSecureScale", "#AIBuilders"],
      "citations": [{ "doc_id": "uuid", "slug": "dec5-speakers", "title": "Dec 5 Confirmed Speakers", "evidence_tag": "organizer_provided" }],
      "has_draft_warning": false,
      "warning_note": null
    }
  }
  ```

---

### 5.14 Global Command Palette Search (`/api/v1/search`)

#### `GET /api/v1/search?q=siman&scope=all`
`scope`: `all` | `kb` | `skills` | `chats` | `references` | `designs`.
- **Response `200 OK`:**
  ```json
  {
    "kb": [{ "id", "slug", "title", "category", "evidence_tag", "status" }],
    "skills": [{ "id", "slug", "name", "description", "role_tags" }],
    "chats": [{ "id", "title", "share_mode", "updated_at" }],
    "references": [{ "id", "title", "url", "ref_type" }],
    "designs": [{ "id", "title", "template_id", "aspect_ratio" }]
  }
  ```

---

## 6. Googly App MCP Server Specification (`/mcp`)

### 6.1 Transport, Discovery & Authentication

- **Discovery Endpoint:** `GET /mcp/info` (unauthenticated — returns public capabilities & tool catalog for UI/CLI discovery):
  ```json
  {
    "name": "googly-workspace",
    "title": "Googly — GDG Kathmandu Community AI Workspace",
    "version": "1.0.0",
    "protocol_version": "2025-03-26",
    "transport": "streamable_http",
    "endpoint": "/mcp",
    "auth": { "type": "bearer", "token_prefix": "googly_pat_" },
    "tools": [ /* array of all 12 tool descriptors with name, description, inputSchema, required_scope */ ]
  }
  ```
- **Streamable HTTP JSON-RPC 2.0 Endpoint:** `POST /mcp` (plus `GET /mcp` returning `405` or SSE heartbeat, `DELETE /mcp` returning `204` for session close).
  - **Authentication:** Mandatory `Authorization: Bearer googly_pat_<prefix>_<secret>`. Missing/invalid/revoked PAT returns HTTP `401 Unauthorized` with `WWW-Authenticate: Bearer realm="googly-mcp"`.
  - **Supported JSON-RPC Methods:**
    - `initialize` -> returns `protocolVersion: "2025-03-26"`, `capabilities: { "tools": { "listChanged": false }, "resources": { "subscribe": false, "listChanged": false } }`, `serverInfo: { "name": "googly-workspace", "version": "1.0.0" }`. Echoes/sets `Mcp-Session-Id` header.
    - `notifications/initialized` -> `202 Accepted` (empty body).
    - `ping` -> `{"jsonrpc":"2.0","id":...,"result":{}}`.
    - `tools/list` -> returns all 12 tools below.
    - `tools/call` -> verifies PAT scope, executes service handler under PAT owner's `user` context (enforcing RBAC!), returns `{ "content": [{ "type": "text", "text": "<json>" }], "structuredContent": {...}, "isError": false }`.
    - `resources/list` & `resources/read` -> exposes `googly://kb/{slug}`, `googly://skills/{slug}`, `googly://memory/me`.
  - **Response Content-Type:** Returns `application/json` by default (and supports `text/event-stream` when client sends `Accept: text/event-stream` without `application/json`), ensuring universal compatibility with Antigravity CLI, Claude Code, Cursor, and `mcp` Python SDK clients.

### 6.2 Exact 12 MCP Tools Contract

Every tool below MUST exist with these **exact names**, input JSON schemas, required scopes, and structured outputs:

| # | Exact Tool Name | Scope | Input Schema (`properties`, *required*) | Structured Output |
| :-: | :--- | :--- | :--- | :--- |
| 1 | `search_knowledge_base` | `kb:read` | `query*` (string), `category` (string), `evidence_tag` (`published\|organizer_provided\|draft`), `include_pending` (bool, default `false`), `limit` (int, default `8`, max `25`) | `{"total": int, "hits": [{"id","slug","title","category","evidence_tag","status","excerpt","score","tags"}]}` |
| 2 | `get_kb_document` | `kb:read` | `id_or_slug*` (string) | `{"id","slug","title","category","evidence_tag","status","content_md","tags","source_path","google_doc_id","version","updated_at"}` |
| 3 | `upsert_kb_document` | `kb:write` | `slug*` (string), `title*` (string), `content_md*` (string), `category` (string, default `"Event Operations"`), `evidence_tag` (`published\|organizer_provided\|draft`, default `"draft"`), `tags` (string[]), `change_note` (string) | `{"action": "created"\|"updated", "document": KbDocOut, "review_required": bool}` *(Non-admin PATs force `status="pending_review"`)* |
| 4 | `list_skills` | `skills:read` | `role` (string), `query` (string) | `{"total": int, "skills": [{"id","slug","name","description","role_tags","is_builtin","updated_at"}]}` |
| 5 | `get_skill` | `skills:read` | `slug_or_id*` (string) | `{"id","slug","name","description","role_tags","content_md","is_builtin","updated_at"}` |
| 6 | `upsert_skill` | `skills:write` | `slug*` (string), `name*` (string), `description*` (string), `content_md*` (string), `role_tags` (string[]) | `{"action": "created"\|"updated", "skill": SkillOut}` |
| 7 | `list_memories` | `memory:read` | `scope` (`user\|global\|all`, default `"all"`), `category` (string), `pinned_only` (bool, default `false`) | `{"total": int, "memories": [{"id","scope","category","content","pinned","source_chat_id","updated_at"}]}` *(Strict isolation: `user` scope returns ONLY PAT owner's memories)* |
| 8 | `save_memory` | `memory:write` | `content*` (string), `scope` (`user\|global`, default `"user"`), `category` (string, default `"general"`), `pinned` (bool, default `false`), `source_chat_id` (string) | `{"memory": MemoryOut}` *(`scope="global"` requires PAT owner `is_admin=True`)* |
| 9 | `add_reference` | `references:write` | `title*` (string), `url` (string), `ref_type` (`url\|google_doc\|drive\|note\|asset`, default `"url"`), `summary` (string), `content_snippet` (string), `tags` (string[]) | `{"reference": ReferenceOut}` |
| 10 | `list_references` | `references:read` | `query` (string), `ref_type` (string), `tag` (string), `limit` (int, default `25`) | `{"total": int, "references": [ReferenceOut]}` |
| 11 | `list_shared_chats` | `chats:read` | `query` (string), `limit` (int, default `20`) | `{"total": int, "chats": [{"id","title","owner_name","model","share_mode","share_slug","updated_at"}]}` *(Lists workspace-shared chats + PAT owner's chats)* |
| 12 | `get_chat_transcript` | `chats:read` | `chat_id_or_slug*` (string) | `{"chat": ChatOut, "messages": [{"id","role","sender_name","content","citations","created_at"}]}` *(Verifies owner/collaborator/workspace share access)* |

### 6.3 Ready-to-Copy MCP Client Configurations (Rendered in UI & README)

Replace `http://localhost:8000` with your deployed Googly host and `googly_pat_YOUR_TOKEN` with your generated PAT.

#### Antigravity CLI (`agy`)
```bash
agy mcp add --transport http \
  --header "Authorization: Bearer googly_pat_YOUR_TOKEN" \
  googly http://localhost:8000/mcp
```
Or in `~/.gemini/config/mcp_config.json` (or workspace `.agents/mcp_config.json`):
```json
{
  "mcpServers": {
    "googly": {
      "serverUrl": "http://localhost:8000/mcp",
      "headers": {
        "Authorization": "Bearer googly_pat_YOUR_TOKEN"
      },
      "timeoutSeconds": 60
    }
  }
}
```

#### Claude Code (`claude`)
```bash
claude mcp add --transport http googly http://localhost:8000/mcp \
  --header "Authorization: Bearer googly_pat_YOUR_TOKEN"
```
Or in `.mcp.json`:
```json
{
  "mcpServers": {
    "googly": {
      "type": "http",
      "url": "http://localhost:8000/mcp",
      "headers": {
        "Authorization": "Bearer googly_pat_YOUR_TOKEN"
      }
    }
  }
}
```

#### Cursor (`.cursor/mcp.json`)
```json
{
  "mcpServers": {
    "googly": {
      "url": "http://localhost:8000/mcp",
      "headers": {
        "Authorization": "Bearer googly_pat_YOUR_TOKEN"
      }
    }
  }
}
```

---

## 7. AI Agent Orchestration, RAG Grounding & Tool Loop

### 7.1 System Prompt Assembly Order (Deterministic)

On `POST /api/v1/chats/{id}/stream`, `agent_orchestrator.py` composes the Gemini `system_instruction`:
1. **Identity & Evidence Rules:** Googly is the GDG Kathmandu Community AI Workspace assistant for DevFest Nepal 2026. Enforce Evidence Priority (`published` > `organizer_provided` > `draft`). Never present `draft` facts as confirmed public truth; tag them `[PENDING CONFIRMATION]`. Cite KB sources inline as `[KB-1]`, `[KB-2]`.
2. **Active User Profile:** Name, `community_role`, NPT (`UTC+05:45`) timezone default.
3. **Pinned Global Guardrails & Active Memories:** All `pinned=True` `global` memories + caller's `pinned=True` `user` memories (plus top relevant unpinned memories).
4. **Active Skills (`chat.active_skill_ids`):** Inject full `SKILL.md` Markdown instructions for every skill attached to the chat.
5. **Retrieved KB Context (if `use_kb_grounding=True`):**
   - Score `kb_documents` (status `published`, plus explicitly `@referenced_doc_ids`) using TF-IDF / token-overlap + title/tag/slug boost + Evidence Priority tiebreaker (`published` > `organizer_provided` > `draft`).
   - Inject top 5 chunks with `[KB-1] slug (evidence_tag)` headers and emit SSE `citations` event before streaming.

### 7.2 Built-in Agent Tools + External MCP Tools

Disable SDK automatic function calling (`AutomaticFunctionCallingConfig(disable=True)`) and run a controlled manual loop (`max_tool_rounds=8`):
- **Built-in Tools Exposed to Gemini:** `search_knowledge_base`, `get_kb_document`, `list_skills`, `get_skill`, `save_memory`, `add_reference`, `list_references`, and (when caller has Google OAuth connected) `list_google_docs`, `read_google_doc`, `export_to_google_doc`.
- **External MCP Tools:** For every enabled `mcp_server` in `chat.active_mcp_ids`, load cached (or live-discovered) tools, namespace as `mcp__{server_slug}__{tool_name}` (max 64 chars), strip `$schema` from `inputSchema`, pass via `types.FunctionDeclaration(parameters_json_schema=...)`, and dispatch via SSRF-checked `external_mcp.call_tool(...)`.
- **SDK Call Quirk:** Always `stream = await client.aio.models.generate_content_stream(...)` BEFORE `async for chunk in stream:`. Catch `google.genai.errors.APIError` for portability across `google-genai` 2.x and 3.x.

---

## 8. Idempotent Seed Data Specification (`backend/app/seed.py`)

Run automatically on FastAPI startup (idempotent: skips existing slugs/emails/rules without duplicating):

1. **Workspace Settings (`id=1`):** `workspace_name="GDG Kathmandu"`, `default_model="gemini-4-hydrogen"`, `vertex_location="us-central1"`.
2. **Bootstrap Admin User** (only if `users` table is empty):
   - Email: `GOOGLY_ADMIN_EMAIL` (default `admin@gdgkathmandu.org`)
   - Password: `GOOGLY_ADMIN_PASSWORD` (default `googly-dev-2026`)
   - Name: `GOOGLY_ADMIN_NAME` (default `Badal Raut`), `community_role="community_lead"`, `is_admin=True`, `avatar_color="#18181B"`.
3. **Knowledge Base Documents (14 Pre-Seeded Docs):**
   - If `SEED_SOURCE_DIR` (`/home/gauravgiri/Developer/gdg-ktm/devfest-nepal-2026`) exists on disk, load full Markdown verbatim from the **11 core files** (`AGENTS.md`, `README.md`, `context/event-calendar-and-links.md`, `context/dec5-buildathon.md`, `context/dec5-speakers.md`, `context/curriculum-and-tech-rules.md`, `context/codelabs-catalog.md`, `context/submissions-and-showcase.md`, `context/dec18-and-dec19.md`, `context/team-and-logistics.md`, `state/open-decisions.md`) + **3 public/ops deliverables** (`deliverables/dec5_buildathon_participant_handbook.md`, `deliverables/dec5_buildathon_speaker_event_format_guide.md`, `deliverables/dec5_buildathon_hosting_script.md`), with exact `slug`, `category`, `evidence_tag`, `tags`, and `status="published"`.
   - **Privacy Rule:** NEVER seed raw attendee/submission CSV files (`*submissions*.csv`, `*Responses*.csv`, `MLH_Buildathon_Judging_Sheet.*`).
   - **Fallback:** If running in an isolated container without `SEED_SOURCE_DIR`, seed clean embedded authoritative summaries for the core docs so the workspace is immediately functional.
4. **Skills (6 Built-in Skills, `is_builtin=True`):**
   - `public-copy` (updated with `10:30 AM – 4:45 PM` `Brit Cafe` hours)
   - `speaker-ops`
   - `handbooks-and-pdfs`
   - `social-media-designer`
   - `sponsor-outreach`
   - `logistics-runsheet`
5. **References (~22 Curated Verified Links):**
   - Official GDG Kathmandu Chapter, Event Hub, Islington Maps pin, Dec 5/18/19 Event Pages, `forms.gle/E8pidJNnysTVJfBc8` (Dec 19 only), `goo.gle/gdg-buildathon-form`, MLH OrganizerHQ registration & submission pages, `goo.gle/builders`, `goo.gle/devfest26-attendee`, `$5/day` Cloud Credits links, `g.dev/ai/build`, `g.dev/ai/vibecode-np`, `g.dev/ai/builderrecipes`, `g.dev/ai/agentskills`, `g.dev/ai/q4codelabs`, Workshop #1 & #2 recordings, and facilitator slide decks.
6. **Global Memories (`scope="global"`):**
   - 10 Non-Negotiable Guardrails (`GM-01`..`GM-10`, `category="guardrail"`, `pinned=True`).
   - 6 Active Open Decisions (`OD-001`..`OD-006`, `category="open_decision"`, `pinned=True`).
   - Key Resolved Decisions (`RES-2026-12-01` through `RES-2026-12-05-B`, `category="resolved_decision"`, `pinned=False`).
7. **Starter Social Designs (2 Gallery Samples):**
   - `Siman Giri — Dec 5 Speaker Spotlight` (`speaker_spotlight`, `4:5`, `dark_blocky_devfest`)
   - `Agents of Change: Buildathon Promo` (`event_promo`, `1:1`, `neo_tactile_blueprint`)

---

## 9. Frontend Architecture, Design System & Social Studio Contract

### 9.1 Aesthetic & Design Tokens (Zero AI-Slop Policy)

- **Benchmark:** Linear + Notion AI + Claude Teams + Canva Lite. Crisp `1px` borders, Zinc/Slate neutrals, **NO** neon purple/pink mesh gradients, **NO** rainbow sparkles on buttons.
- **Google 4-Color Semantic Markers ONLY:**
  - Blue `#4285F4` (Primary CTA, active nav, focus ring, Technical role)
  - Green `#34A853` (`Published` evidence tag, connected status, Logistics role)
  - Amber `#FBBC04` / Text Ink `#9A6700` light & `#FDE047` dark (`Organizer-provided` tag, pending review, Partnership role — WCAG AA compliant!)
  - Red `#EA4335` (Destructive, errors, blocked links, Media role)
- **Light Mode Default / Dark Mode Toggle:**
  - Light: `--bg-canvas: #FFFFFF`, `--bg-sidebar: #FAFAFA`, `--bg-surface: #FFFFFF`, `--bg-subtle: #F4F4F5`, `--border-subtle: #E4E4E7`, `--border-default: #D4D4D8`, `--text-primary: #09090B`, `--text-secondary: #52525B`.
  - Dark: `--bg-canvas: #09090B`, `--bg-sidebar: #0E0E11`, `--bg-surface: #141417`, `--bg-subtle: #1C1C21`, `--border-subtle: #222227`, `--border-default: #2E2E36`, `--text-primary: #FAFAFA`, `--text-secondary: #A1A1AA`.
- **Fonts (`next/font/google`):** `Plus Jakarta Sans` (`--font-display`), `Inter` (`--font-sans`), `JetBrains Mono` (`--font-mono`, `font-variant-ligatures: none`).

### 9.2 App Shell & Navigation Routes

| Route | Component / Purpose |
| :--- | :--- |
| `/login` | Sign in & Register (supports `?next=` redirect) |
| `/invite/[token]` | Verify invite token & complete account creation |
| `/` and `/chat` | New AI Chat with role-aware `2×2` starter prompts |
| `/chat/[id]` | Live streaming chat, collapsible tool call cards, inline `[KB-1]` citations, message actions (`Promote to KB`, `Save to Memory`, `Open in Studio`, `Copy`), collapsible Right Context Inspector (`Citations \| Memory \| Team`), Share Modal |
| `/shared/[slug]` | Shared thread view (`View Only` + `Fork to My Chats`, or `Collaborate` live composer) |
| `/kb` and `/kb/[id]` | Filterable KB library, sticky Amber Pending Proposals Review Queue drawer (approve/reject for admins), split `Edit \| Split \| Preview` Markdown editor, Revision history, Google Docs Import/Export |
| `/skills` | Role-filtered Skills card grid + structured `SKILL.md` editor + `Try in Chat` CTA |
| `/memory` | 2-tab view: References Collector (Quick-Add + `Promote to KB`) & Memory Manager (Personal vs. Global Decisions) |
| `/studio` | Social Media Post Designer Studio: AI Draft Bar + Left Inspector + High-DPI HTML5 Canvas + Right Export/Gallery Rail |
| `/integrations` | 3-tab hub: Google Docs & Drive OAuth/Browser, External MCP Servers + Test/Tools, Googly App MCP Server (PAT Generator + Antigravity/Claude Code/Cursor copy snippets + Live 12-Tool Catalog) |
| `/settings` | 3-tab settings: Members & Invites, AI & Auth Configuration (Workspace Key, Personal BYOK, Vertex OAuth2, Antigravity Local Guide), Workspace General |

### 9.3 Keyboard Shortcuts

- `Cmd/Ctrl + K`: Global Command Palette (searches `/api/v1/search` with `kb:`, `skill:`, `chat:` filters)
- `Cmd/Ctrl + Shift + O`: New Chat
- `Cmd/Ctrl + B`: Collapse/Expand Left Sidebar (`260px` <-> `56px`)
- `Cmd/Ctrl + I`: Toggle Chat Right Context Inspector (`320px`)
- `Cmd/Ctrl + Enter`: Send chat message / Save KB doc

### 9.4 Social Studio `config_json` & HTML5 Canvas 2D Contract

Both Backend (`POST /api/v1/social-designs/generate`) and Frontend (`src/lib/canvas-renderer.ts`) share this exact `SocialDesignConfig` interface:

```ts
export type SocialTemplateId =
  | "speaker_spotlight"
  | "event_promo"
  | "countdown"
  | "quote_card"
  | "workshop_banner"
  | "sponsor_spotlight";

export type SocialAspectRatio = "1:1" | "4:5" | "16:9" | "9:16" | "1.91:1";
export type SocialThemeId = "dark_blocky_devfest" | "neo_tactile_blueprint";

export interface SocialDesignConfig {
  event_title: string;
  badge_pill: string;
  headline: string;
  subtitle: string;
  topic_label: string;
  topic_body: string;
  time_text: string;
  date_text: string;
  venue_text: string;
  room_code: string;
  audience_tags: string[];
  cta_text: string;
  image_url: string | null;
  image_zoom: number;
  image_offset_x: number;
  image_offset_y: number;
  countdown_number: string;
  countdown_label: string;
  sponsor_tier: string;
}
```

**Canvas Dimensions:** `1:1` (`1080×1080`), `4:5` (`1080×1350`), `16:9` (`1920×1080`), `9:16` (`1080×1920`), `1.91:1` (`1200×630`).  
**Two Brand-Locked Canvas Themes:**
1. **`dark_blocky_devfest`**: Deep navy radial gradient (`#101e3f` -> `#070d1c`), top scalloped spectrum wave (`#CBCE2C`, `#22BA5E`, `#F8B92A`, `#EB3949`, `#D4406E`, `#4285F4`, `#02A8F2`), `{ DevFest Nepal 2026 }` lockup, warm amber-orange gradient accents (`#fde68a` -> `#f97316`), white photo frame with gold-orange offset shadow, circular orange footer metadata icons.
2. **`neo_tactile_blueprint`**: Crisp white/blueprint paper (`#F8FAFC` + subtle `24px` `#E2E8F0` grid), `2px solid #20344b` frames with zero-blur `5px 5px 0 #20344b` hard offset shadows, top 4-color Google bar (`#4285f4`, `#ea4335`, `#fbbc04`, `#34a853`), Builders (`#fef7e0` / `#b06000`) & Developers (`#e8f0fe` / `#1a73e8`) badges.

---

## 10. Parallel Build & Verification Checklist

### Backend Engineer Verification Gates
1. `pytest` passes all unit/integration tests: auth & JWT, RBAC (non-admin KB `pending_review` vs admin approve), `MultiFernet` encryption round-trip, strict model allowlist (accepts all 5 `gemini-4-*`/`gemini-3.8-flash`, rejects `gemini-2.5-pro`/`gemini-2.5-flash` with `422`), SSRF private-IP rejection, PAT verification, all **12 MCP tools** over `POST /mcp` JSON-RPC 2.0, and `GET /mcp/info`.
2. `uvicorn app.main:app --port 8000` boots cleanly on SQLite, seeds idempotently (14 KB docs, 6 skills, verified references, global guardrails/decisions, 2 starter designs, default admin), and returns `200` on `/health`.

### Frontend Engineer Verification Gates
1. `npm run build` succeeds with zero TypeScript or ESLint errors.
2. All routes (`/login`, `/invite/[token]`, `/chat`, `/chat/[id]`, `/shared/[slug]`, `/kb`, `/skills`, `/memory`, `/studio`, `/integrations`, `/settings`) render cleanly in both Light and Dark modes, match exact API paths & JSON fields in §5, stream chat via `POST` SSE, and export crisp PNGs from the HTML5 Canvas Social Studio.
