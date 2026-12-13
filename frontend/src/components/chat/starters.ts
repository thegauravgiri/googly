import type { CommunityRole } from "@/lib/types";

export interface StarterPrompt {
  label: string;
  title: string;
  subtitle: string;
  prompt: string;
  tag: string;
  creative?: boolean;
}

export const FEATURED_STARTER_PROMPTS: StarterPrompt[] = [
  {
    label: "Announcement poster",
    title: "Generate DevFest Nepal 2026 announcement poster",
    subtitle: "AI artwork + live 1080×1080 HTML/CSS exportable canvas",
    prompt:
      "Generate a visual asset & build a 1080×1080 DevFest Nepal 2026 announcement poster in HTML/CSS using verified dates, GDG Kathmandu branding, and clean Google color accents.",
    tag: "Creative Canvas",
    creative: true,
  },
  {
    label: "Speaker announcement",
    title: "Draft Dec 19 Main Festival speaker announcement",
    subtitle: "Public-safe LinkedIn, Instagram & X copy",
    prompt:
      "Draft Dec 19 Main Festival speaker announcement copy grounded in our Knowledge Base, clearly flagging any [PENDING CONFIRMATION] details and keeping Draft notes private.",
    tag: "Main Festival",
  },
  {
    label: "Audit open decisions",
    title: "Sync linked Google Docs & audit open decisions",
    subtitle: "Pull latest KB updates + OD blockers summary",
    prompt:
      "Sync our linked Google Docs & summarize open decisions across Dec 5, Dec 18, and Dec 19 with owners and recommended next actions.",
    tag: "Workspace Sync",
  },
  {
    label: "Buildathon slide deck",
    title: "Create 5-slide deck for Dec 18 Doomsday Buildathon",
    subtitle: "Google Slides deck with speaker notes & schedule",
    prompt:
      "Create a 5-slide Google Slides deck for Dec 18 Doomsday Buildathon covering the agenda, Builder vs Developer tracks, Gemini 4 tooling rules, and submission checklist.",
    tag: "Google Slides",
  },
];

export const ROLE_STARTER_PROMPTS: Record<CommunityRole, StarterPrompt[]> = {
  technical: [
    {
      label: "Track architecture graphic",
      title: "Generate Buildathon track architecture graphic",
      subtitle: "1080×1080 HTML/CSS infographic for Builders & Devs",
      prompt:
        "Generate a crisp visual diagram asset & render a 1080×1080 HTML/CSS visual comparing the Builders track and Developers tracks for DevFest Nepal 2026.",
      tag: "Creative Canvas",
      creative: true,
    },
    {
      label: "Gemini 4 workshop check",
      title: "Verify Gemini 4 workshop migration",
      subtitle: "Dec 1, 2026 model policy compliance",
      prompt:
        "Review our curriculum & tech rules for DevFest Nepal 2026 and create a quick facilitator checklist ensuring zero gemini-2.5-* references remain and all labs target gemini-4-* or gemini-3.8-flash.",
      tag: "Policy",
    },
    {
      label: "Buildathon slide deck",
      title: "Create 5-slide deck for Dec 18 Doomsday Buildathon",
      subtitle: "Google Slides deck for facilitators & attendees",
      prompt:
        "Create a 5-slide Google Slides deck for Dec 18 Doomsday Buildathon covering tracks, codelabs, Cloud Credits, and submission steps.",
      tag: "Google Slides",
    },
    {
      label: "Audit room readiness",
      title: "Audit Dec 5 Build Zone room readiness",
      subtitle: "Kumari Hall, LT-04, LT-05, LT-06 & Brit Cafe",
      prompt:
        "Audit the Dec 5 Agents of Change: Buildathon room schedule across Kumari Hall, LT-04, LT-05, LT-06, and Brit Cafe. List each track's prerequisites, confirmed speakers, and any open blockers.",
      tag: "Dec 5 Ops",
    },
  ],
  media: [
    {
      label: "Announcement poster",
      title: "Generate DevFest Nepal 2026 announcement poster",
      subtitle: "1080×1080 HTML/CSS poster + bilingual caption",
      prompt:
        "Generate a visual asset & build a 1080×1080 DevFest Nepal 2026 announcement poster in HTML/CSS, and also write matching English + Nepali Instagram captions.",
      tag: "Creative Canvas",
      creative: true,
    },
    {
      label: "Speaker announcement",
      title: "Draft Dec 19 Main Festival speaker announcement",
      subtitle: "Grounded in verified lineup & public-safe links",
      prompt:
        "Draft Dec 19 Main Festival speaker announcement copy for LinkedIn and Instagram with verified dates, hashtags, and zero Draft leaks.",
      tag: "Campaign",
    },
    {
      label: "Instagram Story countdown",
      title: "Build 1080×1920 Instagram Story countdown",
      subtitle: "Live vertical story card artifact ready for PNG export",
      prompt:
        "Generate a vibrant Kathmandu tech-themed backdrop image and render a 1080×1920 HTML/CSS Instagram Story countdown poster for DevFest Nepal 2026.",
      tag: "Story Artifact",
      creative: true,
    },
    {
      label: "Public links cheatsheet",
      title: "Safe public links cheatsheet",
      subtitle: "Audit Published vs Draft URLs",
      prompt:
        "Extract a clean public-safe link cheatsheet for Media Squad covering Dec 5, Dec 18, and Dec 19 registration pages, and warn us which forms are event-specific so we never mix them up.",
      tag: "Guardrails",
    },
  ],
  design: [
    {
      label: "Speaker spotlight card",
      title: "Design 1080×1350 Speaker Spotlight card",
      subtitle: "4:5 HTML/CSS visual artifact with crisp typography",
      prompt:
        "Generate a high-contrast geometric DevFest backdrop & build a 1080×1350 HTML/CSS Speaker Spotlight card for Siman Giri using verified Dec 5 schedule details.",
      tag: "Artifact",
      creative: true,
    },
    {
      label: "Launch poster",
      title: "DevFest Nepal 2026 square launch poster",
      subtitle: "1080×1080 live preview + native PNG export",
      prompt:
        "Generate a visual asset & build a 1080×1080 DevFest Nepal 2026 announcement poster in HTML/CSS with neo-tactile Google brand styling and crisp visual hierarchy.",
      tag: "Poster",
      creative: true,
    },
    {
      label: "Builder Passport layout",
      title: "Builder Passport 5-stamp card layout",
      subtitle: "Print-ready visual artifact & station copy",
      prompt:
        "Design a 1200×800 HTML/CSS preview layout for the Builder Passport 5-stamp card including verified station names, rules, and GDG Kathmandu branding.",
      tag: "Print Layout",
      creative: true,
    },
    {
      label: "Signage & banner specs",
      title: "DevFest Nepal 2026 signage & banner specs",
      subtitle: "Kumari Hall stage + Build Zone room cards",
      prompt:
        "List all required visual signage and room banner deliverables for Dec 5 at Islington College (Kumari Hall, LT-04–06, Brit Cafe) along with verified room titles and timings.",
      tag: "Signage",
    },
  ],
  logistics: [
    {
      label: "Volunteer run-of-show",
      title: "Hour-by-hour Dec 5 volunteer run-of-show",
      subtitle: "Check-in, Kumari Hall, LT-04–06 & Brit Cafe",
      prompt:
        "Build a concise hour-by-hour volunteer run-of-show for Dec 5 Agents of Change: Buildathon at Islington College, highlighting Brit Cafe hours (10:30 AM – 4:45 PM), room transitions, and key leads.",
      tag: "Runsheet",
    },
    {
      label: "Room wayfinding poster",
      title: "Visual room-wayfinding poster artifact",
      subtitle: "1080×1350 printable venue map & schedule card",
      prompt:
        "Build a clean 1080×1350 HTML/CSS venue schedule & room wayfinding poster for Islington College (Kumari Hall, LT-04–06, Brit Cafe) that we can export as PNG and print for check-in desks.",
      tag: "Signage Artifact",
      creative: true,
    },
    {
      label: "Sync open logistics",
      title: "Sync linked Google Docs & open logistics items",
      subtitle: "Refresh Dec 18 & Dec 19 readiness trackers",
      prompt:
        "Sync our linked Google Docs & summarize open decisions and logistics blockers for Dec 18 and Dec 19 with suggested owners.",
      tag: "Workspace Sync",
    },
    {
      label: "Check-in desk checklist",
      title: "Registration desk & Builder Passport kit",
      subtitle: "Wristbands, lanyards, stamp pads & QR signs",
      prompt:
        "Create a check-in desk readiness checklist for Dec 5 covering Builder Passport kits, wristbands, check-in QR links, and attendee flow contingency steps.",
      tag: "Check-in",
    },
  ],
  partnerships: [
    {
      label: "Partner spotlight poster",
      title: "Design Partner Thank-You spotlight poster",
      subtitle: "1080×1080 HTML/CSS sponsor showcase card",
      prompt:
        "Build a 1080×1080 HTML/CSS Partner Spotlight poster celebrating our confirmed DevFest Nepal 2026 partners (Niural AI, Red Bull, UBA Solutions) with clean GDG Kathmandu styling.",
      tag: "Sponsor Artifact",
      creative: true,
    },
    {
      label: "Sponsor fulfillment",
      title: "Confirmed sponsor fulfillment checklist",
      subtitle: "Niural AI, Red Bull & UBA Solutions",
      prompt:
        "Build a sponsor fulfillment checklist for our confirmed DevFest Nepal 2026 partners (Niural AI, Red Bull, UBA Solutions) covering branding lockups, stage mentions, and deliverables.",
      tag: "Sponsors",
    },
    {
      label: "Partner update email",
      title: "Partner update email (public-safe)",
      subtitle: "Zero internal notes or draft leaks",
      prompt:
        "Draft a polished pre-event coordination email for our DevFest Nepal 2026 partners summarizing Dec 5 Buildathon highlights, venue details at Islington College, and on-site booth setup.",
      tag: "Outreach",
    },
    {
      label: "Attribution check",
      title: "MLH Hack Days & Gemini attribution check",
      subtitle: "Co-branding rules & required mentions",
      prompt:
        "Verify the exact attribution and co-branding scope for MLH Hack Days and Google Gemini across our Dec 5 Buildathon communications and slide decks.",
      tag: "Compliance",
    },
  ],
  community_lead: [
    {
      label: "Audit open decisions",
      title: "Sync linked Google Docs & summarize open decisions",
      subtitle: "Cross-team audit for Dec 5, 18 & 19",
      prompt:
        "Sync our linked Google Docs & summarize open decisions (OD-001..OD-006) across Dec 5, Dec 18, and Dec 19 with owners and priority blockers.",
      tag: "Executive",
    },
    {
      label: "Keynote promo card",
      title: "Generate DevFest Nepal 2026 keynote promo card",
      subtitle: "1080×1080 HTML/CSS hero visual for LinkedIn",
      prompt:
        "Generate a visual asset & build a 1080×1080 DevFest Nepal 2026 announcement poster in HTML/CSS suitable for a Community Lead LinkedIn announcement.",
      tag: "Creative Canvas",
      creative: true,
    },
    {
      label: "Buildathon slide deck",
      title: "Create 5-slide deck for Dec 18 Doomsday Buildathon",
      subtitle: "Executive kickoff slides in Google Slides",
      prompt:
        "Create a 5-slide Google Slides deck for Dec 18 Doomsday Buildathon with mission, schedule, tracks, and organizer milestones.",
      tag: "Google Slides",
    },
    {
      label: "Audit KB conflicts",
      title: "Audit evidence conflicts in Knowledge Base",
      subtitle: "Published vs Organizer-provided vs Draft",
      prompt:
        "Audit our Knowledge Base for any discrepancies between Published public listings, Organizer-provided logistics docs, and Draft proposals, and recommend which facts need sign-off.",
      tag: "Governance",
    },
  ],
  volunteer: [
    {
      label: "Volunteer orientation",
      title: "DevFest Nepal 2026 quick orientation",
      subtitle: "Key dates, venues & team contacts",
      prompt:
        "Give me a quick volunteer orientation for DevFest Nepal 2026: key dates (Dec 5, Dec 18, Dec 19), venue details, Build Zones, and who leads each organizer squad.",
      tag: "Onboarding",
    },
    {
      label: "Attendee FAQ cheatsheet",
      title: "Dec 5 attendee FAQ cheatsheet",
      subtitle: "Wi-Fi, rooms, food, registration & credits",
      prompt:
        "Create a quick FAQ cheatsheet I can keep on my phone at the Dec 5 Buildathon help desk to answer common attendee questions accurately.",
      tag: "Help Desk",
    },
    {
      label: "Compare tracks",
      title: "Explain Builder vs Developer tracks",
      subtitle: "Help attendees pick the right room",
      prompt:
        "Explain the difference between the Builders track (Brit Cafe) and Developers tracks (LT-04, LT-05, LT-06) on Dec 5 so volunteers can guide participants smoothly.",
      tag: "Tracks",
    },
    {
      label: "Verified attendee links",
      title: "Verified links for attendees",
      subtitle: "Codelabs, forms & check-in portals",
      prompt:
        "List the verified official URLs attendees should use on Dec 5 for registration, codelabs, and project submission.",
      tag: "Links",
    },
  ],
};
