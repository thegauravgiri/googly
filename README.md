# Googly — GDG Kathmandu Community AI Workspace

**Googly** is the self-hosted, open-source AI Operations Workspace built for **GDG Kathmandu** and **DevFest Nepal 2026**. It brings together an evidence-aware Knowledge Base, reusable `SKILL.md` operational playbooks, personal & workspace-wide Memory, curated References, multi-user collaborative AI Chat, a brand-faithful Social Post Designer Studio, Google Docs/Drive OAuth2 sync, and **bidirectional Model Context Protocol (MCP)** support.

---

## Table of Contents

1. [Overview & Architecture](#1-overview--architecture)
2. [Quick Start](#2-quick-start)
   - [Local Development](#local-development)
   - [Docker Compose (SQLite Default)](#docker-compose-sqlite-default)
   - [Docker Compose (PostgreSQL 16 Profile)](#docker-compose-postgresql-16-profile)
3. [First-Time Bootstrap & Team Invites](#3-first-time-bootstrap--team-invites)
4. [AI Credentials, Google OAuth2, Vertex AI & Antigravity Harness](#4-ai-credentials-google-oauth2-vertex-ai--antigravity-harness)
5. [Connecting CLI & IDE Agents to Googly's Built-in MCP Server (`/mcp`)](#5-connecting-cli--ide-agents-to-googlys-built-in-mcp-server-mcp)
6. [Connecting External MCP Servers](#6-connecting-external-mcp-servers)
7. [DevFest Nepal 2026 Knowledge Base & Social Post Designer Studio](#7-devfest-nepal-2026-knowledge-base--social-post-designer-studio)
8. [Environment Variables Reference](#8-environment-variables-reference)
9. [Running Tests & Verification](#9-running-tests--verification)

---

## 1. Overview & Architecture

```text
+---------------------------------------------------------------------------------------------------+
|  EXTERNAL CLI / IDE AGENTS (Antigravity CLI · Claude Code · Cursor)                               |
|  Auth: Authorization: Bearer googly_pat_<prefix>_<secret>                                         |
+------------------------------------------------+--------------------------------------------------+
                                                 | Streamable HTTP JSON-RPC 2.0 (/mcp, /mcp/info)
                                                 v
+------------------------------------+   +----------------------------------------------------------+
|  FRONTEND (Next.js 15 App Router)  |   |  BACKEND (FastAPI · SQLAlchemy 2.0 Async · Python 3.12)  |
|  Port 3000 · TypeScript · TW v4    |   |  Port 8000 · MultiFernet Vault · Argon2id · PyJWT        |
|  - AI Chat (SSE Streaming + Tools) |-->|  - /api/v1/* REST & SSE Endpoints                        |
|  - Knowledge Base (Split Markdown) |<--|  - /mcp Inbound Googly MCP Server (12 scoped tools)      |
|  - Skills Studio (SKILL.md)        |   |  - Agent Orchestrator (KB RAG + Skills + Memory + Tools) |
|  - References & Memory Manager     |   |  - Google OAuth2 PKCE (Drive v3 / Docs v1 + Vertex AI)   |
|  - Social Post Studio (Canvas PNG) |   |  - SSRF-Guarded External MCP Client (HTTP/SSE/stdio)     |
|  - Integrations & Team Settings    |   +------------+--------------------+--------------------+---+
+------------------------------------+                |                    |                    |
                                                      v                    v                    v
                                           +------------------+  +------------------+  +------------------+
                                           | SQLite (WAL)     |  | Gemini API /     |  | External MCPs    |
                                           | or PostgreSQL 16 |  | Vertex AI OAuth2 |  | (Notion, Docs,   |
                                           | (DATABASE_URL)   |  | + Imagen         |  | Chitrakala, etc) |
                                           +------------------+  +------------------+  +------------------+
```

### Core Capabilities

| Module | Route | Purpose |
| :--- | :--- | :--- |
| **AI Chat** | `/chat` | Multi-turn streaming assistant grounded in KB citations, active Skills, Memory, and external MCP tools; supports workspace sharing & collaborative threads. |
| **Knowledge Base** | `/kb` | Versioned Markdown repository with `published > organizer_provided > draft` evidence priority, non-admin proposal review queue, and Google Docs import/export. |
| **Skills Studio** | `/skills` | Role-tagged `SKILL.md` operational playbooks injected directly into AI Chat and exposed to external agents over MCP. |
| **References & Memory** | `/memory` | Curated organizer links/docs/notes (promotable to KB) plus strictly isolated personal memories and admin-managed global workspace guardrails. |
| **Social Post Studio** | `/studio` | High-DPI HTML5 Canvas designer with 6 templates, 5 aspect ratios, 2 GDG Kathmandu visual themes, grounded AI copy generation, optional Imagen backgrounds, and PNG export. |
| **Integrations Hub** | `/integrations` | Google Docs/Drive OAuth2 connection, External MCP server manager, and Googly Inbound MCP Personal Access Tokens (PATs). |
| **Team & Settings** | `/settings` | Team roster, single-use role invite links, Workspace & Personal BYOK Gemini API keys, Vertex AI project config, and Antigravity SDK status. |

---

## 2. Quick Start

### Prerequisites

- **Local Development:** Python `>=3.10` (3.12 recommended) and Node.js `>=22` (npm included)
- **Containerized Deployment:** Docker Engine & Docker Compose v2+

### Local Development

1. **Create your `.env` file:**
   ```bash
   cp .env.example .env
   ```
   Set a strong `GOOGLY_SECRET_KEY` (at least 32 random characters):
   ```bash
   python3 -c "import secrets; print(secrets.token_urlsafe(48))"
   ```

2. **Install backend dependencies:**
   ```bash
   cd backend
   python3 -m venv .venv
   .venv/bin/pip install --upgrade pip
   .venv/bin/pip install -r requirements.txt
   cd ..
   ```

3. **Install frontend dependencies:**
   ```bash
   cd frontend
   npm install
   cd ..
   ```

4. **Launch both backend and frontend with the unified dev script:**
   ```bash
   ./scripts/dev.sh
   ```
   This starts:
   - **Web Workspace:** `http://localhost:3000`
   - **Backend API:** `http://localhost:8000`
   - **OpenAPI / Swagger UI:** `http://localhost:8000/docs`
   - **Health Endpoint:** `http://localhost:8000/api/v1/health`
   - **Inbound MCP Server:** `http://localhost:8000/mcp`

   Press `Ctrl+C` to cleanly stop both servers.

### Docker Compose (SQLite Default)

SQLite (WAL mode) persists in `./data/googly.db` on the host, and the sibling `../devfest-nepal-2026` repository is mounted read-only at `/seed/devfest-nepal-2026` so automatic Knowledge Base seeding works inside Docker out of the box.

```bash
cp .env.example .env
# Edit .env and set a strong GOOGLY_SECRET_KEY (and optional GEMINI_API_KEY)

mkdir -p data
docker compose up --build -d
```

Check service health:
```bash
docker compose ps
curl http://localhost:8000/api/v1/health
```

> **Note on bind-mount permissions:** The backend container runs as a non-root user (`uid=10001`). If `./data` is created by root or another UID with restrictive permissions, ensure it is writable by UID `10001` (e.g., `chmod 775 data` or `chown 10001:10001 data`).

### Docker Compose (PostgreSQL 16 Profile)

For multi-organizer production deployments, enable the bundled `postgres:16-alpine` service:

1. In `.env`, switch `DATABASE_URL` to PostgreSQL and set strong credentials:
   ```env
   POSTGRES_DB=googly
   POSTGRES_USER=googly
   POSTGRES_PASSWORD=replace-with-strong-db-password
   DATABASE_URL=postgresql+psycopg://googly:replace-with-strong-db-password@postgres:5432/googly
   ```

2. Start the stack with the `postgres` profile:
   ```bash
   docker compose --profile postgres up --build -d
   ```

3. Stop the stack (preserving the `postgres_data` volume):
   ```bash
   docker compose --profile postgres down
   ```

---

## 3. First-Time Bootstrap & Team Invites

### Initial Admin Bootstrap

On first startup (when the `users` table is empty), Googly automatically runs its idempotent seeder (`backend/app/seed.py`) and creates the initial **Community Lead (Admin)** account using `.env`:

| Variable | Default Value |
| :--- | :--- |
| `GOOGLY_ADMIN_EMAIL` | `admin@gdgkathmandu.org` |
| `GOOGLY_ADMIN_PASSWORD` | `googly-dev-2026` |
| `GOOGLY_ADMIN_NAME` | `GDG Kathmandu` |

> **Security Recommendation:** Override `GOOGLY_ADMIN_EMAIL` and `GOOGLY_ADMIN_PASSWORD` in `.env` before first boot in any shared or internet-facing deployment.

If you start with an empty database without seeding a default admin, the **very first user** to register at `/login` is automatically promoted to `community_lead` with `is_admin = true`.

### Inviting GDG Organizers with Community Roles

1. Sign in as an Admin and open **Settings → Team** (`/settings`).
2. Click **Create Invite Link**, optionally lock the invite to a specific email address, and choose one of the 7 GDG community roles:

| Role ID | Display Label | Default Permissions & Focus |
| :--- | :--- | :--- |
| `community_lead` | Community Lead | Admin (`is_admin=true`): workspace settings, invites, direct KB publishing, global memory management, proposal approval |
| `technical` | Technical / Workshop Lead | Technical curriculum, ADK/Gemini workshops, code reviews, KB proposals |
| `design` | Design & Brand | Social Post Studio, visual identity, Neo-Tactile Blueprint & Dark Blocky DevFest assets |
| `media` | Media & Comms | Public copy, announcements, speaker spotlights, social channels |
| `partnerships` | Partnerships & Sponsors | Partner/sponsor outreach, venue coordination, deliverables |
| `logistics` | Event Logistics | Room routing (`Kumari Hall`, `LT-04`–`LT-06`, `Brit Cafe`), check-in, volunteer schedules |
| `volunteer` | Volunteer | General event assistance, day-of operations, KB proposals |

3. Share the generated single-use URL (`<FRONTEND_BASE_URL>/invite/<token>`, valid for 7 days). When the organizer accepts the link, they receive the assigned role immediately and tailored role-specific chat starters.

---

## 4. AI Credentials, Google OAuth2, Vertex AI & Antigravity Harness

All sensitive credentials stored in Googly are encrypted at rest with **MultiFernet** derived from `GOOGLY_SECRET_KEY`. Raw keys and OAuth tokens are never returned to the browser.

### Strict Gemini Model Policy (Dec 1, 2026)

Googly enforces a workspace allowlist across Chat, Social Studio AI, and Settings. **`gemini-2.5-*` models are strictly prohibited** and rejected with HTTP `422` (`PROHIBITED_MODEL`).

| Model ID | Tier | Best Used For |
| :--- | :--- | :--- |
| `gemini-4-hydrogen` | Balanced *(Default)* | Everyday GDG ops, grounded Q&A, speaker/runbook drafting |
| `gemini-4-neon` | Flagship | Complex multi-step planning, policy synthesis, architecture |
| `gemini-4-carbon` | Efficiency | High-throughput social copy, structured Studio briefs |
| `gemini-4-argon` | Deep Analysis | Long-context KB audits & cross-document consistency checks |
| `gemini-3.8-flash` | Fast | Instant lookups, quick summaries, lightweight edits |

### Credential Resolution Hierarchy

When an organizer sends a message or generates Social Studio copy, Googly resolves AI credentials in strict priority order:

1. **Personal BYOK Gemini API Key** — configured by each user in **Settings → AI & Auth** (`/settings`).
2. **Personal Google OAuth2 → Vertex AI** — used if the user connected Google OAuth2 with the `cloud-platform` scope and an Admin has configured `vertex_project_id`.
3. **Workspace Shared Gemini API Key** — configured once by an Admin in **Settings → AI & Auth** so the entire chapter can use AI without individual keys.
4. **Host Environment Fallback (`GEMINI_API_KEY` / `FALLBACK_GEMINI_API_KEY`)** — optional server-level key in `.env`.

### Configuring Google Docs/Drive OAuth2 & Vertex AI

1. In [Google Cloud Console](https://console.cloud.google.com/), create or select a project and enable:
   - **Google Drive API**
   - **Google Docs API**
   - *(Optional, for Vertex AI)* **Vertex AI API**
2. Under **APIs & Services → Credentials**, create an **OAuth 2.0 Client ID** (Application type: **Web application**):
   - **Authorized redirect URI:** `http://localhost:8000/api/v1/integrations/google/callback` (or your production `APP_BASE_URL` + `/api/v1/integrations/google/callback`).
3. Configure `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, and `GOOGLE_REDIRECT_URI` either in `.env` or directly in **Settings → AI & Auth**.
4. *(Optional Vertex AI)* In **Settings → AI & Auth**, enter your **GCP Project ID** (`vertex_project_id`) and **Location** (default `us-central1`).
5. Each organizer can now visit **Integrations → Google Docs & Drive** (`/integrations`) and click **Connect Google Account** (optionally toggling **Enable Vertex AI** during consent) to:
   - Browse and import Google Docs into the Knowledge Base (with provenance tracking via `google_doc_id`).
   - Export any KB document directly to a newly created Google Doc.
   - Route Gemini API calls through their authenticated Vertex AI quota.

### Optional Antigravity Local Harness

Googly ships with a safe, opt-in hook for local Antigravity SDK workflows without requiring it in standard deployments:

1. Install the optional extra inside `backend/.venv`:
   ```bash
   cd backend
   .venv/bin/pip install -e ".[antigravity]"
   ```
2. Set `ENABLE_ANTIGRAVITY_SDK=true` in `.env` (or toggle it in **Settings → AI & Auth**).
3. Verify `antigravity_available: true` in `GET /api/v1/health`.

---

## 5. Connecting CLI & IDE Agents to Googly's Built-in MCP Server (`/mcp`)

Googly exposes a native **Streamable HTTP JSON-RPC 2.0 MCP Server** at `POST /mcp` (and discovery metadata at `GET /mcp/info`) so external coding and workflow agents can read and update your GDG Kathmandu Knowledge Base, Skills, Memory, References, and Shared Chats directly.

### Step 1: Generate a Personal Access Token (PAT)

1. Open **Integrations → Googly MCP Server** (`/integrations`).
2. Click **Create MCP Token**, give it a label (e.g., `gaurav-agy-cli`), and select the scopes you want to grant:
   - `kb:read`, `kb:write`
   - `skills:read`, `skills:write`
   - `memory:read`, `memory:write`
   - `references:read`, `references:write`
   - `chats:read`
3. Copy the token immediately (`googly_pat_<prefix>_<secret>`). Only its SHA-256 hash is stored on the server.

> **RBAC Safety:** Non-admin PATs writing via `upsert_kb_document` automatically submit proposals with `status="pending_review"` so Community Leads can review before publishing. `save_memory` with `scope="global"` requires an admin PAT owner.

### Step 2: Configure Your Agent Client

Replace `http://localhost:8000/mcp` with your deployed Googly URL and `googly_pat_YOUR_TOKEN` with your generated PAT.

#### Antigravity CLI (`agy`)

Add Googly to your Antigravity MCP configuration (e.g., `~/.gemini/antigravity/mcp_config.json` or project MCP settings):

```json
{
  "mcpServers": {
    "googly": {
      "serverUrl": "http://localhost:8000/mcp",
      "headers": {
        "Authorization": "Bearer googly_pat_YOUR_TOKEN"
      }
    }
  }
}
```

#### Claude Code

Register Googly via the `claude mcp add` CLI:

```bash
claude mcp add --transport http googly http://localhost:8000/mcp \
  --header "Authorization: Bearer googly_pat_YOUR_TOKEN"
```

Or add to `.mcp.json` in your project root:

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

#### Cursor

Add to `~/.cursor/mcp.json` or `.cursor/mcp.json`:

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

### Exposed MCP Tools (12 Total)

| Tool Name | Required Scope | Description |
| :--- | :--- | :--- |
| `search_knowledge_base` | `kb:read` | BM25 + evidence-priority search across DevFest & GDG KB docs |
| `get_kb_document` | `kb:read` | Fetch full Markdown and metadata by UUID or slug |
| `upsert_kb_document` | `kb:write` | Create or update KB docs (non-admins create `pending_review` proposals) |
| `list_skills` | `skills:read` | List `SKILL.md` playbooks filtered by community role or query |
| `get_skill` | `skills:read` | Read full `SKILL.md` Markdown instructions by slug or UUID |
| `upsert_skill` | `skills:write` | Create or update a `SKILL.md` playbook |
| `list_memories` | `memory:read` | List global guardrails and the PAT owner's personal memories |
| `save_memory` | `memory:write` | Save a personal memory (`scope="user"`) or global memory (`scope="global"`, admin only) |
| `list_references` | `references:read` | Search curated links, forms, Google Docs, and notes |
| `add_reference` | `references:write` | Add a verified URL, Google Doc, Drive folder, or note to References |
| `list_shared_chats` | `chats:read` | List workspace-shared chats and the PAT owner's conversations |
| `get_chat_transcript` | `chats:read` | Read full message transcript of an accessible chat by UUID or `share_slug` |

---

## 6. Connecting External MCP Servers

Googly is also an **MCP Client**. Organizers can attach external MCP servers (such as **Notion**, **Chitrakala**, **Google Docs MCP**, **GitHub**, or custom chapter tools) so the Googly AI Chat orchestrator can invoke them live during conversations.

### Adding an External MCP Server

1. Open **Integrations → External MCP Servers** (`/integrations`).
2. Click **Add MCP Server** and choose a transport:
   - **`streamable_http`** *(Recommended)* — Modern HTTP MCP endpoint (e.g., Notion MCP, Chitrakala MCP, hosted Google Docs MCP).
   - **`sse`** — Legacy Server-Sent Events HTTP MCP servers.
   - **`stdio`** — Local subprocess MCP servers (e.g., `npx -y @modelcontextprotocol/server-...`). Disabled by default for security; set `MCP_ENABLE_STDIO=true` in `.env` to enable on trusted single-host installs.
3. Add authentication headers (e.g., `{"Authorization": "Bearer ..."}`) — these are encrypted at rest via MultiFernet and never returned in plaintext.
4. Click **Test & Discover Tools** to verify connectivity and cache the server's tool schemas.
5. Toggle the server **ON** inside any Chat's **Tools / MCP selector** to let the AI invoke its tools with full expandable tool-call traces.

### SSRF Protection & Self-Hosted MCPs

By default, Googly blocks external HTTP/SSE MCP requests to private/loopback IP ranges (`127.0.0.0/8`, `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`, `169.254.169.254`). To connect Googly to a trusted local or Docker-hosted MCP server, explicitly allowlist its hostname in `.env`:

```env
MCP_ALLOW_LOCAL_HOSTS=localhost,127.0.0.1,host.docker.internal
```

---

## 7. DevFest Nepal 2026 Knowledge Base & Social Post Designer Studio

### Pre-Seeded DevFest Nepal 2026 Knowledge Base

On initial boot, Googly automatically seeds the workspace from `DEVFEST_SEED_DIR` (`../devfest-nepal-2026` locally, `/seed/devfest-nepal-2026` in Docker), strictly excluding any raw attendee PII CSV/XLSX files:

- **15 Authoritative KB Documents** covering:
  - Workspace routing & non-negotiable constraints (`agents-routing`)
  - Series overview & official URLs/calendar (`series-overview`, `event-calendar-and-links`)
  - Dec 5 *Agents of Change: Buildathon* timetable, confirmed speakers, room routing (`Kumari Hall`, `LT-04`, `LT-05`, `LT-06`, `Brit Cafe` Always-Open Builder Zone `10:30 AM – 4:45 PM`), curriculum rules, submissions & judging
  - Team roster, partners, open decisions, and operational runbooks
- **6 Built-in `SKILL.md` Playbooks** (e.g., `public-copy`, `speaker-ops`, `event-ops`, `curriculum-review`, `partner-outreach`, `social-creative`) tagged by community role.
- **Curated Official References** (GDG chapter page, Islington College map pin, CFP/forms, codelabs, official assets).
- **Pinned Global Memories** encoding critical guardrails (room capacities, evidence priority, banned `gemini-2.5-*` models, and active open decisions).

#### Evidence Priority Rule

Every KB document carries an evidence tag used in ranking, citations, and AI copy safety:

1. `published` — Verified public facts safe for external announcements.
2. `organizer_provided` — Confirmed internal operational facts.
3. `draft` — Work-in-progress material; Googly flags draft warnings automatically before publishing external copy.

### Social Post Designer Studio (`/studio`)

The **Social Post Studio** lets Design & Media organizers generate on-brand DevFest Nepal 2026 graphics in seconds without leaving Googly:

1. **Choose a Template (6 Layouts):**
   - `Speaker Spotlight` (`4:5` recommended) — Framed portrait, role pill, talk title & room/time footer
   - `Event Announcement` (`1:1`) — Hero headline, Builders & Developers pills, date & venue
   - `Countdown` (`1:1`) — Bold tabular day counter & registration CTA
   - `Quote Card` (`1:1`) — Editorial quote lockup with speaker attribution
   - `Workshop Banner` (`16:9`) — Room/track badge, session title, facilitator & schedule
   - `Sponsor Spotlight` (`1:1`) — Partner tier badge & DevFest Nepal 2026 lockup
2. **Pick an Aspect Ratio (5 Presets):** `1:1` (1080×1080), `4:5` (1080×1350), `16:9` (1920×1080), `9:16` (1080×1920), or `1.91:1` (1200×630).
3. **Select a Visual Theme (2 Brand Systems):**
   - **Dark Blocky DevFest** — High-contrast obsidian canvas with crisp Google primary accents (`#4285F4`, `#34A853`, `#FBBC04`, `#EA4335`).
   - **Neo-Tactile Blueprint** — Crisp paper/grid blueprint aesthetic with tactile offset cards and engineering typography.
4. **AI Brief & Grounded Copy Generation:**
   - Enter a natural-language brief (e.g., *"Siman Giri speaker spotlight for LT-04 Dec 5 Buildathon"*).
   - Googly searches the DevFest KB, populates canvas fields with verified session details, generates platform-ready captions + hashtags with source citations, and optionally generates a custom Imagen background.
5. **Save & Export:** Save designs to the shared chapter gallery and download full-resolution **2× PNG exports** directly from the HTML5 Canvas renderer.

---

## 8. Environment Variables Reference

See [.env.example](.env.example) for the complete annotated template.

| Variable | Required | Default | Description |
| :--- | :--- | :--- | :--- |
| `GOOGLY_SECRET_KEY` | **Yes (Prod)** | *(dev placeholder)* | Master key for JWT signing & MultiFernet secret vault (comma-separated keys supported for rotation) |
| `DATABASE_URL` | No | `sqlite+aiosqlite:///./data/googly.db` | SQLAlchemy async DB URL (SQLite WAL or `postgresql+psycopg://...`) |
| `CORS_ORIGINS` | No | `http://localhost:3000,http://127.0.0.1:3000` | Comma-separated allowed browser origins |
| `NEXT_PUBLIC_API_URL` | No | `http://localhost:8000` | Backend API base URL consumed by the Next.js frontend |
| `APP_BASE_URL` | No | `http://localhost:8000` | Public backend URL for OAuth callbacks & MCP config snippets |
| `FRONTEND_BASE_URL` | No | `http://localhost:3000` | Public frontend URL for invite links & OAuth redirects |
| `DEVFEST_SEED_DIR` | No | `../../devfest-nepal-2026` | Read-only path to `devfest-nepal-2026` seed repo (alias: `SEED_SOURCE_DIR`) |
| `GEMINI_API_KEY` | No | *(empty)* | Optional server-wide fallback Gemini API key (alias: `FALLBACK_GEMINI_API_KEY`) |
| `DEFAULT_GEMINI_MODEL` | No | `gemini-4-hydrogen` | Default allowed Gemini model (`gemini-2.5-*` forbidden) |
| `GOOGLE_CLIENT_ID` | No | *(empty)* | Google OAuth2 Client ID (also configurable in UI) |
| `GOOGLE_CLIENT_SECRET` | No | *(empty)* | Google OAuth2 Client Secret (also configurable in UI) |
| `GOOGLE_REDIRECT_URI` | No | `http://localhost:8000/api/v1/integrations/google/callback` | Google OAuth2 callback URL |
| `MCP_ALLOW_LOCAL_HOSTS` | No | *(empty)* | Comma-separated local/private hostnames exempted from external MCP SSRF guard |
| `MCP_ENABLE_STDIO` | No | `false` | Allow local `stdio` external MCP subprocesses (alias: `ENABLE_LOCAL_STDIO_MCP`) |
| `ENABLE_ANTIGRAVITY_SDK` | No | `false` | Enable optional local `google-antigravity` Python SDK hook |
| `GOOGLY_ADMIN_EMAIL` | No | `admin@gdgkathmandu.org` | Initial bootstrap admin email (used only when DB has 0 users) |
| `GOOGLY_ADMIN_PASSWORD` | No | `googly-dev-2026` | Initial bootstrap admin password |
| `GOOGLY_ADMIN_NAME` | No | `GDG Kathmandu` | Initial bootstrap admin display name |

---

## 9. Running Tests & Verification

```bash
# Backend pytest suite
cd backend
.venv/bin/pytest -q

# Frontend TypeScript & production build check
cd ../frontend
npm run typecheck
npm run build

# Docker Compose configuration validation (SQLite + Postgres profiles)
cd ..
docker compose config --quiet
docker compose --profile postgres config --quiet
```
