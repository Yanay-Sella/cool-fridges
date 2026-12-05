import { useEffect, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { loadFridge, type FridgeData } from "../api";
import { formatDuration, formatExcursionDuration, formatTime } from "../format";
import TemperatureChart from "../TemperatureChart";

export default function Fridge() {
  const { id } = useParams();
  const [searchParams, setSearchParams] = useSearchParams();
  const [data, setData] = useState<FridgeData | null>(null);
  const [error, setError] = useState<string | null>(null);

  // No from/to in the URL: the API picks the last week with data and tells us which days it used.
  useEffect(() => {
    setError(null);
    loadFridge(id!, searchParams)
      .then(setData)
      .catch((err: Error) => setError(`Could not load readings (${err.message}).`));
  }, [id, searchParams]);

  function setRange(from: string, to: string) {
    if (from && to) setSearchParams({ from, to });
  }

  if (!data) return error ? <p className="text-red-700">{error}</p> : <p>Loading…</p>;

  const limit = data.limit_c;
  // The inputs show the dates in the URL (just picked) before the last load's dates, so a quick second
  // change doesn't reuse stale dates while the new data is still loading.
  const pickedFrom = searchParams.get("from") ?? data.from ?? "";
  const pickedTo = searchParams.get("to") ?? data.to ?? "";
  const loggers = [...new Set(data.readings.map((r) => r.logger_id))];
  const failed = data.readings.filter((r) => r.temp_c === null);

  return (
    <>
      <Link to="/" className="text-sm text-slate-600 hover:underline">
        ← All fridges
      </Link>
      <h2 className="mt-1 text-xl font-bold">
        {data.fridge.branch} · {data.fridge.name}
      </h2>
      {loggers.length > 0 && <p className="text-sm text-slate-500">Logger {loggers.join(", ")}</p>}

      <div className="my-4 flex flex-wrap items-end gap-3 text-sm">
        <label className="flex flex-col gap-1 font-semibold">
          From
          <input
            type="date"
            value={pickedFrom}
            max={pickedTo || undefined}
            onChange={(e) => setRange(e.target.value, pickedTo || e.target.value)}
            className="rounded-md border border-slate-300 bg-white px-2 py-1.5 font-normal"
          />
        </label>
        <label className="flex flex-col gap-1 font-semibold">
          To
          <input
            type="date"
            value={pickedTo}
            min={pickedFrom || undefined}
            onChange={(e) => setRange(pickedFrom || e.target.value, e.target.value)}
            className="rounded-md border border-slate-300 bg-white px-2 py-1.5 font-normal"
          />
        </label>
        {data.readings.length > 0 && (
          <>
            <Link
              to={`/fridges/${id}/report?from=${data.from}&to=${data.to}`}
              className="rounded-lg bg-brand px-4 py-2 font-semibold text-white"
            >
              Inspector report
            </Link>
            {/* Same days as the chart, so the file holds exactly what is on screen. */}
            <a
              href={`/api/fridges/${id}/export.xlsx?from=${data.from}&to=${data.to}`}
              download
              className="rounded-lg border border-slate-300 bg-white px-4 py-2 font-semibold text-slate-700 hover:border-slate-500"
            >
              ⤓ Export to Excel
            </a>
          </>
        )}
      </div>

      {error && <p className="mb-3 text-red-700">{error}</p>}

      {data.readings.length === 0 ? (
        <p className="text-slate-600">
          {data.from ? "No readings for this fridge in these dates." : "No readings for this fridge yet."}
        </p>
      ) : (
        <>
          <figure className="rounded-xl border border-slate-200 bg-white p-2 pt-4">
            <figcaption className="sr-only">
              Temperature in °C from {data.from} to {data.to}, with the {limit}°C limit marked and times above it shaded.
            </figcaption>
            <TemperatureChart data={data} height={320} />
          </figure>

          {data.gaps.length > 0 && (
            <div className="mt-3 rounded-lg border-l-4 border-slate-500 bg-white px-4 py-3 text-sm">
              <p className="font-semibold text-slate-800">
                ⚠ {data.gaps.length === 1 ? "1 gap" : `${data.gaps.length} gaps`} with no data ({data.gap_limit_minutes} min or
                more between readings), shaded grey on the chart:
              </p>
              <ul className="mt-1">
                {data.gaps.slice(0, 10).map((g) => (
                  <li key={g.start}>
                    {formatTime(g.start)} → {formatTime(g.end)} ({formatDuration(g.minutes)})
                  </li>
                ))}
                {data.gaps.length > 10 && <li>and {data.gaps.length - 10} more</li>}
              </ul>
            </div>
          )}

          {failed.length > 0 && (
            <p className="mt-3 rounded-lg border-l-4 border-amber-600 bg-white px-4 py-3 text-sm">
              <span className="font-semibold text-amber-800">
                ⚠ {failed.length} failed reading{failed.length === 1 ? "" : "s"} (the logger wrote ERR):
              </span>{" "}
              {failed.slice(0, 10).map((r) => formatTime(r.ts)).join(", ")}
              {failed.length > 10 && ` and ${failed.length - 10} more`}. Marked ERR on the chart; no temperature is known
              for {failed.length === 1 ? "that time" : "those times"}.
            </p>
          )}

          <section className="mt-6">
            <h3 className="mb-2 text-lg font-bold">Times above {limit}°C</h3>
            {data.excursions.length === 0 ? (
              <p className="font-semibold text-green-800">
                ✓ {data.brief_spikes.length === 0 ? `Never above ${limit}°C in these dates.` : "None that count in these dates."}
              </p>
            ) : (
              <ol className="grid gap-2">
                {data.excursions.map((x) => (
                  <li key={x.start} className="rounded-lg border-l-4 border-red-700 bg-white px-4 py-3">
                    <p className="font-semibold">
                      {formatTime(x.start)} → {formatTime(x.end)}
                    </p>
                    <p className="text-sm text-slate-600">
                      {formatExcursionDuration(x.duration_minutes, x.max_duration_minutes)} · highest {x.max_temp} °C
                    </p>
                    {x.max_duration_minutes !== null && x.max_duration_minutes !== x.duration_minutes && (
                      <p className="text-sm text-slate-600">Data is missing next to it, so the exact length isn't known.</p>
                    )}
                    {!x.ended && (
                      <p className="text-sm font-semibold text-red-800">Still above {limit}°C at the last reading shown.</p>
                    )}
                  </li>
                ))}
              </ol>
            )}
          </section>

          {data.brief_spikes.length > 0 && (
            <section className="mt-6">
              <h3 className="text-lg font-bold">Brief spikes (not counted)</h3>
              <p className="mb-2 text-sm text-slate-600">
                A single reading above {limit}°C, with readings at or below it just before and just after: usually a door
                opening. Shown here, but not a problem on the overview.
              </p>
              <ul className="grid gap-1 text-sm">
                {data.brief_spikes.map((x) => (
                  <li key={x.start} className="rounded-lg border-l-4 border-slate-400 bg-white px-4 py-2">
                    {formatTime(x.start)} · {x.max_temp} °C, back at or below {limit}°C by {formatTime(x.end)}
                  </li>
                ))}
              </ul>
            </section>
          )}
        </>
      )}
    </>
  );
}
