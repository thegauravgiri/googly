from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import AsyncSessionLocal
from app.models import (
    EventSpace,
    KbDocument,
    KbRevision,
    Memory,
    Reference,
    Skill,
    SocialDesign,
    User,
    WorkspaceSettings,
    utcnow,
)
from app.security import hash_password_async

logger = logging.getLogger("googly.seed")


@dataclass(frozen=True)
class KbSeedSpec:
    slug: str
    rel_path: str
    title: str
    category: str
    evidence_tag: str
    tags: tuple[str, ...]
    fallback_md: str
    summarize_judging_report: bool = False


# 15 Authoritative DevFest Nepal 2026 KB Documents (STRICTLY excluding PII CSVs/XLSX)
KB_SEED_SPECS: tuple[KbSeedSpec, ...] = (
    KbSeedSpec(
        slug="agents-routing",
        rel_path="AGENTS.md",
        title="DevFest Nepal 2026 Workspace Routing Map & Non-Negotiable Constraints",
        category="Governance & Routing",
        evidence_tag="organizer_provided",
        tags=("routing", "guardrails", "evidence-tags", "gemini-migration", "dec5-rooms"),
        fallback_md=(
            "# DevFest Nepal 2026 Workspace Routing Map\n\n"
            "Enforce Evidence Priority: `published` > `organizer_provided` > `draft`.\n"
            "Rooms: `Kumari Hall`, `LT-04`, `LT-05`, `LT-06`, `Brit Cafe` (Always-Open Builder Zone 10:30 AM - 4:45 PM).\n"
            "Never recommend `gemini-2.5-*`; pin `gemini-4-*` or `gemini-3.8-flash`.\n"
        ),
    ),
    KbSeedSpec(
        slug="series-overview",
        rel_path="README.md",
        title="DevFest Nepal 2026 — GDG Kathmandu Overview & Quick Resources",
        category="Event Overview",
        evidence_tag="published",
        tags=("overview", "event-series", "dec5", "dec18", "dec19", "badges", "codelabs"),
        fallback_md=(
            "# DevFest Nepal 2026 — Build, Secure, Scale\n\n"
            "GDG Kathmandu flagship series spanning Nov 2026 – Jan 2027 at Islington College, Kathmandu.\n"
            "- Dec 5: Agents of Change: Buildathon\n"
            "- Dec 18: Doomsday Buildathon\n"
            "- Dec 19: DevFest Nepal 2026 Main Festival\n"
        ),
    ),
    KbSeedSpec(
        slug="event-calendar-and-links",
        rel_path="context/event-calendar-and-links.md",
        title="Official Event URLs, Venue, Visual Theme & Nov–Jan Calendar",
        category="Event Operations",
        evidence_tag="published",
        tags=("calendar", "urls", "venue", "islington", "workshops", "recordings", "cfp", "mlh"),
        fallback_md=(
            "# Official Event URLs & Calendar\n\n"
            "- Chapter: https://gdg.community.dev/gdg-kathmandu/\n"
            "- Venue: Islington College, Kamal Margha, Kathmandu (https://maps.app.goo.gl/bBkUEZP6FciKaC7T8)\n"
        ),
    ),
    KbSeedSpec(
        slug="dec5-buildathon",
        rel_path="context/dec5-buildathon.md",
        title="Dec 5 Agents of Change: Buildathon — Format, Timetable & Audiences",
        category="Event Operations",
        evidence_tag="organizer_provided",
        tags=("dec5", "buildathon", "timetable", "builders", "developers", "brit-cafe", "rooms", "passport"),
        fallback_md=(
            "# Dec 5 Agents of Change: Buildathon\n\n"
            "Authoritative timetable (8:00 AM – 8:00 PM NPT) at Islington College:\n"
            "- Kumari Hall: Kickoff (10:00–10:30 AM)\n"
            "- LT-04: Agentic AI & Developer Tooling\n"
            "- LT-05: AI on Cloud & Product Engineering\n"
            "- LT-06: Web, Mobile & Applied AI\n"
            "- Brit Cafe: Always-Open Parallel Builder Zone (10:30 AM – 4:45 PM)\n"
        ),
    ),
    KbSeedSpec(
        slug="dec5-speakers",
        rel_path="context/dec5-speakers.md",
        title="Dec 5 Confirmed Speakers, Session Specs, Prerequisites & Stamp Criteria",
        category="Speakers & Curriculum",
        evidence_tag="organizer_provided",
        tags=("dec5", "speakers", "siman-giri", "vo-tu-duc", "akansha-jain", "aatiz-ghimire", "rashika-karki", "simar-preet-singh"),
        fallback_md=(
            "# Dec 5 Confirmed Speakers\n\n"
            "- Siman Giri (LT-04, 12:15–1:45): From Next Token to Real Action\n"
            "- Vo Tu Duc (LT-05, 12:15–1:45): Production RAG Agent with Google ADK & Cloud Run\n"
            "- Akansha Jain (LT-06, 12:15–1:45): Build an AI Agent That Lives on Your Phone\n"
            "- Aatiz Ghimire (LT-04, 2:30–3:30): Local Multi-Agent Systems with Google ADK & Ollama\n"
            "- Rashika Karki (LT-05, 2:30–3:30): Building software that didn't exist yesterday using Gemini\n"
            "- Simar Preet Singh (LT-06, 2:30–3:30): Function Calling with Gemini\n"
        ),
    ),
    KbSeedSpec(
        slug="curriculum-and-tech-rules",
        rel_path="context/curriculum-and-tech-rules.md",
        title="Curriculum, Starter Prompts, Technical Rules & Visual Design System",
        category="Speakers & Curriculum",
        evidence_tag="organizer_provided",
        tags=("curriculum", "starter-prompts", "gemini-4", "starter-tier", "cloud-credits", "design-system", "neo-tactile"),
        fallback_md=(
            "# Curriculum, Technical Rules & Visual Design System\n\n"
            "Dec 1, 2026 Policy: Pin `gemini-4-hydrogen`, `gemini-4-neon`, `gemini-4-carbon`, `gemini-4-argon`, or `gemini-3.8-flash`.\n"
            "Personal `@gmail.com` + Google Developer Profile required for Cloud Starter Tier and daily credits.\n"
        ),
    ),
    KbSeedSpec(
        slug="codelabs-catalog",
        rel_path="context/codelabs-catalog.md",
        title="Complete Dec 5 Participant Codelabs Catalog (51 Codelabs + 3 Facilitator Decks)",
        category="Speakers & Curriculum",
        evidence_tag="published",
        tags=("codelabs", "facilitator-decks", "lt-04", "lt-05", "lt-06", "adk", "mcp", "cloud-run", "flutter", "bigquery"),
        fallback_md=(
            "# Dec 5 Participant Codelabs Catalog\n\n"
            "51 curated codelabs grouped across LT-04, LT-05, and LT-06 plus 3 Google Slides facilitator decks.\n"
        ),
    ),
    KbSeedSpec(
        slug="submissions-and-showcase",
        rel_path="context/submissions-and-showcase.md",
        title="Project Submissions, Challenge Handbook, Evaluation Rubrics & Showcase Pipeline",
        category="Submissions & Judging",
        evidence_tag="organizer_provided",
        tags=("submissions", "mlh", "organizerhq", "rubrics", "cloud-credits", "dec15", "dec17", "dec18"),
        fallback_md=(
            "# Project Submissions & Showcase Pipeline\n\n"
            "MLH OrganizerHQ is mandatory for Dec 5 Hack Day submissions; Gemini API usage is mandatory for winners.\n"
            "Rubric: 30% Problem / 40% Solution & Gemini API / 30% Uniqueness.\n"
        ),
    ),
    KbSeedSpec(
        slug="dec18-and-dec19",
        rel_path="context/dec18-and-dec19.md",
        title="Dec 18 Doomsday Buildathon, Dec 19 Main Festival & Jan 2027 30 Days of Building",
        category="Event Operations",
        evidence_tag="organizer_provided",
        tags=("dec18", "doomsday", "dec19", "main-festival", "30-days", "speakers", "showcase"),
        fallback_md=(
            "# Dec 18 Doomsday Buildathon & Dec 19 Main Festival\n\n"
            "- Dec 18: Doomsday Buildathon (151 pax, 5 finalist demos + 3 tracks)\n"
            "- Dec 19: DevFest Nepal 2026 Main Festival (350 pax, single main track)\n"
        ),
    ),
    KbSeedSpec(
        slug="team-and-logistics",
        rel_path="context/team-and-logistics.md",
        title="GDG Kathmandu Leadership, Working Teams, JDs, Volunteers, Sponsors & Physical Kit",
        category="Team & Partners",
        evidence_tag="organizer_provided",
        tags=("team", "roster", "jds", "volunteers", "sponsors", "partners", "swag", "public-safe"),
        fallback_md=(
            "# GDG Kathmandu Team & Partners\n\n"
            "Powered By: Niural AI & Red Bull · In Association with: UBA Solutions · "
            "Hack Days Partner (Buildathon): MLH · Supported By (Buildathon): Google Gemini · Venue Partner: Islington College.\n"
        ),
    ),
    KbSeedSpec(
        slug="open-decisions",
        rel_path="state/open-decisions.md",
        title="Open Decisions & Pending Organizer Handoffs",
        category="State & Decisions",
        evidence_tag="draft",
        tags=("open-decisions", "blockers", "resolved-log", "governance", "handoffs"),
        fallback_md=(
            "# Open Decisions & Pending Handoffs\n\n"
            "Check active venue, form URL (`forms.gle/5iu7cq8EGY9mt6c46`), speaker materials, MLH/Devpost, and Dec 18/19 blockers before publishing.\n"
        ),
    ),
    KbSeedSpec(
        slug="dec5-participant-handbook",
        rel_path="deliverables/dec5_buildathon_participant_handbook.md",
        title="Dec 5 Buildathon Participant Handbook",
        category="Deliverables & Runbooks",
        evidence_tag="published",
        tags=("deliverable", "handbook", "dec5", "participants", "neo-tactile"),
        fallback_md="# Dec 5 Buildathon Participant Handbook\n\nParticipant field guide for Builders & Developers.\n",
    ),
    KbSeedSpec(
        slug="dec5-speaker-event-format-guide",
        rel_path="deliverables/dec5_buildathon_speaker_event_format_guide.md",
        title="Dec 5 Buildathon Speaker & Event Format Guide",
        category="Deliverables & Runbooks",
        evidence_tag="organizer_provided",
        tags=("deliverable", "speaker-guide", "dec5", "tracks", "brit-cafe"),
        fallback_md="# Dec 5 Buildathon Speaker & Event Format Guide\n\nOps playbook for plenary speakers, track leads, and Brit Cafe mentors.\n",
    ),
    KbSeedSpec(
        slug="dec5-hosting-script",
        rel_path="deliverables/dec5_buildathon_hosting_script.md",
        title="Dec 5 Buildathon 2-Host Stage Hosting Script",
        category="Deliverables & Runbooks",
        evidence_tag="organizer_provided",
        tags=("deliverable", "hosting-script", "mc", "stage", "dec5", "partner-billing"),
        fallback_md="# Dec 5 Buildathon Hosting Script\n\n2-Host MC stage script with official partner billing card and campus cheat sheet.\n",
    ),
    KbSeedSpec(
        slug="mlh-buildathon-judging-report",
        rel_path="deliverables/MLH_Buildathon_Judging_Report.md",
        title="MLH Buildathon Judging Report — Executive Summary & Official Winners",
        category="Submissions & Judging",
        evidence_tag="organizer_provided",
        tags=("judging", "mlh", "winners", "thug-check", "notice-sathi", "calibration"),
        fallback_md=(
            "# MLH Buildathon Judging Report — Executive Summary\n\n"
            "- Scope: 37 real submissions (12 Builder, 22 Developer, 3 Needs Review).\n"
            "- Official Builder Winner: **Thug Check** (90.0/100, Kritagya Basnet & Anish Karmacharya).\n"
            "- Official Developer Winner: **Notice Sathi** (85.0/100, Manish Shrestha).\n"
        ),
        summarize_judging_report=True,
    ),
)


def _extract_judging_summary(raw_md: str) -> str:
    """Keep executive winners, cross-panel calibration, and score tables cleanly summarized."""
    lines = raw_md.splitlines()
    out: list[str] = []
    in_table_section = False
    for idx, line in enumerate(lines):
        if idx < 39:
            out.append(line)
            continue
        if line.startswith("## Developer Submissions") or line.startswith("## Needs Review"):
            out.append("")
            out.append(line)
            in_table_section = True
            continue
        if in_table_section:
            if line.startswith("### "):
                in_table_section = False
                continue
            out.append(line)
    out.append("")
    out.append(
        "> *Full per-repository technical audit logs are archived in `deliverables/MLH_Buildathon_Judging_Report.md`.*"
    )
    return "\n".join(out).strip() + "\n"


def _load_seed_markdown(spec: KbSeedSpec, source_dir: Path) -> str:
    candidate = source_dir / spec.rel_path
    if candidate.is_file():
        raw = candidate.read_text(encoding="utf-8")
        if spec.summarize_judging_report:
            return _extract_judging_summary(raw)
        return raw
    return spec.fallback_md


# ---------------------------------------------------------------------------
# 6 Built-in GDG Skills (3 from devfest-nepal-2026/skills + 3 Community Role Skills)
# ---------------------------------------------------------------------------

SOCIAL_MEDIA_DESIGNER_SKILL_MD = """---
name: social-media-designer
description: Antigravity-style hybrid creative workflow for designing bespoke GDG Kathmandu social media posts, speaker cards, countdowns, sponsor spotlights, and bilingual captions directly in Chat using Gemini image generation + live versioned HTML/CSS artifacts.
---

# Social Media Designer Skill (Antigravity Hybrid Creative Workflow)

Load and follow this workflow when creating visual post layouts, speaker spotlights, event countdowns, recap carousels, posters, or social captions (Instagram, Facebook, LinkedIn, X/Twitter, Stories) for DevFest Nepal 2026 directly inside Googly Chat.

## Required Context Reads First

1. Read `state/open-decisions.md` to confirm public-readiness of venues, speakers, and links.
2. Read `context/dec5-speakers.md` and/or `context/dec18-and-dec19.md` for verified speaker names, bios, titles, and rooms.
3. Read `context/team-and-logistics.md` (Section 4) for exact sponsor/partner billing tiers.
4. Read `context/curriculum-and-tech-rules.md` (Section 6) for exact DevFest Nepal 2026 visual brand tokens.

## Hybrid Creative Workflow (HTML/CSS Artifacts + Gemini Image Generation)

Googly Chat combines **pixel-perfect HTML5/CSS rendering** (`render_html_artifact`) with **Gemini AI image generation & remixing** (`generate_image`, backed by `gemini-nano-banana-3`) and **multimodal pasted/uploaded assets** (`list_chat_assets`).

1. **Inspect Available Assets First:**
   - Check the **Assets in This Chat** section of your context (or call `list_chat_assets`) before generating anything new.
   - If the organizer pasted or uploaded a speaker photo, sponsor logo, event photo, or reference graphic, reuse it directly via its exact `/api/v1/assets/{id}` URL—do NOT hallucinate external image URLs.
2. **When to Call `generate_image` (`gemini-nano-banana-3`):**
   - Generate bespoke visual elements that HTML/CSS cannot draw richly on its own: atmospheric cosmic DevFest backgrounds, 3D/editorial illustrations, Kathmandu skyline silhouettes, stylized abstract textures, or AI-remixed/styled versions of a pasted photo using `reference_asset_ids`.
   - Keep text OUT of generated raster images whenever possible—generate clean artwork/backgrounds with `generate_image`, then overlay razor-sharp typography, badges, dates, rooms, and sponsor bars in HTML/CSS!
   - Always pass the returned `/api/v1/assets/{id}` URL into your HTML/CSS artifact and include its UUID in `asset_ids`.
3. **Render Bespoke Designs via `render_html_artifact`:**
   - Produce a complete, self-contained HTML5 document (`<!DOCTYPE html>`) with exact fixed canvas dimensions matching the target social format (`body { margin: 0; width: Wpx; height: Hpx; overflow: hidden; }`).
   - Embed pasted, uploaded, or generated assets with `<img src="/api/v1/assets/{id}" ...>` or CSS `background-image: url('/api/v1/assets/{id}')`.
   - Use crisp CSS Grid/Flexbox layouts, clean Google-inspired typography (`Plus Jakarta Sans`, `Space Grotesk`, `Inter`, `system-ui`), strong contrast, and zero clipped text.
4. **Iterative Refinement (`v1` -> `v2` -> `v3`):**
   - Whenever the organizer asks to adjust typography, colors, spacing, copy, or swap in a newly pasted logo/photo (e.g., *"make the headline bigger"*, *"put this logo in the top-left"*, *"switch to portrait 4:5"*), start from the **Latest HTML/CSS Artifact in This Chat**, apply the requested edits cleanly, and call `render_html_artifact` again to publish the next versioned iteration.

## Exact Social Media Canvas Dimensions & Aspect Ratios

- **Square Feed (`1:1`):** `1080×1080` — Instagram, Facebook, LinkedIn feed posts & announcement cards.
- **Portrait Feed (`4:5`):** `1080×1350` — Default high-impact Instagram/Facebook speaker spotlights, countdowns, and carousel slides.
- **Landscape / Wide (`16:9`):** `1200×675` — X/Twitter cards, LinkedIn banners, YouTube thumbnails, and event headers.
- **Vertical Story / Reel (`9:16`):** `1080×1920` — Instagram/Facebook Stories, WhatsApp Status, and Reels covers.

## Brand Theme Selection

1. **Dark Blocky / Cosmic DevFest Stage (Default for Social Feeds & Speaker Posters):**
   - Palette: Deep Navy canvas (`#070d1c`–`#0d1730`), top DevFest scalloped spectrum ribbon (`#CBCE2C -> #22BA5E -> #F8B92A -> #EB3949 -> #D4406E -> #4285F4 -> #02A8F2`), warm Buildathon amber-orange gradient (`#fde68a -> #fbbf24 -> #fb923c -> #f97316`), pure white (`#ffffff`) bold typography.
2. **Neo-Tactile Google Blueprint (Default for Educational Carousels, Codelab Guides & Builder Cards):**
   - Palette: Crisp white (`#ffffff`) card inside `2px solid #20344b` frame with hard offset shadow (`5px 5px 0 #20344b`), 6px 4-color Google bar (`#4285f4`, `#ea4335`, `#fbbc04`, `#34a853`), Builders (`#fef7e0`) vs. Developers (`#e8f0fe`) split highlights.

## Mandatory Copy & Brand Guardrails

1. **Exact Verified Identity:** Use full speaker names (**Siman Giri**, **Vo Tu Duc**, **Simar Preet Singh**, **Akansha Jain**, **Aatiz Ghimire**, **Rashika Karki**) and exact room codes (`Kumari Hall`, `LT-04`, `LT-05`, `LT-06`, `Brit Cafe`).
2. **Dual Audience & Event Clarity:** Keep both **Builders** and **Developers** visible; explicitly distinguish **Dec 5 Agents of Change**, **Dec 18 Doomsday Buildathon**, and **Dec 19 Main Festival**.
3. **Sponsor Billing Precision:** Use exact partner labels (**Powered By:** Niural AI & Red Bull; **In Association with:** UBA Solutions; **Hack Days Partner (Buildathon only):** MLH; **Supported By (Buildathon only):** Google Gemini; **Venue Partner:** Islington College). Never attach MLH or Google Gemini Buildathon badges to Dec 19 Main Festival posts without explicit organizer approval.
4. **Caption & Hashtag Pack:** Alongside the rendered HTML/CSS artifact, always provide (a) primary English caption, (b) concise Nepali-friendly/bilingual variant when requested, (c) clean verified URLs only (never expired Workshop #2 credit links or unverified `forms.gle/5iu7cq8EGY9mt6c46`), and (d) standard tags `#DevFestNepal2026 #GDGKathmandu #BuildSecureScale #AIBuilders`.
"""

SPONSOR_OUTREACH_SKILL_MD = """---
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

- **Powered By:** **Niural AI** & **Red Bull** (DevFest Nepal 2026)
- **In Association with:** **UBA Solutions** (DevFest Nepal 2026)
- **Hack Days Partner:** **Major League Hacking (MLH)** (Dec 5 Agents of Change: Buildathon ONLY)
- **Supported By:** **Google Gemini** (Dec 5 Agents of Change: Buildathon ONLY)
- **Venue Partner:** **Islington College** (Dec 5, Dec 18, Dec 19)

## Mandatory Guardrails

1. **Strict Public-Safe Financial & Inventory Privacy:** NEVER include monetary sponsorship amounts, exact in-kind inventory counts, invoice figures, or internal accounting notes in public copy, external emails to other sponsors, or shared KB artifacts.
2. **Scope Isolation:** Keep **MLH (`Hack Days Partner`)** and **Google Gemini (`Supported By`)** scoped strictly to **Agents of Change: Buildathon** unless organizers explicitly expand scope in `state/open-decisions.md`.
3. **No Unapproved Prize Promises:** Verify onboarding email inventory before promising specific MLH/Gemini partner items publicly.
4. **Sponsor Benefit Fulfillment Checklist:** Track logo assets, stage slideshow & backdrop placement, MC script callout, social spotlight, and on-site VIP hospitality owner (Partnership Team: Ashutosh, Ishana, Dilasha).
"""

LOGISTICS_RUNSHEET_SKILL_MD = """---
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
   - **Dec 5 (`8:00 AM–8:00 PM` NPT · 300 pax):** `8:00–9:00` Huddle -> `9:00–10:00` Reg -> `10:00–10:30` Kickoff (`Kumari Hall`) -> `10:30–12:00` Ideation (`Brit Cafe` opens) -> `12:15–1:45` Block 1 (`LT-04`, `LT-05`, `LT-06`, `Brit Cafe`) -> `1:45–2:30` Lunch + `2:00 PM` Group Photo -> `2:30–3:30` Block 2 -> `3:30–5:00` Builder Zone & Wrap-up (`4:45–5:00` Bye Bye) -> `5:00–6:00` Teardown -> `8:00 PM` MLH Submission Cutoff.
   - **Dec 18 (`10:00 AM–6:00 PM` NPT · 151 pax · 3 tracks):** `10:00–11:30` Huddle -> `11:30–12:00` Reg -> `12:00–12:30` Intro & Results -> `12:30–1:30` Demo Space (5 finalists x 10 min) -> `1:30–2:30` Lunch + Photo -> `2:30–4:45` Sessions 1 & 2 -> `4:45–5:00` Townhall + Pizza Party -> `5:00–6:00` Wrap-up.
   - **Dec 19 (`8:00 AM–8:30 PM` NPT · 350 pax · 1 main track):** `8:00–9:00` Huddle -> `10:00–10:45` Reg -> `10:45–11:00` Keynote + Intro -> `11:00–1:00` Sessions/Lightning -> `1:00–1:15` Photo -> `1:15–2:00` Lunch -> `2:00–3:00` Panel -> `3:00–3:40` Lightning 2 & 3 -> `4:00–4:30` Closing + 30 Days Intro -> `4:30–5:30` Networking -> `6:30–8:30` Community Dinner/AfterParty.
2. **3-Desk Mentor Triage (`Brit Cafe` — Track 4):**
   - Desk 1: Account Pre-Flight (personal `@gmail.com`, GDP, Cloud Credits, Starter Tier, Badge check-ins).
   - Desk 2: Builders / Vibe Coding (`g.dev/ai/builderrecipes`, AI Studio, Stitch, local starter prompts).
   - Desk 3: Developers / Debugging (ADK, MCP, Cloud Run IAM, Flutter/Gradle/USB, Ollama/Gemma).
3. **Contingency & Closeout Protocols:**
   - Wi-Fi saturation fallback hotspots, volunteer deployment across 20 Islington Volunteers, and MLH consent-aware closeout photos & receipts.
"""


@dataclass(frozen=True)
class SkillSeedSpec:
    slug: str
    name: str
    description: str
    role_tags: tuple[str, ...]
    rel_path: str | None
    fallback_md: str


SKILL_SEED_SPECS: tuple[SkillSeedSpec, ...] = (
    SkillSeedSpec(
        slug="public-copy",
        name="Public Copy & Comms",
        description="Workflow for drafting participant emails, announcements, registration messages, or GDG event-page copy for DevFest Nepal 2026 without leaking drafts or conflicting links.",
        role_tags=("community_lead", "media", "technical", "partnerships"),
        rel_path="skills/public-copy/SKILL.md",
        fallback_md="---\nname: public-copy\n---\n\n# Public Copy Skill\n\nEnforce Published > Organizer-provided > Draft priority.\n",
    ),
    SkillSeedSpec(
        slug="speaker-ops",
        name="Speaker Operations",
        description="Workflow for onboarding, coordinating, and troubleshooting speakers across Dec 5 Buildathon, Dec 18 Doomsday Buildathon, and Dec 19 Main Festival.",
        role_tags=("community_lead", "technical"),
        rel_path="skills/speaker-ops/SKILL.md",
        fallback_md="---\nname: speaker-ops\n---\n\n# Speaker Operations Skill\n\nUse verified full speaker names and collect missing materials only.\n",
    ),
    SkillSeedSpec(
        slug="handbooks-and-pdfs",
        name="Handbooks & PDF Publishing",
        description="Workflow for updating Dec 5 Buildathon handbooks and regenerating PDFs with Neo-Tactile Google Blueprint styling.",
        role_tags=("community_lead", "technical", "design"),
        rel_path="skills/handbooks-and-pdfs/SKILL.md",
        fallback_md="---\nname: handbooks-and-pdfs\n---\n\n# Handbooks & PDF Generation Skill\n\nPreserve Neo-Tactile Google Blueprint styling.\n",
    ),
    SkillSeedSpec(
        slug="social-media-designer",
        name="Social Media Designer Studio",
        description="Workflow for designing on-brand GDG Kathmandu social media posts, speaker cards, countdowns, sponsor spotlights, and bilingual captions.",
        role_tags=("community_lead", "design", "media"),
        rel_path=None,
        fallback_md=SOCIAL_MEDIA_DESIGNER_SKILL_MD,
    ),
    SkillSeedSpec(
        slug="sponsor-outreach",
        name="Sponsor Outreach & Partnerships",
        description="Workflow for Partnership Team sponsor outreach, benefit fulfillment tracking, stage/social billing verification, and partner hosting briefs.",
        role_tags=("community_lead", "partnerships"),
        rel_path=None,
        fallback_md=SPONSOR_OUTREACH_SKILL_MD,
    ),
    SkillSeedSpec(
        slug="logistics-runsheet",
        name="Logistics & Day-of Runsheet",
        description="Workflow for day-of event runsheets, Islington College room operations, physical kit/swag inventory, AV/Wi-Fi contingencies, and volunteer deployment.",
        role_tags=("community_lead", "logistics", "volunteer"),
        rel_path=None,
        fallback_md=LOGISTICS_RUNSHEET_SKILL_MD,
    ),
)


# ---------------------------------------------------------------------------
# Curated Official References (24 Verified Links)
# ---------------------------------------------------------------------------

REFERENCE_SEED_DATA: tuple[dict, ...] = (
    {
        "title": "GDG Kathmandu Chapter Page",
        "url": "https://gdg.community.dev/gdg-kathmandu/",
        "ref_type": "url",
        "summary": "Official GDG Kathmandu chapter hub on gdg.community.dev.",
        "tags": ["official", "series", "chapter"],
    },
    {
        "title": "DevFest Nepal 2026 Event Hub Website",
        "url": "https://gdg-kathmandu.github.io/devfest-nepal-2026-website/",
        "ref_type": "url",
        "summary": "Public DevFest Nepal 2026 GitHub Pages event hub.",
        "tags": ["official", "series", "website"],
    },
    {
        "title": "Islington College Google Maps Pin",
        "url": "https://maps.app.goo.gl/bBkUEZP6FciKaC7T8",
        "ref_type": "url",
        "summary": "Primary venue pin: Islington College, Kamal Margha, Kathmandu, Bagmati 44600 (Dec 5, 18, 19).",
        "tags": ["venue", "islington", "dec5", "dec18", "dec19"],
    },
    {
        "title": "Agents of Change: Buildathon Event Page (Dec 5)",
        "url": "https://gdg.community.dev/events/details/google-gdg-kathmandu-presents-agents-of-change-buildathon/",
        "ref_type": "url",
        "summary": "Official Dec 5 GDG listing (note: venue listing TBD open decision OD-001).",
        "tags": ["event-page", "dec5", "buildathon"],
    },
    {
        "title": "Doomsday Buildathon Event Page (Dec 18)",
        "url": "https://gdg.community.dev/events/details/google-gdg-kathmandu-presents-doomsday-buildathon-devfest-nepal-2026/",
        "ref_type": "url",
        "summary": "Official Dec 18 GDG listing (authoritative finalist showcase & 3-track event).",
        "tags": ["event-page", "dec18", "doomsday"],
    },
    {
        "title": "DevFest Nepal 2026 Main Festival Event Page (Dec 19)",
        "url": "https://gdg.community.dev/events/details/google-gdg-kathmandu-presents-devfest-nepal-2026/",
        "ref_type": "url",
        "summary": "Official Dec 19 Main Festival event listing (350 pax target).",
        "tags": ["event-page", "dec19", "main-festival"],
    },
    {
        "title": "Dec 19 Main Festival Registration Form",
        "url": "https://forms.gle/E8pidJNnysTVJfBc8",
        "ref_type": "url",
        "summary": "Strictly for Dec 19 Main Festival ONLY — keep separate from Buildathon registration.",
        "tags": ["registration", "dec19"],
    },
    {
        "title": "Dec 5–15 GDG Kathmandu Project Submission Form",
        "url": "https://goo.gle/gdg-buildathon-form",
        "ref_type": "url",
        "summary": "1 submission per team due Dec 15; supplementary to (NEVER replaces) MLH OrganizerHQ.",
        "tags": ["submissions", "dec5", "dec15"],
    },
    {
        "title": "MLH OrganizerHQ Registration (Agents of Change)",
        "url": "https://events.mlh.com/events/15954-agent-of-change-buildathon-nepal",
        "ref_type": "url",
        "summary": "Mandatory MLH Hack Day registration and check-in portal for Dec 5.",
        "tags": ["mlh", "organizerhq", "dec5", "registration"],
    },
    {
        "title": "MLH Project Submission Page (Challenges Tab)",
        "url": "https://www.mlh.com/events/agent-of-change-buildathon-nepal?tab=challenges",
        "ref_type": "url",
        "summary": "Mandatory MLH system of record for Dec 5 submissions (8:00 PM NPT cutoff).",
        "tags": ["mlh", "submissions", "dec5"],
    },
    {
        "title": "MLH Google Gemini Partner Program Guide",
        "url": "https://hackdays-guide.mlh.com/partner-programs/google-gemini",
        "ref_type": "url",
        "summary": "Official MLH x Google Gemini judging and prize rules for Best Use of Gemini API.",
        "tags": ["mlh", "gemini", "judging"],
    },
    {
        "title": "Builder Member Check-In Badge (#AIBuilders)",
        "url": "https://goo.gle/builders",
        "ref_type": "url",
        "summary": "Requires personal @gmail.com + Google Developer Profile (GDP).",
        "tags": ["badges", "builders", "gdp"],
    },
    {
        "title": "2026 DevFest Attendee Badge",
        "url": "https://goo.gle/devfest26-attendee",
        "ref_type": "url",
        "summary": "Official 2026 DevFest attendee badge check-in URL.",
        "tags": ["badges", "attendee", "devfest"],
    },
    {
        "title": "Daily Cloud Credits Link #1 ($5/day, Dec 6–15)",
        "url": "https://g.dev/credits/gdg-kathmandu-agents-of-change-2026",
        "ref_type": "url",
        "summary": "Works for Google Cloud + Antigravity; requires personal @gmail.com + GDP.",
        "tags": ["cloud-credits", "antigravity", "dec5"],
    },
    {
        "title": "Daily Cloud Credits Alternate Link #2",
        "url": "https://g.dev/credits/gdg-kathmandu-agents-of-change-2026-2",
        "ref_type": "url",
        "summary": "Backup daily $5/day Google Cloud credit claim link.",
        "tags": ["cloud-credits", "dec5"],
    },
    {
        "title": "Build with AI Handbook (Official)",
        "url": "https://g.dev/ai/build",
        "ref_type": "url",
        "summary": "3-Step Flow (Think -> Build -> Publish), 5-Step Blueprint, 6-Layer Prompt.",
        "tags": ["handbook", "build-with-ai", "codelabs"],
    },
    {
        "title": "Nepal Vibe Coding / Build with AI Shortcut",
        "url": "https://g.dev/ai/vibecode-np",
        "ref_type": "url",
        "summary": "Verified clean shortcut to public Build with AI Handbook slides.",
        "tags": ["vibe-coding", "builders", "handbook"],
    },
    {
        "title": "7 Official Builder Recipes",
        "url": "https://g.dev/ai/builderrecipes",
        "ref_type": "url",
        "summary": "Easy-to-Creative starter recipes for Brit Cafe Builders.",
        "tags": ["builders", "recipes", "brit-cafe"],
    },
    {
        "title": "Antigravity Skills Companion",
        "url": "https://g.dev/ai/agentskills",
        "ref_type": "url",
        "summary": "1-prompt setup in Antigravity + 1200x630 LinkedIn Builder Card export.",
        "tags": ["antigravity", "skills", "builders"],
    },
    {
        "title": "Q4 2026 Codelabs Hub",
        "url": "https://g.dev/ai/q4codelabs",
        "ref_type": "url",
        "summary": "14+ Q4 2026 labs covering Antigravity 2.0, ADK, MCP, A2A, Model Armor, GenUI.",
        "tags": ["codelabs", "adk", "mcp", "antigravity"],
    },
    {
        "title": "Workshop #1 Recording Folder (Nov 21 — Sajeetharan Sinnathurai)",
        "url": "https://drive.google.com/drive/folders/1lIaCeOCoBlga_23r6pfGDunnHt766NQX?usp=drive_link",
        "ref_type": "drive",
        "summary": "Road to DevFest Online Workshop #1 recording folder.",
        "tags": ["recordings", "workshop-1", "drive"],
    },
    {
        "title": "Workshop #2 Recording Video (Nov 28 — Tarun Jain: Ontology for Agent Memory)",
        "url": "https://drive.google.com/file/d/1pQxxeQ_AJN5QBZKZqNvDQ4NfZENJ2gBz/view?usp=drive_link",
        "ref_type": "drive",
        "summary": "Road to DevFest Online Workshop #2 recording. Do NOT reuse expired Workshop #2 credit links.",
        "tags": ["recordings", "workshop-2", "ontology", "drive"],
    },
    {
        "title": "Vo Tu Duc — Setup & Lab Notes Google Doc (LT-05 RAG Agent)",
        "url": "https://docs.google.com/document/d/1z2F5PRJIVb4PN-h-EHM7C5v8E-hm62reSHN-3vwIEUE/edit?tab=t.vc1b7najpcum",
        "ref_type": "google_doc",
        "summary": "Companion Google Doc for Vo Tu Duc's Dec 5 LT-05 session (Streamlit RAG + ADK + Cloud Run).",
        "tags": ["speakers", "vo-tu-duc", "lt-05", "google-doc"],
    },
    {
        "title": "Simar Preet Singh — Gemini Function Calling Codelab & Hisaab App",
        "url": "https://codelabs.programmersingh.dev/gemini-function-calling/",
        "ref_type": "url",
        "summary": "Step-by-step codelab paired with Hisaab (https://hisaab.programmersingh.dev/) for LT-06 Block 2.",
        "tags": ["speakers", "simar-preet-singh", "lt-06", "codelabs"],
    },
)


# ---------------------------------------------------------------------------
# Global Memories: 10 Non-Negotiable Guardrails + 6 Open Decisions + 10 Resolved Decisions
# ---------------------------------------------------------------------------

GLOBAL_MEMORY_SEEDS: tuple[tuple[str, bool, str], ...] = (
    # 10 Non-Negotiable Guardrails (pinned=True)
    (
        "guardrail",
        True,
        "GM-01 [Dec 1, 2026 Gemini Model Migration]: NEVER recommend, scaffold, or pin gemini-2.5-pro or gemini-2.5-flash. Always use gemini-4-hydrogen (default), gemini-4-neon, gemini-4-carbon, gemini-4-argon, or gemini-3.8-flash.",
    ),
    (
        "guardrail",
        True,
        "GM-02 [Evidence Priority & Draft Blocking]: Enforce published > organizer_provided > draft. Never publish Draft policies or internal speaker coordination notes as confirmed facts; tag unconfirmed drafts [PENDING CONFIRMATION].",
    ),
    (
        "guardrail",
        True,
        "GM-03 [Exact Dec 5 Build Zones & Rooms]: Preserve exact Islington College bindings: Kumari Hall (Kickoff 10:00–10:30 AM), LT-04 (Agentic AI & Developer Tooling), LT-05 (AI on Cloud & Product Engineering), LT-06 (Web, Mobile & Applied AI), and Brit Cafe (Builder Zone — Always Open in Parallel 10:30 AM – 4:45 PM).",
    ),
    (
        "guardrail",
        True,
        "GM-04 [Dual Audience Positioning]: Always include and respect both Builders (non-coders / vibe coding with Stitch & AI Studio) and Developers (programmers / Antigravity, ADK, MCP, Cloud Run) across all public comms.",
    ),
    (
        "guardrail",
        True,
        "GM-05 [Event & Form Disambiguation]: Always separate Dec 5 (Agents of Change: Buildathon), Dec 18 (Doomsday Buildathon — authoritative showcase date), and Dec 19 (Main Festival). Keep forms.gle/E8pidJNnysTVJfBc8 strictly for Dec 19; block forms.gle/5iu7cq8EGY9mt6c46 until verified; never reuse DevFest 2025 logistics.",
    ),
    (
        "guardrail",
        True,
        "GM-06 [Public-Safe Sponsor & Financial Rules]: Use exact billing tiers (Powered By: Niural AI & Red Bull; In Association with: UBA Solutions; Hack Days Partner [Buildathon only]: MLH; Supported By [Buildathon only]: Google Gemini; Venue Partner: Islington College). Never publish monetary amounts, exact inventory counts, or accounting notes.",
    ),
    (
        "guardrail",
        True,
        "GM-07 [MLH OrganizerHQ & Gemini API Mandate]: For Dec 5 MLH Hack Day, OrganizerHQ (mlh.com/events/agent-of-change-buildathon-nepal?tab=challenges) is the sole system of record and verified Gemini API integration is mandatory. Never substitute goo.gle/gdg-buildathon-form or Devpost for OrganizerHQ.",
    ),
    (
        "guardrail",
        True,
        "GM-08 [Personal Account & Credit Hygiene]: Cloud Starter Tier, $5/day Cloud Credits, and goo.gle/builders require a personal @gmail.com + Google Developer Profile (GDP), not Workspace/Edu accounts. Never link expired Workshop #2 12-hour credit URLs.",
    ),
    (
        "guardrail",
        True,
        "GM-09 [Verified Speaker Names & Boundaries]: Always use resolved full names (Siman Giri, Vo Tu Duc, Simar Preet Singh). Never assign unassigned nomination titles to Dec 5; keep Engineering the Agentic SDLC / MCP on Jitendra Gupta (Dec 19).",
    ),
    (
        "guardrail",
        True,
        "GM-10 [Immutable Source Provenance]: Never modify raw archived source documents (.docs/). Record newly confirmed decisions in Global Memory / open-decisions rather than mutating provenance artifacts.",
    ),
    # 6 Active Open Decisions (pinned=True)
    (
        "open_decision",
        True,
        "OD-001 [Dec 5 venue & listing]: Official Dec 5 GDG listing still shows TBD for venue; confirm public readiness before linking venue instructions to Islington College and confirm whether an integration/final Builder Passport stamp is required.",
    ),
    (
        "open_decision",
        True,
        "OD-002 [Unverified registration short URL]: https://forms.gle/5iu7cq8EGY9mt6c46 appears across Dec 5, Dec 18, and older ticket drafts. Verify exact form title and intended event before publishing.",
    ),
    (
        "open_decision",
        True,
        "OD-003 [Dec 5 speaker coordination]: Confirm speaker WhatsApp group invites; verify remaining speaker materials/prerequisites/stamp criteria (Siman Giri prereqs & stamp criteria; Akansha Jain intro vs. ~30-min codelab split).",
    ),
    (
        "open_decision",
        True,
        "OD-004 [Submissions, MLH OrganizerHQ & Devpost]: Verify Gemini partner challenge details (goo.gle/gdg-buildathon-form / Devpost must not replace OrganizerHQ) and confirm any supplementary Devpost URL and draft team-size rules.",
    ),
    (
        "open_decision",
        True,
        "OD-005 [Dec 18 Doomsday Buildathon]: Update GDG listing description from 'location to be announced' to match header ('Islington College'); finalize workshop lineup (Rupak Raj Ghimire, Rohit Man Amatya, Kailash Bohora) and Demo Space judging logistics.",
    ),
    (
        "open_decision",
        True,
        "OD-006 [Dec 19 Main Festival]: Finalize track/room agenda (reconcile Company Spaces & Lunch 1:15–2:00 vs. 2:00–3:00 draft); confirm Damian Sire slot & self-funded travel assumption privately; verify Kshitiz Rimal confirmed slot/title and ticket deadlines.",
    ),
    # 10 Locked Resolved Decisions (pinned=False)
    (
        "resolved_decision",
        False,
        "RES-2026-12-01-A: Dec 5 speaker full display names confirmed as Siman Giri, Vo Tu Duc, and Simar Preet Singh.",
    ),
    (
        "resolved_decision",
        False,
        "RES-2026-12-01-B: Dec 5 Track 4 Builder Zone confirmed as always open in parallel (Brit Cafe, 10:30 AM – 4:45 PM) for both Builders and Developers.",
    ),
    (
        "resolved_decision",
        False,
        "RES-2026-12-01-C: Exact Dec 5 timetable (8:00 AM–8:00 PM NPT) and Islington College rooms confirmed (Kumari Hall, LT-04, LT-05, LT-06, Brit Cafe).",
    ),
    (
        "resolved_decision",
        False,
        "RES-2026-12-01-D: 51 participant codelabs + 3 facilitator decks cataloged; Workshop #1 & #2 recordings recovered; goo.gle/builders, goo.gle/devfest26-attendee, and g.dev/ai/vibecode-np verified.",
    ),
    (
        "resolved_decision",
        False,
        "RES-2026-12-02-A: Siman Giri (LT-04, Block 1) confirmed title & abstract (From Next Token to Real Action: What Agents Are and How They Work).",
    ),
    (
        "resolved_decision",
        False,
        "RES-2026-12-02-B: Vo Tu Duc (LT-05, Block 1) 19-slide deck, companion doc, codelab, and live Cloud Run AI Barista demo archived.",
    ),
    (
        "resolved_decision",
        False,
        "RES-2026-12-02-C: Simar Preet Singh (LT-06, Block 2) Participant Guide, Hisaab app, codelab, starter/solution zips, and 3 tracks (A/B/C) archived.",
    ),
    (
        "resolved_decision",
        False,
        "RES-2026-12-04-A: Official Agents of Change Handbook confirmed: mandatory Gemini API, 30/40/30 rubric, 1 entry/team, $5/day credits (Dec 6–15), Dec 15 GDG form cutoff, Dec 17 Finalists, Dec 18 Presentations & Winners.",
    ),
    (
        "resolved_decision",
        False,
        "RES-2026-12-05-A: MLH registration (events.mlh.com/events/15954-agent-of-change-buildathon-nepal), MLH submission URL, and Aatiz Ghimire's 29-slide deck + GitHub repo confirmed.",
    ),
    (
        "resolved_decision",
        False,
        "RES-2026-12-05-B: Official MLH Buildathon Winners calibrated across 37 valid submissions: Thug Check (Builder Winner, 90.0/100, Kritagya Basnet & Anish Karmacharya) and Notice Sathi (Developer Winner, 85.0/100, Manish Shrestha).",
    ),
)


# ---------------------------------------------------------------------------
# Starter Social Designs (2 Brand-Locked DevFest Nepal 2026 Presets)
# ---------------------------------------------------------------------------

SOCIAL_DESIGN_SEEDS: tuple[dict, ...] = (
    {
        "title": "Siman Giri — Dec 5 Speaker Spotlight",
        "template_id": "speaker_spotlight",
        "aspect_ratio": "4:5",
        "theme_id": "dark_blocky_devfest",
        "config": {
            "event_title": "Agents of Change: Buildathon",
            "badge_pill": "Speaker",
            "headline": "Siman Giri",
            "subtitle": "Machine Learning Engineer · Computer Vision · Data Science · Computational Neuroscience",
            "topic_label": "Topic:",
            "topic_body": "From Next Token to Real Action: What Agents Are and How They Work",
            "time_text": "09:00 AM - 05:00 PM",
            "date_text": "5th December, 2026",
            "venue_text": "Islington College",
            "room_code": "LT-04",
            "audience_tags": ["Builders", "Developers"],
            "cta_text": "Register at gdg.community.dev/gdg-kathmandu",
            "image_url": None,
            "image_zoom": 1.0,
            "image_offset_x": 0.0,
            "image_offset_y": 0.0,
            "countdown_number": "03",
            "countdown_label": "DAYS TO GO",
            "sponsor_tier": "Powered By",
        },
        "generated_copy": {
            "caption_en": (
                "Ready to go from next-token prediction to real agentic action? "
                "Join Siman Giri in LT-04 (Agentic AI & Developer Tooling) at Agents of Change: Buildathon — "
                "built for both Builders and Developers at Islington College on Dec 5, 2026!"
            ),
            "caption_ne": (
                "AI Agents कसरी काम गर्छन् भन्ने प्रत्यक्ष सिक्न चाहनुहुन्छ? "
                "डिसेम्बर ५ मा Islington College को LT-04 मा Siman Giri सँग Agents of Change: Buildathon मा सहभागी हुनुहोस्!"
            ),
            "hashtags": [
                "#DevFestNepal2026",
                "#GDGKathmandu",
                "#BuildSecureScale",
                "#AIBuilders",
            ],
            "citations": [
                {
                    "slug": "dec5-speakers",
                    "title": "Dec 5 Confirmed Speakers, Session Specs, Prerequisites & Stamp Criteria",
                    "evidence_tag": "organizer_provided",
                }
            ],
            "has_draft_warning": False,
            "warning_note": None,
        },
    },
    {
        "title": "Agents of Change: Buildathon Promo",
        "template_id": "event_promo",
        "aspect_ratio": "1:1",
        "theme_id": "neo_tactile_blueprint",
        "config": {
            "event_title": "DevFest Nepal 2026 · Build, Secure, Scale",
            "badge_pill": "Builders + Developers",
            "headline": "Agents of Change: Buildathon",
            "subtitle": "3 Hands-On Build Zones (LT-04, LT-05, LT-06) + Always-Open Parallel Builder Zone at Brit Cafe (10:30 AM – 4:45 PM)",
            "topic_label": "Format:",
            "topic_body": "Think -> Build -> Publish with Gemini 4, Google ADK, MCP & Cloud Run. No-code Builders & Pro Developers welcome!",
            "time_text": "09:00 AM - 05:00 PM",
            "date_text": "5th December, 2026",
            "venue_text": "Islington College, Kathmandu",
            "room_code": "Kumari Hall + Brit Cafe",
            "audience_tags": ["Builders", "Developers"],
            "cta_text": "https://gdg.community.dev/gdg-kathmandu/",
            "image_url": None,
            "image_zoom": 1.0,
            "image_offset_x": 0.0,
            "image_offset_y": 0.0,
            "countdown_number": "05",
            "countdown_label": "DEC 2026",
            "sponsor_tier": "Powered By Niural AI & Red Bull",
        },
        "generated_copy": {
            "caption_en": (
                "One day. Four zones. Both Builders and Developers shipping real Gemini-powered AI Agents! "
                "Join GDG Kathmandu at Islington College on Dec 5, 2026 for Agents of Change: Buildathon — "
                "with our Always-Open Parallel Builder Zone in Brit Cafe (10:30 AM – 4:45 PM). "
                "Powered by Niural AI & Red Bull, in association with UBA Solutions, Hack Days Partner MLH, supported by Google Gemini."
            ),
            "caption_ne": (
                "Builders र Developers दुवैका लागि एकदिने AI Buildathon! "
                "डिसेम्बर ५, २०२६ मा Islington College मा GDG Kathmandu को Agents of Change: Buildathon मा आफ्नो AI Agent बनाउनुहोस्।"
            ),
            "hashtags": [
                "#DevFestNepal2026",
                "#GDGKathmandu",
                "#BuildSecureScale",
                "#AIBuilders",
                "#BuildWithAI",
            ],
            "citations": [
                {
                    "slug": "dec5-buildathon",
                    "title": "Dec 5 Agents of Change: Buildathon — Format, Timetable & Audiences",
                    "evidence_tag": "organizer_provided",
                }
            ],
            "has_draft_warning": False,
            "warning_note": None,
        },
    },
)


DEFAULT_DEVFEST_SPACE_SLUG = "devfest-nepal-2026"

DEVFEST_2026_BRAND_GUIDELINES_MD = """# DevFest Nepal 2026 — Visual Brand & Comms Guidelines

## Theme & Positioning
- **Series Tagline:** Build, Secure, Scale — GDG Kathmandu flagship series (Nov 21, 2026 – Jan 2027)
- **Primary Venue:** Islington College, Kamal Margha, Kathmandu (`Kumari Hall`, `LT-04`, `LT-05`, `LT-06`, `Brit Cafe`)
- **Flagship Dates:** Dec 5 (Agents of Change: Buildathon), Dec 18 (Doomsday Buildathon), Dec 19 (Main Festival)

## Visual Design Systems
1. **Dark Blocky / Cosmic DevFest Stage (Social Feeds, Posters & Speaker Cards):**
   - Deep navy canvas (`#070d1c`–`#0d1730`), DevFest scalloped spectrum ribbon, warm Buildathon amber-orange accents, bold high-contrast white typography.
2. **Neo-Tactile Google Blueprint (Handbooks, Educational Carousels & Builder Guides):**
   - Crisp white (`#ffffff`) cards inside `2px solid #20344B` frames with hard offset shadow (`5px 5px 0 #20344B`) and 4-color Google spectrum bar.

## Core Color Palette
- **Google Blue:** `#4285F4`
- **Google Red:** `#EA4335`
- **Google Yellow:** `#FBBC04`
- **Google Green:** `#34A853`
- **Blueprint Navy Ink:** `#20344B`

## Dual Audience Rule (Builders & Developers)
- Always represent and welcome BOTH **Builders** (non-coders / vibe coding with Stitch, AI Studio, and Brit Cafe parallel zone) AND **Developers** (programmers using Antigravity, Google ADK, MCP, Cloud Run, Flutter, and Gemini 4).
- Never recommend `gemini-2.5-*` models; pin `gemini-4-*` (`gemini-4-hydrogen`, `gemini-4-neon`, `gemini-4-carbon`, `gemini-4-argon`) or `gemini-3.8-flash`.

## Public-Safe Sponsor & Partner Guardrails
- **Powered By:** Niural AI & Red Bull (DevFest Nepal 2026)
- **In Association with:** UBA Solutions (DevFest Nepal 2026)
- **Hack Days Partner (Buildathon ONLY):** Major League Hacking (MLH)
- **Supported By (Buildathon ONLY):** Google Gemini
- **Venue Partner:** Islington College
- **Strict Confidentiality:** NEVER publish monetary sponsorship figures, exact in-kind inventory counts, or internal accounting notes in public posts or external partner comms.
- **Scope Separation:** Never attach MLH or Google Gemini Buildathon badges to Dec 19 Main Festival copy without explicit organizer approval.
"""


async def seed_database(db: AsyncSession) -> dict[str, int]:
    """Idempotently seed WorkspaceSettings, default Admin, EventSpace, KB docs, Skills, References, Global Memories & Social Designs."""
    now = utcnow()
    source_dir = settings.devfest_seed_path
    counts = {
        "workspace_settings": 0,
        "users": 0,
        "event_spaces": 0,
        "kb_documents": 0,
        "skills": 0,
        "references": 0,
        "memories": 0,
        "social_designs": 0,
    }

    # 1. Singleton WorkspaceSettings (id=1)
    ws_res = await db.execute(select(WorkspaceSettings).where(WorkspaceSettings.id == 1))
    ws = ws_res.scalar_one_or_none()
    if ws is None:
        ws = WorkspaceSettings(
            id=1,
            workspace_name="GDG Kathmandu · DevFest Nepal 2026",
            default_model=settings.default_gemini_model,
            google_client_id=settings.google_client_id,
            google_redirect_uri=settings.google_redirect_uri,
            vertex_location="us-central1",
            antigravity_enabled=settings.enable_antigravity_sdk,
            updated_at=now,
        )
        db.add(ws)
        counts["workspace_settings"] += 1
    elif (
        ws.google_redirect_uri
        and ws.google_redirect_uri.startswith("http://localhost:8000/")
        and settings.google_redirect_uri
        and not settings.google_redirect_uri.startswith("http://localhost:8000/")
    ):
        ws.google_redirect_uri = settings.google_redirect_uri
        ws.updated_at = now

    # 2. Bootstrap Admin User (ONLY if users table is empty)
    user_count_res = await db.execute(select(func.count(User.id)))
    total_users = int(user_count_res.scalar() or 0)
    admin_user: User | None = None
    if total_users == 0:
        pwd_hash = await hash_password_async(settings.googly_admin_password)
        admin_user = User(
            email=settings.googly_admin_email.strip().lower(),
            password_hash=pwd_hash,
            full_name=settings.googly_admin_name.strip(),
            community_role="community_lead",
            avatar_color="#18181B",
            is_admin=True,
            created_at=now,
        )
        db.add(admin_user)
        await db.flush()
        counts["users"] += 1
    else:
        admin_res = await db.execute(
            select(User).where(User.is_admin.is_(True)).order_by(User.created_at.asc()).limit(1)
        )
        admin_user = admin_res.scalar_one_or_none()

    admin_id = admin_user.id if admin_user else None

    # 2b. Default Event Space: DevFest Nepal 2026 (+ safe one-time backfill for existing live DBs)
    space_res = await db.execute(
        select(EventSpace).where(EventSpace.slug == DEFAULT_DEVFEST_SPACE_SLUG)
    )
    devfest_space = space_res.scalar_one_or_none()
    newly_created_devfest_space = False
    if devfest_space is None:
        any_default_res = await db.execute(
            select(EventSpace.id).where(EventSpace.is_default.is_(True)).limit(1)
        )
        has_existing_default = any_default_res.scalar_one_or_none() is not None
        devfest_space = EventSpace(
            slug=DEFAULT_DEVFEST_SPACE_SLUG,
            name="DevFest Nepal 2026",
            description="Build, Secure, Scale — GDG Kathmandu flagship series",
            event_dates="Nov 21, 2026 – Jan 2027",
            venue="Islington College, Kamal Margha, Kathmandu",
            brand_guidelines_md=DEVFEST_2026_BRAND_GUIDELINES_MD.strip(),
            accent_color="#1a73e8",
            status="active",
            is_default=not has_existing_default,
            created_by_id=admin_id,
            created_at=now,
            updated_at=now,
        )
        db.add(devfest_space)
        await db.flush()
        counts["event_spaces"] += 1
        newly_created_devfest_space = True

    devfest_space_id = devfest_space.id

    # Safe one-time backfill: when devfest-nepal-2026 is newly created on an already-seeded
    # database (e.g., hydrated Firestore), assign existing seeded DevFest KB docs, References,
    # and Global Memories whose event_space_id IS NULL to devfest_space_id via ORM updates
    # so Firestore write-through captures every backfilled row cleanly.
    if newly_created_devfest_space:
        seed_kb_slugs = [spec.slug for spec in KB_SEED_SPECS]
        existing_unscoped_kb = (
            await db.execute(
                select(KbDocument).where(
                    KbDocument.slug.in_(seed_kb_slugs),
                    KbDocument.event_space_id.is_(None),
                )
            )
        ).scalars().all()
        for existing_doc in existing_unscoped_kb:
            existing_doc.event_space_id = devfest_space_id

        seed_ref_titles = [item["title"] for item in REFERENCE_SEED_DATA]
        existing_unscoped_refs = (
            await db.execute(
                select(Reference).where(
                    Reference.title.in_(seed_ref_titles),
                    Reference.event_space_id.is_(None),
                )
            )
        ).scalars().all()
        for existing_ref in existing_unscoped_refs:
            existing_ref.event_space_id = devfest_space_id

        seed_mem_contents = [content for _cat, _pinned, content in GLOBAL_MEMORY_SEEDS]
        existing_unscoped_mems = (
            await db.execute(
                select(Memory).where(
                    Memory.scope == "global",
                    Memory.content.in_(seed_mem_contents),
                    Memory.event_space_id.is_(None),
                )
            )
        ).scalars().all()
        for existing_mem in existing_unscoped_mems:
            existing_mem.event_space_id = devfest_space_id

    # 3. Knowledge Base Documents (idempotent by slug, scoped to DevFest Nepal 2026)
    existing_kb_slugs = set((await db.execute(select(KbDocument.slug))).scalars().all())
    for spec in KB_SEED_SPECS:
        if spec.slug in existing_kb_slugs:
            continue
        content_md = _load_seed_markdown(spec, source_dir)
        doc = KbDocument(
            slug=spec.slug,
            title=spec.title,
            category=spec.category,
            evidence_tag=spec.evidence_tag,
            status="published",
            content_md=content_md,
            source_path=spec.rel_path,
            event_space_id=devfest_space_id,
            version=1,
            created_by_id=admin_id,
            updated_by_id=admin_id,
            created_at=now,
            updated_at=now,
        )
        doc.tags = list(spec.tags)
        db.add(doc)
        await db.flush()
        db.add(
            KbRevision(
                doc_id=doc.id,
                version=1,
                content_md=content_md,
                change_note=f"Seeded from devfest-nepal-2026/{spec.rel_path}",
                edited_by_id=admin_id,
                created_at=now,
            )
        )
        counts["kb_documents"] += 1

    # 4. Skills (6 built-in skills kept Chapter-wide: event_space_id=None so every event inherits them)
    existing_skill_slugs = set((await db.execute(select(Skill.slug))).scalars().all())
    for spec in SKILL_SEED_SPECS:
        if spec.slug in existing_skill_slugs:
            continue
        content_md = spec.fallback_md
        if spec.rel_path:
            candidate = source_dir / spec.rel_path
            if candidate.is_file():
                content_md = candidate.read_text(encoding="utf-8")
                if spec.slug == "public-copy":
                    # Freshness fix per research-domain-seed.md §2.1
                    content_md = content_md.replace("11:30 AM – 4:00 PM", "10:30 AM – 4:45 PM")
        skill = Skill(
            slug=spec.slug,
            name=spec.name,
            description=spec.description,
            content_md=content_md,
            is_builtin=True,
            event_space_id=None,
            created_by_id=admin_id,
            updated_at=now,
        )
        skill.role_tags = list(spec.role_tags)
        db.add(skill)
        counts["skills"] += 1

    # 5. Curated Official References (idempotent by title/url, scoped to DevFest Nepal 2026)
    existing_ref_urls = set(
        u for u in (await db.execute(select(Reference.url))).scalars().all() if u
    )
    existing_ref_titles = set((await db.execute(select(Reference.title))).scalars().all())
    for item in REFERENCE_SEED_DATA:
        if item["url"] in existing_ref_urls or item["title"] in existing_ref_titles:
            continue
        ref = Reference(
            title=item["title"],
            url=item["url"],
            ref_type=item["ref_type"],
            summary=item["summary"],
            content_snippet=item.get("content_snippet", ""),
            event_space_id=devfest_space_id,
            created_by_id=admin_id,
            created_at=now,
        )
        ref.tags = list(item["tags"])
        db.add(ref)
        counts["references"] += 1

    # 6. Global Memories (idempotent by content, scoped to DevFest Nepal 2026)
    existing_global_contents = set(
        (
            await db.execute(select(Memory.content).where(Memory.scope == "global"))
        ).scalars().all()
    )
    for category, pinned, content in GLOBAL_MEMORY_SEEDS:
        if content in existing_global_contents:
            continue
        mem = Memory(
            scope="global",
            owner_id=admin_id,
            category=category,
            content=content,
            event_space_id=devfest_space_id,
            pinned=pinned,
            created_at=now,
            updated_at=now,
        )
        db.add(mem)
        counts["memories"] += 1

    # 7. Starter Social Designs (idempotent by title)
    existing_design_titles = set((await db.execute(select(SocialDesign.title))).scalars().all())
    for preset in SOCIAL_DESIGN_SEEDS:
        if preset["title"] in existing_design_titles:
            continue
        design = SocialDesign(
            title=preset["title"],
            template_id=preset["template_id"],
            aspect_ratio=preset["aspect_ratio"],
            theme_id=preset["theme_id"],
            created_by_id=admin_id,
            created_at=now,
            updated_at=now,
        )
        design.config = preset["config"]
        design.generated_copy = preset["generated_copy"]
        db.add(design)
        counts["social_designs"] += 1

    await db.commit()
    logger.info("Googly seed completed: %s", counts)
    return counts


async def run_seed() -> dict[str, int]:
    async with AsyncSessionLocal() as session:
        return await seed_database(session)


if __name__ == "__main__":
    import asyncio
    from app.database import init_db

    async def _main() -> None:
        await init_db()
        result = await run_seed()
        print("Seed summary (newly inserted):", result)

    asyncio.run(_main())
