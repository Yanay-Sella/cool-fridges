// Shapes returned by the fridge endpoints, and one loader that the Fridge and Report pages share.

// temp_c is null for an error reading: the logger wrote ERR instead of a temperature.
export type Reading = { ts: string; temp_c: number | null; logger_id: string };
// `ended` is false when the data stops while still above the limit: then `end` is the last reading.
export type Excursion = { start: string; end: string; duration_minutes: number; max_temp: number; ended: boolean };

// A fridge's readings and excursions over one date range (from/to are null when it has no readings).
export type FridgeData = {
  fridge: { id: number; name: string; branch: string };
  from: string | null;
  to: string | null;
  readings: Reading[];
  limit_c: number;
  excursions: Excursion[];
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
  return { ...readings, limit_c: excursions.limit_c, excursions: excursions.excursions };
}
