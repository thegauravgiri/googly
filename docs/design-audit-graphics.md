# Googly Frontend Visual Design Audit (Graphics & Craft)

**Auditor:** Senior Graphics Designer
**Target:** `frontend/src` (Next.js 15 / Tailwind CSS v4)
**Reference System:** [DESIGN.md](../DESIGN.md) (`Operate` Mode)
**User Diagnosis:** *"I feel like the website design is very ai slopped. Too much congested. Too much unnecessary information. Should be simple, clean, neat."*

---

## 1. Executive Summary & Quantitative Evidence

The current frontend suffers from classic **AI-generated SaaS template bloat**: heavy zinc borders, nested bordered boxes, rainbow badge soup, tracked-out uppercase eyebrows, decorative icon boxes on every title, and verbose instructional copy stacked across multiple headers before the user ever reaches their content.

### Measured Violations Across `frontend/src`

| Anti-Pattern | Count in Codebase | Root Impact on User Perception |
|---|---|---|
| Hardcoded rainbow hex values (`#4285F4`, `#34A853`, `#FBBC04`, `#EA4335`, `#6366F1`) | **270** | Visual circus; primary actions, icons, and badges all scream at equal volume |
| `<Badge>`, `<RoleBadge>`, `<EvidenceBadge>` mounts | **92** | "Badge soup" — 2 to 5 pastel bordered pills on almost every row and card |
| Filled pastel pill token usages (`--*-pill-bg`) | **81** | Cluttered, noisy surfaces instead of quiet scannable text |
| Tracked ALL-CAPS micro-labels (`uppercase tracking-[0.05em/0.06em]`) | **30** | Repetitive template chrome above every list, dropdown, and drawer section |
| Appended arrow glyphs in UI copy (`→`, `↗`) | **19** | Recognizable generated-copy tell |
| Decorative boxed page-header icons (`h-8 w-8 rounded-[8px] border bg-subtle`) | **10+** | Wasted header width and visual noise on every workspace page and card |
| Multi-level nested bordered cards (`card inside card`) | **Every module** | Cramped, claustrophobic "boxes inside boxes" feel |

---

## 2. Foundation & Token Violations

### `frontend/src/app/globals.css`
- **Lines 13–15, 62–64 (Heavy Borders & Cold Zinc):** Uses `--border-default: #d4d4d8` and `--border-strong: #a1a1aa` on cards/inputs, creating harsh boxy outlines. Dark mode uses near-black `#09090b` with opaque `#222227` / `#2e2e36` borders instead of translucent hairlines.
  - **Fix:** Replace with Light `#FFFFFF` / `#F9F9FB` / `#F3F4F6` / `#E6E7EB` hairlines and Dark `#0E1014` / `#13161C` / `#191D25` / `rgba(255,255,255,0.08)` per `DESIGN.md §7`.
- **Lines 27–45, 70–88 (Rainbow Pill Token Engine):** Defines 15 CSS variables (`--blue-pill-*`, `--green-pill-*`, `--amber-pill-*`, `--red-pill-*`, `--indigo-pill-*`) that encourage filled pastel boxes everywhere.
  - **Fix:** Delete all 15 `*-pill-*` tokens. Replace with 4 dot-only status variables (`--status-success`, `--status-info`, `--status-warning`, `--status-danger`) plus `--danger-tint` strictly for error alerts.
- **Lines 98–99, 135–140 (Redundant Display Font):** Pairs `Plus Jakarta Sans` with `Inter`. At `14px–18px` app UI sizes, two near-identical geometric sans faces create subtle metric mismatch without clear contrast.
  - **Fix:** Remove `--font-display` / `Plus Jakarta Sans`. Use `Inter` across all UI/headings with crisp feature settings (`"cv02", "cv03", "cv04", "cv11"`) and `JetBrains Mono` strictly for code/IDs/URLs.
- **Lines 154–177 (Incomplete Browser Surface Theming):** Missing `::selection`, `caret-color`, `text-wrap: balance` on headings, `text-wrap: pretty` on `.googly-prose`, and dark-mode prose line-height/tracking compensation.
  - **Fix:** Add `::selection`, `caret-color: var(--accent)`, `h1, h2, h3 { text-wrap: balance; }`, and `.googly-prose p { text-wrap: pretty; }`.

### `frontend/src/app/layout.tsx`
- **Lines 2, 8–12, 52:** Loads `Plus_Jakarta_Sans` alongside `Inter` and `JetBrains_Mono`.
  - **Fix:** Drop `Plus_Jakarta_Sans`; load `Inter` (`weight: ["400", "500", "600"]`) and `JetBrains_Mono` (`weight: ["400", "500"]`) only.

### `frontend/src/lib/utils.ts`
- **Lines 44–102 (`COMMUNITY_ROLES`):** Assigns 6 different bright hex colors and rainbow `badgeVariant`s (`blue`, `indigo`, `red`, `amber`, `green`, `neutral`) to organizer squads, turning Team, Skills, Chat starters, and Sidebar into a rainbow.
  - **Fix:** Render community roles as quiet plain text (`12px text-[var(--ink-secondary)]`) or monochrome subtle tag without per-role rainbow backgrounds.

---

## 3. Core UI Primitives (`frontend/src/components/ui/*`)

### `frontend/src/components/ui/Badge.tsx`
- **Lines 7–134 (Root Cause of Badge Soup):** Default `Badge` renders a bordered, colored, rounded-full pill across 7 variants; `EvidenceBadge` and `RoleBadge` force filled pastel rectangles (`bg-[var(--green-pill-bg)]`, `bg-[var(--amber-pill-bg)]`, etc.) onto every row.
  - **Fix:** Replace with a quiet `StatusDot` component (`inline-flex items-center gap-1.5 text-[12px] text-[var(--ink-secondary)]` + `h-1.5 w-1.5 rounded-full`) with zero border and zero fill. Restrict pill-shaped `Badge` to a single muted monochrome `neutral` chip (`bg-[var(--bg-hover)] border-0`) used sparingly (max 1 per row).

### `frontend/src/components/ui/Button.tsx`
- **Lines 23–24, 31–32:** `primary` button is saturated `#4285F4` Google Blue with `shadow-[var(--shadow-xs)]`; `danger` is solid loud `#EA4335`. Every toolbar and card footer becomes a sea of bright blue buttons.
  - **Fix:** Change `primary` to monochrome charcoal (`bg-[var(--btn-primary-bg)] text-[var(--btn-primary-ink)] shadow-none`). Change `outline` to `border-[var(--border-hairline)] shadow-none`. Change `danger` to subtle red text/border (`text-[var(--status-danger)] border-[var(--danger-border)]`), reserving solid red only for final confirmation actions. Standardize radius to `rounded-[7px]`.

### `frontend/src/components/ui/Card.tsx`
- **Lines 10–12 (`Card`):** Uses heavy `border-[var(--border-default)]` + `shadow-[var(--shadow-xs)]`.
  - **Fix:** Flatten to `border border-[var(--border-hairline)] bg-[var(--bg-canvas)] shadow-none`, and audit callers so cards are only used for top-level grouped forms, never nested or repeated in grids.
- **Lines 74–76 (`CardFooter`):** Adds a separate gray tinted bottom strip (`bg-[var(--bg-sidebar)] border-t`) to every card, slicing cards into heavy visual compartments.
  - **Fix:** Keep card footer on the same surface with subtle top hairline or simple `pt-4` spacing.
- **Lines 97–118 (`EmptyState`):** Draws a dashed outer box + a bordered inner icon box (`h-10 w-10 rounded-[10px] border`).
  - **Fix:** Remove the dashed container and boxed icon wrapper. Render clean centered typography (`14px font-medium` title, `13px` muted 1-line guidance, 1 primary action) directly on `--bg-canvas` with `py-14`.
- **Lines 136–157 (`BrandMark`):** 4 saturated Google dots (`#4285F4`, `#EA4335`, `#FBBC04`, `#34A853`) in a 2×2 grid.
  - **Fix:** Replace with the minimal geometric SVG `BrandMark` defined in `DESIGN.md §3` (monochrome `currentColor` stroke + single `--accent` focal dot).

### `frontend/src/components/ui/Input.tsx`
- **Lines 39, 89, 139:** Heavy `border-[var(--border-default)]`, hardcoded `focus:border-[#4285F4]` and `border-[#EA4335]`.
  - **Fix:** Use `border-[var(--border-hairline)] hover:border-[var(--border-strong)] focus:border-[var(--accent)]` and `rounded-[7px]`.

### `frontend/src/components/ui/Tabs.tsx`
- **Lines 55–59, 93–99:** Tab count badges render inside rounded-full gray pills; active underline hardcodes `bg-[#4285F4]`.
  - **Fix:** Render tab counts as bare `text-[11.5px] tabular-nums text-[var(--ink-muted)]` beside the label; use `bg-[var(--ink-primary)]` (or `bg-[var(--accent)]`) for the `1.5px` active underline.

### `frontend/src/components/ui/Toast.tsx`
- **Lines 61–66, 79, 99:** Hardcoded 4 Google hex icon colors and `#4285F4` action links.
  - **Fix:** Bind icons to `--status-*` tokens, action link to `--accent`, and container to `--shadow-popover` with `--border-hairline`.

---

## 4. Application Shell & Navigation (`frontend/src/components/layout/*`)

### `frontend/src/components/layout/AppShell.tsx`
- **Lines 349–358 (Loud Blue `New Chat` Button):** Bright `#4285F4` full-width rectangle dominates the quiet sidebar.
  - **Fix:** Make `New Chat` a clean monochrome charcoal primary button (`bg-[var(--btn-primary-bg)]`) or a quiet full-width outline/ghost row with `+` icon and `⌘⇧O` muted hint.
- **Lines 360–371 (Boxed Search Input):** Heavy `border-[var(--border-default)]` white box sitting right below the blue CTA.
  - **Fix:** Flatten to `bg-[var(--bg-hover)] border-transparent hover:bg-[var(--bg-active)]` (Linear/Raycast style) with bare `⌘K` text on the right (no bordered `<kbd>` box).
- **Lines 381, 429, 470 (Uppercase Section Eyebrows):** `WORKSPACE`, `RECENT CHATS`, `SHARED TEAM CHATS` in tracked uppercase.
  - **Fix:** Change to quiet sentence-case `12px font-medium text-[var(--ink-muted)]` (`Workspace`, `Recent`, `Shared`), or omit `Workspace` altogether since primary nav is self-evident at the top.
- **Lines 398–418 (Blue Active Nav Pill + Amber Badge):** Active nav row uses `bg-[var(--blue-pill-bg)] text-[var(--blue-pill-ink)]` with `#4285F4` icon, and KB pending count uses a bordered amber pill.
  - **Fix:** Active nav item uses quiet `bg-[var(--bg-hover)] text-[var(--ink-primary)] font-medium` (no blue wash!). Pending KB count renders as plain `11.5px tabular-nums text-[var(--status-warning)]` (or a subtle `6px` amber dot + number).
- **Lines 486 (Hardcoded Blue Icon in Shared Chats):** `<Users className="text-[#4285F4]" />` adds noise to chat history.
  - **Fix:** Use `text-[var(--ink-muted)]` matching personal chat rows.
- **Lines 528–575 (Nested Bordered Profile Card in Sidebar Footer):** Wraps the user avatar, name, rainbow `<RoleBadge>`, and theme/logout buttons in a bordered white card (`rounded-[9px] border bg-[var(--bg-surface)]`) inside the already-bordered sidebar.
  - **Fix:** Remove the card border and background. Render a flat horizontal row directly on `--bg-sidebar` with a monochrome initials avatar (`bg-[var(--bg-active)] text-[var(--ink-primary)]`), user name, plain `11.5px text-[var(--ink-muted)]` role text (no `RoleBadge` pill!), and quiet ghost theme/sign-out icon buttons.
- **Line 588 (Sidebar Width):** `w-[264px]` feels slightly bulky.
  - **Fix:** Slim to `w-[240px]` expanded / `w-[52px]` collapsed.

### `frontend/src/components/layout/CommandPalette.tsx`
- **Lines 380–403 (Cluttered Scope Filter Pill Row):** 6 bordered monospace chips (`All`, `kb:`, `skill:`, `chat:`, `ref:`, `mem:`) with blue active fill clutter the palette header.
  - **Fix:** Replace with a subtle inline underline or text-only tab bar (`All`, `KB`, `Skills`, `Chats`, `References`, `Memory`) in `12px` text without borders on every chip.
- **Lines 421 (Uppercase Group Headers):** `QUICK ACTIONS`, `NAVIGATION`, `PREFERENCES`.
  - **Fix:** Sentence-case `12px font-medium text-[var(--ink-muted)]`.
- **Lines 440–442 (Boxed Icon Wrapper on Every Row):** `h-7 w-7 rounded-[7px] border bg-[var(--bg-surface)]` around every icon.
  - **Fix:** Render bare `16px` Lucide icons in `text-[var(--ink-muted)]`.
- **Lines 453–458 (Multi-Badge Rows):** Result rows show colored `EvidenceBadge`/`Badge` pills.
  - **Fix:** Replace with plain `12px text-[var(--ink-muted)]` right-aligned metadata (or a single quiet `StatusDot`).

---

## 5. Chat Workspace (`frontend/src/components/chat/*`)

### `frontend/src/components/chat/ChatWorkspace.tsx`
- **Lines 851–1239 (Overloaded 48px Top Bar):** Packs 8 elements simultaneously: Title, blue Share badge, Canvas button + blue `v1` pill, bordered mono Model dropdown with blue `Cpu` icon, Skills button + blue count pill, MCP button + green count pill, Share button, and Inspector toggle.
  - **Fix:**
    - Left: Thread title only (share state indicated by a quiet `12px` muted `Shared` label beside it, no blue badge).
    - Right: Compact borderless ghost selectors (`Model ▾`, `Skills`, `MCP` — when active, show a plain tabular count like `Skills 2` without colored fills or nested pills), `Share` ghost button, and `Inspector` icon button.
    - Move uppercase dropdown headers (`lines 957, 1034, 1126`) to sentence case and remove the legacy `gemini-2.5-*` footer lecture (`lines 998–1001`).
- **Lines 1269–1375 (Congested AI-Slop Empty State):**
  - Line 1272–1275: Rounded eyebrow pill (`Multimodal Creative & Knowledge Workspace · DevFest Nepal 2026`) with duplicate `BrandMark`.
  - Line 1276–1280: `26px` giant greeting headline.
  - Line 1281–1297: Long 3-line paragraph with inline green/blue/amber colored words lecturing users on `Published > Organizer-provided > Draft`.
  - Line 1300–1339: 7 rounded-full role-filter pills with colored dots (`Creative & Ops`, `Community Lead`, `Technical`, `Design & Editing`, `Media Squad`, `Partnership`).
  - Line 1342–1374: 2×2 grid of heavy bordered prompt cards where each card has **4 stacked text/badge layers** (Title + colored Badge with Sparkles icon + Subtitle + 2-line truncated raw prompt).
  - **Fix:** Center vertically inside `max-w-3xl`. Keep **only**:
    1. Clean `20px font-semibold` greeting (`What are we working on, Gaurav?`).
    2. Compact 2×2 (or 4-row) list of **single-line** starter prompts (`title` + muted `subtitle` only — drop the Badge, Sparkles icon, truncated prompt preview, eyebrow pill, evidence-priority paragraph, and 7 role-filter pills). Let the user's own role automatically curate the 4 starters by default, with a tiny quiet dropdown (`Showing: Technical ▾`) if they want to switch squads.
- **Lines 1146, 1429:** Remove appended `→` arrow glyphs from link copy.

### `frontend/src/components/chat/ChatComposer.tsx`
- **Lines 229, 236:** `max-w-[820px]` slightly exceeds `max-w-3xl` (`768px`).
  - **Fix:** Align composer and transcript strictly to `max-w-3xl` (`768px`).
- **Lines 276–322 (Nested Attachment Cards):** Attached image thumbnails are wrapped in shadowed bordered mini-cards (`rounded-[10px] border bg-[var(--bg-sidebar)] shadow-[var(--shadow-xs)]`) inside the composer box.
  - **Fix:** Render clean `48×48` rounded-md thumbnails with a subtle hover `×` corner button (Claude/ChatGPT style) — no nested card wrapper or metadata text block.
- **Lines 366–497 (Rainbow Toolbar Soup):** `Image` button (bordered + blue icon), `Assets` button (bordered + green icon + count pill), `KB: On` (full rounded-full green pill), muted instruction text, and bright blue `Send` button.
  - **Fix:** Replace all left controls with quiet borderless ghost icon/text buttons (`h-7 px-2 text-[12px] text-[var(--ink-secondary)] hover:bg-[var(--bg-hover)]`) in monochrome ink. Make `KB` a quiet toggle with a `6px` dot (`• KB`) instead of a green pill. Make `Send` a compact `h-7 w-7` monochrome charcoal icon button (`ArrowUp`). Shorten placeholder to `"Ask Googly anything, or paste an image..."`.
- **Line 409:** Remove uppercase `QUICK-ATTACH THREAD ASSETS` header in popover.

### `frontend/src/components/chat/MessageItem.tsx`
- **Lines 376–381 (User Bubble):** Bordered bubble + bright blue initials avatar circle + name/timestamp header on every turn.
  - **Fix:** Remove bubble border (`bg-[var(--bg-hover)] border-0 rounded-[14px] px-4 py-2.5`) and remove the avatar circle and redundant `"You · 10:14 PM"` header in private threads (keep sender name only in multi-user shared threads).
- **Lines 395–415 (Assistant Turn Chrome):** Boxed avatar (`h-7 w-7 rounded-[8px] border shadow-xs`), `Googly` title, bordered monospace model pill (`gemini-4-hydrogen`), and timestamp on every single message.
  - **Fix:** Bare `16px` `<BrandMark size="sm" />` aligned to the top-left of the message body. Show model name only on hover or inside the Inspector — don't stamp a bordered monospace badge on every message in the transcript.
- **Lines 481–485 (Bouncing Rainbow Dots):** 3 `animate-bounce` dots in blue, green, amber.
  - **Fix:** Replace with a single calm `6px` pulsing neutral dot (`bg-[var(--ink-muted)] animate-pulse`) + quiet `13px` stage text (`Thinking...`).
- **Lines 232–281 (`ArtifactSummaryCard`):** Blue-bordered card containing a `40×40` blue icon box, 2 badges (`v1` blue pill + `1080×1080` mono pill), muted subtitle, and 2 buttons.
  - **Fix:** Clean compact flat row (`border-[var(--border-hairline)] rounded-[9px] px-3.5 py-2.5`): bare `Layout` icon, title + plain muted `v1 · 1080×1080` text, and `Open` / `Export PNG` ghost/secondary buttons.
- **Lines 514–539 (Citation Pill Soup):** Bordered rounded-full pills with dot, mono `KB-1`, title, and `ArrowUpRight` icon.
  - **Fix:** Compact borderless chips (`bg-[var(--bg-hover)] hover:bg-[var(--bg-active)] rounded-[6px] px-2 py-0.5 text-[12px]`) with a `6px` evidence dot and document title.
- **Lines 552–599 (Heavy Bordered Action Bar):** 3 bordered button boxes with green/blue icons (`Promote to Global KB`, `Save to My Memory`, `Copy Markdown`) permanently visible on the latest turn.
  - **Fix:** Borderless `ghost` icon-plus-short-label buttons (`Copy`, `To KB`, `Remember`) in uniform `text-[var(--ink-muted)] hover:text-[var(--ink-primary)]` — zero borders, zero rainbow icon tints.

### `frontend/src/components/chat/ContextInspector.tsx`
- **Lines 147–176 (4 Tabs with Pill Counts):** Compact 340px drawer crams 4 tabs + 4 count pills across the top.
  - **Fix:** Use plain `12px` inline counts (`KB 3`, `Media 2`, `Skills`, `Team`) without pill backgrounds.
- **Lines 195, 256, 317, 398, 443, 481, 561 (7 Uppercase Micro-Headers):** Every section uses tracked uppercase labels.
  - **Fix:** Sentence-case `12px font-medium text-[var(--ink-muted)]`.
- **Lines 204–244, 276–308, 416–435, 460–473, 492–513, 523–614 (Nested Bordered Cards Inside Drawer):** Every citation, artifact, skill, memory, and participant is wrapped in its own bordered card inside the already-bordered side drawer.
  - **Fix:** Flatten all lists inside the drawer to `divide-y divide-[var(--border-hairline)]` rows directly on `--bg-sidebar` (or clean `py-2.5` vertical spacing). Replace `EvidenceBadge` and `RoleBadge` pills with quiet `StatusDot` and plain muted text.

### `frontend/src/components/chat/ToolCallAccordion.tsx`
- **Lines 52, 115–120, 145–165:** Bordered outer box + `Badge` pills per tool + 2 nested bordered cards (`INPUT`, `RESULT PREVIEW` in uppercase) when expanded.
  - **Fix:** Collapsed state renders as a single borderless inline disclosure line (`✓ Used 2 tools  340ms ▾` in `12.5px text-[var(--ink-secondary)]`). Expanded trace renders with a clean `border-l border-[var(--border-hairline)] pl-3.5` indentation — no outer box, no nested cards, sentence-case `Input` / `Output` labels.

### `frontend/src/components/chat/ArtifactCanvas.tsx`
- **Lines 180–303 (Double Stacked Header Toolbars):** A `48px` title bar (with blue Sparkles icon box + dimension pill) stacked directly above a second toolbar with boxed version switcher, boxed Preview/Code switcher, and 3 export buttons.
  - **Fix:** Consolidate into a single `48px` top bar: Title + muted `1080×1080` text on the left; inline `Preview / Code` toggle, version dropdown (if > 1 version), `Export PNG` primary button, `Copy` icon button, and `Close` on the right. Remove the floating bottom-right status pill (`lines 350–359`) and the decorative Sparkles icon box (`lines 182–184`).

### `frontend/src/components/chat/ShareModal.tsx`
- **Lines 217, 264, 303:** Uppercase micro-labels (`ACCESS SCOPE`, `SHAREABLE URL`, `INVITE SPECIFIC ORGANIZERS`).
- **Lines 232–248:** Active option has BOTH blue border + blue tint fill + blue icon + a redundant `<Badge variant="blue">Active</Badge>` pill.
- **Lines 352–399:** Nested bordered collaborator rows with `RoleBadge` AND permission `Badge` pills.
  - **Fix:** Sentence-case section labels; active mode shows a crisp monochrome border + simple check icon (no blue wash, no `Active` pill); collaborator list uses flat `divide-y` hairline rows with muted role text.

---

## 6. Auth & Public Shared Pages

### `frontend/src/app/login/page.tsx`
- **Lines 60–69 & 88–91 (Duplicate Brand Chrome + Eyebrow Pill):** Top bar shows `BrandMark + Googly · GDG Kathmandu`, then the card 80px below repeats `BrandMark` inside a rounded eyebrow pill (`Community AI Workspace`) right above `Sign in to Googly`.
- **Lines 86, 109, 119:** Heavy shadowed bordered card + decorative `Mail`/`Lock` icons inside already-labeled inputs + blue `Sign in` button with `ArrowRight`.
  - **Fix:** Place bare `<BrandMark size="lg" />` + `Sign in to Googly` (`20px font-semibold`) cleanly centered on `--bg-canvas` (`max-w-[360px]`) without a heavy shadowed box or eyebrow pill. Drop input `leftIcon`s and button `ArrowRight`. Use monochrome charcoal primary `Sign in` button. Keep theme toggle minimal in top-right corner.

### `frontend/src/app/register/page.tsx`
- **Lines 106–117 (Giant Blue System-Mechanics Banner):** A 6-line blue info box explains first-user admin bootstrapping inside the registration card, overwhelming the form.
  - **Fix:** Remove the blue banner. If needed, show a single quiet `12px text-[var(--ink-muted)]` line beneath the submit button (`First workspace account automatically receives Admin access.`). Match the clean frameless layout of `/login`.

### `frontend/src/app/invite/[token]/page.tsx`
- **Lines 147–150, 162–175:** Green eyebrow pill (`Verified Organizer Invitation`) + nested bordered metadata box containing `RoleBadge`.
  - **Fix:** Delete the eyebrow pill; fold assigned role and expiry into one clean subtitle sentence (`Invited by Gaurav as Technical · expires Dec 17`) under `Join GDG Kathmandu`.

### `frontend/src/app/shared/[slug]/page.tsx`
- **Lines 291–375:** Two stacked horizontal header bars (`56px` nav bar + `40px` mode banner with colored `Collaborate Mode` / `Public Link View` pill).
  - **Fix:** Merge into a single clean `52px` header (`BrandMark / Thread Title`, muted `Shared by Name · View only`, theme toggle, and monochrome `Fork` button).

---

## 7. Workspace Pages (`kb`, `skills`, `integrations`, `settings`, `memory`)

### `frontend/src/components/kb/KnowledgeBaseWorkspace.tsx`
- **Lines 601–1044 (5 Stacked Header / Banner Strips Above Content):**
  1. Top page header with decorative boxed `BookOpen` icon + 2-line subtitle + 3 action buttons (`Import Google Doc` blue icon, `Export to Doc` green icon, `New Document` blue button).
  2. Filter bar with search input + 4 bordered evidence pills + category select.
  3. Full-width amber Pending Review banner.
  4. Right-pane 3-row document metadata bar (Title + 2 pills + Edit/Split/Preview + History + Save + Delete; Category/Evidence/Slug/Google Doc pill; Tags + add tag + revision note).
  5. Draft Guardrail banner + uppercase `MARKDOWN SOURCE` sub-header bar.
  - **Fix:**
    - Consolidate the top header into a single `56px` row: `Knowledge Base` (`18px font-semibold`, NO icon box, NO subtitle) on left; `Import` (ghost/outline) and `New document` (monochrome primary) on right.
    - Move search + subtle filter dropdowns into the **left document list column** (`260px` wide) directly above the list, freeing the entire top of the screen!
    - Replace bordered doc cards (`lines 776–809`) with clean hairline list rows (`divide-y divide-[var(--border-hairline)]`, `px-3.5 py-2.5`): title + single `6px` evidence dot on line 1, muted category + relative time on line 2 (zero `EvidenceBadge` pills, zero `Pending` pills).
    - Simplify the right editor header to **one** row: editable title + `Preview / Edit` toggle + `History` icon + `Save` monochrome button + compact `⋯` (or `Details` popover) for Category, Evidence tag, Slug, Tags, Export to Doc, and Delete!
    - Delete the uppercase `MARKDOWN SOURCE` / `RENDERED PREVIEW` bars (`lines 1037, 1057`).

### `frontend/src/components/skills/SkillsStudioWorkspace.tsx`
- **Lines 521–603 (Header Clutter):** Boxed `Zap` icon + verbose subtitle + 8 bordered role filter buttons with rainbow dots.
  - **Fix:** Single `56px` header (`Skills` + compact search + single Role dropdown + `New skill` monochrome primary button). Remove Grid/List toggle and default to a clean hairline list view!
- **Lines 626–705 (AI-Slop 3-Column Card Grid):** Every card has a bordered icon box (`h-7 w-7`), title, mono slug pill, blue `Built-in` pill, 1–4 rainbow `RoleBadge` pills, gray `CardFooter`, `Edit SKILL.md` button, and bright blue `Use in New Chat →` button.
  - **Fix:** Replace the card grid with a crisp **hairline list** (`max-w-4xl mx-auto`, `divide-y divide-[var(--border-hairline)]`). Each row (`py-3.5`) displays:
    - Left: Skill name (`14px font-medium`) + muted `/slug` (`font-mono text-[12px] text-[var(--ink-muted)]`) + 1-line description (`13px text-[var(--ink-secondary)]`).
    - Right: Plain muted role label (no `RoleBadge` pills!) + hover-revealed `Edit`, `Export`, and `Use in chat` ghost/secondary buttons.
- **Lines 465, 485, 495 (Editor View):** Remove uppercase `SKILL.MD INSTRUCTIONS`, `LIVE RENDERED PREVIEW`, and `YAML FRONTMATTER SUMMARY` labels; flatten frontmatter preview into clean monospace metadata.

### `frontend/src/app/(workspace)/integrations/page.tsx` & `components/integrations/*`
- **`integrations/page.tsx` (Lines 41–54):** Decorative boxed `Plug` icon + 2-line verbose technical subtitle.
  - **Fix:** Clean `Integrations` (`18px font-semibold`) + hairline underline tabs (`Google Workspace`, `External MCP`, `App MCP`) with zero tab icons and zero subtitle.
- **`GoogleDriveTab.tsx` (Lines 630–682, 812–838):** Boxed `HardDrive` icon + 6 rainbow badges (`Connected` green, `Docs` blue, `Sheets` green, `Slides` amber, `Drive` indigo, `Vertex AI` blue) + colored tab icons (`blue`, `green`, `amber`).
  - **Fix:** Flatten the connection status into a single hairline header row (`Google Workspace` + `StatusDot` `Connected · user@gmail.com` + `Refresh / Reconnect / Disconnect` ghost buttons). Remove the 5 scope pills (show a subtle inline warning only if scopes are missing). Make `Docs / Sheets / Slides` tabs monochrome.
- **`ExternalMcpTab.tsx` (Lines 228–246, 277–374):** Bordered security disclaimer banner at top + every MCP server in a shadowed `<Card>` with boxed icon + **3 badges** (`connected`, `streamable_http`, `Auth Encrypted`) + colored icon buttons.
  - **Fix:** Remove the top disclaimer box. Render servers as clean `divide-y` hairline rows: Server name + `StatusDot` + muted endpoint URL + tool count on left; hover/inline `Test`, `Enable/Disable`, `Delete` on right.
- **`GooglyMcpTab.tsx` (Lines 271–599):** 3-level nested borders (outer `<Card>` → bordered PAT card → bordered scope chips; outer `<Card>` → uppercase `CLI QUICK-ADD COMMAND` / `JSON CONFIG` → bordered `<pre>` boxes) + 12 tool rows each carrying **2 colored badges** (`Read`/`Write` + `scope`).
  - **Fix:**
    - Replace the top Endpoint `<Card>` with a single clean inline strip: `Endpoint` + copyable mono URL + `StatusDot` (`Live`).
    - Render Personal Access Tokens as flat `divide-y` rows (Token name, masked prefix, last used, plain text scope count like `9 scopes`, `Revoke` link) — NO nested cards, NO 9 tiny bordered scope boxes per token.
    - Render the 12 MCP tools as a clean hairline table: `tool_name` (mono) | concise description | muted `read` / `write` text (`kb:read`) — zero pills.

### `frontend/src/app/(workspace)/settings/page.tsx` & `components/settings/*`
- **`settings/page.tsx` (Lines 22–39):** Decorative boxed `Users`/`Settings` icon + 2-line subtitle + icons inside every underline tab.
  - **Fix:** Clean `Settings` (`18px font-semibold`) + plain text underline tabs (`Team`, `AI & Auth`, `General`).
- **`AiAuthPanel.tsx` (Lines 312–766 — Highest Nested-Card Density in the App):**
  - Lines 312–363: Bordered card with uppercase `ACTIVE AI CREDENTIAL RESOLUTION ORDER` + 4 pill chain separated by `→` arrows + `Active:` badge + `Test` button.
  - Lines 388–585: Two side-by-side `<Card>`s each containing inner bordered status boxes (`lines 407, 511`), an amber model-policy alert box (`lines 444–457`), a bordered checkbox box (`line 531`), and tinted gray `CardFooter`s.
  - Lines 687–765: Outer Antigravity `<Card>` → two inner bordered sub-cards (`lines 720, 735`) → inner bordered `pip install` command box (`line 743`) = **3 levels of nested borders**.
  - **Fix:** Convert `AiAuthPanel` into a clean **single-column (`max-w-3xl`) stacked settings layout** separated by `1px` hairline horizontal dividers (`divide-y divide-[var(--border-hairline)]`, Stripe/Linear Settings pattern):
    1. **Active Provider Summary:** 1 quiet inline row (`Active credential: Workspace Key` + `StatusDot` + `Test connection` secondary button). Drop the 4-pill arrow diagram.
    2. **Workspace Gemini Key & Default Model:** Clean 2-column label-left / control-right form rows. Drop the amber policy box (the model dropdown already enforces allowed models!).
    3. **Personal API Key (BYOK) & Vertex OAuth:** Flat form rows + plain checkbox (no inner bordered box).
    4. **Google OAuth2 & Vertex Config:** Flat 2-column form grid.
    5. **Local Harness (Antigravity / MCP):** Simple 2-line text section with a clean copyable command and a plain text link `Configure App MCP`.
- **`TeamPanel.tsx` (Lines 223–422):** Member rows display 3 stacked badges (`You`, `Admin`, rainbow `RoleBadge`), middot chains (`email · Key · Google Connected`), plus an always-visible bordered `<select>` + button on every row.
  - **Fix:** Clean hairline directory table (`Name & Email` | `Role` | `Access` | `Actions`). Keep role as a clean borderless-until-hover select for admins (plain text for non-admins), show `Admin` as quiet muted text, and remove `RoleBadge` pills.
- **`WorkspaceGeneralPanel.tsx` (Lines 106–249):** Two `<Card>`s with gray footers and a nested bordered `Backend Diagnostics` box (`line 209`).
  - **Fix:** Single-column hairline settings sections (`Profile`, `Workspace`, `System Info` as a 3-row key/value list — no nested box).

### `frontend/src/app/(workspace)/memory/page.tsx` & `components/memory/*`
- **`memory/page.tsx` (Lines 21–38):** Decorative boxed icon + 2-line subtitle.
  - **Fix:** Clean `Memory` (`18px font-semibold`) + plain underline tabs (`References`, `Memory`).
- **`ReferencesPanel.tsx` (Lines 332–593):** Bordered quick-add card with uppercase label (`QUICK ADD REFERENCE...`), 6 bordered type filter buttons, and list rows with boxed icon (`h-8 w-8 border`) + colored `Badge` (`Web URL`/`Google Doc`/`Note`) + green `In Global KB ↗` pill + bordered `#tag` chips + 5 action buttons per row.
  - **Fix:** Single-line borderless-feeling quick-add input at top (`Paste URL or note, press Enter to save`) + clean hairline list rows: bare `16px` icon, linked title, muted hostname/snippet, plain `#tag` text, and hover-revealed actions (`Chat`, `Promote`, `Edit`, `Delete`).
- **`MemoryPanel.tsx` (Lines 258–498):** Segmented tabs + bordered callout box + 5 filter buttons + individual bordered shadowed cards for every single memory item (`lines 401–497`), each stamped with **2 colored badges** (`Guardrail` red pill + `Pinned in AI Prompt` blue pill) and 4 action buttons.
  - **Fix:** Remove the scope callout box (`lines 301–319`) and individual item cards. Render memories as clean `divide-y divide-[var(--border-hairline)]` hairline rows: memory statement (`14px`) on top, quiet `12px` metadata line below (`StatusDot` category + subtle `Pin` icon if pinned + timestamp), and hover-revealed `Pin / Edit / Delete` ghost controls on the right.

---

## 8. Prioritized Implementation Roadmap

Execute in four clean passes so visual harmony lands globally before screen-level refinements:

1. **Pass 1 — Tokens, Typography & Core Primitives (Highest Leverage)**
   - Update `globals.css` and `layout.tsx` (new `#FFFFFF`/`#F9F9FB`/`#E6E7EB` & `#0E1014`/`#13161C` tokens, drop `Plus Jakarta Sans`, remove all 15 `*-pill-*` variables, add browser surface theming).
   - Refactor `Button.tsx` (monochrome charcoal primary), `Badge.tsx` (introduce quiet `StatusDot`, deprecate rainbow variants), `Card.tsx` (minimal SVG `BrandMark`, flat `Card`, frameless `EmptyState`), `Input.tsx`, `Tabs.tsx`, and `Toast.tsx`.
2. **Pass 2 — Global Shell, Auth & Command Palette**
   - Clean `AppShell.tsx` (240px rail, flat search trigger, monochrome active nav, flat footer without profile card/role pill).
   - Clean `CommandPalette.tsx`, `login/page.tsx`, `register/page.tsx`, `invite/[token]/page.tsx`, and `shared/[slug]/page.tsx`.
3. **Pass 3 — Chat Workspace (Primary Surface)**
   - Redesign `ChatWorkspace.tsx` empty state & top bar, `ChatComposer.tsx`, `MessageItem.tsx`, `ToolCallAccordion.tsx`, `ContextInspector.tsx`, `ArtifactCanvas.tsx`, and `ShareModal.tsx`.
4. **Pass 4 — Operational Modules (Hairline List & Flat Settings Migration)**
   - Simplify `KnowledgeBaseWorkspace.tsx` (collapse 5 header bars → 1, move filters into left rail, hairline doc rows).
   - Convert `SkillsStudioWorkspace.tsx`, `ReferencesPanel.tsx`, and `MemoryPanel.tsx` from card/badge soup to clean hairline lists.
   - Convert `AiAuthPanel.tsx`, `TeamPanel.tsx`, `WorkspaceGeneralPanel.tsx`, and `integrations/*` to flat single-column hairline sections with zero nested cards.
