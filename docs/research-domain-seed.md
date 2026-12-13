# Googly Community AI Workspace — Domain & Seed Data Specification

> **Source Repository (Read-Only):** `/home/gauravgiri/Developer/gdg-ktm/devfest-nepal-2026`  
> **Organization:** GDG Kathmandu · **Flagship Series:** DevFest Nepal 2026 (*"Build, Secure, Scale"*)  
> **Primary Venue:** Islington College, Kamal Margha, Kathmandu, Bagmati 44600  
> **Timezone:** Nepal Time (`NPT`, `UTC+05:45`)  
> **Prepared:** December 10, 2026 (reflecting source repository snapshots through Dec 5, 2026 + MLH Judging Report)

This specification defines the complete, ground-truth seed dataset for **Googly** (the GDG Kathmandu Community AI Workspace): Global Knowledge Base documents, modular Skills (`SKILL.md`), Community Roles & RBAC roster mapping, References & Links catalog, Global Memory / Open Decisions & Guardrails, and Visual Brand Tokens for the Social Post Designer Studio and Handbook PDF renderer.

---

## 1. Global Knowledge Base (KB) Pre-Seed Specification

### 1.1 Evidence Tag Taxonomy

Every Global KB document carries a primary `evidence_tag` aligned with `AGENTS.md`:

| Evidence Tag | Definition | Publishing Rule |
| :--- | :--- | :--- |
| `published` | Verified on official GDG Kathmandu event pages, `g.dev/ai/build`, or live public deliverables. | Safe for direct public quotation and social/email generation. |
| `organizer_provided` | Confirmed in internal organizer briefs, schedules, speaker handoffs, or sponsor confirmations (`.docs/`, `context/*.md`). | Safe for internal planning and public copy **unless** flagged by an active blocker in `state/open-decisions.md` or a public-safe guardrail (e.g., sponsor financials, speaker private logistics). |
| `draft` | Unapproved policy, tentative proposals, early starter prompts, or working internal drafts. | **NEVER** publish as confirmed fact; must carry `[PENDING CONFIRMATION]` if surfaced in draft copy. |

### 1.2 Core Markdown Knowledge Base Documents (11 Primary Seed Docs)

Seed these files verbatim from `devfest-nepal-2026/` into Googly's Global Knowledge Base with full-text + vector indexing and progressive-disclosure routing metadata.

| # | Seed ID | Source File Path (`devfest-nepal-2026/...`) | KB Document Title | Category | Primary Evidence Tag | Tags | Summary |
| :-: | :--- | :--- | :--- | :--- | :---: | :--- | :--- |
| 1 | `kb-agents-routing` | `AGENTS.md` | DevFest Nepal 2026 Workspace Routing Map & Non-Negotiable Constraints | Governance & Routing | `organizer_provided` | `routing`, `guardrails`, `evidence-tags`, `gemini-migration`, `dec5-rooms` | Master progressive-disclosure routing table and the 6 non-negotiable workspace constraints (evidence hierarchy, exact Dec 5 room codes, Buildathon disambiguation, Builders+Developers dual audience, Dec 1 Gemini 2.5 migration ban, provenance hygiene). |
| 2 | `kb-series-overview` | `README.md` | DevFest Nepal 2026 — GDG Kathmandu Overview & Quick Resources | Event Overview | `published` | `overview`, `event-series`, `dec5`, `dec18`, `dec19`, `badges`, `codelabs` | High-level public summary of the Nov 2026–Jan 2027 DevFest Nepal 2026 arc, quick links to Dec 5 handbooks, Islington College room map, badge check-ins (`goo.gle/builders`, `goo.gle/devfest26-attendee`), and PDF build command. |
| 3 | `kb-calendar-links` | `context/event-calendar-and-links.md` | Official Event URLs, Venue, Visual Theme & Nov–Jan Calendar | Event Operations | `published` *(contains organizer venue/link warnings)* | `calendar`, `urls`, `venue`, `islington`, `workshops`, `recordings`, `cfp`, `mlh` | Canonical directory of all GDG Kathmandu event listings, Google Maps link, MLH & GDG forms, Sessionize/Advocu CFPs, Workshop #1 & #2 recordings and references, full 6-event Nov–Jan calendar, visual theme summary, and stale/malformed link warnings. |
| 4 | `kb-dec5-buildathon` | `context/dec5-buildathon.md` | Dec 5 Agents of Change: Buildathon — Format, Timetable & Audiences | Event Operations | `organizer_provided` *(format `published`)* | `dec5`, `buildathon`, `timetable`, `builders`, `developers`, `brit-cafe`, `rooms`, `passport` | Authoritative Dec 1 updated Dec 5 timetable (`8:00 AM–8:00 PM` NPT), exact Islington College rooms (`Kumari Hall`, `LT-04`, `LT-05`, `LT-06`, `Brit Cafe`), Always-Open Parallel Builder Zone (`10:30 AM–4:45 PM`), 80% project-push target, and Builders vs. Developers positioning matrix. |
| 5 | `kb-dec5-speakers` | `context/dec5-speakers.md` | Dec 5 Confirmed Speakers, Session Specs, Prerequisites & Stamp Criteria | Speakers & Curriculum | `organizer_provided` *(contains internal coordination notes)* | `dec5`, `speakers`, `siman-giri`, `vo-tu-duc`, `akansha-jain`, `aatiz-ghimire`, `rashika-karki`, `simar-preet-singh`, `passport-stamps` | Complete speaker profiles, verified display names, session topics, slide/repo/app links, setup prerequisites, Builder Passport stamp criteria, and cross-source reconciliation notes (with internal coordination warnings not to publish). |
| 6 | `kb-curriculum-tech` | `context/curriculum-and-tech-rules.md` | Curriculum, Starter Prompts, Technical Rules & Visual Design System | Speakers & Curriculum | `organizer_provided` *(contains 6 `draft` local prompts + `published` tech rules)* | `curriculum`, `starter-prompts`, `gemini-4`, `starter-tier`, `cloud-credits`, `skills-companion`, `design-system`, `neo-tactile` | 3 Dec 5 project paths, 6 draft Nepal/campus starter prompts, Build with AI 3-step loop & 7 Builder Recipes, 14+ Q4 codelabs, Dec 1 Gemini model migration pricing/IDs, Google Cloud Starter Tier & credit redemption rules, and Neo-Tactile Blueprint PDF design tokens. |
| 7 | `kb-codelabs-catalog` | `context/codelabs-catalog.md` | Complete Dec 5 Participant Codelabs Catalog (51 Codelabs + 3 Facilitator Decks) | Speakers & Curriculum | `published` | `codelabs`, `facilitator-decks`, `lt-04`, `lt-05`, `lt-06`, `adk`, `mcp`, `cloud-run`, `flutter`, `bigquery` | Exhaustive index of 51 curated codelabs grouped by Dec 5 Build Zone (`LT-04`, `LT-06`, `LT-05`) with difficulty, duration, Cloud credits badge, quickest beginner pick per zone, and 3 paired Google Slides facilitator decks. |
| 8 | `kb-submissions-showcase` | `context/submissions-and-showcase.md` | Project Submissions, Challenge Handbook, Evaluation Rubrics & Dec 6–18 Showcase Pipeline | Submissions & Judging | `organizer_provided` *(sections 5–6 `draft`)* | `submissions`, `mlh`, `organizerhq`, `rubrics`, `cloud-credits`, `dec15`, `dec17`, `dec18`, `devpost` | Official Agents of Change challenge statement, 5 official example use cases, 1-submission-per-team & mandatory Gemini API rules, `$5/day` Cloud credit links, 30/40/30 rubric, MLH OrganizerHQ non-substitution rules, consent-aware photography closeout, and draft Devpost checklists. |
| 9 | `kb-dec18-dec19` | `context/dec18-and-dec19.md` | Dec 18 Doomsday Buildathon, Dec 19 Main Festival & Jan 2027 30 Days of Building | Event Operations | `organizer_provided` *(contains `draft` proposals & unconfirmed slots)* | `dec18`, `doomsday`, `dec19`, `main-festival`, `30-days`, `speakers`, `showcase`, `run-of-show` | Full schedules, participant targets (151 for Dec 18; 350 for Dec 19), speaker lineups (Sanket Bisne, Geeta Kakrani, Tarun R. Jain, Abhishek Sharma, Arindam Majumder, Damian Sire, Senthil Kumar, Jitendra Gupta, Kshitiz Rimal), travel/slot caveats, and Jan 2027 30 Days of Building scope. |
| 10 | `kb-team-logistics` | `context/team-and-logistics.md` | GDG Kathmandu Leadership, Working Teams, JDs, Volunteers, Sponsors & Physical Kit | Team & Partners | `organizer_provided` *(section 1 `published`)* | `team`, `roster`, `jds`, `volunteers`, `sponsors`, `partners`, `swag`, `inventory`, `public-safe` | Published GDG Kathmandu leadership roster, 5 internal working teams & JDs, 20 Islington Volunteers, physical kit/swag inventory counts, confirmed sponsor/partner tiers (Niural AI, Red Bull, UBA Solutions, MLH, Google Gemini, Islington College), and public-safe financial guardrail. |
| 11 | `kb-open-decisions` | `state/open-decisions.md` | Open Decisions & Pending Organizer Handoffs | State & Decisions | `draft` *(volatile operational tracker)* | `open-decisions`, `blockers`, `resolved-log`, `governance`, `handoffs` | Volatile tracker of 6 unresolved organizer blockers (venue listings, unverified form URL, speaker materials, MLH/Devpost, Dec 18 & Dec 19 logistics) plus 9 dated entries in the Resolved Log. Must be checked before drafting public copy. |

### 1.3 Deliverables & Reference Artifacts Inventory (`deliverables/` & `speaker-post/`)

Seed editable Markdown deliverables as **Reference Templates / Runbooks** in the KB, expose media assets to the **Social Post Designer Studio**, and enforce **Privacy Gating** on raw attendee/submission CSVs.

| Path (`devfest-nepal-2026/...`) | Type / Size | KB / Workspace Disposition | Evidence Tag | Notes |
| :--- | :--- | :--- | :---: | :--- |
| `deliverables/dec5_buildathon_participant_handbook.md` | Markdown (19 KB) + PDF (`Dec5_Buildathon_Participant_Handbook.pdf`, 820 KB) | **Seed to KB** (`Deliverables & Runbooks`) | `published` | 3-page visual field guide with inline SVG schedule diagram, Builders vs. Developers cards, setup checklist, and submission flow. |
| `deliverables/dec5_buildathon_speaker_event_format_guide.md` | Markdown (17 KB) + PDF (`Dec5_Buildathon_Speaker_Event_Format_Guide.pdf`, 703 KB) | **Seed to KB** (`Deliverables & Runbooks`) | `organizer_provided` | 3-page ops playbook for plenary speakers, Track 1–3 leads, and Track 4 `Brit Cafe` mentors. |
| `deliverables/dec5_buildathon_hosting_script.md` | Markdown (17 KB) + DOCX (`Dec5_Buildathon_Hosting_Script.docx`, 47 KB) | **Seed to KB** (`Deliverables & Runbooks`) | `organizer_provided` | Complete 2-Host MC stage script (Host A, Host B, Special Guest Gaurav Giri), official stage partner billing card, and campus/link cheat sheet. |
| `deliverables/MLH_Buildathon_Judging_Report.md` | Markdown (94 KB) | **Seed to KB (Role-Gated: Leads/Judging)** | `organizer_provided` | Multi-agent judging report for 37 MLH submissions (`12` Builder, `22` Developer, `3` Needs Review + `1` excluded test). Official Winners: **Thug Check** (Builder, `90.0/100`) and **Notice Sathi** (Developer, `85.0/100`). |
| `deliverables/md_to_pdf.py` | Python (33 KB, 1,112 lines) | **Seed as Tool / Brand Token Source** | `organizer_provided` | Headless Chrome Markdown-to-PDF renderer implementing the **Neo-Tactile Google Blueprint** CSS design system. |
| `deliverables/DevFest_Nepal_2026_Stage_Slideshow.html` | Self-contained HTML (5.8 MB) | **Seed as Stage Template / Brand Token Source** | `organizer_provided` | 16:9 Cosmic Navy / Dark Blocky stage slideshow containing embedded SVG scalloped rainbow ribbon, zone accents, sponsor cards, and speaker room cards. |
| `deliverables/Claim_Cloud_Credits_and_Link_Antigravity.mp4` | Video (6.7 MB) | **Media Library Asset** | `published` | Walkthrough video for claiming Google Cloud credits and linking Antigravity. |
| `deliverables/MLH_Buildathon_Judging_Sheet.{csv,xlsx}` & `mlh_submissions_*.csv` (4 files) | CSV / XLSX | **Role-Gated Data (`organizer_private`)** | `organizer_provided` | Categorized MLH submission sheets (`all`, `builders`, `developers`, `needs_review`). Restrict to `chapter_admin` / `technical_lead` due to team member names/emails. |
| `context/agent-of-change-buildathon-nepal-submissions.csv` & `context/Agent of Change - Buildathon (Responses) - Form Responses 1.csv` | Raw CSVs | **EXCLUDE from Public KB (`organizer_private`)** | `organizer_provided` | Contains raw participant registration/submission PII (emails, phone numbers, form responses). Never expose in public KB search. |
| `speaker-post/*.jpg` (6 files) | JPEG Posters (`1080×1350` & `1638×2048`, 4:5 portrait) | **Seed to Social Post Studio Reference Gallery** | `published` | Official published Dec 5 speaker announcement posters (detailed mapping in Section 6.5). |
| `CLAUDE.md`, `GEMINI.md` | Markdown (4 lines each) | **Do Not Seed** | — | Thin local CLI entry-point pointers redirecting to `AGENTS.md`. |

---

## 2. Skills (`SKILL.md`) Pre-Seed Specification

Googly pre-seeds **6 modular Skills**: the **3 existing production skills** from `devfest-nepal-2026/skills/` (ported with minimal freshness fixes noted below) plus **3 new GDG community role skills** covering Social Media Design, Sponsor Outreach, and Day-of Logistics Runsheets.

### 2.1 Existing Skills from `devfest-nepal-2026/skills/` (3 Skills)

#### Skill 1: `public-copy`
- **Source:** `devfest-nepal-2026/skills/public-copy/SKILL.md`
- **Category:** Communications & Marketing
- **Target Roles:** `chapter_admin`, `media_marketing`, `technical_lead`, `partnerships`
- **Required KB Context:** `state/open-decisions.md`, `context/event-calendar-and-links.md`, `context/dec5-buildathon.md`, `context/submissions-and-showcase.md`
- **Summary & Guardrails:**
  - Enforces **Evidence Priority** (`Published` > `Organizer-provided` > `Draft`); labels unconfirmed Draft policies as `[PENDING CONFIRMATION]`; strips internal speaker coordination notes.
  - Disambiguates **Dec 5 (Agents of Change: Buildathon)**, **Dec 18 (Doomsday Buildathon)**, and **Dec 19 (Main Festival)**; keeps `https://forms.gle/E8pidJNnysTVJfBc8` strictly for Dec 19; blocks unverified `https://forms.gle/5iu7cq8EGY9mt6c46` unless resolved.
  - Preserves dual **Builders + Developers** positioning and exact Dec 5 Build Zone names (`Agentic AI & Developer Tooling`, `AI on Cloud & Product Engineering`, `Web, Mobile & Applied AI`, plus Always-Open `Builder Zone`).
  - Blocks DevFest 2025 reuse, expired Workshop #2 12-hour credit URLs, malformed Vibe Coding URLs, and `gemini-2.5-pro` / `gemini-2.5-flash`.
- **Porting Note for Googly Seed:** Update line 26's legacy time string from `11:30 AM – 4:00 PM` to the authoritative Dec 1 schedule **`10:30 AM – 4:45 PM`** (`Brit Cafe`) so it matches `AGENTS.md` and `context/dec5-buildathon.md`.

#### Skill 2: `speaker-ops`
- **Source:** `devfest-nepal-2026/skills/speaker-ops/SKILL.md`
- **Category:** Speaker & Technical Operations
- **Target Roles:** `chapter_admin`, `technical_lead`
- **Required KB Context:** `context/dec5-speakers.md`, `context/dec18-and-dec19.md`, `context/curriculum-and-tech-rules.md` (Section 5), `state/open-decisions.md`
- **Summary & Guardrails:**
  - Enforces resolved full display names (**Siman Giri**, **Vo Tu Duc**, **Simar Preet Singh** — never draft shorthands).
  - Prevents leaking unassigned nomination titles (*Safe Agent Sandbox*, *Let an AI Agent Test Your Flutter App*, *Build and Ship a Real Web App with AI Agents*, *SQLWhisperer*) onto Dec 5; pins *Engineering the Agentic SDLC / MCP* to **Jitendra Gupta (Dec 19)**.
  - Runs missing-item-only material collection (slides, starter repo, demo files, beginner exercise duration, setup prerequisites, Passport stamp criteria), accounting for Akansha Jain's Flutter/Gradle/USB risks and Vo Tu Duc's 3-stamp progression.
  - Enforces Dec 1 Gemini model migration reminder (`gemini-4-*` / `gemini-3.8-flash`) on all speaker repos/demos.
  - Protects sensitive Dec 19 checks (**Damian Sire** self-funded travel assumption; **Kshitiz Rimal** unconfirmed slot/title) and logs confirmed updates to `state/open-decisions.md`.

#### Skill 3: `handbooks-and-pdfs`
- **Source:** `devfest-nepal-2026/skills/handbooks-and-pdfs/SKILL.md`
- **Category:** Publishing & Design Ops
- **Target Roles:** `chapter_admin`, `technical_lead`, `design_lead`
- **Required KB Context:** `context/dec5-buildathon.md`, `context/curriculum-and-tech-rules.md`, `deliverables/md_to_pdf.py`
- **Summary & Guardrails:**
  - Preserves **Neo-Tactile Google Blueprint** styling (`Google Sans`, `Google Sans Text`, `JetBrains Mono` with `font-variant-ligatures: none`, 4-color Google accent bar, `#20344b` navy frames with `5px 5px 0 #20344b` hard shadows, Builders `#fef7e0` vs. Developers `#e8f0fe` persona cards, Track 1–4 banners).
  - Maintains semantic Markdown directives (`<!-- always-open-banner -->`, `<!-- steps-row -->`, `<!-- pagebreak -->`, `:::diagram`, `:::two-col`, cover metadata table).
  - Executes Headless Chrome PDF rendering with `--virtual-time-budget=5000` and requires page-by-page visual QA (single-line footers, `h2` badge alignment, table pagination, URL wrapping).
- **Porting Note for Googly Seed:** Parameterize `LOGO_PATH` (currently hardcoded to `/Users/gauravgiri/Downloads/GDG Kathmandu logo.png`) and `deliv_dir` to workspace-relative asset paths, and update `ALWAYS_OPEN_BANNER_*` HTML strings in `md_to_pdf.py` from `11:30 AM – 4:00 PM` to `10:30 AM – 4:45 PM`.

---

### 2.2 New GDG Community Role Skills to Pre-Seed (3 Additional Skills)

#### Skill 4: `social-media-designer`

```markdown
---
name: social-media-designer
description: Workflow for designing on-brand GDG Kathmandu social media posts, speaker cards, countdowns, sponsor spotlights, and bilingual captions in the Social Post Designer Studio.
---

# Social Media Designer Skill (GDG Kathmandu Studio)

Load and follow this workflow when creating visual post layouts, speaker spotlights, event countdowns, recap carousels, or social captions (Instagram, Facebook, LinkedIn, X/Twitter) for DevFest Nepal 2026.

## Required Context Reads First

1. Read `state/open-decisions.md` to confirm public-readiness of venues, speakers, and links.
2. Read `context/dec5-speakers.md` and/or `context/dec18-and-dec19.md` for verified speaker names, bios, titles, and rooms.
3. Read `context/team-and-logistics.md` (Section 4) for exact sponsor/partner billing tiers.
4. Read `context/curriculum-and-tech-rules.md` (Section 6) and Googly's Visual Brand Tokens for exact theme specs.

## Theme & Format Selection

1. **Dark Blocky / Cosmic DevFest Stage (Default for Social Feeds & Speaker Posters):**
   - Canvas: `1080×1350` (4:5 Instagram/Facebook portrait; Hi-Res `1638×2048`), `1080×1080` (1:1 square), or `1200×630` (LinkedIn/OG).
   - Palette: Deep Navy canvas (`#070d1c`–`#0d1730`), top DevFest scalloped spectrum ribbon (`#CBCE2C → #22BA5E → #F8B92A → #EB3949 → #D4406E → #4285F4 → #02A8F2`), warm Buildathon amber-orange gradient (`#fde68a → #fbbf24 → #fb923c → #f97316`), pure white (`#ffffff`) typography (`Google Sans` Bold/ExtraBold).
   - Required Anatomy (Speaker Card): Top-left event title with vertical gold bar (`Agents of Change: Buildathon`) + top-right `{ DevFest [GDG → Nepal 2026] }` lockup; rounded white photo card framed with yellow-orange gradient offset shadow; amber-orange `Speaker` pill + Name + verified role/bio; gradient-outlined `Topic:` container; footer strip with circular orange icon badges for Time, Date, and Venue (`Islington College`).
2. **Neo-Tactile Google Blueprint (Default for Educational Carousels, Codelab Guides & Builder Cards):**
   - Canvas: `1080×1350` carousel slides or `1200×630` LinkedIn Builder Card.
   - Palette: Crisp white (`#ffffff`) card inside `2px solid #20344b` frame with hard offset shadow (`5px 5px 0 #20344b`), 6px 4-color Google bar (`#4285f4`, `#ea4335`, `#fbbc04`, `#34a853`), Builders (`#fef7e0`) vs. Developers (`#e8f0fe`) split highlights.

## Mandatory Copy & Brand Guardrails

1. **Exact Verified Identity:** Use full speaker names (**Siman Giri**, **Vo Tu Duc**, **Simar Preet Singh**, **Akansha Jain**, **Aatiz Ghimire**, **Rashika Karki**) and exact room codes (`Kumari Hall`, `LT-04`, `LT-05`, `LT-06`, `Brit Cafe`).
2. **Dual Audience & Event Clarity:** Keep both **Builders** and **Developers** visible; explicitly distinguish **Dec 5 Agents of Change**, **Dec 18 Doomsday Buildathon**, and **Dec 19 Main Festival**.
3. **Sponsor Billing Precision:** Use exact partner labels (**Powered By:** Niural AI & Red Bull; **In Association with:** UBA Solutions; **Hack Days Partner (Buildathon only):** MLH; **Supported By (Buildathon only):** Google Gemini; **Venue Partner:** Islington College). Never attach MLH or Google Gemini Buildathon badges to Dec 19 Main Festival posts without explicit organizer approval.
4. **Caption & Hashtag Pack:** Output (a) primary English caption, (b) concise Nepali-friendly/bilingual variant when requested, (c) clean verified URLs only (never expired Workshop #2 credit links or unverified `forms.gle/5iu7cq8EGY9mt6c46`), and (d) standard tags `#DevFestNepal2026 #GDGKathmandu #BuildSecureScale #AIBuilders`.
5. **Pre-Export Visual QA:** Verify text contrast (`>= 4.5:1`), safe margins (`>= 60px` on 1080px canvas), non-truncated speaker titles, and consent-safe attendee photos (no exposed laptop PII or messy backgrounds).
```

#### Skill 5: `sponsor-outreach`

```markdown
---
name: sponsor-outreach
description: Workflow for Partnership Team sponsor outreach, benefit fulfillment tracking, stage/social billing verification, and partner hosting briefs with strict public-safe financial guardrails.
---

# Sponsor Outreach & Partnership Ops Skill

Load and follow this workflow when drafting sponsor proposals, cold/warm outreach emails, benefit fulfillment checklists, sponsor hosting briefs, or partner thank-you comms for DevFest Nepal 2026.

## Required Context Reads First

1. Read `context/team-and-logistics.md` (Section 2 Partnership Team & Section 4 Confirmed Sponsors & Partners).
2. Read `context/event-calendar-and-links.md` (event dates, scale targets: 300 Dec 5, 151 Dec 18, 350 Dec 19).
3. Read `context/submissions-and-showcase.md` (Section 4 MLH & Google Gemini Partner Program obligations).
4. Check `state/open-decisions.md` for unresolved Company Spaces or event-page blockers.

## Confirmed Partner Matrix & Scopes

| Official Billing Title | Partner / Sponsor | Event Scope | Key Fulfillment Notes |
| :--- | :--- | :--- | :--- |
| **Powered By** | **Niural AI** & **Red Bull** | DevFest Nepal 2026 | Lead tier billing; Red Bull refreshments/swag support. |
| **In Association with** | **UBA Solutions** | DevFest Nepal 2026 | Lead association partner. |
| **Hack Days Partner** | **Major League Hacking (MLH)** | **Dec 5 Agents of Change: Buildathon ONLY** | Must use OrganizerHQ (no substitution), MLH Code of Conduct, opening slides, consent-aware closeout photos & receipts. |
| **Supported By** | **Google Gemini** | **Dec 5 Agents of Change: Buildathon ONLY** | Supports *Best Use of Gemini API* winners; require verified Gemini API usage in judging. |
| **Venue Partner** | **Islington College** | Dec 5, Dec 18, Dec 19 | Kamal Margha campus (`Kumari Hall`, `LT-04/05/06`, `Brit Cafe`) + 20 Islington Volunteers. |

## Mandatory Guardrails

1. **Strict Public-Safe Financial & Inventory Privacy:** NEVER include monetary sponsorship amounts, exact in-kind inventory counts, invoice figures, or internal accounting notes in public copy, external emails to other sponsors, or shared KB artifacts.
2. **Scope Isolation:** Keep **MLH (`Hack Days Partner`)** and **Google Gemini (`Supported By`)** scoped strictly to **Agents of Change: Buildathon** unless organizers explicitly expand scope in `state/open-decisions.md`.
3. **No Unapproved Prize Promises:** For MLH/Google Gemini partner prizes (swag bag, keyboard, gift card), verify the onboarding email inventory before promising specific items publicly.
4. **Sponsor Benefit Fulfillment Checklist:** For each confirmed partner, track: (a) high-res transparent SVG/PNG logo collected, (b) stage slideshow & backdrop placement verified, (c) MC hosting script callout verified, (d) social spotlight & post-event impact summary scheduled, (e) on-site VIP hospitality owner assigned (Partnership Team: Ashutosh, Ishana, Dilasha).
```

#### Skill 6: `logistics-runsheet`

```markdown
---
name: logistics-runsheet
description: Workflow for day-of event runsheets, Islington College room operations, physical kit/swag inventory, AV/Wi-Fi contingencies, and volunteer deployment across Dec 5, Dec 18, and Dec 19.
---

# Logistics & Day-of Runsheet Skill

Load and follow this workflow when building operational runsheets, volunteer shift briefings, room-readiness checklists, catering/swag distribution plans, or contingency playbooks for Islington College events.

## Required Context Reads First

1. Read `context/team-and-logistics.md` (Logistics Team, 20 Islington Volunteers, Physical Kit & Swag Inventory).
2. Read the target event schedule: `context/dec5-buildathon.md` (Dec 5) and/or `context/dec18-and-dec19.md` (Dec 18 / Dec 19).
3. Read `context/dec5-speakers.md` for technical setup bottlenecks (e.g., Akansha Jain's Flutter/Gradle/USB/model download risks, Simar Preet Singh's Wi-Fi fallback).
4. Check `state/open-decisions.md` for active venue or schedule reconciliation items.

## Operational Runsheet Checklist

1. **Master Clocks & Room Ownership (Islington College):**
   - **Dec 5 (`8:00 AM–8:00 PM` NPT · 300 pax):** `8:00–9:00` Team Huddle → `9:00–10:00` Registration → `10:00–10:30` Kickoff (`Kumari Hall`) → `10:30–12:00` Ideation (`Brit Cafe` opens) → `12:15–1:45` Block 1 (`LT-04`, `LT-05`, `LT-06`, `Brit Cafe`) → `1:45–2:30` Lunch + `2:00 PM` Group Photo → `2:30–3:30` Block 2 → `3:30–5:00` Builder Zone & Wrap-up (`4:45–5:00` Bye Bye) → `5:00–6:00` Teardown → `8:00 PM` MLH Submission Cutoff.
   - **Dec 18 (`10:00 AM–6:00 PM` NPT · 151 pax · 3 tracks):** `10:00–11:30` Huddle → `11:30–12:00` Reg → `12:00–12:30` Intro & Results → `12:30–1:30` Demo Space (5 finalists × 10 min) → `1:30–2:30` Lunch + Photo → `2:30–4:45` Sessions 1 & 2 → `4:45–5:00` Townhall + Pizza Party → `5:00–6:00` Wrap-up.
   - **Dec 19 (`8:00 AM–8:30 PM` NPT · 350 pax · 1 main track):** `8:00–9:00` Huddle → `10:00–10:45` Reg → `10:45–11:00` Keynote + Intro → `11:00–1:00` Sessions/Lightning → `1:00–1:15` Photo → `1:15–2:00` Lunch → `2:00–3:00` Panel → `3:00–3:40` Lightning 2 & 3 → `4:00–4:30` Closing + 30 Days Intro → `4:30–5:30` Networking → `6:30–8:30` Community Dinner/AfterParty.
2. **Physical Kit & Swag Verification (Internal Ops Only — Do Not Publish Counts):**
   - Builder Passports + **5 physical stamps & 5 stamp pads** (`1.1.5'`).
   - Check-in stock: **400 Buildathon wristbands**, **500–600 ID holders** (split across Buildathon + Conference).
   - Merch & Swag: **900 stickers** (BwAI + past DevFest), **600 notebooks & pens**, **450 badges/keychains**, **500 socks**.
   - Venue Signage & Catering: **4 banners (`5×2`)**, **2 backdrops (`12×7` + Fun board)**, Photobooth, Pizza (Buildathon/Doomsday), Red Bull refreshments.
3. **3-Desk Mentor Triage (`Brit Cafe` — Track 4):**
   - Desk 1: Account Pre-Flight (personal `@gmail.com`, GDP, Cloud Credits, Starter Tier, Badge check-ins).
   - Desk 2: Builders / Vibe Coding (`g.dev/ai/builderrecipes`, AI Studio, Stitch, local starter prompts).
   - Desk 3: Developers / Debugging (ADK, MCP, Cloud Run IAM, Flutter/Gradle/USB, Ollama/Gemma).
4. **Contingency & Closeout Protocols:**
   - **Wi-Fi Saturation:** Prepare local mobile-hotspot fallback for API key/demo testing; advise Track C offline downloads ahead of time; route stalled laptops from `LT-04/05/06` to `Brit Cafe` so session clocks stay on time.
   - **Volunteer Roster:** Deploy 20 Islington Volunteers across Registration/Queue Control, Room Timers (`Kumari Hall`, `LT-04/05/06`, `Brit Cafe`), Catering/Pizza, Swag Distribution, and Wayfinding; track volunteer certificates.
   - **MLH Closeout (Dec 5):** Assign 1 closeout owner to capture checked-in headcount, OrganizerHQ project count, consent-aware photos (no non-consenting attendees, messy food trash, or exposed screens/PII), and itemized receipts.
```

---

## 3. Community Roles, Team Roster & RBAC Mapping

Grounded directly in `context/team-and-logistics.md` (Sections 1 & 2).

### 3.1 Named Team Roster Mapping (GDG Kathmandu)

| Member Name | Published Chapter Role | Internal Working Team(s) | Googly Workspace Role ID | Core Ownership |
| :--- | :--- | :--- | :--- | :--- |
| **Badal Raut** | Community Lead | Design & Editing Team (**Lead**) | `chapter_admin` + `design_lead` | Overall chapter governance, final approvals, design system/assets, signage/backdrops/swag, BwAI & DevFest visual consistency. |
| **Manjul Tamrakar** | Technical Lead | Technical Team (**Co-Lead**) | `technical_lead` | Speaker comms, schedule, tech/session resources, Devpost/MLH/OrganizerHQ setup, Cloud credits, judging oversight. |
| **Gaurav Giri** | Ed-Tech Lead | Technical Team (**Co-Lead**) | `technical_lead` | EdTech curriculum, codelab catalog, handbooks & PDFs, DevFest website, stage walkthroughs, AI workspace/skills architecture. |
| **Ashutosh Vaidya** | Digital Marketing Head | Media Squad (**Lead**), Partnership Team (**Lead**), Logistics Team (**Lead**) | `media_marketing` + `partnerships` + `logistics_ops` | Social content & media campaigns, sponsor pipeline & fulfillment, venue/AV/catering/registration/stage timer logistics. |
| **Alisha Chaudhary** | Social Media Member | Media Squad | `media_marketing` | Social media copy, campaign scheduling, interactive participant games, community engagement. |
| **Anish Thakur** | Tech Member | Technical Team | `technical_member` | Venue tech setup, session/codelab prep, online streams, Builder Zone mentorship. |
| **Raj Kumar Nepal** | Tech Member | Technical Team | `technical_member` | Venue tech setup, DevFest website/tech support, Cloud Credits & Builder Zone mentorship. |
| **Shashi Baralwan** | Editor | Design & Editing Team | `design_editor` | Social & email graphics, poster production, visual editing. |
| **Alex Maharjan** | Video Editor | Design & Editing Team | `design_editor` | Promo videos, AI intro video, Dec 18 highlight reel, post-event recap edits. |
| **Riya**, **Suvani** | *(Internal Member)* | Technical Team | `technical_member` | Speaker hospitality, EdTech/session support, Builder Zone triage. |
| **Neeya**, **Biwas**, **Sandesh** | *(Internal Member)* | Design & Editing Team | `design_editor` | Social graphics, print/swag layouts, signage assets. |
| **Krilsha**, **Prashna** | *(Internal Member)* | Media Squad | `media_marketing` | Podcasts/interviews, live photography/videography, interactive games. |
| **Ishana**, **Dilasha** | *(Internal Member)* | Partnership Team | `partnerships` | Sponsor outreach, benefit fulfillment, on-site sponsor hosting. |
| **Ronit**, **Nishan** | *(Internal Member)* | Logistics Team | `logistics_ops` | Venue setup, seating, AV, catering, physical registration, queue control, swag distribution, master stage timer. |
| **Islington Volunteers (×20)** | *(Event Volunteers)* | Venue Operations | `volunteer_mentor` | On-site registration, room wayfinding, Passport stamping, queue control, swag distribution (certificates budgeted). |

### 3.2 Workspace Role Permissions & Default Active Skills Matrix

| Googly Role ID | Display Label | Global KB Access | Open Decisions & Global Memory | Skills Access | Social Post Studio | Private / Internal Data (`organizer_private`) | Default Active Skills |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `chapter_admin` | Community Lead / Admin | Read, Create, Edit, Approve `published` | Read, Propose, **Resolve & Lock** | Create, Edit, Delete, Run All | Create, **Approve & Publish**, Edit Brand Tokens | Full Access (Sponsors, Judging, CSVs) | `public-copy`, `speaker-ops`, `social-media-designer`, `sponsor-outreach`, `handbooks-and-pdfs`, `logistics-runsheet` |
| `technical_lead` | Technical / Ed-Tech Lead | Read, Create, Edit, Approve `organizer_provided` | Read, Propose, **Resolve** | Create, Edit, Run All | Create, Export | Full Access (Speaker Ops, Judging, CSVs) | `speaker-ops`, `handbooks-and-pdfs`, `public-copy` |
| `technical_member` | Tech Team / Mentor | Read All Public + `organizer_provided`; Suggest Edits | Read, Propose | Run Assigned | View Only | Speaker Setup Notes Only (No Financials/Raw PII) | `speaker-ops`, `handbooks-and-pdfs` |
| `design_lead` / `design_editor` | Design & Editing Team | Read All Public + `organizer_provided`; Upload Visuals | Read | Run Assigned (`design_lead` can edit `social-media-designer`) | Create, Edit Templates, Export (`design_lead` can edit tokens) | No Financials / No Raw Attendee PII | `social-media-designer`, `handbooks-and-pdfs` |
| `media_marketing` | Media Squad / Digital Marketing | Read All Public + `organizer_provided`; Draft Copy | Read, Propose | Run Assigned | Create, Export, Draft Captions | Confirmed Partner Tiers Only (No Financials/Raw PII) | `public-copy`, `social-media-designer` |
| `partnerships` | Partnership Team | Read All Public + `organizer_provided`; Edit Partner Docs | Read, Propose | Run Assigned | Draft Sponsor Cards | Partner Fulfillment & Tier Docs (No Raw Attendee PII) | `sponsor-outreach`, `public-copy` |
| `logistics_ops` | Logistics Team | Read All Public + `organizer_provided`; Edit Runsheets | Read, Propose | Run Assigned | View Signage/Slides | Kit Inventory & Volunteer Lists (No Sponsor Financials) | `logistics-runsheet` |
| `volunteer_mentor` | Islington Volunteer / Mentor | Read `published` + Day-of Runbooks Only | Read (Public-Safe View) | Run `logistics-runsheet` (Read-Only Checklist) | None | None (Strictly `published` + Room Checklists) | `logistics-runsheet` |

---

## 4. References & Links Catalog to Pre-Seed

All URLs below are extracted and verified directly from `devfest-nepal-2026/`. Seed into Googly's structured **References & Links Registry** with `category`, `status`, and `event_scope`.

### 4.1 Official Chapter, Event Hub & Venue

| Label | URL | Scope | Status |
| :--- | :--- | :--- | :---: |
| GDG Kathmandu Chapter Page | `https://gdg.community.dev/gdg-kathmandu/` | Series | `verified` |
| DevFest Nepal 2026 Event Hub Website | `https://gdg-kathmandu.github.io/devfest-nepal-2026-website/` | Series | `verified` |
| Islington College Google Maps Pin | `https://maps.app.goo.gl/bBkUEZP6FciKaC7T8` | Dec 5, 18, 19 | `verified` |

### 4.2 Official Event Pages, Forms & CFPs

| Label | URL | Scope | Status / Guardrail |
| :--- | :--- | :--- | :--- |
| Road to DevFest — Online Workshop #1 (Nov 21) | `https://gdg.community.dev/events/details/google-gdg-kathmandu-presents-road-to-devfest-nepal-2026-online-workshop-series-1/` | Nov 21 | `verified` |
| Road to DevFest — Online Workshop #2 (Nov 28) | `https://gdg.community.dev/events/details/google-gdg-kathmandu-presents-road-to-devfest-nepal-2026-online-workshop-series-2/` | Nov 28 | `verified` |
| Agents of Change: Buildathon Event Page (Dec 5) | `https://gdg.community.dev/events/details/google-gdg-kathmandu-presents-agents-of-change-buildathon/` | Dec 5 | `verified` *(venue listing still shows `TBD` — see Open Decision #1)* |
| Doomsday Buildathon Event Page (Dec 18) | `https://gdg.community.dev/events/details/google-gdg-kathmandu-presents-doomsday-buildathon-devfest-nepal-2026/` | Dec 18 | `verified` *(description still says TBA — see Open Decision #5)* |
| DevFest Nepal 2026 Main Festival Event Page (Dec 19) | `https://gdg.community.dev/events/details/google-gdg-kathmandu-presents-devfest-nepal-2026/` | Dec 19 | `verified` |
| Dec 19 Main Festival Registration Form | `https://forms.gle/E8pidJNnysTVJfBc8` | Dec 19 ONLY | `verified` — **Keep strictly separate from Buildathon** |
| Dec 5–15 GDG Kathmandu Project Submission Form | `https://goo.gle/gdg-buildathon-form` | Dec 5–15 | `verified` — **1 submission/team; due Dec 15; does NOT replace MLH OrganizerHQ** |
| Buildathon CFP (Sessionize) | `https://sessionize.com/buildathon-devfest-nepal-2026/` | Dec 5 / 18 | `verified` |
| Conference CFP (Advocu) | `https://app.advocu.com/public/gde/events/6ad247680caef04a08860ac9?cfpid=6ad248a40caef04a08860aca` | Dec 19 | `verified` |
| Unverified Short Registration Form | `https://forms.gle/5iu7cq8EGY9mt6c46` | Unresolved | **`FLAGGED_UNVERIFIED`** — **DO NOT PUBLISH** until organizer confirms target event |

### 4.3 MLH Hack Days & Google Gemini Partner Program

| Label | URL | Scope | Notes |
| :--- | :--- | :--- | :--- |
| MLH Registration (OrganizerHQ) | `https://events.mlh.com/events/15954-agent-of-change-buildathon-nepal` | Dec 5 | Mandatory for MLH Hack Day registration/check-in |
| MLH Project Submission Page (Challenges Tab) | `https://www.mlh.com/events/agent-of-change-buildathon-nepal?tab=challenges` | Dec 5 (8:00 PM NPT) | Mandatory system of record — **NEVER substitute with Google Form or Devpost** |
| MLH Hack Days Organizer Guide | `https://hackdays-guide.mlh.com/` | Dec 5 Ops | Includes MCP endpoint `https://hackdays-guide.mlh.com/~gitbook/mcp` |
| MLH Google Gemini Partner Program Guide | `https://hackdays-guide.mlh.com/partner-programs/google-gemini` | Dec 5 Ops | Judging & prize rules for *Best Use of Gemini API* |
| MLH Google Gemini Opening Ceremony Slides | `https://mlh.link/hackdays-gemini-slides` | Dec 5 Stage | Remove unassigned partner categories before showing |
| MLH Code of Conduct | `https://github.com/MLH/mlh-policies/blob/main/code-of-conduct.md` | Dec 5 | Mandatory enforcement |
| Google AI Studio | `https://aistudio.google.com` (`https://ai.studio/build`) | Series | Primary vibe-coding & Gemini playground |
| Free Gemini API Key (`18+` Google Account) | `https://aistudio.google.com/apikey` | Series | Free-tier API key setup |
| Gemini API Documentation | `https://ai.google.dev/gemini-api/docs` | Series | Official developer docs |

### 4.4 Badges, Google Cloud Credits & Build with AI Resources

| Label | URL | Notes |
| :--- | :--- | :--- |
| Builder Member Check-In Badge (`#AIBuilders`) | `https://goo.gle/builders` *(resolves to `developers.google.com/profile/badges/builder/member/award`)* | Requires personal `@gmail.com` + Google Developer Profile (GDP) |
| 2026 DevFest Attendee Badge | `https://goo.gle/devfest26-attendee` *(resolves to `developers.google.com/community/awarders/devfest/2026/attendee`)* | Official 2026 attendee badge check-in |
| Daily Cloud Credits Link #1 (`$5/day`, Dec 6–15) | `https://g.dev/credits/gdg-kathmandu-agents-of-change-2026` | Works for Google Cloud + Antigravity; requires personal `@gmail.com` + GDP |
| Daily Cloud Credits Alternate Link #2 | `https://g.dev/credits/gdg-kathmandu-agents-of-change-2026-2` | Backup daily claim link |
| Cloud Credits Redemption Guide | `https://g.dev/ai/usecloudcredits` | Signed-in Chrome + `@gmail.com` + GDP + smartphone QR (3–5 min) |
| Google Cloud Starter Tier Docs | `https://docs.cloud.google.com/docs/starter-tier` | Up to 2 Cloud Run services without billing account (personal `@gmail.com` only) |
| Build with AI Handbook (Official) | `https://g.dev/ai/build` | 3-Step Flow (`Think → Build → Publish`), 5-Step Blueprint, 6-Layer Prompt |
| Nepal Vibe Coding / Build with AI Shortcut | `https://g.dev/ai/vibecode-np` | Resolves to `[PUBLIC] Build with AI Handbook` slide `id.g3fa4f41c6b2_0_83` |
| 7 Official Builder Recipes | `https://g.dev/ai/builderrecipes` | Easy-to-Creative recipes for `Brit Cafe` Builders |
| Antigravity Skills Companion | `https://g.dev/ai/agentskills` | 1-prompt setup in Antigravity + `1200×630` LinkedIn Builder Card export |
| Q4 2026 Codelabs Hub | `https://g.dev/ai/q4codelabs` | 14+ Q4 2026 labs (Antigravity 2.0, ADK, MCP, A2A, Model Armor, GenUI) |
| `$5` Workshop Voucher Portal | `https://g.dev/ai/workshop` | Linked from Skills Companion |

### 4.5 Workshop Recordings & Reference Repos (Road to DevFest)

| Label | URL | Speaker / Event |
| :--- | :--- | :--- |
| Workshop #1 Recording Folder (Nov 21) | `https://drive.google.com/drive/folders/1lIaCeOCoBlga_23r6pfGDunnHt766NQX?usp=drive_link` | Sajeetharan Sinnathurai |
| Workshop #2 Recording Video (Nov 28) | `https://drive.google.com/file/d/1pQxxeQ_AJN5QBZKZqNvDQ4NfZENJ2gBz/view?usp=drive_link` | Tarun Jain (*What an Ontology Does for Agent Memory*) |
| Workshop #2 Demo Repo (`ontology-ai-memory`) | `https://github.com/lucifertrj/ontology-ai-memory` | Tarun Jain |
| Workshop #2 Speaker Resource Shortcut | `https://bit.ly/taruncog` | Tarun Jain |
| FinRegOnt Ontology Reference | `https://finregont.com/` | Workshop #2 |
| NVIDIA Auto Ontology | `https://github.com/NVIDIA/auto-ontology` | Workshop #2 |
| FIBO Ontology | `https://github.com/edmcouncil/fibo` | Workshop #2 |
| Cognee Retrieval Module | `https://github.com/topoteretes/cognee/tree/main/cognee/modules/retrieval` | Workshop #2 |

### 4.6 Facilitator Slide Decks & Quick-Start Codelab Picks

*(Note: All 51 curated codelabs are pre-seeded via `context/codelabs-catalog.md`; the highest-traffic decks and beginner picks below are elevated to the top-level Links Registry.)*

| Category | Label | URL | Zone / Duration |
| :--- | :--- | :--- | :--- |
| Facilitator Deck | RAG AI Agent in Streamlit (ADK & Cloud Run) | `https://docs.google.com/presentation/d/1bw1aROXPLQERycP6YFPlVDHtQ3Bqoa1sD0CV2wrQQ6U/edit?slide=id.g375228e637a_1_43#slide=id.g375228e637a_1_43` | `LT-05` · ~70 min |
| Facilitator Deck | Gemma 4 and BigQuery MCP | `https://docs.google.com/presentation/d/1HFausuEpCYlIJjtUb5YHGU1fRG00D1HAoPzHz0c6qYM/edit?slide=id.g375228e637a_1_43#slide=id.g375228e637a_1_43` | `LT-05` · ~70 min |
| Facilitator Deck | Personal Agent on a Cloud Run Service | `https://docs.google.com/presentation/d/1LC0s5QI54w-_F8ULPW8VBu2HkD6uqyKD0KmDHMJN0oA/edit?slide=id.g375228e637a_1_33#slide=id.g375228e637a_1_33` | `LT-05` · ~70 min |
| Quick-Start Pick | Developer Knowledge MCP in Antigravity | `https://codelabs.developers.google.com/developer-knowledge-mcp-antigravity#0` | `LT-04` · 25 min |
| Quick-Start Pick | Launch your portfolio website with AI | `https://codelabs.developers.google.com/codelabs/cloud-run/launch-your-portfolio-website-with-ai#0` | `LT-06` · ~15 min |
| Quick-Start Pick | Build a database-backed web app with Cloud SQL | `https://codelabs.developers.google.com/build-ai-studio-csql#0` | `LT-05` · ~30 min |
| Intro Quick-Start | Vibe Code with Gemini in Google AI Studio | `https://codelabs.developers.google.com/vibe-code-with-gemini-in-aistudio?hl=en` | Browser-first / Builders |
| Intro Quick-Start | Launch your to-do web app with AI | `https://codelabs.developers.google.com/codelabs/cloud-run/launch-your-to-do-web-app-ai` | Web & Firebase |
| Intro Quick-Start | Create your first Android app | `https://developer.android.com/codelabs/basic-android-kotlin-compose-first-app` | Android |
| Intro Quick-Start | Your first Flutter app | `https://codelabs.developers.google.com/codelabs/flutter-codelab-first` | Flutter |
| Intro Quick-Start | Build an AI Agent with Google ADK | `https://codelabs.developers.google.com/build-ai-agent-google-adk` | Agents / ADK |

### 4.7 Dec 5 Speaker Profiles & Companion Resources

| Speaker (Room & Block) | Resource Type | URL |
| :--- | :--- | :--- |
| **Siman Giri** (`LT-04`, 12:15–1:45) | LinkedIn | `https://www.linkedin.com/in/siman-giri-24b9739a/` |
| **Vo Tu Duc** (`LT-05`, 12:15–1:45) | LinkedIn | `https://www.linkedin.com/in/votuduc` |
| Vo Tu Duc | Google Slides (19 slides) | `https://docs.google.com/presentation/d/1gGy8KBRWZNx_jxE2rsWi6WWuzfkAtDezpo2AG3ICYkg/edit?slide=id.h150d23d3d01f117c_0_335#slide=id.h150d23d3d01f117c_0_335` |
| Vo Tu Duc | Setup & Lab Notes Google Doc | `https://docs.google.com/document/d/1z2F5PRJIVb4PN-h-EHM7C5v8E-hm62reSHN-3vwIEUE/edit?tab=t.vc1b7najpcum` |
| Vo Tu Duc | Paired Codelab (Streamlit RAG + ADK + Cloud Run) | `https://codelabs.developers.google.com/codelabs/cloud-run/build-streamlit-rag-agent-google-adk-cloud-run#0` |
| Vo Tu Duc | Live Demo (AI Barista on Cloud Run) | `https://coffee-barista-380921864905.us-central1.run.app/` |
| **Akansha Jain** (`LT-06`, 12:15–1:45) | LinkedIn | `https://www.linkedin.com/in/akansha-jain-2001/` |
| **Aatiz Ghimire** (`LT-04`, 2:30–3:30) | LinkedIn | `https://www.linkedin.com/in/aatizghimire/` |
| Aatiz Ghimire | Slides & Code Repository | `https://github.com/aatizghimire/gdg-kathmandu-bulidathon-2026` |
| **Rashika Karki** (`LT-05`, 2:30–3:30) | LinkedIn | `https://www.linkedin.com/in/rashikakarki/` |
| **Simar Preet Singh** (`LT-06`, 2:30–3:30) | LinkedIn | `https://www.linkedin.com/in/programmersingh` |
| Simar Preet Singh | Hisaab (`हिसाब`) Landing & Live App | `https://hisaab.programmersingh.dev/` · `https://hisaab.programmersingh.dev/app/` |
| Simar Preet Singh | Step-by-Step Codelab | `https://codelabs.programmersingh.dev/gemini-function-calling/` |
| Simar Preet Singh | Track B Starter & Solution Code Zips | `https://codelabs.programmersingh.dev/data/gemini-function-calling/starter.zip` · `https://codelabs.programmersingh.dev/data/gemini-function-calling/solution.zip` |

### 4.8 Banned / Expired / Do-Not-Reuse Links

- **Workshop #2 12-Hour Cloud Credit Links:** Historical and expired — **never** include individual claim URLs from Workshop #2 in reusable public copy.
- **Malformed Vibe Coding URL:** An older ticket draft had a double-prefixed URL — **always** validate `https://g.dev/ai/vibecode-np`.
- **DevFest Kathmandu 2025 URLs/Dates:** Strictly prohibited for 2026 logistics or comms.

---

## 5. Global Memory, Open Decisions & Non-Negotiable Guardrails

### 5.1 Active Open Decisions (Pre-Seeded from `state/open-decisions.md`)

| Decision ID | Work Item | Open Questions / Blockers | Affected KB Docs | Owner Role | Status |
| :--- | :--- | :--- | :--- | :--- | :---: |
| `OD-001` | **Dec 5 venue & listing** | Official Dec 5 GDG listing still shows `TBD` for venue; confirm public readiness before linking venue instructions to Islington College (`Kumari Hall`, `LT-04/05/06`, `Brit Cafe`). Also confirm whether an integration/final Builder Passport stamp is required. | `kb-calendar-links`, `kb-dec5-buildathon` | `chapter_admin`, `technical_lead` | `open` |
| `OD-002` | **Unverified registration short URL** | `https://forms.gle/5iu7cq8EGY9mt6c46` appears in Dec 5, Dec 18, and older ticket references. Verify exact form title and organizer-intended event before publishing. | `kb-calendar-links` | `chapter_admin`, `media_marketing` | `open` |
| `OD-003` | **Dec 5 speaker coordination** | Confirm speaker WhatsApp group creation/invites; verify remaining speaker materials/prerequisites/stamp criteria (Siman Giri prereqs & stamp criteria pending; Akansha Jain exact intro vs. ~30-min codelab split). *(Vo Tu Duc, Simar Preet Singh, and Aatiz Ghimire decks/guides archived.)* | `kb-dec5-speakers` | `technical_lead` | `open` |
| `OD-004` | **Submissions, MLH OrganizerHQ & Devpost** | Verify Gemini partner challenge details (`goo.gle/gdg-buildathon-form` / Devpost must **not** replace OrganizerHQ for MLH) and confirm any supplementary Devpost URL + draft team-size/Devpost rules. | `kb-submissions-showcase` | `technical_lead` | `open` |
| `OD-005` | **Dec 18 Doomsday Buildathon** | Update GDG listing description from "location to be announced" to match header ("Islington College"); finalize workshop lineup (**Rupak Raj Ghimire**, **Rohit Man Amatya**, **Kailash Bohora**) and Demo Space judging logistics (`Dec 17` finalists → `Dec 18` 5×10-min demos & winners). | `kb-dec18-dec19` | `chapter_admin`, `technical_lead`, `logistics_ops` | `open` |
| `OD-006` | **Dec 19 Main Festival** | Finalize track/room agenda (reconcile Company Spaces & Lunch `1:15–2:00` vs. `2:00–3:00` draft); confirm **Damian Sire** slot time & self-funded travel vs. exception; verify **Kshitiz Rimal** confirmed slot/title; confirm ticket tiers/deadlines and approved invite links. | `kb-dec18-dec19` | `chapter_admin`, `technical_lead`, `partnerships` | `open` |

### 5.2 Resolved Decisions Log (Locked Historical Memory — Do Not Regress)

Seed these 9 resolved facts into Global Memory so agents never revert to superseded `.docs/` drafts:

1. **`RES-2026-12-01-A`:** Dec 5 speaker full display names confirmed as **Siman Giri**, **Vo Tu Duc**, and **Simar Preet Singh**.
2. **`RES-2026-12-01-B`:** Dec 5 **Track 4 Builder Zone** confirmed as **always open in parallel** (`Brit Cafe`, `10:30 AM – 4:45 PM`) for both Builders and Developers.
3. **`RES-2026-12-01-C`:** Exact Dec 5 timetable (`8:00 AM–8:00 PM` NPT) and Islington College rooms confirmed (`Kumari Hall`, `LT-04`, `LT-05`, `LT-06`, `Brit Cafe`); earlier draft buffers (`Company Spaces x2`, `11:00–11:15`, `2:30–2:45`) removed.
4. **`RES-2026-12-01-D`:** Official 51 participant codelabs + 3 facilitator decks cataloged; Workshop #1 & #2 recordings recovered; MLH OrganizerHQ & Gemini Partner rules documented; `goo.gle/builders`, `goo.gle/devfest26-attendee`, and `g.dev/ai/vibecode-np` verified.
5. **`RES-2026-12-02-A`:** **Siman Giri** (`LT-04`, Block 1) confirmed title & abstract (*From Next Token to Real Action: What Agents Are and How They Work*).
6. **`RES-2026-12-02-B`:** **Vo Tu Duc** (`LT-05`, Block 1) 19-slide deck, companion doc, codelab, and live Cloud Run AI Barista demo archived.
7. **`RES-2026-12-02-C`:** **Simar Preet Singh** (`LT-06`, Block 2) 4-page Participant Guide, **Hisaab (`हिसाब`)** app, codelab, starter/solution zips, and 3 tracks (A/B/C) archived.
8. **`RES-2026-12-04-A`:** Official Agents of Change Handbook confirmed: Gemini API/AI Studio/Antigravity challenge, mandatory Gemini API for MLH/winners, 5 example use cases, 30%/40%/30% rubric, 1 entry/team, `$5/day` credits (`Dec 6–15`) at `g.dev/credits/gdg-kathmandu-agents-of-change-2026` & `-2`, GDG form `goo.gle/gdg-buildathon-form` (Dec 15 cutoff), Dec 17 Finalists, Dec 18 Presentations & Winners.
9. **`RES-2026-12-05-A`:** MLH registration (`events.mlh.com/events/15954-agent-of-change-buildathon-nepal`), MLH submission URL (`mlh.com/events/agent-of-change-buildathon-nepal?tab=challenges`), and Aatiz Ghimire's 29-slide deck + GitHub repo confirmed.
10. **`RES-2026-12-05-B` *(from Judging Report)*:** Official MLH Buildathon Winners calibrated across 37 valid submissions: **Thug Check** (Builder Winner, `90.0/100`, Kritagya Basnet & Anish Karmacharya) and **Notice Sathi** (Developer Winner, `85.0/100`, Manish Shrestha).

### 5.3 Non-Negotiable Global Memory Guardrails (Always-Injected System Rules)

| Rule ID | Guardrail Name | Mandatory Workspace Rule | Forbidden Patterns / Triggers |
| :--- | :--- | :--- | :--- |
| `GM-01` | **Dec 1, 2026 Gemini Model Migration** | **NEVER** recommend, scaffold, or pin `gemini-2.5-pro` or `gemini-2.5-flash` (auto-routed to `gemini-3.8-flash` / `gemini-3.5-flash-lite` at new pricing). Always pin **`gemini-4-hydrogen`**, **`gemini-4-neon`**, **`gemini-4-carbon`**, **`gemini-4-argon`**, or **`gemini-3.8-flash`**. | `gemini-2.5-pro`, `gemini-2.5-flash` |
| `GM-02` | **Evidence Priority & Draft Blocking** | Enforce `published` > `organizer_provided` > `draft`. Never state Draft policies or internal speaker coordination notes as confirmed public facts; tag unconfirmed drafts `[PENDING CONFIRMATION]`. | Publishing WhatsApp status, Damian Sire travel notes, draft Devpost rules, or unassigned nomination titles as confirmed |
| `GM-03` | **Exact Dec 5 Build Zones & Rooms** | Always preserve exact room-to-zone bindings: **`Kumari Hall`** (Kickoff `10:00–10:30 AM`), **`LT-04`** (`Agentic AI & Developer Tooling`), **`LT-05`** (`AI on Cloud & Product Engineering`), **`LT-06`** (`Web, Mobile & Applied AI`), and **`Brit Cafe`** (`Builder Zone` — **Always Open in Parallel `10:30 AM – 4:45 PM`**). | Older `Product & UX / AI / Cloud & Firebase / Web / Mobile` splits used as room names; outdated `11:30–4:00` hours |
| `GM-04` | **Dual Audience Positioning** | Always include and respect both **Builders** (non-coders / vibe coding with Stitch & AI Studio) and **Developers** (programmers / Antigravity, ADK, MCP, Cloud Run) across all public comms and invitations. | Developer-only framing; excluding non-coders |
| `GM-05` | **Event & Form Disambiguation** | Always separate **Dec 5: Agents of Change: Buildathon**, **Dec 18: Doomsday Buildathon** (authoritative showcase date), and **Dec 19: Main Festival**. Keep `forms.gle/E8pidJNnysTVJfBc8` strictly for Dec 19; block `forms.gle/5iu7cq8EGY9mt6c46` until verified; never reuse DevFest 2025 logistics. | Mixing Dec 5/18/19 dates/forms; DevFest 2025 references |
| `GM-06` | **Public-Safe Sponsor & Financial Rules** | Use exact billing tiers (**Powered By:** Niural AI & Red Bull; **In Association with:** UBA Solutions; **Hack Days Partner (Buildathon only):** MLH; **Supported By (Buildathon only):** Google Gemini; **Venue Partner:** Islington College). Keep monetary amounts, exact in-kind counts, and accounting notes strictly out of public copy. | Dollar/NPR sponsor amounts; applying MLH/Gemini Buildathon tier to Dec 19 |
| `GM-07` | **MLH OrganizerHQ & Gemini API Mandate** | For Dec 5 MLH Hack Day, **OrganizerHQ** is the sole system of record (`mlh.com/events/agent-of-change-buildathon-nepal?tab=challenges`) and **Gemini API integration is mandatory** for eligibility/winners. Never substitute `goo.gle/gdg-buildathon-form` or Devpost for OrganizerHQ. | Directing MLH submissions only to Google Forms or Devpost |
| `GM-08` | **Personal Account & Credit Hygiene** | Always remind attendees that Cloud Starter Tier, `$5/day` Cloud Credits, and `goo.gle/builders` require a **personal `@gmail.com`** + **Google Developer Profile (GDP)** (not Workspace/Edu). Never link expired Workshop #2 12-hour credit URLs. | Recommending university/Workspace emails for Starter Tier; reusing Workshop #2 credit links |
| `GM-09` | **Verified Speaker Names & Boundaries** | Always use resolved full names (**Siman Giri**, **Vo Tu Duc**, **Simar Preet Singh**). Never assign unassigned nomination titles to Dec 5; keep *Engineering the Agentic SDLC / MCP* on **Jitendra Gupta (Dec 19)**. | `"Simon Giri"`, `"Vo"`, `"Simar Preet"` in public copy |
| `GM-10` | **Immutable Source Provenance** | Never modify raw archived source documents (`.docs/`). Record newly confirmed decisions in Global Memory / `open-decisions` rather than mutating static system guardrails. | Overwriting raw provenance artifacts |

---

## 6. Visual Brand Tokens (Social Post Designer Studio & Handbooks)

Googly supports **two official DevFest Nepal 2026 visual themes** extracted directly from `context/curriculum-and-tech-rules.md`, `deliverables/md_to_pdf.py`, `deliverables/DevFest_Nepal_2026_Stage_Slideshow.html`, and the 6 published speaker posters in `speaker-post/*.jpg`.

### 6.1 Typography System (Shared Across Both Themes)

| Role | Font Family | Weights | CSS / Rendering Rules |
| :--- | :--- | :--- | :--- |
| **Display / Headings / Badges** | `Google Sans` *(fallbacks: `Product Sans`, `Plus Jakarta Sans`, sans-serif)* | `500`, `700`, `800`, `900` | Tight display tracking `-0.02em` to `-0.03em`; uppercase pills use `+0.04em` to `+0.16em` |
| **Body / Captions / UI** | `Google Sans Text` *(fallbacks: `Inter`, `-apple-system`, sans-serif)* | `400`, `500`, `700` | Line height `1.44`–`1.48`; print exact color adjust enabled |
| **Code / URLs / Room Codes** | `JetBrains Mono` *(fallback: `ui-monospace`, `Menlo`, monospace)* | `400`, `500` | **Mandatory:** `font-variant-ligatures: none; font-feature-settings: "liga" 0, "calt" 0;` (prevents mangling URLs/arrows) |

Google Fonts Import URL:
```text
https://fonts.googleapis.com/css2?family=Google+Sans:wght@500;700&family=Google+Sans+Text:wght@400;500;700&family=JetBrains+Mono:wght@400;500&display=swap
```

---

### 6.2 Theme A — Neo-Tactile Google Blueprint (Light Theme)

**Use For:** Participant Handbooks, Speaker Guides, Educational Instagram/LinkedIn Carousels, Codelab Quick-Cards, LinkedIn Builder Cards (`1200×630`).  
**Source:** `deliverables/md_to_pdf.py` & `context/curriculum-and-tech-rules.md` (Section 6).

| Token Group | Token Name | Value | Usage |
| :--- | :--- | :--- | :--- |
| **Google 4-Color Bar** | `--g-blue` / `--g-red` / `--g-yellow` / `--g-green` | `#4285f4` / `#ea4335` / `#fbbc04` / `#34a853` | 6px 4-column top accent strip on Cover Cards & 4px Step Card bars |
| **Primary Frame & Ink** | `--blueprint-navy` | `#20344b` | Card borders (`2px solid`), hard tactile shadows, table headers, section number badges |
| **Body Ink & Muted** | `--ink-body` / `--ink-sub` / `--ink-muted` | `#2d3748` / `#475569` / `#64748b` | Body text, cover subtitle, page footers |
| **Surfaces & Borders** | `--surface-white` / `--surface-tint` / `--border-subtle` | `#ffffff` / `#f8fafc` / `#e2e8f0` (`#cbd5e1` boxes) | Cards, metadata tiles, zebra table rows |
| **Hard Tactile Shadows** | `--shadow-cover` / `--shadow-card` / `--shadow-step` | `5px 5px 0 #20344b` / `3px 3px 0 #20344b` / `2.5px 2.5px 0 #20344b` | Zero-blur Neo-Tactile offset shadows |
| **Persona: Builders** | `--builder-bg` / `--builder-fg` / `--builder-border` | `#fef7e0` / `#b06000` / `#fde68a` | Builders card header & `No / Low Code` amber pill |
| **Persona: Developers** | `--dev-bg` / `--dev-fg` / `--dev-border` | `#e8f0fe` / `#1a73e8` / `#bfdbfe` | Developers card header & `Code & Agents` blue pill |
| **Track 1 (`LT-04`)** | `--track1-accent` / `--track1-bg` | `#1a73e8` / `#eff6ff` | Agentic AI & Developer Tooling banner (`5px` left bar) |
| **Track 2 (`LT-06`/`LT-05`)** | `--track2-accent` / `--track2-bg` | `#188038` / `#ecfdf5` | Green track banner (`5px` left bar) |
| **Track 3 (`LT-05`/`LT-06`)** | `--track3-accent` / `--track3-bg` | `#d97706` / `#fffbeb` | Amber track banner (`5px` left bar) |
| **Track 4 (`Brit Cafe`)** | `--track4-accent` / `--track4-bg` / `--bz-bg` | `#0f766e` / `#f0fdfa` / `#e6f4ea` | Always-Open Builder Zone banner (`2px solid #0f766e`, `3px 3px 0 #20344b`) |
| **Alert / Migration Callout** | `--alert-accent` / `--alert-bg` | `#d93025` / `#fce8e6` | Critical alerts (Dec 1 Gemini 2.5 migration, venue discrepancies) |
| **Info Callout & Code** | `--callout-bg` / `--code-bg` / `--pre-bg` | `#f0f4fa` / `#eef2f7` / `#f4f7fb` | Blockquotes (`4px solid #4285f4`), inline code, fenced prompt blocks |
| **Corner Radii** | `--radius-cover` / `--radius-card` / `--radius-pill` | `14px` / `10px–11px` / `999px` | Cover hero, persona/step cards, uppercase badges |

---

### 6.3 Theme B — Dark Blocky / Cosmic DevFest Stage (Dark Theme)

**Use For:** Official Social Media Speaker Posters (`1080×1350` / `1638×2048`), Event Countdowns, Sponsor Spotlights, Stage Slideshows (`1920×1080`), Winner Announcements.  
**Source:** `speaker-post/*.jpg`, `deliverables/DevFest_Nepal_2026_Stage_Slideshow.html`, `context/event-calendar-and-links.md` (`Dark, Blocky Aesthetic, Skeuomorphic`).

| Token Group | Token Name | Value | Usage |
| :--- | :--- | :--- | :--- |
| **Canvas Backgrounds** | `--navy-deep` / `--navy-mid` / `--navy-light` | `#070d1c` / `#0d1730` / `#132245` | Primary poster & stage background (`radial-gradient` from `#101e3f` → `#091228` → `#060b18`) |
| **Frosted Dark Card** | `--card-dark-surface` | `rgba(15, 23, 42, 0.84)` + `backdrop-filter: blur(12px)` | Room cards, Builder Zone stage cards, topic containers |
| **Foreground Ink** | `--ink-white` / `--ink-soft` / `--ink-muted-dark` | `#ffffff` (`#f8fafc`) / `#e2e8f0` (`#cbd5e1`) / `#94a3b8` | Speaker names, topic headlines, bios, eyebrows |
| **DevFest Scalloped Top Ribbon** | `--ribbon-spectrum` | `linear-gradient(90deg, #CBCE2C 0%, #22BA5E 18%, #F8B92A 35%, #EB3949 52%, #D4406E 68%, #4285F4 84%, #02A8F2 100%)` | Signature top scalloped wave border across ALL speaker posters & stage slides |
| **Buildathon Gold–Orange Gradient** | `--grad-buildathon` | `linear-gradient(95deg, #fde68a 0%, #fbbf24 38%, #fb923c 78%, #f97316 100%)` | "Buildathon" hero title, `Speaker` pill, `Topic:` badge, speaker photo frame shadow, topic outline stroke, footer icon circles |
| **Heading Spectrum Gradient** | `--grad-heading-cool` | `linear-gradient(90deg, #60a5fa, #34d399, #fbbf24)` | Highlighted span accents on sponsor/event slides |
| **Dark Zone Accent — `LT-04`** | `--zone-lt04-accent` / `--zone-lt04-glow` | `#4285F4` / `rgba(66, 133, 244, 0.32)` | Agentic AI & Developer Tooling room card border & ambient aura |
| **Dark Zone Accent — `LT-05`** | `--zone-lt05-accent` / `--zone-lt05-glow` | `#34A853` / `rgba(52, 168, 83, 0.30)` | AI on Cloud & Product Engineering room card border & ambient aura |
| **Dark Zone Accent — `LT-06`** | `--zone-lt06-accent` / `--zone-lt06-glow` | `#FBBC04` / `rgba(251, 188, 4, 0.28)` | Web, Mobile & Applied AI room card border & ambient aura |
| **Dark Zone Accent — `Brit Cafe`** | `--zone-brit-accent` / `--zone-brit-glow` | `#EA4335` / `rgba(234, 67, 53, 0.22)` | Builder Zone pill, card border (`3px solid`), and glow |
| **Sponsor Logo Dock** | `--dock-white` / `--dock-ring` | `#ffffff` + `0 0 0 3px rgba(251, 188, 4, 0.65)` | High-contrast rounded (`26px–30px`) white containers ensuring sponsor logo legibility on dark navy |
| **DevFest Lockup** | `{ DevFest [GDG → Nepal 2026] }` | White curly braces `{ }`, `DevFest` bold white, GDG 4-color brackets `< >`, blue-to-green arrow `→`, rainbow-gradient `Nepal` + white `2026` pill | Top-right brand mark on all Dark Blocky speaker & event posters |

---

### 6.4 Social Post Designer Studio — Canvas Presets & Template Blueprints

| Template ID | Canvas Size (Aspect) | Default Theme | Target Channels | Editable Slots |
| :--- | :--- | :--- | :--- | :--- |
| `tpl-speaker-portrait` | `1080×1350` (4:5; Hi-Res `1638×2048`) | **Dark Blocky** | Instagram Feed, Facebook, LinkedIn | Event Title, Speaker Portrait (cutout on white rounded card w/ gold-orange offset frame), `Speaker` Pill, Full Name, Bio/Role, `Topic:` Text, Time (`09:00 AM - 5:00 PM`), Date (`5th December, 2026`), Venue (`Islington College`) |
| `tpl-event-announcement` | `1080×1080` (1:1) | **Dark Blocky** or **Neo-Tactile** | Instagram, X, Discord | Top Scalloped Ribbon / Google 4-Color Bar, Hero Headline, Builders + Developers Badges, Date/Time/Venue Strip, CTA URL |
| `tpl-linkedin-builder-card` | `1200×630` (1.91:1) | **Neo-Tactile Blueprint** | LinkedIn, OG Meta, Builder Showcase | 4-Color Google Bar, Navy Frame (`5px 5px 0 #20344b`), Builder/Project Name, Track Badge, Tech Stack Chips (`Gemini 4` / `ADK` / `Cloud Run`), GDG Kathmandu Logo |
| `tpl-edu-carousel-slide` | `1080×1350` (4:5) | **Neo-Tactile Blueprint** | Instagram & LinkedIn Carousels | Numbered Section Badge (`sec-num`), Builders vs. Developers 2-Col Split or 3-Step (`Think → Build → Publish`) Cards, Monospace URL Footer |
| `tpl-sponsor-spotlight` | `1080×1080` or `1920×1080` | **Dark Blocky** | Social Feeds & Stage Display | Tier Label (`Powered By` / `In Association with` / `Hack Days Partner` / `Supported By` / `Venue Partner`), Rounded White Logo Dock (`#ffffff`), Event Scope Tag |
| `tpl-stage-speaker-room` | `1920×1080` (16:9) | **Dark Blocky** | Venue Projectors (`Kumari Hall`, `LT-04/05/06`) | Top Scalloped Ribbon, Zone Aura Glow, Speaker Photo + Name + Topic (Left), Giant Room Code Card (`LT-04` / `LT-05` / `LT-06` / `Brit Cafe`) (Right) |

### 6.5 Published Reference Speaker Posters (`speaker-post/` Gallery Seed)

Pre-seed these 6 official posters from `devfest-nepal-2026/speaker-post/` as visual reference benchmarks in the Social Post Designer Studio:

| Filename | Dimensions | Speaker | Poster Subtitle / Bio | Poster Topic |
| :--- | :---: | :--- | :--- | :--- |
| `925136332_1613797007442405_6186155781741351012_n.jpg` | `1080×1350` | **Rashika Karki** | Software Engineer @ Major League Hacking \| Lead Organizer at CNCF Kathmandu | *The art of building software that didn't exist yesterday using Gemini* |
| `925274546_1613716857450420_1446487267917932023_n.jpg` | `1638×2048` | **Akansha Jain** | Software Developer \| Google WTM Ambassador | *Build an AI Agent That Lives on Your Phone* |
| `927679438_1613676167454489_3987556764948359450_n.jpg` | `1638×2048` | **Simar Preet Singh** | Software Engineer \| React · Angular · Nodejs · AI Engineer \| Speaker & GDG Jalandhar Organiser \| Open to Remote | *Function Calling with Gemini: Let Your App's Features Become Tools* |
| `927854986_1613756814113091_3860130225964747363_n.jpg` | `1638×2048` | **Vo Tu Duc** | Google Developer Expert \| AppSheet \| Apps Script \| Google Cloud | *Build Zone: Deploying Your First Production RAG Agent with Google ADK & Cloud Run* |
| `932123272_1613225264166246_3540110141925003000_n.jpg` | `1638×2048` | **Siman Giri** | Machine Learning Engineer, Computer Vision, Data Science, Computational Neuroscience | *From Next Token to Real Action: What Agents Are and How They Work* |
| `934750607_1613174534171319_3713177034875446982_n.jpg` | `1638×2048` | **Aatiz Ghimire** | AI Infra \| HPC \| Cyber \| Weather \| Robotics \| PCB/SoC | *Local Multi-Agent Systems with Google ADK & Ollama* |

*(All 6 posters share the identical bottom metadata footer: `09:00 AM - 5:00 PM` · `5th December, 2026` · `Islington College`.)*

### 6.6 Machine-Readable Brand Token JSON (Direct Frontend Seed)

```json
{
  "brand": {
    "organization": "GDG Kathmandu",
    "eventSeries": "DevFest Nepal 2026",
    "themeTagline": "Build, Secure, Scale",
    "googleCore": {
      "blue": "#4285f4",
      "red": "#ea4335",
      "yellow": "#fbbc04",
      "green": "#34a853"
    },
    "typography": {
      "display": "\"Google Sans\", \"Product Sans\", \"Plus Jakarta Sans\", sans-serif",
      "body": "\"Google Sans Text\", \"Inter\", -apple-system, BlinkMacSystemFont, sans-serif",
      "mono": "\"JetBrains Mono\", ui-monospace, SFMono-Regular, Menlo, monospace",
      "monoLigatures": "none"
    }
  },
  "themes": {
    "neoTactileBlueprint": {
      "mode": "light",
      "bgCanvas": "#ffffff",
      "bgSubtle": "#f8fafc",
      "frameNavy": "#20344b",
      "inkPrimary": "#2d3748",
      "inkSecondary": "#475569",
      "inkMuted": "#64748b",
      "borderSubtle": "#e2e8f0",
      "shadows": {
        "cover": "5px 5px 0 #20344b",
        "card": "3px 3px 0 #20344b",
        "step": "2.5px 2.5px 0 #20344b"
      },
      "personas": {
        "builders": { "bg": "#fef7e0", "fg": "#b06000", "border": "#fde68a" },
        "developers": { "bg": "#e8f0fe", "fg": "#1a73e8", "border": "#bfdbfe" }
      },
      "tracks": {
        "track1": { "accent": "#1a73e8", "bg": "#eff6ff" },
        "track2": { "accent": "#188038", "bg": "#ecfdf5" },
        "track3": { "accent": "#d97706", "bg": "#fffbeb" },
        "track4BuilderZone": { "accent": "#0f766e", "bg": "#f0fdfa", "bannerBg": "#e6f4ea" }
      },
      "alert": { "accent": "#d93025", "bg": "#fce8e6" }
    },
    "darkBlockyStage": {
      "mode": "dark",
      "navyDeep": "#070d1c",
      "navyMid": "#0d1730",
      "navyLight": "#132245",
      "cardSurface": "rgba(15, 23, 42, 0.84)",
      "inkPrimary": "#ffffff",
      "inkSecondary": "#e2e8f0",
      "inkMuted": "#94a3b8",
      "ribbonSpectrum": ["#CBCE2C", "#22BA5E", "#F8B92A", "#EB3949", "#D4406E", "#4285F4", "#02A8F2"],
      "buildathonGradient": ["#fde68a", "#fbbf24", "#fb923c", "#f97316"],
      "headingGradient": ["#60a5fa", "#34d399", "#fbbf24"],
      "zoneAccents": {
        "LT-04": { "accent": "#4285F4", "glow": "rgba(66, 133, 244, 0.32)" },
        "LT-05": { "accent": "#34A853", "glow": "rgba(52, 168, 83, 0.30)" },
        "LT-06": { "accent": "#FBBC04", "glow": "rgba(251, 188, 4, 0.28)" },
        "BritCafe": { "accent": "#EA4335", "glow": "rgba(234, 67, 53, 0.22)" }
      },
      "sponsorDockBg": "#ffffff"
    }
  }
}
```
