# Googly — Senior Product & UX Design Audit

> **Mode:** Operate (Work Surface — Linear / Notion / Claude restraint standard)  
> **Scope:** Full frontend audit of `Googly/frontend/src/` (all pages, workspaces, drawers, modals, and microcopy)  
> **Audit Mandate:** Eliminate AI-slop verbosity, visual congestion, and operational complexity while preserving **100% of existing product functionality** through progressive disclosure.

---

## 0. Executive Diagnosis

The user's critique is dead-on:

> *"I feel like the website design is very ai slopped. I see too many irrelevant text. Too much congested. Too much unnecessary information. Too much complexity while using. Should be simple, clean, neat."*

Every screen in Googly suffers from **five structural anti-patterns** that compound into visual exhaustion:

1. **Architecture-as-UI Copy ("AI Slop Prose")** — Interfaces narrate their own engineering specs to the user: *"Evidence priority: Published > Organizer-provided > Draft"*, *"encrypted with MultiFernet"*, *"Outbound URLs are SSRF-guarded"*, *"JSON-RPC 2.0 · tools/list & tools/call"*, *"Interactive HTML/CSS visual artifact · Sandboxed live preview"*, *"First-user admin bootstrap..."*, *"Legacy `gemini-2.5-*` models are strictly blocked..."*. Users came to write copy, inspect a doc, or invite a teammate — not read a system architecture spec.
2. **200px Multi-Row Hero Headers on Every Workspace Page** — Almost every page stacks: (a) a decorative 32×32 icon tile + `18px` H1 + 1–2 sentence explainer subtitle + 3–4 buttons, (b) a second row of search + 6–8 filter pills + select dropdown, and (c) a third row status/explanation banner. Up to **30% of the viewport** is spent before the user sees a single item.
3. **Fractured Chat Controls & Overstuffed Empty State** — On the #1 screen (`ChatWorkspace.tsx`), Skills and MCP live in the **top-right header**, KB Grounding and Images live in the **bottom composer**, and the empty state opens with a pill badge, a long greeting, a 2-line evidence-priority lecture, **7 role tabs**, and **4 heavy multi-paragraph cards** (each containing a title, tag badge, subtitle, AND 2-line prompt preview). Meanwhile the actual input box is pinned away at the bottom edge.
4. **Badge & Pill Soup** — List rows across Skills, Memory, References, Team, and Integrations stack 3–6 bordered pills per item (`Built-in`, `/slug`, `RoleBadge`, `Pinned in AI Prompt`, `Unlinked`, `Auth Encrypted`, `Read`, `kb:read`). When everything is a colored pill, nothing has hierarchy.
5. **Zero Progressive Disclosure in Settings & Integrations** — Advanced GCP Vertex configs, OAuth setup tutorials, `pip install` commands, 12 JSON-RPC tool schemas, and 4-step credential resolution flowcharts are dumped inline at full visual weight on every visit.

### Baseline Heuristic Scorecard (Impeccable Critique Scale)

| # | Heuristic | Current | Target | Primary Failure |
|---|---|---:|---:|---|
| 1 | Visibility of System Status | 3/4 | 4/4 | Real status signals exist, but drowned out by static "status" badges (`Unlinked`, `Not Installed`, `Sandboxed`). |
| 2 | Match System / Real World | 1/4 | 4/4 | Leaks internal jargon (`MultiFernet`, `SSRF-guarded`, `JSON-RPC 2.0`, `RAG index`, `slug`, `PAT`, `GM-*`, `OD-*`, `BYOK`). |
| 3 | User Control & Freedom | 3/4 | 4/4 | Good modals/undo flows, but controls are scattered across top bars, drawers, and sub-tabs. |
| 4 | Consistency & Standards | 2/4 | 4/4 | Duplicate routes (`/references` vs `/memory?tab=references`, `/team` vs `/settings?tab=team`) with inconsistent headers. |
| 5 | Error Prevention | 3/4 | 4/4 | Solid RBAC & draft guardrails, undermined by walls of warning text users tune out. |
| 6 | Recognition Rather Than Recall | 2/4 | 4/4 | 7+ top-bar controls and 8 sidebar items exceed working-memory limits (>4 visible decision points). |
| 7 | Flexibility & Efficiency | 3/4 | 4/4 | Great `⌘K`, `⌘B`, `⌘I`, `⌘⇧O`, `⌘V` shortcuts — keep them, remove the visual noise advertising them. |
| 8 | Aesthetic & Minimalist Design | **1/4** | 4/4 | **Critical bottleneck.** Massive copy bloat, nested boxes, redundant headers, pill overload. |
| 9 | Error Recovery | 3/4 | 4/4 | Actionable errors (e.g., `AI_KEY_NOT_CONFIGURED` link), can be tightened to 1 crisp line. |
| 10 | Help & Documentation | 2/4 | 4/4 | Help text is dumped inline permanently instead of disclosed on demand (`?` / accordion / modal). |
| **Total** | | **23/40** | **40/40** | **Acceptable → Excellent** |

> **Architectural Note on File Paths:** There is no separate `components/layout/Sidebar.tsx` in the codebase; the sidebar lives inline inside `components/layout/AppShell.tsx` (lines 268–579). Extracting a focused `Sidebar.tsx` during implementation is optional, but all sidebar cuts below cite exact lines in `AppShell.tsx`.

---

## 1. Copy Slaughter List (File-by-File)

**Rule:** Say each idea once. If the control or heading already communicates what it is, the subtitle/caption/badge is **DELETED**. Never expose internal implementation details (`MultiFernet`, `SSRF`, `RAG`, `JSON-RPC`, `slug`, `SKILL.md` frontmatter jargon) in primary UI chrome.

### 1.1 Auth & Public Pages

#### `src/app/login/page.tsx`
| Lines | Current Bloated Copy | Verdict | Replacement |
|---|---|---|---|
| L66–68 | `· GDG Kathmandu` (in top bar beside `Googly`) | **DELETE** | Keep `BrandMark` + `Googly` only (or move workspace name inside app). |
| L88–91 | Pill badge: `[BrandMark] Community AI Workspace` | **DELETE** | Silence. Duplicate logo + marketing tag above H1. |
| L92–94 | `Sign in to Googly` | **KEEP / TIGHTEN** | `Sign in` (or `Sign in to Googly`) |
| L95–98 | `Access GDG Kathmandu's verified Knowledge Base, Skills, and DevFest Nepal 2026 ops tools.` | **DELETE** | Silence. Everyone landing on `/login` knows what they're signing into. |
| L142–148 | `New to the chapter workspace? Create an organizer account` | **TIGHTEN** | `No account? Create one` |

#### `src/app/register/page.tsx`
| Lines | Current Bloated Copy | Verdict | Replacement |
|---|---|---|---|
| L76–78 | `· GDG Kathmandu` | **DELETE** | Silence. |
| L97–99 | `Create your organizer account` | **TIGHTEN** | `Create account` |
| L100–103 | `Join GDG Kathmandu's community workspace for DevFest Nepal 2026.` | **DELETE** | Silence. |
| L106–117 | Entire blue callout box: `First-user admin bootstrap: If this is a fresh Googly workspace with no existing accounts, your account is automatically promoted to Community Lead (Admin). Otherwise, have an invite link from a lead to receive a specific team role immediately.` | **DELETE** | Silence by default. (If the backend exposes a lightweight `needs_bootstrap` boolean, show a 1-line subtle caption `First account becomes workspace admin.` ONLY when 0 users exist; otherwise show nothing.) |
| L151 | `Chapter Team / Role` | **TIGHTEN** | `Role` |
| L158 | `hint="New open registrations join as Volunteer unless bootstrapping the first admin or using an invite link."` | **DELETE** | Silence (or `Assigned after admin approval` if role isn't applied immediately — better yet, hide the Role dropdown on open registration if backend forces Volunteer anyway, or keep 1-line `Default role: Volunteer`). |
| L180–186 | `Already have an account? Sign in` | **KEEP** | `Have an account? Sign in` |

#### `src/app/invite/[token]/page.tsx`
| Lines | Current Bloated Copy | Verdict | Replacement |
|---|---|---|---|
| L147–150 | Green pill badge: `Verified Organizer Invitation` | **DELETE** | Silence. The heading `Join {workspace_name}` already confirms validity. |
| L154–158 | `{name} invited you to collaborate in Googly.` / `You have been invited to collaborate with GDG Kathmandu organizers in Googly.` | **TIGHTEN** | `Invited by {name}` (or omit if null). |
| L162–175 | Bordered metadata box: `Assigned role: [RoleBadge] | Expires Dec 17` | **TIGHTEN** | Single quiet inline line under heading: `{Role} · Expires {date}` (no boxed container). |
| L196–200 | `This invitation is reserved for this email address.` | **TIGHTEN** | `Locked to invite` |
| L228 | `Accept invite & enter workspace` | **TIGHTEN** | `Join workspace` |
| L234 | `Already have a Googly account? Sign in` | **TIGHTEN** | `Have an account? Sign in` |

#### `src/app/shared/[slug]/page.tsx`
| Lines | Current Bloated Copy | Verdict | Replacement |
|---|---|---|---|
| L330 | `Fork to My Workspace` | **TIGHTEN** | `Fork` (or `Copy to workspace`) |
| L337–375 | Entire separate secondary horizontal banner bar (`Collaborate Mode` / `Public Link View` / `View Only` + `Shared by ...` + `Back to Workspace`) | **CONSOLIDATE** | Move subtle status label (`Shared by {name} · Read-only` or `Collaborative`) into the main sticky header or single compact metadata line — eliminate the double-header stack. |
| L470 | `Continue collaborating in this shared team thread...` | **TIGHTEN** | `Reply in thread...` |

---

### 1.2 Navigation Shell & Command Palette

#### `src/components/layout/AppShell.tsx`
| Lines | Current Bloated Copy | Verdict | Replacement |
|---|---|---|---|
| L288–290 | Second line under `Googly`: `{workspaceSettings?.workspace_name || "GDG Kathmandu"}` | **DELETE** (from header stack) | Single-line brand mark `Googly` (show workspace name on tooltip or inside Settings/profile menu). |
| L357 | `<kbd>⌘⇧O</kbd>` inside `New Chat` primary button | **DELETE** (keep shortcut working, remove visual badge clutter; show in hover `title`) | Clean `New chat` row. |
| L366 | `Search or jump...` | **TIGHTEN** | `Search` (with quiet `⌘K` on the right). |
| L381–383 | Section label `WORKSPACE` | **DELETE** | Silence. Top nav items are self-evident. |
| L430 | `RECENT CHATS` | **TIGHTEN** | `Recents` |
| L434 | `No personal threads yet` | **DELETE** | Silence (hide the empty section or show nothing until chats exist). |
| L471 | `SHARED TEAM CHATS` | **TIGHTEN** | `Shared` |
| L528–575 | Bordered `Organizer Footer Card` with colored `RoleBadge` pill + 2 icon buttons squeezed beside name | **SIMPLIFY** | Borderless flat user row: small avatar + name + single `...` or click-to-open compact account popover (contains Role label, Theme toggle, Settings, Sign out). |
| L224 | Nav item `Integrations & MCP` | **TIGHTEN** | `Integrations` |
| L195 | Nav item `Knowledge Base` | **TIGHTEN** | `Knowledge` |

#### `src/components/layout/CommandPalette.tsx`
| Lines | Current Bloated Copy | Verdict | Replacement |
|---|---|---|---|
| L146–224 | All 9 multi-word `subtitle` strings in default Quick Actions (`"Start a grounded DevFest Nepal 2026 conversation"`, `"Browse verified docs, proposals & Google Docs sync"`, `"Inspect or edit SKILL.md organizer playbooks"`, `"Saved URLs, Google Drive links & quick notes"`, `"Personal organizer preferences & global guardrails"`, `"Google Docs OAuth, external MCP servers & Googly PATs"`, `"Manage GDG Kathmandu organizer roster & invites"`, `"Workspace Gemini key, personal BYOK & model policy"`, `"Toggle Googly interface theme"`) | **DELETE** | Silence. Single-line rows (`New chat`, `Knowledge`, `Skills`, `References`, `Memory`, `Integrations`, `Team`, `Settings`, `Switch theme`) like Linear's `⌘K`. |
| L372 | `Type a command, search KB, skills, or chats...` | **TIGHTEN** | `Search or jump to...` |
| L380–403 | Permanent monospace filter bar (`All`, `kb:`, `skill:`, `chat:`, `ref:`, `mem:`) visible even when query is empty | **DISCLOSE** | Show scope tabs ONLY when the user has typed a query (keep prefix shortcuts `kb:`, `skill:`, etc. working anytime). |
| L411 | `Searching Googly workspace...` | **TIGHTEN** | `Searching...` |
| L414–416 | `Try a different keyword or switch scope filter above.` | **DELETE** | Silence. |
| L469–482 | Footer bar `↑↓ Navigate · ↵ Open · Googly Search · GDG Kathmandu` | **DELETE** | Silence (or keep only `↑↓` `↵` if desired, definitely delete `Googly Search · GDG Kathmandu`). |

---

### 1.3 Chat Workspace (The #1 Screen)

#### `src/components/chat/ChatWorkspace.tsx`
| Lines | Current Bloated Copy | Verdict | Replacement |
|---|---|---|---|
| L896–904 | Header badge `Team Collab` / `Link Shared` / `Team View` next to title | **TIGHTEN** | Subtle dot or text inside Share button (`Shared`) instead of an extra pill beside the title. |
| L958 | `GEMINI MODEL (DEC 2026 POLICY)` | **TIGHTEN** | `Model` |
| L998–1001 | Footer inside model dropdown: `Legacy gemini-2.5-* models are retired in Googly.` | **DELETE** | Silence. Users can only pick from the allowed list anyway. |
| L1006–1202 | Separate `Skills` and `MCP` dropdowns in top header + empty states `"No skills available yet."` / `"No external MCP servers connected yet."` | **MOVE** | Move into unified `+` / `Tools` popover inside `ChatComposer`. |
| L1272–1275 | Pill badge: `[BrandMark] Multimodal Creative & Knowledge Workspace · DevFest Nepal 2026` | **DELETE** | Silence. Pure AI-slop hero badge. |
| L1276–1280 | `{getGreeting()}, {firstName} — what are we creating for GDG Kathmandu?` | **TIGHTEN** | `{getGreeting()}, {firstName}` or `What can I help with?` |
| L1281–1297 | 2-line explainer paragraph: `Paste images, generate visuals, build exportable HTML/CSS artifacts, or sync Docs & Slides — grounded in Evidence Priority (Published > Organizer-provided > Draft).` | **DELETE** | Silence. Zero instructional prose on the empty chat canvas. |
| L1301–1339 | 7 role filter pills (`Creative & Ops`, `Technical`, `Media`, `Design`, `Logistics`, `Partnerships`, `Community Lead`) | **DELETE** | Auto-select the 3–4 chips relevant to `user.community_role` (with fallback to featured). No filter bar needed on a blank chat screen. |
| L1342–1374 | 2×2 grid of 4 heavy cards with title + colored `Badge` + `subtitle` + 2-line `prompt` text | **REPLACE** | 3–4 compact single-line pill chips (`h-9 rounded-full`) below the centered composer. Each chip is 3–6 words max. |

#### `src/components/chat/starters.ts`
| Lines | Current Bloated Copy | Verdict | Replacement |
|---|---|---|---|
| L11–262 | Every entry has `title` (7–9 words) + `subtitle` (6–10 words) + `tag` badge + `creative` flag + `prompt` | **SLIM** | Replace UI display with a single crisp 3–5 word `label` per chip (keep the rich `prompt` string sent on click!). E.g.:<br>• `Announcement poster`<br>• `Speaker announcement`<br>• `Audit open decisions`<br>• `Buildathon slide deck` |

#### `src/components/chat/ChatComposer.tsx`
| Lines | Current Bloated Copy | Verdict | Replacement |
|---|---|---|---|
| L346–350 | `Ask Googly, paste an image (⌘V / Ctrl+V), or build a 1080×1080 HTML/CSS DevFest visual...` | **TIGHTEN** | `Message Googly...` (when assets attached: `Ask about attached images...`; when read-only: `Read-only thread — fork to reply`). |
| L409–414 | Popover header: `QUICK-ATTACH THREAD ASSETS` + `Click to attach` | **TIGHTEN** | `Thread images` (delete `Click to attach`). |
| L422–424 | `Paste, drop, or generate an image and reuse it here in 1 click.` | **TIGHTEN** | `No images in this chat.` |
| L490–492 | Green bordered pill `KB: On` / `KB: Off` always sitting in composer | **MOVE** | Move inside unified `Tools` popover (default On; only show a tiny muted indicator if explicitly turned Off). |
| L494–496 | Helper caption: `Paste image · Enter to send` | **DELETE** | Silence. Universal chat behavior doesn't need instructions. |
| L511–513 | Button with icon + text `Send` | **TIGHTEN** | Clean circular icon-only `ArrowUp` send button (and circular `Square` stop button while streaming). |

#### `src/components/chat/MessageItem.tsx`
| Lines | Current Bloated Copy | Verdict | Replacement |
|---|---|---|---|
| L140–143 | Overlay pill on generated image: `Generated Asset · 1024×1024` | **TIGHTEN** | Show dimensions subtly on hover or single tiny `1024×1024` caption; drop `Generated Asset ·`. |
| L178 | `Attach to Next Prompt` | **TIGHTEN** | `Use in prompt` |
| L253–255 | `Interactive HTML/CSS visual artifact · Sandboxed live preview` | **DELETE** | Silence. Keep just `{title} · v{n} · {w}×{h}` + `Open` + `PNG`. |
| L401–415 | Per-turn header: `Googly` + bordered monospace `{modelLabel}` pill + timestamp on EVERY assistant message | **SIMPLIFY** | Remove repetitive `Googly` + model badge header from every message turn (Claude/ChatGPT style: just the clean brand mark or clean left-aligned prose; show model/time in tooltip or subtle hover footer). |
| L545–547 | `Contains Draft context — verify before publishing externally.` | **TIGHTEN** | `Includes draft sources — verify before publishing.` |
| L568 / L578 / L594 | Bordered pills: `Promote to Global KB`, `Save to My Memory`, `Copy Markdown` | **TIGHTEN** | Subtle borderless icon+short-label ghost buttons on hover: `Copy`, `Save to KB`, `Remember` (or icon buttons with tooltips). |

#### `src/components/chat/ContextInspector.tsx`
| Lines | Current Bloated Copy | Verdict | Replacement |
|---|---|---|---|
| L134 | `Context Inspector` | **TIGHTEN** | `Context` |
| L188–191 | `Grounded Knowledge Base documents cited in this thread appear here sorted by evidence priority.` | **TIGHTEN** | `Sources cited in this chat appear here.` |
| L239 | `Open in Knowledge Base` | **TIGHTEN** | `Open doc` |
| L266–269 | `Ask Googly to build an HTML/CSS poster, speaker card, or infographic to open it in the live Split-Pane Canvas.` | **TIGHTEN** | `No artifacts yet.` |
| L327–329 | `Paste (⌘V), drag-and-drop, or generate images in chat.` | **TIGHTEN** | `No images yet.` |
| L410–411 | `No skills attached. Pick a skill in the toolbar to inject a SKILL.md playbook.` | **TIGHTEN** | `No active skills.` |
| L455 | `No personal organizer memories saved yet.` | **TIGHTEN** | `No personal memories.` |
| L554 | `Manage Sharing & Access` | **TIGHTEN** | `Manage access` |

#### `src/components/chat/ArtifactCanvas.tsx`
| Lines | Current Bloated Copy | Verdict | Replacement |
|---|---|---|---|
| L320 | `Preparing sandboxed canvas & assets…` | **TIGHTEN** | `Rendering preview…` |
| L349–359 | Floating status pill: `82% · 1080×1080 · Sandboxed` | **TIGHTEN** | Keep `82%` or delete `· Sandboxed` (dimensions already shown in header). |

#### `src/components/chat/ShareModal.tsx` & `MessageActionModals.tsx`
| File & Lines | Current Bloated Copy | Verdict | Replacement |
|---|---|---|---|
| `ShareModal.tsx` L206 | `Control how GDG Kathmandu organizers view, fork, or collaborate on this conversation.` | **DELETE** | Silence. Title `Share chat` is self-explanatory. |
| `ShareModal.tsx` L248 | `Active` badge on selected mode (which is already blue-highlighted) | **DELETE** | Silence (use checkmark icon instead of an `Active` pill). |
| `ShareModal.tsx` L274 | `Regenerate slug` | **TIGHTEN** | `Reset link` |
| `ShareModal.tsx` L342–344 | `All registered organizers are already invited (or invite more organizers from Team settings).` | **TIGHTEN** | `Everyone in the workspace is added.` |
| `MessageActionModals.tsx` L104–109 | `Promote to Global Knowledge Base` + 1-line description | **TIGHTEN** | Title: `Save to Knowledge` (1-line note only for non-admins: `Submitted for admin review.`). |
| `MessageActionModals.tsx` L237 | `Distill a concise preference, fact, or community decision for future Googly chats.` | **DELETE** | Silence. |
| `MessageActionModals.tsx` L282 | `Concise Memory Statement` | **TIGHTEN** | `Memory` |
| `MessageActionModals.tsx` L295 | `Pin memory (always injected into system prompt)` | **TIGHTEN** | `Always include in chats` |

---

### 1.4 Knowledge Base

#### `src/components/kb/KnowledgeBaseWorkspace.tsx`
| Lines | Current Bloated Copy | Verdict | Replacement |
|---|---|---|---|
| L604–614 | 32×32 icon box + `Knowledge Base` + subtitle `Source-of-truth DevFest Nepal 2026 repository · Evidence priority: Published > Organizer-provided > Draft` | **DELETE** (icon box + subtitle) | Clean single-line 56px header: `Knowledge` + Search + Filter popover/dropdown + `Import` + `New doc`. |
| L654 | `Search titles, slugs, tags, or content...` | **TIGHTEN** | `Search docs...` |
| L718–720 | `— Pending documents are isolated from public truth until approved by a Community Lead.` | **DELETE** | Compact pill/tab `Pending (N)` with `Review` button. No full-width amber wall banner. |
| L822–823 | `Select or create a Knowledge Base document` + `Every verified GDG Kathmandu schedule, speaker brief, and logistics guide lives here and grounds Googly AI Chat.` | **TIGHTEN** | `Select a document` (no subtitle). |
| L947–949 | Always-visible `slug: {activeDoc.slug}` inline in metadata row | **HIDE** | Move slug, tags, and Google Doc link into a compact collapsible `Properties` row or subtle secondary line. |
| L1018–1026 | Full-width `Draft Guardrail: Googly Chat will never cite this document as confirmed public fact until promoted to Published.` | **TIGHTEN / DELETE** | The `Draft` status selector already communicates this; if warning is needed, put a single quiet icon+tooltip beside `Draft`. |
| L1037–1044 | Sub-header bar above textarea: `MARKDOWN SOURCE` + `Synced with RAG index ✓` | **DELETE** | Silence. Show subtle `Saved` / `Unsaved` dot in top toolbar beside `Save`. |
| L1057–1064 | Sub-header bar above preview: `LIVE RENDERED PREVIEW` + `Updated 2h ago` | **DELETE** | Silence (in Split mode, a clean 1px vertical divider is enough). |
| L1085–1089 | Modal description: `Published documents immediately ground Googly AI Chat and MCP queries.` | **DELETE** | Silence (for non-admins only: `Will be submitted for review.`). |
| L1172 | `Inspect past snapshots, view line differences against the editor, or restore an earlier version.` | **DELETE** | Silence. |
| L1249 | `Green = added since v2 · Red = removed` | **DELETE** | Silence. `+`/`-` colors are universal. |
| L1417 | `Convert a Google Doc from your Drive into a Googly Knowledge Base Markdown document with provenance.` | **DELETE** | Silence. |

---

### 1.5 Skills Studio

#### `src/components/skills/SkillsStudioWorkspace.tsx`
| Lines | Current Bloated Copy | Verdict | Replacement |
|---|---|---|---|
| L524–534 | Icon box + `Skills Studio` + `Reusable SKILL.md playbooks for GDG Kathmandu organizers — attach in Chat or export for CLI agents.` | **DELETE** (icon box + subtitle) | Single-line 56px header: `Skills` + Search + Role dropdown + `New skill`. |
| L561 | `Search skills by name, slug, or rules...` | **TIGHTEN** | `Search skills...` |
| L566–601 | Row of **8** bordered filter pills (`All Roles (N)` + 7 role pills) | **REPLACE** | Compact single `Role: All ▾` dropdown next to search input. |
| L644–652 | Two badges per card: `/slug` + `Built-in` (plus `RoleBadge` pills at L676–680 = up to 5 pills per card!) | **TRIM** | Monospace `/slug` as plain muted text (not a pill); omit `Built-in` pill (or subtle muted word); max 1–2 muted role tags. |
| L691 / L699 | `Edit SKILL.md` + `Use in New Chat →` on every card footer | **TIGHTEN** | Click row to edit; single compact `Use` button on the right (`Export` in `...` menu or editor bar). |
| L469–471 | `Injected into Gemini system prompt when attached` | **DELETE** | Silence. |
| L494–501 | Separate `YAML Frontmatter Summary` code box above preview | **DELETE** | Silence (frontmatter is already edited cleanly in the inputs above). |

---

### 1.6 References & Memory

#### `src/app/(workspace)/memory/page.tsx` & `src/app/(workspace)/references/page.tsx`
| File & Lines | Current Bloated Copy | Verdict | Replacement |
|---|---|---|---|
| `memory/page.tsx` L31–36 | `References & Memory Hub` + `Collect verified GDG Kathmandu links & notes, promote them into Global KB, and manage personal vs. community AI memory.` | **DELETE** subtitle; simplify title | Single-line 56px header with clean tab switcher (`References` | `Memory`) + primary action button right-aligned. |
| `memory/page.tsx` L47 / L52 | `References Collector` / `Memory Hub` | **TIGHTEN** | `References` / `Memory` |
| `references/page.tsx` L18–33 | Entire duplicate wrapper page with `References Collector` + 2-line subtitle + `Open Memory Hub →` button | **CONSOLIDATE** | Redirect `/references` → `/memory?tab=references` (or share the exact same single-line header component so both routes feel identical). |

#### `src/components/memory/ReferencesPanel.tsx`
| Lines | Current Bloated Copy | Verdict | Replacement |
|---|---|---|---|
| L337–339 | `QUICK ADD REFERENCE (AUTO-DETECTS WEB URL, GOOGLE DOC, DRIVE, OR RESEARCH NOTE)` | **DELETE** | Silence. The input placeholder says it all. |
| L349 | `Paste https://..., Google Doc/Drive link, or type a quick organizer note...` | **TIGHTEN** | `Paste a URL or note...` |
| L340–343 | Separate `Full Form` button + `Add Reference` button | **SIMPLIFY** | Inline single-row quick-add (`Paste URL or note...` + `Add`), with `New reference` modal button in the top 56px header. |
| L373–405 | 6 separate type filter pills (`All`, `Web URL`, `Google Doc`, `Google Drive`, `Note`, `Asset`) | **CONSOLIDATE** | Single compact `Type ▾` dropdown next to `Tag ▾` and Search. |
| L485–492 | Type `Badge` + `In Global KB ↗` pill + raw URL + summary + `#tag` chips + `Added 2d ago` + **5 action buttons** (`Copy`, `Chat`, `Promote to Global KB`, `Edit`, `Delete`) per row | **SLIM** | Flat calm row: icon (conveys type!) + clickable title + short domain/snippet + `In KB` subtle link if promoted. On hover/right: `Chat`, `Promote` (or `View KB`), and `•••` menu (`Copy URL`, `Edit`, `Delete`). |
| L600 | `Store verified links, Google Docs, Drive folders, assets, or organizer research notes.` | **DELETE** | Silence. |
| L654 | `Short Summary / Guardrail Note` | **TIGHTEN** | `Summary` |

#### `src/components/memory/MemoryPanel.tsx`
| Lines | Current Bloated Copy | Verdict | Replacement |
|---|---|---|---|
| L271 / L277 | `My Personal Memory` / `Global Community Memory & Open Decisions` | **TIGHTEN** | `Personal` / `Workspace` |
| L291 | `Add Personal Memory` / `Log Global Decision / Guardrail` | **TIGHTEN** | `Add memory` |
| L295 | `Read-only · Managed by Community Leads` | **TIGHTEN** | `Read-only` (muted text, no pill) |
| L300–319 | Full-width callout banner (`Private to you: Pinned personal memories...` / `Shared across GDG Kathmandu: Pinned guardrails (GM-*) and open decisions (OD-*)...`) | **DELETE** | Silence. `Personal` vs `Workspace` tabs are self-explanatory. |
| L417–423 | `Pinned in AI Prompt` blue pill AND `Unpinned` neutral pill on every single row | **REPLACE** | Single small pin icon button (filled blue when pinned, muted outline on hover when unpinned). Zero `Pinned` / `Unpinned` text pills! |
| L442–494 | 4 visible action buttons per row (`Unpin`, `Promote to Global`, `Edit`, `Delete`) | **SLIM** | Pin icon toggle + `•••` menu (`Edit`, `Promote to Workspace`, `Delete`) on hover. |
| L511–515 | `Applies to every GDG Kathmandu organizer in Chat and MCP.` / `Private to your organizer account only.` | **DELETE** | Silence. |
| L564–570 | Two-line checkbox box: `Pin to active AI system prompt` + `Pinned items are always included when Googly responds.` | **TIGHTEN** | Simple checkbox: `Always include in chats` |

---

### 1.7 Integrations & MCP

#### `src/app/(workspace)/integrations/page.tsx`
| Lines | Current Bloated Copy | Verdict | Replacement |
|---|---|---|---|
| L43–53 | Icon box + `Integrations & MCP Hub` + 2-line subtitle `Connect Google Workspace (Docs · Sheets · Slides), attach outbound external MCP servers, or bridge Antigravity CLI / Claude Code / Cursor to Googly's App MCP Server.` | **DELETE** icon box + subtitle | Single-line 56px header: `Integrations` + clean underline tabs (`Google Workspace`, `External MCP`, `Googly MCP`). |

#### `src/components/integrations/GoogleDriveTab.tsx`
| Lines | Current Bloated Copy | Verdict | Replacement |
|---|---|---|---|
| L639 | `Google Workspace (Docs · Sheets · Slides)` | **TIGHTEN** | `Google Workspace` |
| L655–657 | `Read, sync, create, and import across Google Docs, Google Sheets, and Google Slides — both from this Workspace browser and directly inside Googly AI Chat.` | **DELETE** | Silence. |
| L660–680 | Row of 5 colored scope pills (`Docs`, `Sheets`, `Slides`, `Drive`, `Vertex AI`) | **DELETE** (when healthy) | Show connected email only (`Connected · user@gmail.com`). Only surface a compact warning if a scope is missing. |
| L717–725 | `Also request Vertex AI (cloud-platform) scope` checkbox always visible | **DISCLOSE** | Tuck behind a quiet `Advanced options ▸` toggle on the Connect card. |
| L773–808 | Permanent 4-step amber `Setup Required` wall of text with API names & callback URL | **COLLAPSE** | Compact 1-line banner `Google OAuth not configured` + `Configure in Settings` button + collapsible `Setup instructions ▸` accordion. |
| L1022 / L1112 / L1201 | `Unlinked` neutral badge on EVERY unlinked Doc, Sheet, and Slide | **DELETE** | Silence. Only show a quiet green `In KB` link on files that ARE linked! |
| L1026–1029 / L1116–1119 / L1205–1208 | `Modified 2d ago · ID: 1a2b3c4d5e6f7g…` (raw Drive file ID shown on every single row!) | **DELETE** `· ID: ...` | Show `Modified 2d ago` only. Nobody reads raw Drive hashes. |
| L1041 / L1049 | `Save to Ref` + `Import to KB` buttons on every row | **TIGHTEN** | `Import` (or `Sync`) primary action + `Save ref` in `•••` overflow menu (and `Preview` button for Sheets/Slides). |
| L1244–1250 / L1308 / L1517 / L1676 | Multi-line modal descriptions repeating the modal title | **DELETE** | Silence. |

#### `src/components/integrations/ExternalMcpTab.tsx`
| Lines | Current Bloated Copy | Verdict | Replacement |
|---|---|---|---|
| L228–246 | Full-width banner: `Connect external Streamable HTTP, SSE, or local stdio MCP servers so Googly Chat can call third-party tools. Outbound URLs are SSRF-guarded and headers are encrypted at rest.` | **DELETE** prose | Move `Add server` button cleanly to a compact top toolbar row (or page header). Delete the SSRF/encryption marketing sentence. |
| L258 | `Attach GitHub, Notion, Linear, or custom internal MCP endpoints to give GDG Kathmandu organizers live external tool execution inside Chat.` | **TIGHTEN** | `No external MCP servers yet.` |
| L306–314 | 3 stacked pills on every server: status + transport (`streamable_http`) + `Auth Encrypted` | **SLIM** | Status dot + plain muted text (`Connected · 42ms · 12 tools`). Delete `Auth Encrypted` pill. |
| L503–505 | `Local stdio (Requires ENABLE_LOCAL_STDIO_MCP=true)` | **TIGHTEN** | `Local stdio` |
| L534 / L544 | `Endpoint URL (HTTPS required unless allowlisted)` / `Bearer Token (optional — encrypted with MultiFernet)` | **TIGHTEN** | `Endpoint URL` / `Bearer token (optional)` |

#### `src/components/integrations/GooglyMcpTab.tsx`
| Lines | Current Bloated Copy | Verdict | Replacement |
|---|---|---|---|
| L280–292 | `Googly App MCP Server (Local Harness Bridge)` + `Live · Streamable HTTP` + `MCP 2025-03-26` + 2-line description | **SLIM** | Compact 1-row bar: `MCP Endpoint` + copyable URL + `Generate token` button. Delete protocol version pill & 2-line marketing copy. |
| L357–432 | Always-open giant card showing BOTH `CLI Quick-Add Command` AND full `JSON Config` for Antigravity/Claude/Cursor | **DISCLOSE** | Compact segmented switcher (`Antigravity` | `Claude Code` | `Cursor`) showing **1 copyable command** by default, with a `Show JSON config ▸` toggle underneath! |
| L438–442 | `Scoped Bearer tokens (googly_pat_...) bound to your RBAC role` | **DELETE** | Silence. |
| L510–519 | Up to **9 monospace scope pills** rendered on EVERY token row (`kb:read`, `kb:write`, `skills:read`...) | **SUMMARIZE** | Show `Full access` or `Read-only` or `5 scopes` (expand on click/tooltip). |
| L529–599 | Always-visible 12-row `Exposed Googly MCP Tools (12)` card with `JSON-RPC 2.0 · tools/list & tools/call` badge + 3 pills per tool | **COLLAPSE** | Collapse the entire 12-tool catalog behind a clean accordion row: `Available MCP tools (12) ▸`! Most users only need the copyable snippet + token once. |
| L606 | `Tokens inherit your GDG Kathmandu RBAC permissions. Non-admin KB writes automatically route to Pending Review.` | **TIGHTEN** | `Inherits your workspace role.` |

---

### 1.8 Team & Settings

#### `src/app/(workspace)/team/page.tsx` & `src/app/(workspace)/settings/page.tsx`
| File & Lines | Current Bloated Copy | Verdict | Replacement |
|---|---|---|---|
| `team/page.tsx` L18–33 | Duplicate page wrapper with `Team & Invites` + subtitle + `AI & Workspace Settings →` | **CONSOLIDATE** | Redirect `/team` → `/settings?tab=team` (or use one unified `Settings` page header). |
| `settings/page.tsx` L32–37 | `Team & Workspace Settings` + `Manage GDG Kathmandu organizers, role invites, Gemini API / BYOK keys, Vertex OAuth2, and Antigravity local harness.` | **DELETE** subtitle | Single-line 56px header: `Settings` + clean underline tabs (`Team`, `AI & Keys`, `General`). |
| `settings/page.tsx` L48 / L53 / L58 | `Members & Invites` / `AI & Auth Configuration` / `Workspace General` | **TIGHTEN** | `Team` / `AI & Keys` / `General` |

#### `src/components/settings/TeamPanel.tsx`
| Lines | Current Bloated Copy | Verdict | Replacement |
|---|---|---|---|
| L228–232 | `GDG Kathmandu Organizer Directory (N)` + `Organizers receive role-tailored Chat starters, Skill suggestions, and RBAC permissions.` | **TIGHTEN / DELETE** | Heading: `Members (N)`. Delete description completely. |
| L261–286 | Every member row shows: Name + `You` pill + `Admin` pill + `RoleBadge` pill + Email + `Personal BYOK` / `Workspace Key` + `Google Connected` + Role `<select>` + `Make Admin` button (up to 7 elements per row!) | **SLIM** | Clean Linear-style member row: Avatar + `Name` (muted `You`) / `email` on left; Role `<select>` (or muted role text for non-admins) + Admin toggle/`•••` on right. Remove `Personal BYOK`/`Google Connected` credential leaks from the team directory! |
| L337–341 | `Workspace Invite Links (N)` + `Share single-use onboarding links (/invite/[token]) with assigned community roles.` | **TIGHTEN / DELETE** | Heading: `Pending invites (N)`. Delete description. |
| L429 | `Generate a shareable /invite/[token] onboarding link with a pre-assigned community squad role.` | **DELETE** | Silence. |

#### `src/components/settings/AiAuthPanel.tsx`
| Lines | Current Bloated Copy | Verdict | Replacement |
|---|---|---|---|
| L312–363 | Full-width 4-step flowchart card `ACTIVE AI CREDENTIAL RESOLUTION ORDER: 1. Personal BYOK → 2. Vertex OAuth2 → 3. Workspace Key → 4. Host Env` + `Active: ...` pill + `Test Active Key` | **REPLACE** | Single sleek 1-line status strip: `Active key: Workspace Key · Test` (no 4-step flowchart). |
| L395–397 | `Shared chapter quota for all GDG Kathmandu organizers (encrypted with MultiFernet).` | **TIGHTEN** | `Shared API key for all members.` |
| L443–457 | Full amber callout box `Dec 1, 2026 Gemini Model Policy Active` listing all 5 allowed models + `gemini-2.5-*` retirement warning | **DELETE** | Silence. The `<Select>` dropdown already restricts choices to the 5 allowed models. |
| L505–507 | `Optional — overrides the shared workspace key for your own Chat & Creative Artifact calls. Encrypted per user, never shared.` | **TIGHTEN** | `Overrides the workspace key for your chats.` |
| L531–546 | Boxed Vertex OAuth checkbox + 2-line `cloud-platform` technical explanation | **DISCLOSE** | Move inside collapsible `Advanced (Google OAuth & Vertex AI) ▸` section. |
| L588–684 | Always-expanded full-width `Google OAuth2 & Vertex AI Configuration` card with 5 technical fields | **COLLAPSE** | Collapse into an expandable `Google OAuth & Vertex AI ▸` settings row (with status indicator `Configured` / `Not configured`). |
| L687–765 | Always-expanded `Antigravity Subscription & Local Harness` 2-column tutorial card with `SDK: Not Installed` pill + `pip install` box + duplicate link to MCP tab | **COLLAPSE** | Collapse into a single 1-line row inside `Advanced ▸`: `Antigravity SDK` + toggle + link to `Googly MCP`. |

#### `src/components/settings/WorkspaceGeneralPanel.tsx`
| Lines | Current Bloated Copy | Verdict | Replacement |
|---|---|---|---|
| L114–116 | `Displayed on shared threads, KB revisions, and team directory.` | **DELETE** | Silence. |
| L190–192 | `Chapter branding shown in the sidebar, invite links, and MCP server info.` | **DELETE** | Silence. |
| L202–204 | `Visible across all GDG Kathmandu organizers.` | **DELETE** | Silence. |
| L208–232 | Always-visible `Backend Diagnostics` box showing `Version`, `Database`, `Default Model` | **COLLAPSE** | Tuck behind a quiet `System info ▸` link at the bottom of General settings (or 1 muted footer line: `Googly v1.0 · Healthy`). |

---

## 2. Complexity & Progressive Disclosure Redesign Spec

### 2.1 Sidebar & App Shell (`components/layout/AppShell.tsx`)

**Current Problems:**
- 8 flat nav items (including redundant tab-split links: `References` & `Memory`, `Team` & `Settings`), competing with `New Chat` CTA, `Search or jump...` box, `Recent Chats`, `Shared Team Chats`, and a heavy boxed profile card.
- Visual clutter: 4 uppercase section headers, blue `New Chat` button with `⌘⇧O`, bordered search input, colored role pill in footer.

**Target Design (Linear / Claude Calm Rail — `240px` expanded / `52px` collapsed):**
1. **Top Row (`48px`)**: Clean `BrandMark` + `Googly` + collapse rail icon (`⌘B`). Drop the 2-line subtitle.
2. **Primary Actions (compact, borderless-feeling)**:
   - Subtle `New chat` button (ghost/subtle fill or crisp single-accent button, no visible `⌘⇧O` badge — keep shortcut + hover tooltip).
   - Quiet `Search` trigger (`⌘K` subtle text on right, no heavy bordered white input box inside sidebar).
3. **Consolidated Navigation (6 calm items — no `WORKSPACE` label)**:
   - `Chat` (`/chat`) — *optional: since `New chat` + `Recents` are right there, you can even drop `Chat` as a duplicate nav row or keep it as the top item; keeping 6 clean items is effortless to scan:*
   - `Knowledge` (`/kb`) — subtle count number (plain tabular text, not an amber bordered pill) if `pendingKbCount > 0`.
   - `Skills` (`/skills`)
   - `Memory` (`/memory` — houses `References` & `Memory` tabs cleanly, eliminating 2 redundant sidebar items!)
   - `Integrations` (`/integrations`)
   - `Settings` (`/settings` — houses `Team`, `AI & Keys`, `General` tabs cleanly, eliminating `Team` as a separate top-level item OR keeping `Team` if frequently visited; max **5–6** top-level items total!).
4. **Chats List**:
   - `Recents` (personal chats, max 7, show delete `×` on hover — drop the repetitive `MessageSquare` icon on every single chat row to let titles breathe cleanly, just like Claude/ChatGPT!).
   - `Shared` (only render section when `sharedChats.length > 0`, quiet title + small member count).
5. **Calm Footer**:
   - Borderless clickable profile row: `24px` avatar circle + User Name (1 line, no boxed border, no colored `RoleBadge` pill).
   - Clicking opens a compact upward popover: Role label, `Light / Dark theme`, `Settings`, `Sign out`.

---

### 2.2 Chat Workspace — The #1 Screen (`ChatWorkspace.tsx`, `ChatComposer.tsx`, `ContextInspector.tsx`, `ArtifactCanvas.tsx`)

**Current Problems:**
- Top header jams 7 controls across `48px` (`Title`, `Share badge`, `Canvas`, `Model`, `Skills`, `MCP`, `Share`, `Inspector`).
- Empty state forces a vertical scroll of badge + greeting + evidence lecture + 7 role pills + 4 giant multi-paragraph cards, while the composer sits disconnected at the very bottom.
- Composer has 4 bordered pills + helper caption below the textarea.

**Target Design (Claude / ChatGPT Calm Canvas):**

#### A. Header Bar (`48px`, borderless or ultra-subtle `1px` divider, **max 4 controls**)
```
[ Thread title (click to rename) ]            [ Model ▾ ]  [ Canvas* ]  [ Share* ]  [ ◧ ]
```
- **Left**: Editable chat title (on new chat: clean empty space or quiet `New chat` — no extra badges).
- **Right**:
  1. **Model selector** (`gemini-4-hydrogen ▾`) — clean ghost trigger (no border box), popover lists the 5 models with 1-line description (delete `DEC 2026 POLICY` header & `gemini-2.5-*` retirement footer).
  2. **Canvas toggle** (`*` only rendered when `threadArtifacts.length > 0`).
  3. **Share** (`*` only rendered on saved threads — subtle ghost/outline icon+label button).
  4. **Context Inspector toggle** (`PanelRight` icon, `⌘I`) — **closed by default** (`inspectorOpen = false`). Never auto-opens unless the user explicitly clicks a citation pill or the toggle.
- **Removed from Top Bar**: `Skills` dropdown and `MCP` dropdown are **moved into the composer's unified `+` / `Tools` popover** so all prompt configuration happens in one place!

#### B. Empty State (Centered, Open, Effortless)
Instead of pinning the composer to the bottom and filling the middle with a marketing hero + 7 role pills + 4 heavy cards:
```
                      [ BrandMark (subtle) ]
                     Good evening, Gaurav

        ┌──────────────────────────────────────────────┐
        │ Message Googly...                            │
        │                                              │
        │ [ + ]  [ Tools ▾ ]                     [ ↑ ] │
        └──────────────────────────────────────────────┘

     [ Announcement poster ]  [ Speaker copy ]  [ Audit decisions ]  [ Slide deck ]
```
- **Centered vertically** (`flex-1 flex flex-col items-center justify-center max-w-[680px] mx-auto px-4`).
- **One clean greeting** (`24px`, calm, 1 line — zero badge pill above, zero paragraph below).
- **The sleek rounded composer sits right beneath the greeting** (same `ChatComposer` component; once the first message is sent, it transitions to the bottom of the transcript).
- **3–4 crisp 1-line prompt chips** (`h-8` / `h-9` rounded pills, 2–4 words each, derived automatically from `user.community_role` or featured defaults). No 7-tab switcher, no multi-paragraph card grid!

#### C. Single Sleek Composer (`ChatComposer.tsx`)
- Rounded `16px–20px` single surface (`max-w-[740px] mx-auto`), subtle border + gentle elevation, zero outer footer border chrome.
- **Attachments & active chips** appear cleanly inside the top of the box ONLY when attached (images as compact `44×44` thumbnails with hover `×`; active Skills/MCP as quiet removable chips ONLY when active).
- **Bottom toolbar row (only 2 left controls + 1 right send button)**:
  1. **`+` (Attach) button**: Opens compact menu or triggers file upload (`Upload image`, plus `Thread images (N)` submenu if `threadAssets.length > 0`). Drag-and-drop & `⌘V` paste continue working seamlessly with zero caption text advertising them.
  2. **`Tools` pill/button** (shows subtle count badge e.g. `Tools · 2` only when skills/MCP are active or KB is off): Opens ONE clean unified popover with 3 lightweight sections:
     - **Knowledge Base** — single toggle switch (`KB Grounding` On/Off, default On)
     - **Skills** — compact checklist of skills (with `Manage →` link to `/skills`)
     - **MCP Servers** — compact checklist of enabled MCP servers (with `Configure →` link to `/integrations?tab=external-mcp`)
  3. **Right**: Single circular `↑` Send button (or `■` Stop button while streaming).
- **Deleted**: Separate `Image`, `Assets`, `KB: On` bordered pills and the `Paste image · Enter to send` caption.

#### D. Messages & Drawers (`MessageItem.tsx`, `ContextInspector.tsx`, `ArtifactCanvas.tsx`)
- **Messages**: Max reading width `740px`. Drop the repetitive `Googly [gemini-4-hydrogen] 10:42 PM` header above every assistant turn; render clean prose directly with subtle hover actions (`Copy`, `Save to KB`, `Remember`) underneath.
- **Context Inspector**: Stays **closed by default**. When opened (`⌘I` or clicking a citation pill), keep the 4 compact tabs (`Sources`, `Media`, `Context`, `Access`) with stripped-down empty states and flatter rows (no card-inside-card nesting).
- **Artifact Canvas**: Already clean; keep live preview, version switcher, Preview/Code toggle, and Export PNG / `.html` / Copy. Trim the redundant `· Sandboxed` footer label and simplify the inline `ArtifactSummaryCard` in chat to 1 calm row.

---

### 2.3 Auth Pages (`login/page.tsx`, `register/page.tsx`, `invite/[token]/page.tsx`)

- **Ultra-clean centered single-column form** (`max-w-[360px]`, no heavy outer shadow card needed or ultra-subtle flat surface, generous whitespace).
- **Top bar**: Only `BrandMark` + `Googly` on left, subtle theme toggle icon on right.
- **Login**: `Sign in` → `Email` → `Password` → `Sign in` button → `No account? Create one`. Zero pill badge, zero marketing blurb.
- **Register**: `Create account` → `Full name` → `Email` → `Password` → `Role` (only if applicable) → `Create account` → `Have an account? Sign in`. **Delete** the 4-line blue `First-user admin bootstrap` callout box and the 2-line role hint.
- **Invite**: `Join {workspace_name}` + quiet 1-line subtitle `Invited by {name} · {Role}` → `Full name` → `Email` → `Password` → `Join workspace`. Delete the green `Verified Organizer Invitation` pill and the boxed metadata strip.

---

### 2.4 Workspace Pages — Unified 56px Single-Line Header Standard

**Every workspace page (`Knowledge`, `Skills`, `Memory & References`, `Integrations`, `Settings`) MUST follow ONE consistent, calm top bar contract:**

```
┌────────────────────────────────────────────────────────────────────────────┐
│  Title (or Title + Tabs)                 [ Search... ]  [ Filter ▾ ]  [ + Primary ] │  ← 56px tall, 1 line
└────────────────────────────────────────────────────────────────────────────┘
```
- **Height**: `56px` (`h-14`), single horizontal line.
- **Zero 32×32 decorative icon tiles** next to page titles (the sidebar already shows the icon).
- **Zero multi-sentence subtitle paragraphs** under page titles.
- **Zero full-width instructional banners** below headers.

#### A. Knowledge Base (`components/kb/KnowledgeBaseWorkspace.tsx`)
- **Header (`56px`)**: `Knowledge` | inline compact search + single `Filter ▾` popover (Evidence tag + Category, instead of 4 bordered pills + dropdown eating a whole second row) | `Import` (Google Doc) | `New doc`.
  - Move `Export to Doc` into the active document's toolbar (`•••` menu or icon button) since it acts on the selected doc, not the whole library!
  - Replace the full-width amber `Pending Review Queue` banner with the existing `Pending (N)` tab in the left rail + a clean `Review (N)` button right beside it when `pendingDocs.length > 0`.
- **Left Document Rail (`260px`)**: Clean flat rows (`title` + tiny colored evidence dot + relative time). Drop per-row `v1` monospace text and boxed bordered cards.
- **Right Editor**:
  - Clean Notion-like top bar: editable title + `Edit / Split / Preview` segmented toggle + `History` + `Save` + `•••` (`Export to Google Doc`, `Approve & Publish` if pending & admin, `Delete` if admin).
  - Collapse Category, Evidence tag, Slug, Tags, and Linked Google Doc into **one compact muted inline properties row** (`Category ▾ · Evidence ▾ · #tags · Google Doc ↗`) — delete the `Draft Guardrail:` banner and both `MARKDOWN SOURCE` / `LIVE RENDERED PREVIEW` sub-bars!

#### B. Skills (`components/skills/SkillsStudioWorkspace.tsx`)
- **Header (`56px`)**: `Skills` | Search input + single `Role: All ▾` dropdown (replaces 8 bordered role pills!) | `New skill`.
- **Default Layout → Clean Flat List** (Linear style) instead of heavy 3-column card grid with 5 badges per card! (Optionally keep Grid/List toggle tucked cleanly, or standardize on scannable flat list rows):
  - Each row: `Skill Name` + muted `/slug` + 1-line truncated description + quiet role text on left; hover/right actions: `Use in chat` (primary ghost/subtle) + `Edit` + `•••` (`Export .md`, `Delete`).
- **Editor View**: Keep split Markdown editor & preview + snippet chips (`+ Context Reads`, `+ Guardrails`, `+ Output Format`), but remove the `YAML Frontmatter Summary` box in preview and remove the `Injected into Gemini system prompt...` sub-bar caption.

#### C. References & Memory (`memory/page.tsx`, `references/page.tsx`, `ReferencesPanel.tsx`, `MemoryPanel.tsx`)
- **Unify `/references` and `/memory`**: Single `56px` header with tabs `References` | `Memory`, Search input, compact Filter dropdown, and primary `+ Add` button.
- **References**:
  - Replace the 2-row labeled `Quick Add Reference (Auto-detects...)` box with a clean 1-line borderless-feeling quick-capture bar (`Paste a URL or note...` + optional `#tags` + `Add`), with full-form modal triggered by `+ Add` in the header.
  - Replace the 6 type filter pills with a single `Type ▾` dropdown.
  - Flat list rows: subtle type icon + Title (clickable if URL) + 1-line summary/domain + `In KB` green link (only when promoted). Actions on right: `Chat` + `Promote` (or `Open KB`) + `•••` (`Copy URL`, `Edit`, `Delete`).
- **Memory**:
  - Delete the full-width `Private to you` / `Shared across GDG Kathmandu` callout box.
  - Rename scope switcher to `Personal (N)` | `Workspace (N)` + single `Category ▾` filter dropdown (instead of 5 pills).
  - Flat scannable list rows: small colored category dot + memory text + quiet relative time. Right side: clickable Pin icon (filled = pinned, outline = unpinned — eliminates `Pinned in AI Prompt` & `Unpinned` badges!) + `•••` (`Edit`, `Promote to Workspace`, `Delete`).

#### D. Integrations (`integrations/page.tsx`, `GoogleDriveTab.tsx`, `ExternalMcpTab.tsx`, `GooglyMcpTab.tsx`)
- **Header (`56px`)**: `Integrations` + clean tabs (`Google Workspace` | `External MCP` | `Googly MCP`).
- **Google Workspace Tab**:
  - Compact 1-row connection bar: `Google Workspace` + `Connected · email@gmail.com` (or `Not connected`) + `Refresh` / `Reconnect` / `Disconnect` (or `Connect`). Delete the 5 scope pills and the 2-line description.
  - Collapse OAuth setup instructions into a `Setup guide ▸` accordion when unconfigured.
  - Clean tabbed file browser (`Docs` | `Sheets` | `Slides`) with inline search + `Sync linked` + `New`.
  - Flat file rows: icon + clickable file name + `In KB ↗` (ONLY if linked; delete `Unlinked` badge and `ID: 1a2b3c...` hash!) + `Modified 2d ago`. Right actions: `Preview` (Sheets/Slides) + `Import` / `Sync` + `•••` (`Save to References`).
- **External MCP Tab**:
  - Delete the SSRF/MultiFernet banner paragraph. Put `Add server` button cleanly in the section header row.
  - Flat expandable server rows: status dot + Server name + `12 tools · 42ms` + muted URL. Right actions: `Test` + Enable switch + `•••` (`Delete`). Clicking row expands discovered tools cleanly.
- **Googly MCP Tab**:
  - **Progressive Disclosure Cut**:
    1. **Top compact bar**: `Endpoint` (`POST .../mcp` + copy icon) + `Generate token` primary button.
    2. **Quick Connect**: Segmented client picker (`Antigravity` | `Claude Code` | `Cursor`) showing **1 copyable CLI command** (or JSON for Cursor), with a collapsible `View JSON config ▸` toggle so both blocks aren't stacked open simultaneously.
    3. **Access Tokens**: Clean flat list (`Name` + `Active`/`Revoked` + `googly_pat_xxxx` + `All scopes` / `N scopes` + `Last used` + `Revoke`) — no 9-pill scope clouds per token!
    4. **Exposed Tools (12)**: **Collapsed by default** behind a single clean accordion bar `Exposed MCP tools (12) ▸` (expands to show all 12 tools & JSON schemas on demand).

#### E. Team & Settings (`team/page.tsx`, `settings/page.tsx`, `TeamPanel.tsx`, `AiAuthPanel.tsx`, `WorkspaceGeneralPanel.tsx`)
- **Unify `/team` and `/settings`**: Single `56px` header with tabs `Team` | `AI & Keys` | `General`.
- **Team Tab**:
  - Single-row toolbar: Search + `Role ▾` + `Invite member` button.
  - Clean flat `Members (N)` table/list: Avatar + `Name` (`You`) + `email` on left; Role `<select>` + Admin toggle (in clean `•••` or subtle toggle) on right. Remove `Personal BYOK` / `Workspace Key` / `Google Connected` status clutter from the roster.
  - `Pending invites (N)` below (only show active/pending invites prominently, or compact flat list with `Copy link` + `Revoke`).
- **AI & Keys Tab** (the single biggest progressive-disclosure win in Settings!):
  - **Compact Active Status Line**: `Active key: Workspace Key` + `Test connection` button (replaces the 4-step flowchart card).
  - **Clean 2-section flat settings layout** (like Linear/Notion settings — subtle dividers instead of 5 heavy boxed cards):
    1. **Workspace AI** (Admin): Masked key status + key input + `Default model` select + `Test` / `Save`. (Delete the amber `Dec 1, 2026 Gemini Model Policy` wall of text!)
    2. **Personal API Key (BYOK)**: Masked key status + key input + `Test` / `Save`.
    3. **Advanced (Collapsed Accordions by Default)**:
       - `Google OAuth & Vertex AI ▸` (shows `Configured` / `Not configured` badge on right; expands to Client ID, Client Secret, Redirect URI, Vertex Project ID, Vertex Location, and personal Vertex OAuth checkbox).
       - `Antigravity Local SDK ▸` (shows `Enabled` / `Disabled`; expands to SDK toggle, `pip install` copyable command, and link to Googly MCP).
- **General Tab**:
  - Clean vertical single-column settings form (`max-w-[640px]`):
    - **Profile**: Avatar swatch picker + Full name + `Save`.
    - **Workspace**: Workspace name + `Save`.
    - **System info ▸** (collapsed single muted line `Googly v1.0 · Healthy` — expands to Version, Database, Default Model diagnostics).

---

## 3. Global Design Standards & Terminology Glossary

### 3.1 Badge Budget
- **Maximum 1 semantic badge per list row.** Never stack 3–5 pills on a single item.
- **Never render "negative default" badges**: Delete `Unlinked`, `Unpinned`, `Not Installed`, `Not set`, `Active` (on an already-selected card), `Built-in` (use plain muted text if needed). Silence = default state.
- **Reserve color for meaning**: Green (Published / Connected), Blue (Selected / Organizer-provided), Amber (Draft / Pending Review), Red (Error / Destructive). Everything else uses neutral ink hierarchy.

### 3.2 Canonical Terminology Glossary (Enforce Everywhere)
| Retire (Inconsistent / Jargon) | Standardize On |
|---|---|
| `Knowledge Base` / `Global KB` / `Global Knowledge Base` | `Knowledge` (nav/header) · `KB` (compact inline) |
| `Skills Studio` / `SKILL.md playbooks` | `Skills` |
| `References Collector` | `References` |
| `Memory Hub` / `My Personal Memory` / `Global Community Memory & Open Decisions` | `Memory` (`Personal` / `Workspace`) |
| `Integrations & MCP Hub` / `Googly App MCP Server (Local Harness Bridge)` | `Integrations` (`Google Workspace` / `External MCP` / `Googly MCP`) |
| `Team & Invites` / `GDG Kathmandu Organizer Directory` | `Team` / `Members` |
| `AI & Auth Configuration` | `AI & Keys` |
| `Context Inspector` | `Context` |
| `Promote to Global KB` | `Save to KB` |
| `Save to My Memory` | `Remember` |
| `Regenerate slug` | `Reset link` |
| `Thread` / `Conversation` | `Chat` |

---

## 4. 100% Functionality Preservation Matrix

Every single existing feature remains 100% intact — only relocated to calmer, progressively disclosed entry points:

| Feature | Current Location | New Calm Location (Zero Loss) |
|---|---|---|
| Login, Register, First-user Admin Bootstrap, Invite `/invite/[token]` | Full cards with multi-line callouts & badges | Clean centered single-column forms; bootstrap still automatic server-side |
| Chat SSE streaming, stop, auto-title, inline title rename | `ChatWorkspace.tsx` | Identical behavior in cleaner `48px` header & `740px` transcript |
| Model selector (5 allowed Gemini 4 / 3.8 models) | Top header bordered dropdown with policy footer | Clean ghost dropdown in top header (same 5 models, zero policy lecture) |
| Active Skills & External MCP toggles per chat | 2 separate top-bar dropdowns | Unified `Tools` popover inside `ChatComposer` (with active count indicator) |
| KB Grounding On/Off toggle | Always-visible green pill in composer | Inside `Tools` popover in `ChatComposer` (default On) |
| Image attach, `⌘V` paste, drag-and-drop, Thread Assets picker | 2 bordered pills (`Image`, `Assets`) + caption | Unified `+` attach button (`Upload image` + `Thread images`) + invisible `⌘V`/drop |
| Starter prompts (role-tailored) | 7 role filter pills + 4 heavy cards | 3–4 crisp 1-line chips auto-matched to user's role below centered composer |
| AI Image Generation cards (`Download PNG`, `Use in prompt`, `Copy URL`) | Heavy bordered cards | Cleaner media cards with compact hover/footer actions |
| Live HTML/CSS Artifact Canvas (versions, Preview/Code, PNG/HTML/Copy) | Split pane + top bar toggle | Preserved 100% (cleaner inline summary row & canvas footer) |
| Context Inspector (`KB`, `Assets`, `Skills`, `Team` + `⌘I`) | Right drawer (closed by default) | Stays closed by default; opens on `⌘I` or citation click; trimmed copy |
| Chat Sharing (4 scopes, link copy, slug reset, specific collaborators) & `/shared/[slug]` fork/collab | `ShareModal` + double-header shared page | Same `ShareModal` (tightened copy) + single-header shared page |
| Message actions (`Promote to KB`, `Save to Memory`, `Copy`) | 3 bordered pills on latest turn | Subtle ghost action icons/labels on hover; identical modals |
| KB CRUD, Split/Edit/Preview, Tags, Revisions + line diff + restore, Pending Review Queue (approve/reject) | `KnowledgeBaseWorkspace.tsx` | Identical features inside 56px header + compact properties row + `Pending` tab |
| KB ↔ Google Docs Import & Export | 2 header buttons | `Import` in KB header; `Export to Doc` in active document toolbar |
| Skills CRUD, split Markdown editor, template snippets, `.SKILL.md` export, Use in Chat | `SkillsStudioWorkspace.tsx` | Identical editor; calmer flat list + single Role dropdown on index |
| References quick-add (auto-detect URL/Doc/Drive/Note), full modal, filter, Chat, Promote to KB | `ReferencesPanel.tsx` | 1-line quick-add + `Type`/`Tag` dropdowns + flat rows with `•••` overflow |
| Memory Personal vs Workspace, categories, Pin/Unpin, Promote to Global | `MemoryPanel.tsx` | Flat rows with inline Pin icon toggle + `•••` overflow; identical modal |
| Google Workspace Docs, Sheets (table preview + A1 range + create), Slides (slide/notes preview + create), Sync All Linked Docs, Import to KB | `GoogleDriveTab.tsx` | Identical tabs & modals; cleaner 1-line connection bar & flat file rows |
| External MCP (Streamable HTTP / SSE / stdio, presets, SSRF-safe headers, Test + latency + discovered tools) | `ExternalMcpTab.tsx` | Flat expandable server rows; identical Add modal (de-jargoned labels) |
| Googly App MCP Server (endpoint, Antigravity/Claude/Cursor CLI & JSON configs, PAT create/revoke/scopes, 12-tool schema catalog) | `GooglyMcpTab.tsx` | Compact endpoint bar + 1-command Quick Connect (`Show JSON ▸`) + compact PAT rows + collapsed `Exposed tools (12) ▸` accordion |
| Team roster, role editing, Admin toggle, Invite link generator & list | `TeamPanel.tsx` | Clean flat member & invite rows; identical invite modal |
| Settings: Workspace Gemini key, Personal BYOK key, Test credential, Google OAuth2/Vertex config, Antigravity SDK toggle, Profile, Workspace Name, Health | `AiAuthPanel.tsx` + `WorkspaceGeneralPanel.tsx` | Clean 2-section AI Keys view + collapsed `Google OAuth & Vertex AI ▸` & `Antigravity SDK ▸` accordions + collapsed `System info ▸` |

---

## 5. Prioritized Implementation Plan

1. **P0 — Chat Workspace Calm Redesign** (`ChatWorkspace.tsx`, `ChatComposer.tsx`, `starters.ts`, `MessageItem.tsx`):
   - Centered empty state (1 greeting + centered composer + 3–4 1-line chips).
   - Move `Skills`, `MCP`, and `KB Grounding` into one `Tools` popover inside `ChatComposer`; merge `Image` + `Assets` into `+`.
   - Strip top bar to `Title` + `Model` + (`Canvas`) + (`Share`) + `Context`.
   - Remove per-turn model pills and helper captions.
2. **P0 — Calm Sidebar & Command Palette** (`AppShell.tsx`, `CommandPalette.tsx`):
   - Trim sidebar to 5–6 nav items, remove subtitles/section-label bloat, clean borderless user footer with popover, strip `CommandPalette` default subtitles and empty-state filter bar.
3. **P1 — Unified 56px Workspace Headers & Copy Slaughter**:
   - Apply the single-line `56px` header across `KnowledgeBaseWorkspace`, `SkillsStudioWorkspace`, `memory/page.tsx`, `integrations/page.tsx`, `settings/page.tsx` (and redirect `/references` & `/team`).
   - Execute all `DELETE` / `TIGHTEN` cuts from Section 1 across every file.
4. **P1 — Settings & Integrations Progressive Disclosure** (`AiAuthPanel.tsx`, `GooglyMcpTab.tsx`, `GoogleDriveTab.tsx`, `ExternalMcpTab.tsx`, `TeamPanel.tsx`):
   - Collapse `Google OAuth & Vertex AI`, `Antigravity SDK`, `JSON Config`, `Exposed MCP tools (12)`, `OAuth setup guide`, and `System info` into clean accordions.
   - Remove `Unlinked`, `Unpinned`, `Auth Encrypted`, `ID: ...`, and scope-pill clouds.
5. **P2 — Auth Surfaces & Flat-Row Polish** (`login/page.tsx`, `register/page.tsx`, `invite/[token]/page.tsx`, `shared/[slug]/page.tsx`, `SkillsStudioWorkspace.tsx`, `ReferencesPanel.tsx`, `MemoryPanel.tsx`):
   - Strip auth pages to pure centered forms; convert Skills/References/Memory to calm flat list rows with hover/overflow actions.
