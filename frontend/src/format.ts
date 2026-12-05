// Date and duration formatting shared by the Fridge and Report pages.
// Times are the logger's local wall-clock time ("2026-09-14T06:15:00"); without an offset JS reads them as local.

/** A chart day tick, e.g. "Mon 14" (the month is shown next to the chart). */
export const formatDay = (t: number) => new Date(t).toLocaleDateString("en-GB", { weekday: "short", day: "numeric" });

export const formatTime = (t: number | string) =>
  new Date(t).toLocaleString("en-GB", { weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });

/** A "2026-09-14" day as "14 Sept 2026". */
export const formatDate = (day: string) =>
  new Date(`${day}T00:00:00`).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });

export const formatDuration = (minutes: number) =>
  minutes < 60 ? `${minutes} min` : `${Math.floor(minutes / 60)} h ${minutes % 60} min`;

/** A time above the limit: exact, "at least X" (no end seen) or "at least X, up to Y" (data missing next to it). */
export function formatExcursionDuration(minutes: number, maxMinutes: number | null) {
  if (maxMinutes === null) return `at least ${formatDuration(minutes)}`;
  if (maxMinutes === minutes) return formatDuration(minutes);
  return `at least ${formatDuration(minutes)}, up to ${formatDuration(maxMinutes)}`;
}
