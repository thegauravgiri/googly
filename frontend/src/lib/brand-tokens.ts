import type {
  SocialAspectRatio,
  SocialDesignConfig,
  SocialTemplateId,
  SocialThemeId,
} from "./types";

export interface AspectRatioSpec {
  id: SocialAspectRatio;
  label: string;
  shortLabel: string;
  width: number;
  height: number;
  usage: string;
}

export const ASPECT_RATIOS: AspectRatioSpec[] = [
  {
    id: "1:1",
    label: "1:1 Square",
    shortLabel: "1:1",
    width: 1080,
    height: 1080,
    usage: "Instagram / LinkedIn",
  },
  {
    id: "4:5",
    label: "4:5 Portrait",
    shortLabel: "4:5",
    width: 1080,
    height: 1350,
    usage: "Instagram Optimal",
  },
  {
    id: "16:9",
    label: "16:9 Landscape",
    shortLabel: "16:9",
    width: 1920,
    height: 1080,
    usage: "X / Stage / YouTube",
  },
  {
    id: "9:16",
    label: "9:16 Story",
    shortLabel: "9:16",
    width: 1080,
    height: 1920,
    usage: "Stories / Reels",
  },
  {
    id: "1.91:1",
    label: "1.91:1 Link Banner",
    shortLabel: "1.91:1",
    width: 1200,
    height: 630,
    usage: "OG / Event Header",
  },
];

export function getAspectSpec(ratio: SocialAspectRatio): AspectRatioSpec {
  return ASPECT_RATIOS.find((r) => r.id === ratio) || ASPECT_RATIOS[1];
}

export interface TemplateSpec {
  id: SocialTemplateId;
  label: string;
  description: string;
  recommendedRatio: SocialAspectRatio;
}

export const SOCIAL_TEMPLATES: TemplateSpec[] = [
  {
    id: "speaker_spotlight",
    label: "Speaker Spotlight",
    description: "Framed portrait, speaker badge, name, role & topic callout",
    recommendedRatio: "4:5",
  },
  {
    id: "event_promo",
    label: "Event Announcement",
    description: "Hero headline, Builders & Developers badges, date & venue",
    recommendedRatio: "1:1",
  },
  {
    id: "countdown",
    label: "Countdown",
    description: "Bold tabular day counter, event title & registration CTA",
    recommendedRatio: "1:1",
  },
  {
    id: "quote_card",
    label: "Quote Card",
    description: "Editorial quote typography with speaker attribution footer",
    recommendedRatio: "1:1",
  },
  {
    id: "workshop_banner",
    label: "Workshop Banner",
    description: "Room/track badge, session title, facilitator & schedule",
    recommendedRatio: "16:9",
  },
  {
    id: "sponsor_spotlight",
    label: "Sponsor Spotlight",
    description: "Partner tier badge & DevFest Nepal 2026 lockup",
    recommendedRatio: "1:1",
  },
];

export interface ThemeSpec {
  id: SocialThemeId;
  label: string;
  subtitle: string;
  swatches: string[];
}

export const SOCIAL_THEMES: ThemeSpec[] = [
  {
    id: "dark_blocky_devfest",
    label: "Dark Blocky DevFest",
    subtitle: "Deep obsidian navy, spectrum wave, amber-gold accents",
    swatches: ["#070D1C", "#101E3F", "#F97316", "#4285F4"],
  },
  {
    id: "neo_tactile_blueprint",
    label: "Neo-Tactile Blueprint",
    subtitle: "Off-white grid, navy hard shadows, Google 4-color bar",
    swatches: ["#F8FAFC", "#20344B", "#4285F4", "#34A853"],
  },
];

export interface AccentPreset {
  id: string;
  label: string;
  hex: string;
  secondaryHex: string;
}

export const ACCENT_PRESETS: AccentPreset[] = [
  { id: "devfest_orange", label: "DevFest Amber", hex: "#F97316", secondaryHex: "#FDE68A" },
  { id: "google_blue", label: "Google Blue", hex: "#4285F4", secondaryHex: "#93C5FD" },
  { id: "google_green", label: "Google Green", hex: "#34A853", secondaryHex: "#86EFAC" },
  { id: "google_red", label: "Google Red", hex: "#EA4335", secondaryHex: "#FCA5A5" },
  { id: "google_amber", label: "Google Yellow", hex: "#FBBC04", secondaryHex: "#FEF08A" },
];

export const DEVFEST_SPECTRUM_COLORS = [
  "#CBCE2C",
  "#22BA5E",
  "#F8B92A",
  "#EB3949",
  "#D4406E",
  "#4285F4",
  "#02A8F2",
];

export const GOOGLE_FOUR_COLORS = ["#4285F4", "#EA4335", "#FBBC04", "#34A853"];

export interface SpeakerAssetPreset {
  id: string;
  name: string;
  subtitle: string;
  topic: string;
  date: string;
  time: string;
  venue: string;
  room: string;
  eventTitle: string;
  accentHex: string;
}

export const DEVFEST_QUICK_PRESETS: SpeakerAssetPreset[] = [
  {
    id: "siman-giri",
    name: "Siman Giri",
    subtitle: "Machine Learning Engineer · Computer Vision · Data Science",
    topic: "From Next Token to Real Action: What Agents Are and How They Work",
    date: "5th December, 2026",
    time: "09:00 AM - 05:00 PM",
    venue: "Islington College",
    room: "LT-04",
    eventTitle: "Agents of Change: Buildathon",
    accentHex: "#F97316",
  },
  {
    id: "jitendra-gupta",
    name: "Jitendra Gupta",
    subtitle: "Google Developer Expert · Cloud & AI Architecture",
    topic: "Build, Secure, Scale: Production Agentic AI Systems for Real Impact",
    date: "19th December, 2026",
    time: "09:30 AM - 05:00 PM",
    venue: "Kathmandu Main Festival",
    room: "Main Stage",
    eventTitle: "DevFest Nepal 2026 Main Festival",
    accentHex: "#4285F4",
  },
  {
    id: "buildathon-promo",
    name: "Agents of Change: Buildathon",
    subtitle: "Hands-on AI Agent Build Day for Builders & Developers",
    topic: "Ship real Gemini 4 powered agents, earn Builder Passport stamps & demo live",
    date: "5th December, 2026",
    time: "09:00 AM - 05:00 PM",
    venue: "Islington College, Kathmandu",
    room: "Kumari Hall & LT-04–06",
    eventTitle: "DevFest Nepal 2026",
    accentHex: "#34A853",
  },
  {
    id: "dec15-deadline",
    name: "Buildathon Submissions",
    subtitle: "Final GitHub & Demo Submission Window Closing Soon",
    topic: "Submit your working prototype, repo & 2-minute demo video before midnight NPT",
    date: "15th December, 2026",
    time: "11:59 PM NPT",
    venue: "Online · MLH OrganizerHQ",
    room: "All Tracks",
    eventTitle: "DevFest Nepal 2026",
    accentHex: "#EA4335",
  },
];

export const DEFAULT_DESIGN_CONFIG: SocialDesignConfig = {
  event_title: "Agents of Change: Buildathon",
  badge_pill: "Speaker",
  headline: "Siman Giri",
  subtitle: "Machine Learning Engineer · Computer Vision · Data Science",
  topic_label: "Topic:",
  topic_body: "From Next Token to Real Action: What Agents Are and How They Work",
  time_text: "09:00 AM - 05:00 PM",
  date_text: "5th December, 2026",
  venue_text: "Islington College",
  room_code: "LT-04",
  audience_tags: ["Builders", "Developers"],
  cta_text: "gdg.community.dev/gdg-kathmandu",
  image_url: null,
  image_zoom: 1,
  image_offset_x: 0,
  image_offset_y: 0,
  countdown_number: "03",
  countdown_label: "DAYS TO GO",
  sponsor_tier: "Powered By",
};
