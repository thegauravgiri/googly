# Googly — Product & UI/UX Specification

> **Product:** Googly — GDG Kathmandu Community AI Workspace  
> **Role:** Principal Product & UI/UX Design Specification  
> **Design Benchmarks:** Linear (precision & speed), Notion AI (knowledge ergonomics), Claude Teams (transparent tool execution & collaboration), Figma / Canva Lite (focused canvas studio)  
> **Target Audience:** GDG Kathmandu Organizers across **Community Lead**, **Technical**, **Design & Editing**, **Media Squad**, **Partnership**, and **Logistics** teams.

---

## 1. Design System & Visual Identity

Googly is built as a **high-craft productivity workspace**, not a flashy AI demo. Organizers use it under real event pressure (managing speakers, checking venue logistics, drafting copy, exporting social cards, reviewing sponsor tiers). Every pixel prioritizes legibility, speed, factual provenance, and calm focus.

### 1.1 Aesthetic Philosophy & Anti-Patterns

- **Core Aesthetic:** Refined, editorial neutrality (Zinc/Slate architectural surfaces) punctuated by disciplined, functional Google 4-color semantic markers.
- **Explicit Anti-Patterns (Zero AI-Slop Policy):**
  - **NO** purple/pink/cyan neon mesh gradients or glowing aura borders around chat inputs.
  - **NO** gratuitous rainbow sparkle icons on every button or heavy dark-mode glassmorphism blur over busy backgrounds.
  - **NO** multi-color Google gradients on body chrome — the 4 Google brand hues are reserved strictly for **semantic meaning**, **status indicators**, **evidence badges**, and the **subtle brand mark**.

### 1.2 Color Palette & Semantic Tokens

All UI surfaces use crisp Zinc/Slate neutrals with `1px` borders. Light mode is the default for daytime organizer operations; dark mode uses deep neutral charcoal (never muddy blue-black) to prevent eye strain during late-night hackathon prep.

#### Surface & Neutral Tokens

| Token | Light Mode | Dark Mode | Usage |
| :--- | :--- | :--- | :--- |
| `--bg-canvas` | `#FFFFFF` | `#09090B` | Main content viewport & editor background |
| `--bg-sidebar` | `#FAFAFA` | `#0E0E11` | Left navigation rail & right context inspector |
| `--bg-surface` | `#FFFFFF` | `#141417` | Cards, modals, tool call panels, popovers |
| `--bg-subtle` | `#F4F4F5` | `#1C1C21` | Hover fills, code blocks, input tracks, muted pills |
| `--bg-workbench` | `#F1F3F5` | `#050507` | Social Studio canvas backdrop (with subtle dot grid) |
| `--border-subtle` | `#E4E4E7` | `#222227` | Hairline dividers, table rows, sidebar edges |
| `--border-default` | `#D4D4D8` | `#2E2E36` | Inputs, buttons, cards, tool call containers |
| `--border-strong` | `#A1A1AA` | `#3F3F46` | Active input hover, selected non-primary states |
| `--text-primary` | `#09090B` | `#FAFAFA` | Headings, chat body prose, primary labels |
| `--text-secondary` | `#52525B` | `#A1A1AA` | Metadata, helper descriptions, sidebar section headers |
| `--text-muted` | `#71717A` | `#71717A` | Timestamps, placeholders, disabled controls, shortcuts |

#### Disciplined Google 4-Color Semantic Markers

> **Accessibility Guardrail (WCAG 2.1 AA):** Pure `#FBBC04` (Google Yellow/Amber) fails contrast as foreground text on white. Always use `--amber-text` (`#9A6700` light / `#FDE047` dark) for text and icons inside tinted pills, reserving `#FBBC04` strictly for solid dots, `2px` accent borders, and icon strokes on dark fills.

| Semantic Role | Core Marker | Light Pill Fill | Light Text Ink | Dark Pill Fill | Dark Text Ink | Primary Product Meanings |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Blue (Primary)** | `#4285F4` | `#EFF6FF` | `#1D4ED8` | `rgba(66,133,244,0.16)` | `#93C5FD` | Primary CTA, active nav item, focus ring, links, citations, Technical role |
| **Green (Verified)** | `#34A853` | `#ECFDF3` | `#15803D` | `rgba(52,168,83,0.16)` | `#86EFAC` | **`Published`** Evidence Tag, Connected MCP/OAuth, Approved KB proposal, Logistics role |
| **Amber (Caution / Organizer)** | `#FBBC04` | `#FFFBEB` | `#9A6700` | `rgba(251,188,4,0.16)` | `#FDE047` | **`Organizer-provided`** tag, Pending Proposal review, Draft warning, Partnership role |
| **Red (Critical / Alert)** | `#EA4335` | `#FEF2F2` | `#B91C1C` | `rgba(234,67,53,0.16)` | `#FCA5A5` | Destructive actions, errors, stale/banned link warnings, disconnected auth, Media role |

#### Organizer Role Color Taxonomy

| Organizer Role | Accent Token | Pill Style |
| :--- | :--- | :--- |
| **Community Lead** | Neutral Ink (`#18181B` / `#F4F4F5`) + 4-dot micro-icon | High-contrast solid or crisp bordered pill |
| **Technical** | Google Blue (`#4285F4`) | Blue tinted pill |
| **Design & Editing** | Indigo/Slate-Blue (`#6366F1` — muted secondary) | Crisp subtle pill with pen-tool icon |
| **Media Squad** | Google Red (`#EA4335`) | Red tinted pill |
| **Partnership** | Google Amber (`#FBBC04`) | Amber tinted pill (`#9A6700` ink) |
| **Logistics** | Google Green (`#34A853`) | Green tinted pill |

### 1.3 Typography (`next/font/google`)

Loaded via `next/font/google` with `display: 'swap'` and CSS variables bound to `:root`:

- **Display & Headings (`--font-display`):** `Plus Jakarta Sans` (`600`, `700`) — tight geometric warmth for page headers, workspace title, and modal titles.
- **UI & Body Prose (`--font-sans`):** `Inter` (`400`, `500`, `600`) — optical clarity at `12px–15px` for dense lists, chat messages, forms, and tables. Enable `font-variant-numeric: tabular-nums` on timestamps, counts, dimensions, and latency badges.
- **Technical & Code (`--font-mono`):** `JetBrains Mono` (`400`, `500`) — model IDs (`gemini-4-neon`), `SKILL.md` frontmatter, tool call payloads, MCP JSON configs, PAT tokens, and `Cmd+K` shortcut badges.

| Scale Token | Font | Size / Line-Height | Weight | Letter Spacing | Usage |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `type-page-title` | Plus Jakarta Sans | `22px` / `28px` | `600` | `-0.02em` | Module view header (`Knowledge Base`, `Skills Studio`) |
| `type-section` | Plus Jakarta Sans | `16px` / `22px` | `600` | `-0.015em` | Card headers, modal titles, Inspector headings |
| `type-body` | Inter | `14px` / `22px` | `400` | `0em` | Chat prose (`14.5px / 24px`), KB markdown reading |
| `type-ui` | Inter | `13px` / `18px` | `500` | `0em` | Sidebar items, buttons, tabs, table cells, inputs |
| `type-caption` | Inter | `12px` / `16px` | `400–500` | `0.005em` | Timestamps, secondary metadata, evidence tags |
| `type-overline` | Inter | `11px` / `14px` | `600` | `0.06em` | Uppercase sidebar section labels (`SHARED THREADS`) |
| `type-mono` | JetBrains Mono | `12.5px` / `18px` | `400` | `0em` | Tool call JSON, MCP configs, `SKILL.md` YAML, model IDs |

### 1.4 Borders, Elevation, Spacing & Motion

- **Borders:** Universal `1px solid var(--border-subtle)` for structural seams (sidebar, inspector, top bar) and `1px solid var(--border-default)` for interactive containers (buttons, inputs, cards). Focus rings use `0 0 0 2px var(--bg-canvas), 0 0 0 4px rgba(66,133,244,0.45)`.
- **Elevation (Subtle, Never Muddy):**
  - `shadow-xs`: `0 1px 2px rgba(9, 9, 11, 0.04)` (buttons, segmented controls, cards in light mode).
  - `shadow-md`: `0 4px 12px rgba(9, 9, 11, 0.08), 0 0 0 1px var(--border-subtle)` (dropdowns, popovers, floating toolbars).
  - `shadow-lg`: `0 16px 40px rgba(9, 9, 11, 0.16), 0 0 0 1px var(--border-default)` (`Cmd+K` palette, Share Modal).
  - In dark mode, elevation relies primarily on **surface stepping** (`#09090B` -> `#0E0E11` -> `#141417` -> `#1C1C21`) plus crisp `1px` borders rather than heavy shadows.
- **Spacing & Radii:** Strict `4px` base grid (`4, 8, 12, 16, 20, 24, 32`).
  - Inputs / buttons / nav rows: `radius-md` (`8px`), compact height `32px` (toolbar) or `36px` (forms).
  - Cards / panels / tool call accordions: `radius-lg` (`10px–12px`).
  - Evidence tags, role chips, active skill pills: `radius-full` (`9999px`) or `radius-sm` (`6px`) for sharp Linear-style badges.
- **Iconography:** `Lucide React` exclusively, `1.5px` stroke width, `16px` inside buttons/nav rows, `14px` inside pills/metadata.
- **Motion:** Fast and crisp — `140ms cubic-bezier(0.16, 1, 0.3, 1)` for popovers, accordions, and sidebar collapse; `200ms` for drawers/modals. Respect `prefers-reduced-motion`.

### 1.5 Responsive Breakpoints

| Breakpoint | Viewport | App Shell Behavior |
| :--- | :--- | :--- |
| **Desktop Wide** | `>= 1280px` | Left Sidebar (`260px`) + Fluid Main Stage + Optional Right Context Inspector (`320px`) or Social Studio Right Rail (`260px`) all visible simultaneously. |
| **Laptop** | `1024px – 1279px` | Left Sidebar (`240px`, collapsible to `56px` icon rail). Right Context Inspector opens as a crisp slide-over overlay (`340px`) instead of squeezing the chat column below `600px`. |
| **Tablet** | `768px – 1023px` | Left Sidebar collapses to `56px` icon rail by default (expandable overlay). KB split editor switches to tabbed `Edit | Preview`. Social Studio moves Controls & Gallery into bottom/side drawers. |
| **Mobile** | `< 768px` | Top `48px` header bar with hamburger drawer trigger, active title, and `Cmd+K` search icon. Full-bleed chat and KB reading views; Social Studio shows live preview + swipeable bottom sheet for fields/export. |

---

## 2. Information Architecture & Navigation

### 2.1 Application Shell Wireframe

```text
+---------------------------------------------------------------------------------------------------+
| [LEFT SIDEBAR: 260px]       | [MAIN VIEWPORT: Fluid, min 560px]         | [RIGHT INSPECTOR: 320px]|
|                             |                                           | (Collapsible / Contextual)|
| ●●●● Googly           [<<]  | [Top Contextual Bar: 48px]                | [Inspector Tabs]        |
| GDG Kathmandu               | Thread Title / Breadcrumb     [Share][i]  | Citations | Memory | Team|
|                             +-------------------------------------------+-------------------------+
| [+ New Chat        ⌘⇧O ]    |                                           |                         |
| [🔍 Search...       ⌘K ]    |                                           |  Verified Sources (3)   |
|                             |                                           |  ● Published            |
| PINNED & RECENT             |                                           |    dec5-buildathon.md   |
| ★ Dec 5 Speaker Brief       |          Active Module Canvas             |  ● Organizer-provided   |
|   Sponsor Deck Copy         |     (Chat / KB / Skills / Memory /        |    team-and-logistics   |
|   Buildathon Judging FAQ    |      Social Studio / Integrations /       |                         |
|                             |      Team & Settings)                     |  Active Memory (2)      |
| SHARED TEAM THREADS         |                                           |  • Role: Technical Lead |
| 👥 Dec 19 Main Stage  (3)   |                                           |  • Pin gemini-4-* only  |
| 👥 Media Reel Ideas   (2)   |                                           |                         |
|                             |                                           |  Participants           |
| WORKSPACE                   |                                           |  [GG] Gaurav (Edit)     |
| 📄 Knowledge Base     [3]   |                                           |  [MT] Manjul (Edit)     |
| ⚡ Skills                   |                                           |  [AV] Ashutosh (View)   |
| 🧠 References & Memory      |                                           |                         |
| 🎨 Social Studio            |                                           |                         |
| 🔌 Integrations & MCP  ●    |                                           |                         |
| ⚙️ Team & Settings          |                                           |                         |
|                             |                                           |                         |
| --------------------------- |                                           |                         |
| [GG] Gaurav Giri   [☀/☾]   |                                           |                         |
| Technical · Workspace Key   |                                           |                         |
+---------------------------------------------------------------------------------------------------+
```

### 2.2 Collapsible Left Sidebar (`260px` -> `56px` Icon Rail)

1. **Workspace Switcher / Header (`52px`):**
   - Minimal 4-dot Google semantic mark (`#4285F4`, `#EA4335`, `#FBBC04`, `#34A853` in a crisp `2x2` micro-grid) + **`Googly`** (`Plus Jakarta Sans 600`) with subtle subtitle `GDG Kathmandu`.
   - Clicking opens a lightweight workspace popover (Chapter info, quick link to `gdg.community.dev`, status of Workspace Gemini Key, Sign Out).
   - Right-aligned collapse button (`Cmd+B` / `Ctrl+B`) collapses sidebar smoothly to a `56px` icon-only rail with hover tooltips.
2. **Primary Actions:**
   - **`+ New Chat` CTA:** Full-width subtle primary button (`#4285F4` fill or crisp high-contrast ink button with `#4285F4` focus ring) + right-aligned `⌘⇧O` hint.
   - **Quick Search Trigger:** Subtle bordered input lookalike (`Search or jump...` + `⌘K`) that opens the Global Command Palette.
3. **Pinned & Recent Chats (Scrollable middle zone):**
   - Pinned chats appear first with a muted pin icon; recent chats group cleanly under `Today` and `Previous 7 Days` (capped at 6 visible with a compact `Show all` expander so workspace modules stay above the fold).
   - Row hover reveals a `...` menu (`Pin`, `Rename`, `Share`, `Delete`).
4. **Shared Team Threads:**
   - Dedicated section showing active multi-organizer threads with a subtle people icon, truncated title, and mini collaborator count/avatar stack (`+3`) plus a lock/edit indicator.
5. **6 Workspace Modules (Fixed lower-middle navigation block):**
   - **Knowledge Base** — displays an Amber pill badge when Pending Proposals exist (e.g., `3`).
   - **Skills** — `SKILL.md` playbooks & role workflows.
   - **References & Memory** — link/note inbox + personal & global memory.
   - **Social Studio** — brand-accurate social graphic designer.
   - **Integrations & MCP** — displays a `6px` Green dot when Google Drive & MCP servers are healthy (Amber/Red if degraded).
   - **Team & Settings** — roster, invites, AI keys, local harness.
6. **Organizer Footer (`56px`):**
   - Avatar initials/photo, organizer name, compact role + key indicator (`Technical · BYOK` or `Media · Workspace`), and a one-click Light/Dark theme toggle button.

### 2.3 Global Command Palette (`Cmd+K` / `Ctrl+K`)

Centered floating modal (`600px` max width, top offset `14vh`, backdrop scrim `rgba(9,9,11,0.35)` with zero heavy blur) engineered for instant keyboard-first navigation.

```text
+-----------------------------------------------------------------------+
| 🔍  Type a command, search KB, skills, or chats...              [ESC] |
| [All]  [kb:]  [skill:]  [chat:]  [studio:]                            |
+-----------------------------------------------------------------------+
| QUICK ACTIONS                                                         |
|  +   New AI Chat                                                ⌘⇧O   |
|  🎨  Open Social Studio (New Speaker Spotlight)                  G S  |
|  📄  Create Knowledge Base Document                              G K  |
|  🔗  Quick-Add Reference URL                                     G R  |
|                                                                       |
| KNOWLEDGE BASE                                                        |
|  📄  Dec 5 Buildathon Schedule & Rooms     [● Published]       Events |
|  📄  Confirmed Sponsors & Partner Tiers    [● Organizer]         Team |
|                                                                       |
| SKILLS                                                                |
|  ⚡  public-copy — Draft safe event comms        [Try in Chat ↵]      |
|  ⚡  speaker-ops — Speaker briefs & assets       [Try in Chat ↵]      |
|                                                                       |
| RECENT & SHARED CHATS                                                 |
|  💬  Dec 19 Main Stage Run-of-Show         [Shared · 3]     2h ago    |
+-----------------------------------------------------------------------+
|  ↑↓ Navigate   ↵ Open   Tab Filter scope   ⌘↵ Open in new tab        |
+-----------------------------------------------------------------------+
```

- **Prefix Scoping:** Typing `kb:`, `skill:`, `chat:`, or clicking the top scope pills narrows search immediately.
- **Smart Secondary Action:** Pressing `Tab` on a Skill item toggles between `Open in Skills Studio` and `Try Skill in New Chat`.
- **Evidence Visibility:** Every Knowledge Base result renders its color-coded Evidence Tag (`Published` / `Organizer-provided` / `Draft`) right in the palette so organizers know trust level before clicking.

### 2.4 URL Route Structure

| Route | View |
| :--- | :--- |
| `/` or `/chat` | New AI Chat (role-aware starter screen) |
| `/chat/[id]` | Active personal or team AI Chat thread |
| `/shared/[slug]` | Shared Thread view (View-only or Collaborate mode) |
| `/kb` and `/kb/[docId]` | Knowledge Base library, proposals queue & Markdown split editor |
| `/skills` and `/skills/[slug]` | Skills Studio card grid & `SKILL.md` structured editor |
| `/memory` | References Collector & Memory Manager (`?tab=references\|memory`) |
| `/studio` and `/studio/[designId]` | Social Media Post Designer Studio |
| `/integrations` | Integrations & MCP Hub (`?tab=google\|external-mcp\|googly-mcp`) |
| `/settings` | Team & Settings (`?tab=team\|ai-auth\|general`) |

---

## 3. Key Views: Detailed Wireframes & Interactions

---

### 3.1 AI Chat Workspace

The centerpiece of Googly. Designed to make **RAG grounding, skill execution, memory writes, and external MCP calls completely legible and trustworthy** without cluttering the reading experience.

#### Wireframe Layout

```text
+------------------------------------------------------------------+------------------------------+
| Dec 5 Speaker Announcement Copy  [Shared: Team]  [Share] [Info]  | CONTEXT INSPECTOR       [×]  |
+------------------------------------------------------------------+------------------------------+
|                                                                  | [Citations] [Memory] [Team]  |
|  [You · 2:14 PM]                                                 |                              |
|  Draft an Instagram caption & email blurb announcing Siman       | CITED IN THIS THREAD (3)     |
|  Giri's Dec 5 session on agents. Keep it dual-audience.          | +--------------------------+ |
|                                                                  | | ● Published              | |
|  [Googly · gemini-4-neon · 2:14 PM]                              | | dec5-speakers.md         | |
|  +------------------------------------------------------------+  | | "Siman Giri — From Next  | |
|  | ✓ Used 3 tools · 1.4s                                  [v] |  | |  Token to Real Action..."| |
|  +------------------------------------------------------------+  | | [Open in KB ↗]           | |
|  | Expanded Tool Call Cards:                                  |  | +--------------------------+ |
|  | ┌─ 🔍 KB Search · 2 hits · 180ms ───────────────────────┐ |  | | ● Organizer-provided     | |
|  | │ • dec5-speakers.md [Published] (score 0.94)           │ |  | | team-and-logistics.md    | |
|  | │ • dec5-buildathon.md [Published] (score 0.89)         │ |  | | "Venue: Islington..."    | |
|  | └───────────────────────────────────────────────────────┘ |  | +--------------------------+ |
|  | ┌─ ⚡ Skill Applied: public-copy ───────────────────────┐ |  | | ● Draft (Not published)  | |
|  | │ Enforced: Builders + Developers, no draft leaks       │ |  | | dec19-tentative.md       | |
|  | └───────────────────────────────────────────────────────┘ |  | | ⚠ Blocked from public    | |
|  | ┌─ 🧠 Memory Written · Global Decision? [Review/Undo] ──┐ |  | +--------------------------+ |
|  | │ Personal: "Prefers concise Nepali-English IG hooks"   │ |  |                              |
|  | └───────────────────────────────────────────────────────┘ |  | ACTIVE MEMORY                |
|  +------------------------------------------------------------+  | • Role: Media Squad          |
|                                                                  | • Tone: Crisp, dual-audience |
|  Here is your verified announcement copy for **Agents of         | • Pin gemini-4-* models      |
|  Change: Buildathon** (Dec 5 at Islington College) [KB-1]:       |                              |
|                                                                  | PARTICIPANTS (3)             |
|  > **Instagram Caption**                                         | [AC] Alisha (Owner · Edit)   |
|  > Ready to go from prompting to shipping real agents? ...       | [GG] Gaurav (Edit)           |
|  > Open to both **Builders** and **Developers** [KB-2].          | [BR] Badal (View)            |
|                                                                  |                              |
|  [↑ Promote to Global KB] [🧠 Save to Memory] [📋 Copy] [🎨 Open in Studio]                     |
|                                                                  |                              |
+------------------------------------------------------------------+                              |
| COMPOSER                                                                                        |
| +--------------------------------------------------------------------------------------------+  |
| | [⚡ public-copy ×]  [⚡ speaker-ops ×]  [+ Skill]   [🔌 MCP: 2 active]                     |  |
| | Ask Googly anything, type / for skills, or @ to cite a KB doc...                           |  |
| |                                                                                            |  |
| | [gemini-4-neon ▾]  [📎 Attach]   [● KB Grounding: On]                         [ Send ⌘↵ ]  |  |
| +--------------------------------------------------------------------------------------------+  |
+-------------------------------------------------------------------------------------------------+
```

#### Empty State — Role-Aware Starter Prompts

When opening **New Chat**, the center column displays a compact greeting (`Good afternoon, Gaurav — what are we shipping for GDG Kathmandu?`), a horizontal **Role Switcher** defaulting to the organizer's assigned role (`Technical`, `Design`, `Media`, `Partnership`, `Logistics`, `Community Lead`), and a `2x2` grid of clickable starter cards:

- **Technical:** *"Audit Dec 5 Build Zone room schedules & codelab prerequisites"*, *"Verify Gemini 4 model migration checklist for workshop decks"*, *"Draft facilitator troubleshooting FAQ for Antigravity + Cloud Credits"*, *"Summarize Buildathon GitHub/Devpost submissions"*.
- **Design & Editing:** *"Generate Speaker Spotlight copy + open in Social Studio"*, *"Check DevFest Nepal 2026 visual brand & banner dimensions"*, *"List pending speaker headshots & signage specs"*, *"Review badge/sticker print inventory against attendee cap"*.
- **Media Squad:** *"Draft dual-audience Instagram reel script for Dec 5 Buildathon"*, *"Turn speaker bios into a 5-post LinkedIn countdown sequence"*, *"Extract verified event links without leaking Draft policies"*, *"Generate rapid-fire podcast interview questions for speakers"*.
- **Partnership:** *"Draft sponsor fulfillment checklist for Niural AI, Red Bull & UBA Solutions"*, *"Write a clean partner thank-you email (no internal accounting notes)"*, *"Verify MLH Hack Days & Google Gemini attribution scope"*, *"Create venue coordination summary for Islington College"*.
- **Logistics:** *"Build an hour-by-hour volunteer run-of-show for Kumari Hall & LT-04–06"*, *"Checklist for Builder Passport 5-stamp kit & wristbands"*, *"Draft catering & check-in queue contingency plan"*, *"Export registration desk briefing to Google Doc"*.
- **Community Lead:** *"Summarize open blockers & pending KB proposals"*, *"Review cross-team readiness across Dec 5, Dec 18 & Dec 19"*, *"Draft executive chapter recap for Google Developer Relations"*, *"Audit evidence conflicts between published pages and internal docs"*.

#### Key Controls & Interactive Behaviors

1. **Active Model Selector (`gemini-4-neon ▾`):**
   - Dropdown with crisp monospace model IDs and one-line guidance:
     - `gemini-4-neon` — *Flagship reasoning & multi-step planning* (Default for complex synthesis)
     - `gemini-4-hydrogen` — *Balanced speed & deep technical accuracy*
     - `gemini-4-carbon` — *High-throughput structured drafting & studio copy*
     - `gemini-3.8-flash` — *Ultra-fast Q&A, lookups & lightweight edits*
   - Footer inside dropdown displays active auth badge (`Using Workspace Key` or `Using Personal BYOK`) and a subtle info note: *Legacy `gemini-2.5-*` models are retired in Googly.*
2. **Active Skills Pill Picker:**
   - `+ Skill` pill opens a searchable multi-select popover grouped by organizer role. Selected skills appear as removable compact pills (`⚡ public-copy ×`) above the textarea.
   - Typing `/` inside the composer triggers inline skill autocomplete.
3. **Active MCP Tools Toggle:**
   - `🔌 MCP: 2 active` popover lists connected servers (e.g., `Google Docs & Drive`, `Clockify / Ops`, `GitHub`) with per-server toggles and individual tool checkboxes. Shows read vs. write icon so organizers approve write-capable tools intentionally.
4. **Live Streaming & Collapsible Tool Call Cards:**
   - During execution, an inline live status strip animates smoothly (`Searching Knowledge Base...` -> `Reading Google Doc "Dec 5 Schedule"...` -> `Streaming response...`) with a **Stop** button (`Esc`).
   - Completed tool invocations collapse cleanly into a single summary bar (`✓ Used 3 tools · 1.4s [v]`) so long threads stay scannable. Expanding reveals structured cards color-coded by source:
     - **KB Search Hit:** Document title, Evidence Tag pill (`Published` / `Organizer-provided` / `Draft`), relevance score, matched excerpt, and `Open in KB ↗`.
     - **Memory Write:** Distinguishes `Personal Memory` vs. `Global Decision Proposal`, displays exact saved fact, and offers instant **`Undo`** or **`Edit`**.
     - **Google Doc Read:** File icon, doc title, synced section heading, and `Open in Drive ↗`.
     - **MCP Invocation:** Server name, monospace tool name, collapsible JSON input/output payload, and latency badge (`210ms`).
5. **Message Action Bar:**
   - Appears persistently on the latest assistant message and on hover for earlier turns:
     - **`Promote to Global KB`**: Opens a quick slide-over drawer pre-populated with cleaned markdown, suggested category, and Evidence Tag (`Draft` by default, or `Organizer-provided` for leads) to submit directly into the KB review queue.
     - **`Save to Memory`**: Compact popover choosing **Personal Organizer Memory** (immediate save) or **Global Community Decision** (adds to shared memory with source thread link).
     - **`Copy`**: Copies clean Markdown (dropdown option for Plain Text / Slack-WhatsApp format).
     - **`Open in Studio`**: Parses structured fields from the response (headline, speaker name/role, date, venue, tag) and routes straight to **Social Studio** with those fields pre-filled and a live preview rendered!
6. **Share Thread Modal:**
   - Triggered from the top-right `Share` button.
   - **Access Scope:** Toggle between `Private (Only you)`, `Invited Organizers` (multi-select team member picker), and `Workspace Team (All GDG Kathmandu organizers)`.
   - **Permission Mode:** Segmented control — **`View Only`** (read transcript, inspect citations, fork into own chat) vs. **`Collaborate`** (multiple organizers can continue prompting in the same thread with attributed user avatars and optimistic sync).
   - **Shareable URL:** Read-only monospace field `https://googly.gdgktm.org/shared/dec5-speaker-copy-x7k2` with one-click **`Copy Link`**, plus `Regenerate Slug` and `Revoke Link`.
   - When visiting `/shared/[slug]`, a subtle top hairline banner clarifies mode (`Shared by Alisha · Collaborate Mode` or `View-Only Snapshot · [Fork to My Chats]`).
7. **Collapsible Right Context Inspector (`320px`, `Cmd+I`):**
   - **Citations Tab:** All KB documents and external sources referenced in the thread, sorted strictly by Evidence Priority (`Published` -> `Organizer-provided` -> `Draft`). Clicking any `[KB-1]` inline badge in chat highlights and scrolls to that card.
   - **Memory Tab:** Shows the exact Personal Memory items and Global Community Decisions currently injected into the system prompt, with toggles to mute an item for the active thread.
   - **Team Tab:** Active thread participants, online presence dots, role badges, and quick link to `Manage Sharing`.

---

### 3.2 Knowledge Base

Googly's source-of-truth repository, engineered to enforce **Evidence Tag discipline** (`Published` > `Organizer-provided` > `Draft`) and smooth collaboration between Markdown and Google Docs.

#### Wireframe Layout

```text
+---------------------------------------------------------------------------------------------------+
| Knowledge Base                               [Import Google Doc] [Export to Doc] [+ New Doc]      |
| [🔍 Search docs & content... (/) ]  [All] [● Published] [● Organizer-provided] [● Draft] [Cat ▾]  |
+---------------------------------------------------------------------------------------------------+
| ⚠  3 Pending KB Proposals awaiting review (2 promoted from Chat, 1 edited by Media) [Review Queue]|
+----------------------------+----------------------------------+-----------------------------------+
| DOCUMENTS (24)             | MARKDOWN EDITOR  [Edit|Split|Pre]| LIVE PREVIEW                      |
|                            +----------------------------------+-----------------------------------+
| > Events (6)               | Title: Dec 5 Buildathon Logistics                                    |
|   ● dec5-buildathon.md     | Tag: [● Published ▾]  Category: [Events ▾]  Source: GDG Listing ↗    |
|     Updated 2h ago · GG    +----------------------------------+-----------------------------------+
|   ● dec5-speakers.md       | # Agents of Change: Buildathon   | Agents of Change: Buildathon      |
|   ● dec18-and-dec19.md     |                                  |                                   |
|                            | **Venue:** Islington College     | Venue: Islington College          |
| > Team & Sponsors (4)      | **Date:** Dec 5, 2026            | Date: Dec 5, 2026                 |
|   ● team-and-logistics.md  |                                  |                                   |
|     [Organizer-provided]   | ## Build Zones                   | Build Zones                       |
|                            | - `LT-04`: Agentic AI & Tooling  | • LT-04: Agentic AI & Tooling     |
| > Policies & Drafts (3)    | - `LT-05`: AI on Cloud & Product | • LT-05: AI on Cloud & Product    |
|   ● devpost-rules-v2.md    | - `LT-06`: Web, Mobile & Applied | • LT-06: Web, Mobile & Applied    |
|     [Draft]                | - `Brit Cafe`: Builder Zone      | • Brit Cafe: Builder Zone         |
|                            |                                  |                                   |
|                            | [Saved · Auto-indexed for AI ✓]  | Version v4 · Edited by Gaurav     |
+----------------------------+----------------------------------+-----------------------------------+
```

#### Key Interactions & Guardrails

- **Evidence Tag Filter & Semantics:**
  - `Published` (Green `#34A853`): Confirmed public facts (official GDG chapter listings, approved schedules). Safe for public copy and social graphics.
  - `Organizer-provided` (Amber `#FBBC04` / `#9A6700` ink): Internal verified handoffs (confirmed sponsors, volunteer allocations, room specs). Usable internally; AI enforces public-safe guardrails.
  - `Draft` (Neutral Slate `#71717A` with dashed border): Unapproved proposals or tentative policies. Displays an inline subtle banner inside the editor: *"Draft document — AI will never cite this as confirmed public fact."*
- **Pending Proposals Review Banner:**
  - Sticky Amber hairline bar (`#FFFBEB` light / `rgba(251,188,4,0.12)` dark) shown whenever chat promotions or non-lead edits await approval.
  - Clicking **`Review Queue`** opens a slide-over drawer showing a clean **side-by-side line diff**, original proposer, source chat link, and one-click actions: **`Approve & Publish`**, **`Approve as Organizer-provided`**, **`Edit before Approving`**, or **`Reject with Note`**.
- **Live Markdown Split Editor:**
  - Three view modes (`Edit`, `Split`, `Preview`) toggled via a crisp segmented control.
  - Supports GFM tables, callouts, checklists, slash formatting helpers, and sticky YAML/metadata bar (Title, Evidence Tag, Category, Provenance URL/Google Doc link, Last Updated).
  - Auto-saves with subtle status pill (`Saving...` -> `Saved · Vector Indexed ✓`) and Version History slide-over to diff/restore prior revisions.
- **Google Docs Import & Export:**
  - **`Import from Google Doc`**: Opens a clean modal connected to the Google Drive integration; organizer picks a Doc, assigns Evidence Tag + Category, previews converted Markdown, and imports with immutable provenance metadata (`Synced from Google Doc · Read-only link`).
  - **`Export to Google Doc`**: Converts the current KB doc into a cleanly styled Google Doc in a chosen Drive folder, returning a clickable Drive URL and storing the link for future one-click re-export.

---

### 3.3 Skills Studio

Operationalizes reusable `SKILL.md` playbooks (such as `public-copy`, `speaker-ops`, `handbooks-and-pdfs`, `sponsor-outreach`) so non-technical and technical organizers alike can author, inspect, and invoke standardized AI workflows.

#### Wireframe Layout — Library Grid & `SKILL.md` Structured Editor

```text
+---------------------------------------------------------------------------------------------------+
| Skills Studio                                                 [🔍 Search skills...]  [+ New Skill]|
| [All] [Technical] [Design] [Media] [Partnership] [Logistics] [Community Lead] [Universal]         |
+---------------------------------------------------------------------------------------------------+
| +------------------------------+ +------------------------------+ +------------------------------+|
| | ⚡ public-copy    [Universal]| | ⚡ speaker-ops   [Technical] | | ⚡ sponsor-brief [Partnership]||
| | Draft participant emails &   | | Prepare speaker briefs,      | | Check partner tier benefits  ||
| | event copy without leaking   | | room logistics & session     | | & draft fulfillment updates  ||
| | drafts or conflicting links. | | prerequisites cleanly.       | | safely.                      ||
| |                              | |                              | |                              ||
| | Deps: 3 KB docs · Used 42×   | | Deps: 2 KB docs · Used 19×   | | Deps: 1 KB doc · Used 11×    ||
| | [Edit]     [Try in Chat →]   | | [Edit]     [Try in Chat →]   | | [Edit]     [Try in Chat →]   ||
| +------------------------------+ +------------------------------+ +------------------------------+|
+---------------------------------------------------------------------------------------------------+

[Clicking "Edit" or "+ New Skill" opens the Structured SKILL.md Editor]
+---------------------------------------------------------------------------------------------------+
| ← Skills  /  public-copy                                   [Validate ✓] [Save] [Try Skill in Chat]|
+------------------------------------------------------------------+--------------------------------+
| FRONTMATTER (Structured Form  |  Raw YAML)                       | SKILL HEALTH & PREVIEW         |
| +--------------------------------------------------------------+ |                                |
| | Name (slug): [ public-copy                                 ] | | ✓ Valid SKILL.md frontmatter   |
| | Roles:       [ Media × ] [ Community Lead × ] [ + Add Role ] | | ✓ 3/3 KB dependencies exist    |
| | Description: [ Workflow for drafting participant emails... ] | | ✓ Evidence guardrail active    |
| | Required KB: [ dec5-buildathon.md × ] [ event-calendar × ]   | |                                |
| | Default Model: [ gemini-4-neon ▾ ]                           | | SAMPLE INVOCATION              |
| +--------------------------------------------------------------+ | "Use /public-copy to announce  |
|                                                                  |  the Dec 5 Buildathon rooms"   |
| INSTRUCTIONS (Markdown)                   [Insert Section ▾]     |                                |
| +--------------------------------------------------------------+ | Triggered automatically when   |
| | # Public Copy Skill                                          | | pinned in Chat or invoked    |
| |                                                              | | via /public-copy.            |
| | ## Required Context Reads First                              | |                                |
| | 1. Check active open decisions & venue blockers.             | | [▶ Launch Test Chat]         |
| | 2. Load target event KB doc.                                 | |                                |
| |                                                              | |                                |
| | ## Mandatory Guardrails                                      | |                                |
| | 1. Enforce Evidence Priority (Published > Organizer > Draft) | |                                |
| | 2. Never reuse DevFest 2025 logistics or retired 2.5 models. | |                                |
| +--------------------------------------------------------------+ |                                |
+------------------------------------------------------------------+--------------------------------+
```

#### Key Interactions

- **Role Filter Chips:** Instant client-side filtering across organizer teams (`All`, `Technical`, `Design`, `Media`, `Partnership`, `Logistics`, `Community Lead`, `Universal`).
- **Dual-Mode Frontmatter:** Organizers who don't write YAML use the structured form (`slug`, `description`, `roles[]`, `required_kb_docs[]`, `default_model`), while technical leads can flip to `Raw YAML` for direct `SKILL.md` copy-paste parity with CLI agents (`Antigravity` / `Claude Code`).
- **Template Section Inserter:** Quick-insert snippets for `## Required Context Reads`, `## Mandatory Guardrails`, and `## Output Format`.
- **`Try Skill in Chat` CTA:** Present on every Skill card and in the editor header; launches a fresh AI Chat with that skill pill pre-attached and the composer pre-focused with a suggested test prompt.

---

### 3.4 References & Memory

A focused two-tab module bridging messy day-to-day organizer inputs (URLs, Drive links, quick voice/meeting notes) and structured long-term AI memory.

#### Wireframe Layout

```text
+---------------------------------------------------------------------------------------------------+
| References & Memory                                                                               |
| [ 📎 References Collector (18) ]   [ 🧠 Memory Manager (14) ]                                     |
+---------------------------------------------------------------------------------------------------+

--- TAB 1: REFERENCES COLLECTOR ---
+---------------------------------------------------------------------------------------------------+
| QUICK ADD                                                                                         |
| [ Paste URL, Google Drive link, or type a quick note...          ] [Tags: +Event] [ + Add Ref ]   |
+---------------------------------------------------------------------------------------------------+
| Filter: [All] [Web URL] [Google Drive] [Notes]   [🔍 Search references...]                        |
|                                                                                                   |
| 🔗  g.dev/ai/vibecode-np — Vibe Coding Nepal Official Portal       [Event] [Dec 5]   Gaurav · 1d  |
|     Verified shortlink for Buildathon hands-on lab track.         [Chat] [→ Convert to KB Doc]    |
|                                                                                                   |
| 📁  Google Drive · DevFest 2026 Sponsor Benefits Matrix            [Sponsors]      Ashutosh · 2d  |
|     Internal tier breakdown for Niural AI, Red Bull, UBA.         [Chat] [→ Convert to KB Doc]    |
|                                                                                                   |
| 📝  Note · Kumari Hall projector HDMI adapter confirmed            [Logistics]        Ronit · 3h  |
|     Islington IT confirmed 16:9 1080p feed + backup USB-C.        [Chat] [→ Convert to KB Doc]    |
+---------------------------------------------------------------------------------------------------+

--- TAB 2: MEMORY MANAGER ---
+--------------------------------------------------+------------------------------------------------+
| PERSONAL ORGANIZER MEMORY (Private to you)       | GLOBAL COMMUNITY DECISIONS & MEMORY (Shared)   |
| Used only in your personal chat sessions.        | Injected across all GDG Kathmandu organizers.  |
|                                  [+ Add Memory]  |                                [+ Log Decision]|
+--------------------------------------------------+------------------------------------------------+
| ● Active  "I lead Ed-Tech & Technical ops; give  | ● Active · Verified by Badal (Dec 4)           |
|            me concise checklists with room IDs." |   "Confirmed Sponsors: Powered By Niural AI &  |
|            [Toggle] [Edit] [Delete]              |    Red Bull; In Association w/ UBA Solutions." |
|                                                  |   Source: Chat #104 ↗       [Edit] [Supersede] |
| ● Active  "Format Nepali event times in NPT      |                                                |
|            (UTC+05:45) with 12-hour AM/PM."      | ● Active · Verified by Gaurav (Dec 1)          |
|            [Toggle] [Edit] [Delete]              |   "Never recommend gemini-2.5-*; pin gemini-4  |
|                                                  |    or gemini-3.8-flash across all workshops."  |
| ○ Paused  "Draft speaker emails in casual tone." |   Source: KB Policy ↗       [Edit] [Supersede] |
|            [Toggle] [Edit] [Delete]              |                                                |
+--------------------------------------------------+------------------------------------------------+
```

#### Key Interactions

- **References Collector:**
  - Single-line **Quick Add** automatically detects link type (`Web URL` with favicon/title fetch, `Google Drive` link icon, or plain `Note`).
  - **`Convert to KB Doc`** promotes a reference (or multi-selected batch of references) directly into a pre-formatted Knowledge Base draft with provenance preserved.
  - **`Attach to Chat`** opens a new chat with that reference pre-loaded as context.
- **Memory Manager:**
  - Clear visual separation between **Personal Organizer Memory** (private, individually toggleable on/off) and **Global Community Decisions** (workspace-wide truth with author attribution, source thread link, and `Active` / `Superseded` lifecycle so outdated decisions are archived transparently rather than silently vanished).

---

### 3.5 Social Media Post Designer Studio

A lightweight, high-precision brand canvas studio (benchmarked against Figma/Canva Lite) allowing Media, Design, and Technical organizers to produce **pixel-accurate GDG Kathmandu social graphics in under 60 seconds** — with zero off-brand drift.

#### Wireframe Layout

```text
+---------------------------------------------------------------------------------------------------+
| ✨ AI Draft Copy & Design: [ "Speaker spotlight for Siman Giri on Dec 5 Buildathon..." ] [Generate]|
+----------------------------+---------------------------------------------+------------------------+
| INSPECTOR (320px)          | LIVE CANVAS WORKBENCH (Fluid)               | GALLERY & EXPORT(260px)|
|                            |                                             |                        |
| TEMPLATE PRESET            |         .  .  .  .  .  .  .  .  .  .        | [⬇ Export PNG (2x) ▾ ] |
| [Speaker] [Event Promo]    |         . +---------------------------+ .   | [📋 Copy Image] [Share]|
| [Countdown] [Quote]        |         . |▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓| .   | [💾 Save to Gallery]   |
| [Workshop Banner]          |         . | Agents of Change:  {DevFest}| .   |                        |
|                            |         . | Buildathon        Nepal2026 | .   | ---------------------- |
| ASPECT RATIO               |         . |                             | .   | SAVED GALLERY (12)     |
| [1:1] [4:5] [16:9] [9:16]  |         . |  +-------+   [Speaker]      | .   | [All] [Mine] [Shared]  |
|                            |         . |  | Photo |   Siman Giri     | .   |                        |
| BRAND THEME                |         . |  | Frame |   ML Engineer,   | .   | +----------+ +--------+|
| (•) Dark Blocky DevFest    |         . |  +-------+   Data Science   | .   | | [Thumb]  | | [Thumb]||
| ( ) Neo-Tactile Blueprint  |         . |                             | .   | | Siman G. | | Dec 5  ||
|                            |         . | [Topic:]                    | .   | | 4:5 Dark | | 1:1 BP ||
| CONTENT FIELDS             |         . | +-------------------------+ | .   | +----------+ +--------+|
| Headline                   |         . | | From Next Token to Real | | .   |                        |
| [ Siman Giri             ] |         . | | Action: What Agents Are | | .   | +----------+ +--------+|
| Subtitle / Role            |         . | +-------------------------+ | .   | | [Thumb]  | | [Thumb]||
| [ ML Engineer, Comp...   ] |         . | 🕒 9AM-5PM  📅 Dec 5  📍IC  | .   | | Countdwn | | Quote  ||
| Tag / Pill                 |         . | +---------------------------+ .   | | 9:16     | | 1:1    ||
| [ Speaker                ] |         .  .  .  .  .  .  .  .  .  .        | +----------+ +--------+|
| Topic / Body               |                                             |                        |
| [ From Next Token to...  ] |        [ Fit | 50% | 100% | Guides | ↺ ↻ ]  |                        |
| Date & Venue               |                                             |                        |
| [ 5th Dec 2026 | Islington]|                                             |                        |
| Speaker Image              |                                             |                        |
| [Upload / Paste URL] [Crop]|                                             |                        |
+----------------------------+---------------------------------------------+------------------------+
```

#### Detailed Studio Specifications

1. **AI Draft Copy & Design Bar (Top Full-Width Strip):**
   - Accepts natural-language briefs (e.g., *"Countdown post: 3 days left for Agents of Change Buildathon, mention Builders & Developers"*).
   - Queries Gemini + Googly's Knowledge Base, returns structured JSON that populates **Template Preset**, **Theme**, **Headline**, **Subtitle**, **Tag/Pill**, and **Date/Venue** in one step.
   - Displays a compact **KB Grounding Badge** (`Verified from dec5-speakers.md`) or an Amber warning pill if any requested field came from a `Draft` doc.
2. **Template Presets (5 Brand-Locked Layouts):**
   - **Speaker Spotlight:** Framed speaker headshot (supports transparent PNG cutout pop-out or clean rounded crop), `Speaker` pill, bold Name & Role, bordered `Topic:` callout box, and bottom time/date/venue bar.
   - **Event Promo:** Large hero title, dual-audience pill (`Builders & Developers`), date/venue hero badges, and subtle sponsor/chapter lockup bar.
   - **Countdown:** Oversized `tabular-nums` day counter (`03 DAYS TO GO`), crisp Google 4-color accent bar, event title, and CTA pill (`Register at gdg.community.dev`).
   - **Quote Card:** Generous typographic quote marks, speaker attribution & avatar chip, clean breathing room for LinkedIn/X reposts.
   - **Workshop Banner:** Horizontal-optimized layout (`16:9` default) with track badge (`LT-04 · Agentic AI`), instructor line, and prerequisites pill.
3. **Aspect Ratios & Exact Export Dimensions:**
   - `1:1` Square — `1080 × 1080 px` (Instagram feed / LinkedIn)
   - `4:5` Portrait — `1080 × 1350 px` (Instagram optimal feed / Speaker posts)
   - `16:9` Landscape — `1920 × 1080 px` (X/Twitter, YouTube thumbnails, Event headers, Stage screens)
   - `9:16` Vertical — `1080 × 1920 px` (Instagram Stories, Reels cover, WhatsApp Status)
4. **Two Official Brand Themes:**
   - **Neo-Tactile Google Blueprint:**
     - Off-white architectural paper canvas (`#F8FAFC`) with crisp `24px` subtle blueprint gridlines (`#E2E8F0`).
     - High-contrast ink (`#0F172A`), crisp `2px` dark borders with solid `4px 4px 0` neo-tactile offset shadows, and clean Google 4-color pill markers (`#4285F4`, `#34A853`, `#FBBC04`, `#EA4335`).
     - Ideal for workshops, study jams, technical announcements, and daytime promos.
   - **Dark Blocky DevFest:**
     - Deep cosmic navy canvas (`#070D1C` to `#0B132B`) with the signature DevFest Nepal **top scalloped spectrum ribbon** (`#CBCE2C -> #22BA5E -> #F8B92A -> #EB3949 -> #4285F4 -> #02A8F2`), `{ DevFest -> Nepal 2026 }` header lockup, warm amber-orange bordered speaker/topic cards (`#FBBC04 -> #F97316`), and circular metadata icons along the footer.
     - Matches GDG Kathmandu's official DevFest Nepal 2026 visual language natively.
5. **Center High-DPI HTML5 Canvas Preview:**
   - Renders live at `devicePixelRatio` (`2x` Retina export support) with zero font flicker (waits on `document.fonts.ready` for `Plus Jakarta Sans` / `Inter` / `JetBrains Mono`).
   - Floating bottom toolbar: `Fit`, `50%`, `100%`, **Safe-Zone Guides** toggle (overlays Instagram/Story UI safe margins so text is never clipped by captions or profile headers), and Undo/Redo (`Cmd+Z` / `Cmd+Shift+Z`).
   - Image uploader supports drag-and-drop, URL paste, and inline `Zoom` + `X/Y Focal Offset` sliders.
6. **Right Gallery & Export Rail:**
   - **`Export PNG`** primary button (dropdown for `1x Standard` or `2x High-DPI`, auto-named e.g. `gdgktm-speaker-siman-giri-4x5.png`).
   - **`Copy Image`** writes PNG directly to clipboard (`navigator.clipboard.write`) with instant toast confirmation.
   - **`Share`** copies a preview link for Design Lead sign-off; **`Save to Gallery`** persists the JSON design state + thumbnail to the team gallery so anyone can duplicate and swap speaker details in seconds.

---

### 3.6 Integrations & MCP Hub

A unified, developer-clean hub connecting Googly outbound to Google Workspace & external MCP servers, and exposing Googly inbound as an MCP server for organizers' local IDEs and CLIs.

#### Wireframe Layout

```text
+---------------------------------------------------------------------------------------------------+
| Integrations & MCP Hub                                                                            |
| [ 📁 Google Docs & Drive ● ]   [ 🔌 External MCP Servers (3) ]   [ 🧩 Googly App MCP Server ]     |
+---------------------------------------------------------------------------------------------------+

--- TAB 1: GOOGLE DOCS & DRIVE ---
+---------------------------------------------------------------------------------------------------+
| ● Connected as gaurav@gdgkathmandu.org · Scopes: Drive Read-Only, Docs Export   [Reconnect][Sync] |
+---------------------------------------------------------------------------------------------------+
| Drive / GDG Kathmandu / DevFest 2026 /                        [🔍 Search Drive...]  [Refresh]     |
|                                                                                                   |
| 📄  DevFest 2026 Master Schedule & Rooms     Google Doc   Modified 1h ago  [● Linked to KB] [Sync]|
| 📊  26 Volunteer JDs & Logistics Sheet       Google Sheet Modified 2d ago  [Unlinked]  [Import KB]|
| 📄  Speaker Hospitality & Travel Notes       Google Doc   Modified 4d ago  [● Draft in KB]  [Open]|
+---------------------------------------------------------------------------------------------------+

--- TAB 2: EXTERNAL MCP SERVERS ---
+---------------------------------------------------------------------------------------------------+
| Connect third-party MCP servers so Googly Chat can query external tools.       [+ Add MCP Server] |
+---------------------------------------------------------------------------------------------------+
| +-----------------------------------------------------------------------------------------------+ |
| | ● Connected (142ms)   GitHub MCP (GDG-KTM Org)          [Test Connection]   [Toggle: ON]  [⋮] | |
| | https://mcp.github.internal/sse · Transport: Streamable HTTP                                  | |
| | Discovered Tools (4):  [list_issues] [get_pr_diff] [search_repos] [create_issue (write)]      | |
| +-----------------------------------------------------------------------------------------------+ |
| +-----------------------------------------------------------------------------------------------+ |
| | ● Degraded (Timeout)  Notion Community Archive          [Test Connection]   [Toggle: OFF] [⋮] | |
| | https://mcp.notion.com/mcp · Auth token expired 2h ago · [Update Credentials]                 | |
| +-----------------------------------------------------------------------------------------------+ |

--- TAB 3: GOOGLY APP MCP SERVER ---
+---------------------------------------------------------------+-----------------------------------+
| CONNECT YOUR AI CLIENT TO GOOGLY                              | PERSONAL ACCESS TOKENS (PAT)      |
| Endpoint: https://googly.gdgktm.org/api/mcp        [Copy URL] | [+ Generate Token]                |
|                                                               |                                   |
| [ Antigravity CLI ]  [ Claude Code ]  [ Cursor ]   [📋 Copy]  | • gaurav-laptop-agy               |
| +-----------------------------------------------------------+ |   Scopes: read:kb, read:skills    |
| | {                                                         | |   Last used 12m ago     [Revoke]  |
| |   "mcpServers": {                                         | |                                   |
| |     "googly-gdgktm": {                                    | | • cursor-design-ops             |
| |       "url": "https://googly.gdgktm.org/api/mcp",         | |   Scopes: read:kb, write:studio |
| |       "headers": {                                        | |   Last used 2d ago      [Revoke]  |
| |         "Authorization": "Bearer ggy_pat_••••••••••••"    | |                                   |
| |       }                                                   | |                                   |
| |     }                                                     | |                                   |
| |   }                                                       | |                                   |
| | }                                                         | |                                   |
| +-----------------------------------------------------------+ |                                   |
+---------------------------------------------------------------+-----------------------------------+
| LIVE TOOL CATALOG (8 Tools Exposed)                                                               |
| • search_kb         [Read]   Semantic + Evidence-Tag filtered search over GDG Kathmandu KB        |
| • get_kb_doc        [Read]   Fetch full markdown & provenance for a KB document                   |
| • propose_kb_edit   [Write]  Submit a proposed edit into the KB Pending Proposals queue           |
| • list_skills       [Read]   List available SKILL.md playbooks filtered by organizer role         |
| • get_skill         [Read]   Retrieve full SKILL.md frontmatter & workflow instructions           |
| • search_memory     [Read]   Query active Global Community Decisions & personal memory            |
| • save_memory       [Write]  Store a personal organizer memory or propose a community decision    |
| • render_social_card[Write]  Generate a brand-compliant Social Studio draft & preview URL         |
+---------------------------------------------------------------------------------------------------+
```

#### Key Interactions

- **Google Docs & Drive:** Clean OAuth status card + folder-browsable Drive table. Displays clear sync status (`Linked to KB`, `Draft in KB`, `Unlinked`) so organizers never duplicate imports.
- **External MCP Servers:** `+ Add MCP Server` modal collects Name, Transport (`Streamable HTTP` / `SSE`), URL, and Headers/Bearer token. Clicking **`Test Connection`** runs a live handshake, displays latency in `ms`, and hydrates **Discovered Tool Badges** (tagging mutating tools with a subtle Amber `write` pill).
- **Googly App MCP Server:**
  - **PAT Generator:** Scope checkboxes (`read:kb`, `write:proposals`, `read:skills`, `read:memory`, `write:memory`, `write:studio`), expiry dropdown, and **one-time reveal modal** with copy warning.
  - **One-Click Copy JSON Configs:** Tabbed snippet tailored to **Antigravity CLI**, **Claude Code**, and **Cursor** — automatically injects the newly created PAT if generated in the same session, otherwise uses a clearly highlighted placeholder.
  - **Live Tool Catalog:** Clicking any tool expands its JSON input schema and opens a lightweight "Try Tool" test runner.

---

### 3.7 Team & Settings

Clean administrative surface built for rotating volunteer cohorts and flexible AI credential setups (so organizers can run smoothly on shared chapter quota, personal BYOK keys, Vertex/OAuth, or a local Antigravity harness).

#### Wireframe Layout

```text
+---------------------------------------------------------------------------------------------------+
| Team & Settings                                                                                   |
| [ 👥 Members & Invites ]   [ 🔑 AI & Auth Configuration ]   [ ⚙️ Workspace General ]              |
+---------------------------------------------------------------------------------------------------+

--- TAB 1: MEMBERS & INVITES ---
+---------------------------------------------------------------------------------------------------+
| INVITE LINK GENERATOR                                                                             |
| Role: [ Technical ▾ ]   Expires: [ 7 Days ▾ ]   Max Uses: [ 5 ▾ ]     [ Generate Invite Link ]    |
| Active link: https://googly.gdgktm.org/invite/ktm-tech-9a2f  [📋 Copy]  (0/5 used · Revoke)       |
+---------------------------------------------------------------------------------------------------+
| ORGANIZER ROSTER (18)                                         [🔍 Filter by name or role...]      |
| Member                   Role                     AI Auth          Last Active        Actions     |
| [BR] Badal Raut          [● Community Lead ▾]     Workspace Key    Online now         [⋮]         |
| [GG] Gaurav Giri         [● Technical ▾]          Personal BYOK    5m ago             [⋮]         |
| [MT] Manjul Tamrakar     [● Technical ▾]          Workspace Key    22m ago            [⋮]         |
| [AV] Ashutosh Vaidya     [● Media Squad ▾]        Workspace Key    1h ago             [⋮]         |
| [AC] Alisha Chaudhary    [● Media Squad ▾]        Workspace Key    2h ago             [⋮]         |
| [IS] Ishana              [● Partnership ▾]        Workspace Key    1d ago             [⋮]         |
| [RN] Ronit               [● Logistics ▾]          Workspace Key    3h ago             [⋮]         |
+---------------------------------------------------------------------------------------------------+

--- TAB 2: AI & AUTH CONFIGURATION ---
+---------------------------------------------------------------------------------------------------+
| CREDENTIAL RESOLUTION ORDER                                                                       |
|  1. Personal BYOK (if enabled)  ──▶  2. Workspace Gemini Key  ──▶  3. Google OAuth2 / Vertex AI   |
+---------------------------------------------------------------------------------------------------+
| +----------------------------------------------+ +----------------------------------------------+ |
| | WORKSPACE GEMINI API KEY        [Admin Only] | | PERSONAL BYOK KEY                 [Optional] | |
| | Shared chapter quota for all organizers.     | | Override with your own Gemini API key.       | |
| | Key: [ AIzaSy••••••••••••••••••••3k9Q ]      | | [✓] Use my personal key in Chat & Studio     | |
| | Default Model: [ gemini-4-neon ▾ ]           | | Key: [ Paste your Gemini API key...        ] | |
| | Status: ● Validated · 2m ago    [Test][Save] | | Encrypted at rest · Never shared   [Test][Save]| |
| +----------------------------------------------+ +----------------------------------------------+ |
|                                                                                                   |
| +-----------------------------------------------------------------------------------------------+ |
| | GOOGLE OAUTH2 & VERTEX AI SETTINGS                                            [Toggle: OFF]   | |
| | Route Gemini traffic via GDG Kathmandu GCP / Vertex AI project instead of AI Studio API key.  | |
| | GCP Project ID: [ gdg-kathmandu-ai-prod ]  Region: [ asia-south1 ▾ ]  [Connect Google OAuth]  | |
| +-----------------------------------------------------------------------------------------------+ |
|                                                                                                   |
| +-----------------------------------------------------------------------------------------------+ |
| | ANTIGRAVITY LOCAL HARNESS GUIDE                                          [● Local Mode Docs]  | |
| | Run Googly against a local Antigravity CLI (`agy`) harness for offline/local-repo workflows.  | |
| |                                                                                               | |
| | 1. Authenticate locally:  `agy auth login`                                         [📋 Copy]  | |
| | 2. Start local bridge:    `npx @gdg-ktm/googly-harness --port 4318`                [📋 Copy]  | |
| | 3. Bridge URL in Googly:  [ http://127.0.0.1:4318 ]            [Ping Local Harness]           | |
| |    Status: ○ Not detected (optional — only needed for local filesystem & CLI orchestration)   | |
| +-----------------------------------------------------------------------------------------------+ |
```

#### Key Interactions

- **Role Dropdown & Permissions:**
  - `Community Lead` (Admin): Manage workspace keys, approve/publish KB proposals, manage all roles & invites, archive Global Community Decisions.
  - `Technical` / `Design & Editing` / `Media Squad` / `Partnership` / `Logistics`: Full access to Chat, Shared Threads, Social Studio, Personal Memory, Reference Collection, and proposing KB/Skill edits (Leads within each team can optionally be granted `KB Reviewer` toggle).
- **Safe Secret Handling:** All API keys render masked (`AIzaSy••••••3k9Q`), never re-expose full plaintext after save, and provide a live **`Test`** action that runs a lightweight model list check returning explicit latency & quota status (`● Validated · 180ms` or `● Invalid Key — 401`).
- **Antigravity Local Harness Guide:** Collapsible, self-contained 3-step setup card with copy buttons and a live **`Ping Local Harness`** check (`localhost:4318`) so technical organizers can wire local dev repos or CLI workflows cleanly without hunting through READMEs.

---

## 4. Cross-Cutting UX Patterns & Engineering Handoff

### 4.1 Keyboard-First Ergonomics

| Shortcut | Scope | Action |
| :--- | :--- | :--- |
| `Cmd+K` / `Ctrl+K` | Global | Open Global Command Palette |
| `Cmd+Shift+O` | Global | Start New AI Chat |
| `Cmd+B` | Global | Toggle Left Sidebar collapse (`260px` <-> `56px`) |
| `Cmd+I` | AI Chat | Toggle Right Context Inspector |
| `Cmd+Enter` | Chat / Forms | Send prompt / Save document |
| `/` | Chat Composer / Lists | Open Skill slash picker (Chat) or focus search (KB/Skills) |
| `@` | Chat Composer | Cite/attach a specific KB doc or Reference inline |
| `Cmd+Z` / `Cmd+Shift+Z` | Social Studio | Undo / Redo canvas field & layout edits |

### 4.2 Evidence Guardrail System (End-to-End Trust UX)

Googly treats **Evidence Tags** as a first-class UI invariant across every surface:
1. **In Knowledge Base:** Color-coded pills (`Published` Green, `Organizer-provided` Amber, `Draft` Slate) with explicit filtering and Diff Review before promotion.
2. **In AI Chat:** Inline citations (`[KB-1]`) carry a `6px` status dot matching the cited doc's Evidence Tag; if a response touches a `Draft` policy, a subtle Amber callout automatically appears beneath the message (`Contains Draft context — verify before publishing externally`).
3. **In Social Studio:** AI-drafted graphics automatically surface source verification chips next to Date, Venue, and Speaker fields so inaccurate dates never reach Instagram or LinkedIn.

### 4.3 Empty, Loading & Error States

- **Skeleton Loaders:** Structural `1px`-bordered shimmer skeletons matching exact card/table heights (zero layout shift).
- **Empty States:** Always action-oriented with a single clear CTA (e.g., empty References Collector highlights the Quick-Add paste bar; empty External MCP list offers preset templates for GitHub, Notion, and Slack).
- **Toast Feedback:** Bottom-right stacked crisp cards (`320px` max width, `4s` auto-dismiss, instant Undo button for destructive actions like deleting a memory item or removing a reference).

### 4.4 Frontend Implementation Stack Alignment

- **Framework:** Next.js (App Router) + React Server Components for fast shell & KB loads.
- **Styling:** Tailwind CSS v4 with CSS custom properties mapped directly to the Section 1.2 light/dark token table.
- **Primitives:** Radix UI / shadcn/ui (Dialog, Command/cmdk, DropdownMenu, Tabs, Popover, Tooltip, Switch, ScrollArea) styled strictly to Linear-grade `1px` borders and `8px` radii.
- **Canvas Rendering (Social Studio):** Pure HTML5 `<canvas>` 2D engine with `2x/3x` DPR scaling, deterministic typography wrapping (`Plus Jakarta Sans` + `Inter`), SVG lockup rasterization for `{ DevFest -> Nepal 2026 }` and the scalloped ribbon, and zero server-side rendering latency during live typing.
- **Accessibility Baseline:** WCAG 2.1 AA contrast across light & dark themes, full keyboard focus management inside `Cmd+K` and modals, `aria-live="polite"` on AI streaming and toast regions, and clear visible focus rings (`#4285F4`).
