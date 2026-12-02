const ROLE_KEY = "recruit-ai.active-role";

export function displayName(fileName: string): string {
  return fileName.replace(/\.(pdf|docx|doc|txt)$/i, "").replace(/_/g, " ");
}

export function formatItem(item: unknown): string {
  if (item === null || item === undefined) return "";
  if (typeof item === "string") return item;
  if (Array.isArray(item)) return item.map(formatItem).filter(Boolean).join(", ");
  if (typeof item === "object") {
    return Object.values(item).map(formatItem).filter(Boolean).join(" · ");
  }
  return String(item);
}

export function errorMessage(err: unknown): string {
  return err instanceof Error ? err.message : "Unexpected error";
}

// "Fri, 4 Dec 2026, 15:30 · 45 min · Asia/Kolkata" for an interview's local start time.
export function formatInterview(i: {
  start: string;
  timezone: string;
  duration_minutes: number;
}): string {
  const date = new Date(i.start);
  const when = Number.isNaN(date.getTime())
    ? i.start
    : date.toLocaleString("en-GB", {
        weekday: "short",
        day: "numeric",
        month: "short",
        year: "numeric",
        hour: "2-digit",
        minute: "2-digit",
        hour12: false,
      });

  return `${when} · ${i.duration_minutes} min · ${i.timezone}`;
}

export function browserTimeZone(): string {
  return Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC";
}

export function allTimeZones(): string[] {
  const intl = Intl as unknown as {
    supportedValuesOf?: (key: string) => string[];
  };

  return intl.supportedValuesOf?.("timeZone") ?? [];
}

export function initials(name: string): string {
  const parts = name.replace(/[^\p{L}\s]/gu, " ").split(/\s+/).filter(Boolean);
  return parts
    .slice(0, 2)
    .map((p) => p[0].toUpperCase())
    .join("");
}

export interface Entry {
  title: string;
  subtitle: string;
  period: string;
  details: string[];
  tags: string[];
}

const TITLE_KEYS = ["title", "role", "position", "degree", "name", "project", "certification"];
const ORG_KEYS = ["company", "institution", "school", "university", "organization", "issuer"];
const PERIOD_KEYS = ["dates", "period", "duration", "date", "year", "graduation_year"];
const START_KEYS = ["start_date", "start", "from", "start_year"];
const END_KEYS = ["end_date", "end", "to", "end_year"];
const DETAIL_KEYS = ["summary", "description", "highlights", "responsibilities", "achievements", "details"];
const TAG_KEYS = ["technologies", "tech_stack", "tools", "skills"];

const scalar = (v: unknown): string =>
  typeof v === "string" ? v.trim() : typeof v === "number" ? String(v) : "";

const first = (o: Record<string, unknown>, keys: string[]): string =>
  keys.map((k) => scalar(o[k])).find(Boolean) ?? "";

const list = (o: Record<string, unknown>, keys: string[]): string[] => {
  for (const k of keys) {
    const v = o[k];
    if (Array.isArray(v)) return v.map(formatItem).filter(Boolean);
    if (scalar(v)) return [scalar(v)];
  }
  return [];
};

// Profiles come from an LLM, so the same field can appear under different keys.
export function toEntry(item: unknown): Entry {
  if (!item || typeof item !== "object" || Array.isArray(item)) {
    return { title: formatItem(item), subtitle: "", period: "", details: [], tags: [] };
  }

  const o = item as Record<string, unknown>;
  const consumed = new Set([
    ...TITLE_KEYS,
    ...ORG_KEYS,
    ...PERIOD_KEYS,
    ...START_KEYS,
    ...END_KEYS,
    ...DETAIL_KEYS,
    ...TAG_KEYS,
    "location",
  ]);

  const start = first(o, START_KEYS);
  const end = first(o, END_KEYS);
  const period =
    first(o, PERIOD_KEYS) ||
    (start ? `${start} – ${end || "Present"}` : end);

  const extras = Object.entries(o)
    .filter(([k, v]) => !consumed.has(k) && scalar(v))
    .map(([k, v]) => `${k.replace(/_/g, " ")}: ${scalar(v)}`);

  return {
    title: first(o, TITLE_KEYS) || formatItem(item),
    subtitle: [first(o, ORG_KEYS), scalar(o.location)].filter(Boolean).join(" · "),
    period,
    details: [...list(o, DETAIL_KEYS), ...extras],
    tags: list(o, TAG_KEYS),
  };
}

export function loadActiveRole(): number | null {
  const id = Number(localStorage.getItem(ROLE_KEY));
  return Number.isInteger(id) && id > 0 ? id : null;
}

export function saveActiveRole(id: number | null): void {
  if (id === null) localStorage.removeItem(ROLE_KEY);
  else localStorage.setItem(ROLE_KEY, String(id));
}
