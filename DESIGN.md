# Googly Design System (`DESIGN.md`)

> **Mode:** `Operate` — A calm, high-craft operational workspace for GDG Kathmandu organizers.
> **North Star:** Linear's quiet precision, Vercel's monochrome clarity, Stripe's typographic discipline, and Apple's surface restraint.
> **Core Rule:** The interface disappears into the task. Every border, badge, icon, and pixel of color must earn its place with functional information.

---

## 1. Visual Philosophy

Googly is a daily operational tool (Chat, Knowledge Base, Skills, Memory, Integrations, Settings), not a marketing landing page or a template dashboard.

1. **Monochrome chrome, surgical accent.** Neutral surfaces and dark charcoal ink carry 95% of the interface. Color is scarce, so when it appears, it immediately signals focus, state, or action.
2. **Proximity over boxes.** Group related items with spacing (`gap`, whitespace) and `1px` hairline dividers (`divide-y`) before reaching for a container border. Never put a bordered card inside another bordered card.
3. **Typography carries hierarchy.** Use weight (`400` / `500` / `600`), size, and ink contrast (`primary` / `secondary` / `muted`) instead of uppercase eyebrows, colored pills, or icon boxes.
4. **Progressive disclosure.** Show the primary information cleanly at rest; reveal secondary actions (copy, edit, delete, promote) on row hover or keyboard focus, and keep inspectors/configs tucked away until requested.
5. **The Chanel Rule.** Before shipping any screen, inspect it and remove one decorative layer (a wrapper box, a redundant subtitle, a secondary badge, or an unnecessary icon).

---

## 2. Surface & Color Architecture

### 2.1 Semantic Color Tokens

#### Light Mode (Default — Crisp Architectural Paper)

| Token | Value | Role |
|---|---|---|
| `--bg-canvas` | `#FFFFFF` | Primary page canvas, chat stage, document reading/editing surface |
| `--bg-sidebar` | `#F9F9FB` | Quiet navigation rail, secondary side panels, inspector surface |
| `--bg-surface` | `#FFFFFF` | Elevated overlays (modals, popovers, command palette) and inputs |
| `--bg-hover` | `#F3F4F6` | Subtle row hover, active nav item fill, user chat message fill, code blocks |
| `--bg-active` | `#EAECEF` | Pressed state or active segmented control background |
| `--border-hairline` | `#E6E7EB` | Default `1px` structural divider (sidebar edge, header rule, list rows, inputs) |
| `--border-strong` | `#D1D5DB` | Input hover border, floating modal/popover outline |
| `--ink-primary` | `#111318` | Headings, body copy, primary controls, active labels (18.6:1 on `#FFFFFF`) |
| `--ink-secondary` | `#5F6572` | Supporting descriptions, inactive nav items, table metadata (5.9:1 on `#FFFFFF`) |
| `--ink-muted` | `#8C92A0` | Timestamps, placeholders, disabled text, keyboard shortcut hints (3.2:1 — never use for critical body copy; use `--ink-secondary` for WCAG AA ≥ 4.5:1) |

#### Dark Mode (Deep Quiet Obsidian)

| Token | Value | Role |
|---|---|---|
| `--bg-canvas` | `#0E1014` | Deep quiet obsidian canvas |
| `--bg-sidebar` | `#13161C` | Slightly elevated sidebar and drawer chrome |
| `--bg-surface` | `#161A22` | Floating surfaces (modals, popovers, command palette) and inputs |
| `--bg-hover` | `#191D25` | Subtle row hover, active nav fill, user message fill, code blocks |
| `--bg-active` | `#222733` | Pressed state or active segmented tab |
| `--border-hairline` | `rgba(255, 255, 255, 0.08)` | Default `1px` hairline structural divider |
| `--border-strong` | `rgba(255, 255, 255, 0.15)` | Input hover border, floating overlay outline |
| `--ink-primary` | `#F2F4F8` | Primary headings, body copy, active items (17.2:1 on `#0E1014`) |
| `--ink-secondary` | `#949BA8` | Supporting text, inactive nav items, metadata (6.8:1 on `#0E1014`) |
| `--ink-muted` | `#666E7D` | Placeholders, timestamps, shortcut hints |

### 2.2 Color Restraint & Accent Budget (The 95 / 4 / 1 Rule)

| Role | Light Value | Dark Value | Strict Permitted Usage |
|---|---|---|---|
| **Primary Chrome CTA** | `#111318` (ink `#FFFFFF`) | `#F2F4F8` (ink `#0E1014`) | Primary buttons (`New Chat`, `Save`, `Send`, `Sign in`), active segmented control |
| **Single Refined Accent** | `#1A73E8` (hover `#1557B0`) | `#60A5FA` (hover `#93C5FD`) | Keyboard `:focus-visible` ring, inline prose/text links, active tab underline, text selection/caret, single dot in Googly Brand Mark |
| **Semantic: Success / Published** | `#16A34A` | `#4ADE80` | `6px` status dot or icon tint only (`Published`, `Connected`, toast check) |
| **Semantic: Info / Organizer** | `#1A73E8` | `#60A5FA` | `6px` status dot or icon tint only (`Organizer-provided`, active sync) |
| **Semantic: Warning / Draft** | `#D97706` | `#FBBF24` | `6px` status dot or inline text (`Draft`, `Pending review`) |
| **Semantic: Danger / Error** | `#DC2626` | `#F87171` | Destructive action hover/confirmation, form validation errors, inline error alert (`rgba(220,38,38,0.06)` bg + `rgba(220,38,38,0.2)` border) |

> **Deprecated Tokens (Remove Completely):** Delete `--blue-pill-bg`, `--green-pill-bg`, `--amber-pill-bg`, `--red-pill-bg`, `--indigo-pill-bg`, and all `*-pill-border` / `*-pill-ink` variables. Never paint filled pastel rectangles behind tags, roles, nav items, or status labels.

### 2.3 Elevation & Shadow Scale

Default surfaces are **completely flat** (`shadow-none`). Depth is reserved exclusively for floating layers that sit above the page canvas.

| Layer | Light Shadow | Dark Shadow | Usage |
|---|---|---|---|
| Flat (Default) | `none` | `none` | Cards, rows, buttons, inputs, sidebar, inspector |
| `--shadow-popover` | `0 4px 16px -2px rgba(17, 19, 24, 0.08), 0 0 0 1px #E6E7EB` | `0 8px 24px -4px rgba(0, 0, 0, 0.45), 0 0 0 1px rgba(255, 255, 255, 0.10)` | Dropdown menus, tooltips, toasts |
| `--shadow-modal` | `0 20px 48px -12px rgba(17, 19, 24, 0.16), 0 0 0 1px #D1D5DB` | `0 24px 56px -12px rgba(0, 0, 0, 0.65), 0 0 0 1px rgba(255, 255, 255, 0.12)` | Modals, Command Palette (`⌘K`) |

---

## 3. Brand Mark Specification

Replace the 4-colored-dot rainbow cluster with a single, architectural geometric mark: an open precision `G` aperture constructed on a `24×24` grid with a `2px` stroke in `--ink-primary` and one `3.5px` accent focal dot in `#1A73E8` (`#60A5FA` dark).

- **Tone:** Quiet, technical, unmistakably GDG/Google-adjacent without loud four-color clutter.
- **Sizes:** `16px` (`sm` — chat turns, mobile), `20px` (`md` — sidebar header, login), `28px` (`lg` — standalone auth mark).
- **Container Rule:** Render the mark bare on the surface — NEVER wrap it in a bordered rounded square box.

```tsx
export function BrandMark({
  size = "md",
  className,
}: {
  size?: "sm" | "md" | "lg";
  className?: string;
}) {
  const px = size === "sm" ? 16 : size === "lg" ? 28 : 20;
  return (
    <svg
      width={px}
      height={px}
      viewBox="0 0 24 24"
      fill="none"
      aria-hidden="true"
      className={cn("shrink-0", className)}
    >
      <path
        d="M18.36 6.64A8.5 8.5 0 1 0 20.5 12h-6.5"
        stroke="currentColor"
        strokeWidth="2.1"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <circle cx="19" cy="6" r="2.2" fill="var(--accent)" />
    </svg>
  );
}
```

---

## 4. Typography & Spacing Rhythm

### 4.1 Font Pairing

Load **two** families only (drop `Plus Jakarta Sans` — pairing two near-identical geometric sans faces adds weight and creates subtle metric drift without adding contrast):

1. **Primary UI & Prose (`--font-sans`):** `Inter` (loaded via `next/font/google`, weights `400`, `500`, `600`; enable `font-feature-settings: "cv02", "cv03", "cv04", "cv11"` for crisp tabular clarity and distinguishable numerals).
2. **Code, IDs & Paths (`--font-mono`):** `JetBrains Mono` (weights `400`, `500`; `font-variant-ligatures: none`). Strictly restricted to code blocks, markdown source, API keys, endpoints, slugs, and `kbd` shortcuts — NEVER used as a decorative "tech" font for headings or regular UI labels.

### 4.2 Strict Type Scale

| Role | Size | Weight | Line Height | Tracking | Color | Rules |
|---|---|---|---|---|---|---|
| **Page Title (`H1`)** | `18px–20px` | `600` | `1.3` | `-0.02em` | `--ink-primary` | `text-wrap: balance`. Never larger than `20px` inside workspace chrome (`22px` max on Auth page). |
| **Section Heading (`H2`)** | `14px–15px` | `600` | `1.35` | `-0.015em` | `--ink-primary` | Sentence case only. More space above (`24px–32px`) than below (`8px–12px`). |
| **Row / Item Title (`H3`)** | `14px` | `500` | `1.4` | `-0.01em` | `--ink-primary` | Single-line `truncate` in lists. |
| **Body & Chat Prose** | `14px` | `400` | `1.6` (dark: `1.65`) | `0` (dark: `0.005em`) | `--ink-primary` | `text-wrap: pretty`. Keep prose measure within `65ch–72ch` (`max-w-3xl`). |
| **UI Control / Nav** | `13px` | `500` | `1.35` | `0` | `--ink-primary` / `--ink-secondary` | Buttons, nav links, tabs, form labels. |
| **Metadata / Table Head** | `12px` | `400` / `500` | `1.4` | `0` | `--ink-secondary` / `--ink-muted` | Sentence case! Apply `tabular-nums` to all dates, counts, versions, latency, and dimensions. |
| **Code / Inline Mono** | `12.5px` | `400` | `1.55` | `0` | `--ink-primary` | `JetBrains Mono`, subtle fill `--bg-hover`, no border on inline code. |

### 4.3 Spatial Architecture & Rhythm

- **Base Grid:** `4px` (`0.25rem`). All spacing steps are multiples of `4px` (`4, 8, 12, 16, 20, 24, 32, 48`).
- **Page Padding:** `24px` (`px-6 py-6`) on standard viewports; `32px` (`px-8 py-8`) on wide viewports (`lg:`).
- **Content Max-Widths:**
  - Chat conversation & composer: `max-w-3xl` (`768px`) centered.
  - Settings, Memory, References, Integrations: `max-w-4xl` (`896px`) or `max-w-5xl` (`1024px`) centered with generous margins.
  - Knowledge Base / Skills reading prose: `max-w-[68ch]`.
- **Navigation Rail (Sidebar):** `240px` expanded / `52px` collapsed. Single `1px` `--border-hairline` on the right edge.
- **Top Page Header:** Single clean row (`56px` height) containing Page `H1` on the left and at most `1–2` actions on the right. If tabs exist, place a single hairline underline tab bar directly below. Zero decorative icon boxes, zero 2-line marketing descriptions.

```
┌───────────────┬──────────────────────────────────────────────────────────┐
│ Googly   [◧]  │  Page Title                                [Primary CTA] │  ← 56px single row
│               ├──────────────────────────────────────────────────────────┤
│ [+ New Chat]  │  Tab A    Tab B    Tab C                                 │  ← optional hairline tabs
│ [Search  ⌘K]  ├──────────────────────────────────────────────────────────┤
│               │                                                          │
│ Chat          │     max-w-3xl / max-w-4xl centered workspace             │
│ Knowledge     │     px-6 py-6 (lg: px-8 py-8)                            │
│ Skills        │                                                          │
│ Memory        │     Clean 1px hairline list rows (divide-y)              │
│ Integrations  │     ──────────────────────────────────────────────────   │
│ Settings      │     Row title                           · Status   2h    │
│               │     ──────────────────────────────────────────────────   │
│ Recent        │     Row title                           · Status   1d    │
│  Thread 1     │     ──────────────────────────────────────────────────   │
│  Thread 2     │                                                          │
│               │                                                          │
│ [G] Name  ☾ ↪ │                                                          │  ← flat footer, no box
└───────────────┴──────────────────────────────────────────────────────────┘
```

---

## 5. Component Blueprints

### 5.1 Buttons

| Variant | Light | Dark | Usage |
|---|---|---|---|
| `primary` | `bg-[#111318] text-white hover:bg-[#232730]` | `bg-[#F2F4F8] text-[#0E1014] hover:bg-white` | Single primary action per view (`Save`, `Send`, `New Document`, `Sign in`) |
| `secondary` | `bg-[#F3F4F6] text-[#111318] hover:bg-[#EAECEF]` | `bg-[#191D25] text-[#F2F4F8] hover:bg-[#222733]` | Supporting actions (`Export`, `Test Connection`) |
| `outline` | `bg-transparent border border-[#E6E7EB] text-[#111318] hover:bg-[#F3F4F6]` | `bg-transparent border border-white/10 text-[#F2F4F8] hover:bg-[#191D25]` | Toolbar selectors, secondary modal actions |
| `ghost` | `bg-transparent text-[#5F6572] hover:bg-[#F3F4F6] hover:text-[#111318]` | `bg-transparent text-[#949BA8] hover:bg-[#191D25] hover:text-[#F2F4F8]` | Row hover actions, icon buttons, dismiss/cancel |
| `danger` | `bg-transparent border border-[#DC2626]/25 text-[#DC2626] hover:bg-[#DC2626]/8` | `bg-transparent border border-[#F87171]/25 text-[#F87171] hover:bg-[#F87171]/10` | Destructive actions (`Delete`, `Revoke`, `Disconnect`); filled `#DC2626` only inside final confirmation dialog |

- **Geometry:** `rounded-[7px]`, `h-8` (`32px`) standard toolbar/inline, `h-9` (`36px`) forms/modals, `shadow-none`.
- **Icons inside buttons:** Always monochrome (`currentColor` or `--ink-muted`) — never tint individual button icons with rainbow Google colors (`text-[#34A853]`, `text-[#4285F4]`).

### 5.2 Status & Metadata Indicators (Replacing Badge Soup)

Replace bordered rainbow `<Badge>` pills with a quiet **`StatusDot`** primitive:

```tsx
// Quiet metadata indicator: 6px dot + 12px secondary text. Zero border, zero background fill.
<span className="inline-flex items-center gap-1.5 text-[12px] text-[var(--ink-secondary)]">
  <span className="h-1.5 w-1.5 rounded-full bg-[#16A34A]" />
  Published
</span>
```

- **Max Indicator Budget:** **Maximum 1 status indicator per list row.** Secondary attributes (category, role, timestamp, version) render as plain `12px` `--ink-muted` text separated by `12px` (`gap-3`) spacing — NOT middot chains (`A · B · C`) and NOT stacked pills.
- **Monospace Tokens (slugs/versions):** Render inline as plain `font-mono text-[12px] text-[var(--ink-muted)]` without pill borders.

### 5.3 Lists vs. Cards

- **Default to Hairline Lists:** Knowledge Base docs, Skills, References, Memories, Team members, Invites, MCP servers, and Exposed Tools MUST render as clean horizontal rows separated by `divide-y divide-[var(--border-hairline)]` directly on `--bg-canvas` (or inside one flat `border rounded-[10px]` group container when paired with a section header).
- **Zero Nested Cards:** If a section already has a border (e.g., Settings card or Context Inspector drawer), child items inside it MUST use `divide-y` hairlines or whitespace — NEVER inner `border rounded-[8px]` boxes.
- **Row Anatomy:**
  - Left: Primary title (`14px font-medium`) + optional single-line muted description (`13px text-[var(--ink-secondary)]`).
  - Right: At most 1 quiet status dot + tabular timestamp/count (`12px text-[var(--ink-muted)]`) + subtle action controls revealed on hover/focus (`opacity-0 group-hover:opacity-100 focus-within:opacity-100`).

### 5.4 Inputs, Selects & Search

- `h-9` (`36px`) in forms, `h-8` (`32px`) in filter toolbars.
- `rounded-[7px] border border-[var(--border-hairline)] bg-[var(--bg-surface)] px-3 text-[13px]`.
- Hover: `border-[var(--border-strong)]`. Focus: `border-[var(--accent)]` with crisp `2px` focus ring (`rgba(26,115,232,0.18)`).
- Labels: `13px font-medium text-[var(--ink-primary)]` in sentence case. No icons crammed inside every standard form input (`Mail`, `Lock`, `User` leftIcons are unnecessary noise on labeled fields; keep `Search` icon only on search fields).

### 5.5 Chat Canvas & Composer

- **Top Thread Bar (`48px`):** Editable thread title on the left. Right side shows only: compact Model picker (plain ghost button, no heavy border box), subtle `Skills` / `Tools` trigger (single count number when > 0, no colored pill), `Share`, and `Inspector` icon toggle.
- **Empty State:** Centered vertically inside `max-w-3xl`. Simple greeting (`20px font-semibold`), clean composer immediately visible, and **3–4 single-line suggested prompt buttons** below (quiet `border-[var(--border-hairline)]` chips/rows — NO eyebrow pill, NO 4-color policy lecture, NO 7 role-filter tabs, NO 4-layer prompt cards).
- **Messages (`max-w-3xl mx-auto`):**
  - **User turn:** Right-aligned subtle fill (`bg-[var(--bg-hover)]`, `rounded-[14px]`, NO border, NO avatar circle, NO redundant name/timestamp header unless in a multi-user shared thread).
  - **Assistant turn:** Full-width clean editorial prose (`14px leading-[1.65]`) starting flush-left with a bare `16px` `<BrandMark size="sm" />` beside the first line (NO bordered avatar box, NO bordered mono model pill on every single message).
  - **Tool calls:** Single collapsible muted status line (`Used 2 tools · 340ms ▾`) — expands inline with a hairline left border (`border-l`), not a boxed card stack.
  - **Citations:** Quiet inline superscript/chip references (`[1] Venue Schedule`) in muted neutral style (`bg-[var(--bg-hover)]`, no border, subtle 6px evidence dot).
  - **Message actions:** Minimal ghost icon/text row (`Copy`, `Save to KB`, `Save to Memory`) hidden until message hover/focus (and visible in muted text on the latest turn without bordered pill wrappers).
- **Composer (`max-w-3xl mx-auto`):** Single flat `rounded-[12px] border border-[var(--border-hairline)] bg-[var(--bg-surface)]` with `focus-within:border-[var(--border-strong)]`. Bottom bar uses monochrome ghost icon buttons (`Attach image`, `Thread assets`, quiet `KB` toggle text/dot) and a single crisp monochrome `Send` icon/button on the right.

### 5.6 Browser Surfaces & Motion

- **Selection:** `::selection { background: rgba(26, 115, 232, 0.16); color: inherit; }`
- **Caret:** `caret-color: var(--accent);`
- **Focus Ring:** `:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }`
- **Scrollbars:** `6px` ultra-subtle thumb (`rgba(17,19,24,0.14)` light / `rgba(255,255,255,0.14)` dark), transparent track.
- **Motion:** Functional state transitions only (`120ms–160ms cubic-bezier(0.16, 1, 0.3, 1)`). Zero decorative bounce animations (`animate-bounce` rainbow loading dots banned — replace with a single calm pulsing opacity dot or subtle text shimmer). Strictly honor `@media (prefers-reduced-motion: reduce)`.

---

## 6. Strict Anti-Slop Visual Laws

Every PR touching `frontend/src` MUST pass all 10 laws:

| # | Banned Pattern (AI Slop) | Required Replacement |
|---|---|---|
| 1 | **Nested bordered cards** (`border rounded` inside `border rounded`) | Flat `divide-y divide-[var(--border-hairline)]` hairline rows or whitespace grouping |
| 2 | **All-caps micro-eyebrows** (`text-[11px] uppercase tracking-[0.06em]`) | Sentence-case `12px font-medium text-[var(--ink-muted)]` or delete entirely and let the heading speak |
| 3 | **Decorative icon boxes** (`h-8 w-8 rounded-[8px] border bg-subtle text-[#4285F4]` beside headings) | Bare heading text; use icons only for nav items, compact buttons, or distinct list item types (`16px`, `--ink-muted`) |
| 4 | **Badge / pill soup** (2–5 colored rounded-full pills per row/card) | Max **1** quiet `6px` status dot + `12px` text per row; render slugs/counts/roles as muted plain text |
| 5 | **Rainbow chrome** (hardcoded `#4285F4`, `#34A853`, `#FBBC04`, `#EA4335`, `#6366F1` on buttons/icons/tabs) | Monochrome charcoal chrome (`#111318` / `#F2F4F8`) + single `#1A73E8` (`#60A5FA` dark) accent strictly for focus/links |
| 6 | **SaaS equal-card grids** (3-column grids of identical icon + title + badges + gray footer cards) | Scannable hairline list rows with generous row height (`52px–64px`) and hover-revealed actions |
| 7 | **Stacked header congestion** (3–5 stacked toolbars/banners above workspace content) | Single `56px` page header + optional inline filter row; move secondary metadata into a compact popover or inspector |
| 8 | **Appended arrow glyphs in copy** (`Open in KB →`, `In Global KB ↗`) | Clean verb labels (`Open in KB`, `Settings`) or a `14px` Lucide icon when opening externally |
| 9 | **Middot chains & system jargon** (`A · B · C` metadata soup, explanatory boxes about DB/bootstrap internals) | Scannable `gap-3` columns and concise human copy (max 1 short sentence if a helper hint is truly required) |
| 10 | **Decorative emojis / bouncing rainbow dots** | Consistent `1.5px`-stroke Lucide icons and calm single-tone subtle pulse indicators |

---

## 7. Ready-to-Use CSS Token Foundation (`globals.css`)

```css
:root {
  /* Surfaces — Crisp Architectural Light */
  --bg-canvas: #ffffff;
  --bg-sidebar: #f9f9fb;
  --bg-surface: #ffffff;
  --bg-hover: #f3f4f6;
  --bg-active: #eaecef;
  --bg-workbench: #f6f7f9;

  /* Hairline Borders */
  --border-hairline: #e6e7eb;
  --border-strong: #d1d5db;

  /* Ink Hierarchy */
  --ink-primary: #111318;
  --ink-secondary: #5f6572;
  --ink-muted: #8c92a0;

  /* Primary Chrome CTA (Monochrome Charcoal) */
  --btn-primary-bg: #111318;
  --btn-primary-hover: #232730;
  --btn-primary-ink: #ffffff;

  /* Single Refined Accent (Focus & Links Only) */
  --accent: #1a73e8;
  --accent-hover: #1557b0;
  --accent-ring: rgba(26, 115, 232, 0.22);

  /* Quiet Semantic Dots & Inline States */
  --status-success: #16a34a;
  --status-info: #1a73e8;
  --status-warning: #d97706;
  --status-danger: #dc2626;
  --danger-tint: rgba(220, 38, 38, 0.06);
  --danger-border: rgba(220, 38, 38, 0.22);

  /* Floating Elevation Only */
  --shadow-popover: 0 4px 16px -2px rgba(17, 19, 24, 0.08), 0 0 0 1px #e6e7eb;
  --shadow-modal: 0 20px 48px -12px rgba(17, 19, 24, 0.16), 0 0 0 1px #d1d5db;

  color-scheme: light;
}

.dark {
  /* Surfaces — Deep Quiet Obsidian */
  --bg-canvas: #0e1014;
  --bg-sidebar: #13161c;
  --bg-surface: #161a22;
  --bg-hover: #191d25;
  --bg-active: #222733;
  --bg-workbench: #0a0c10;

  /* Hairline Borders */
  --border-hairline: rgba(255, 255, 255, 0.08);
  --border-strong: rgba(255, 255, 255, 0.15);

  /* Ink Hierarchy */
  --ink-primary: #f2f4f8;
  --ink-secondary: #949ba8;
  --ink-muted: #666e7d;

  /* Primary Chrome CTA (Crisp Monochrome Light) */
  --btn-primary-bg: #f2f4f8;
  --btn-primary-hover: #ffffff;
  --btn-primary-ink: #0e1014;

  /* Single Refined Accent */
  --accent: #60a5fa;
  --accent-hover: #93c5fd;
  --accent-ring: rgba(96, 165, 250, 0.28);

  /* Quiet Semantic Dots & Inline States */
  --status-success: #4ade80;
  --status-info: #60a5fa;
  --status-warning: #fbbf24;
  --status-danger: #f87171;
  --danger-tint: rgba(248, 113, 113, 0.08);
  --danger-border: rgba(248, 113, 113, 0.24);

  /* Floating Elevation Only */
  --shadow-popover: 0 8px 24px -4px rgba(0, 0, 0, 0.45), 0 0 0 1px rgba(255, 255, 255, 0.1);
  --shadow-modal: 0 24px 56px -12px rgba(0, 0, 0, 0.65), 0 0 0 1px rgba(255, 255, 255, 0.12);

  color-scheme: dark;
}
```
