// Shapes returned by the fridge endpoints, and one loader that the Fridge and Report pages share.

// temp_c is null for an error reading: the logger wrote ERR instead of a temperature.
export type Reading = { ts: string; temp_c: number | null; logger_id: string };
// `ended` is false when the data stops while still above the limit: then `end` is the last reading.
// With data missing next to it, duration_minutes is what was seen and max_duration_minutes the most it could
// have been (equal when nothing is missing; null when no end was seen).
export type Excursion = {
  start: string;
  end: string;
  duration_minutes: number;
  max_duration_minutes: number | null;
  max_temp: number;
  ended: boolean;
};
// gap_limit_minutes or more between two good readings: no data, shown and never filled in.
export type Gap = { start: string; end: string; minutes: number };

// A fridge's readings and excursions over one date range (from/to are null when it has no readings).
export type FridgeData = {
  fridge: { id: number; name: string; branch: string };
  from: string | null;
  to: string | null;
  readings: Reading[];
  gap_limit_minutes: number;
  gaps: Gap[];
  limit_c: number;
  // Fewer readings in a row than this above the limit, with readings at or below on both sides, is a brief spike.
  min_excursion_readings: number;
  excursions: Excursion[];
  // Times above the limit too short to count (e.g. a door opening): shown, but not a problem.
  brief_spikes: Excursion[];
};

async function getJson(url: string) {
  const res = await fetch(url);
  if (!res.ok) throw new Error((await res.json().catch(() => null))?.detail ?? `HTTP ${res.status}`);
  return res.json();
}

/** Readings and excursions for one fridge; no from/to in `params` means its last 7 days with data. */
export async function loadFridge(id: string, params: URLSearchParams): Promise<FridgeData> {
  const [readings, excursions] = await Promise.all([
    getJson(`/api/fridges/${id}/readings?${params}`),
    getJson(`/api/fridges/${id}/excursions?${params}`),
  ]);
  return {
    ...readings,
    limit_c: excursions.limit_c,
    min_excursion_readings: excursions.min_excursion_readings,
    excursions: excursions.excursions,
    brief_spikes: excursions.brief_spikes,
  };
}
