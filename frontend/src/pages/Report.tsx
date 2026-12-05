import { useEffect, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { loadFridge, type FridgeData } from "../api";
import { formatDate, formatDuration, formatExcursionDuration, formatTime } from "../format";
import TemperatureChart from "../TemperatureChart";

export default function Report() {
  const { id } = useParams();
  const [searchParams] = useSearchParams();
  const [data, setData] = useState<FridgeData | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    loadFridge(id!, searchParams)
      .then(setData)
      .catch((err: Error) => setError(`Could not load the report (${err.message}).`));
  }, [id, searchParams]);

  if (error) return <p className="text-red-700">{error}</p>;
  if (!data) return <p>Loading…</p>;

  const limit = data.limit_c;
  const loggers = [...new Set(data.readings.map((r) => r.logger_id))];
  const first = data.readings[0];
  const last = data.readings[data.readings.length - 1];
  const totalMinutes = data.excursions.reduce((sum, x) => sum + x.duration_minutes, 0);
  // Unknown (null) if any time above has no end in view.
  const totalMaxMinutes = data.excursions.some((x) => x.max_duration_minutes === null)
    ? null
    : data.excursions.reduce((sum, x) => sum + x.max_duration_minutes!, 0);
  const someOpen = data.excursions.some((x) => !x.ended);
  const failed = data.readings.filter((r) => r.temp_c === null);
  const generatedAt = new Date().toLocaleString("en-GB", { dateStyle: "medium", timeStyle: "short" });

  // Fixed max width: the chart keeps its size when printing (A4 fits ~720px), so nothing re-lays out mid-print.
  return (
    <article className="mx-auto max-w-[700px]">
      <div className="mb-4 flex items-center justify-between gap-3 print:hidden">
        <Link to={`/fridges/${id}?${searchParams}`} className="text-sm text-slate-600 hover:underline">
          ← Back to fridge
        </Link>
        <button
          type="button"
          onClick={() => window.print()}
          className="cursor-pointer rounded-lg bg-brand px-4 py-2 font-semibold text-white"
        >
          Print / Save PDF
        </button>
      </div>

      <header className="mb-4 border-b border-slate-300 pb-3">
        <p className="text-sm font-semibold uppercase tracking-wide text-slate-500">Squanchy Bakery</p>
        <h2 className="text-2xl font-bold">Fridge temperature report</h2>
      </header>

      <dl className="grid grid-cols-[auto_1fr] gap-x-6 gap-y-1 text-sm">
        <dt className="font-semibold">Branch</dt>
        <dd>{data.fridge.branch}</dd>
        <dt className="font-semibold">Fridge</dt>
        <dd>{data.fridge.name}</dd>
        <dt className="font-semibold">Logger</dt>
        <dd>{loggers.join(", ") || "—"}</dd>
        <dt className="font-semibold">Period</dt>
        <dd>{data.from && data.to ? `${formatDate(data.from)} – ${formatDate(data.to)}` : "—"}</dd>
        <dt className="font-semibold">Limit</dt>
        <dd>Above {limit} °C</dd>
        <dt className="font-semibold">Readings</dt>
        <dd>
          {data.readings.length > 0
            ? `${data.readings.length}, from ${formatTime(first.ts)} to ${formatTime(last.ts)}`
            : "None in this period"}
        </dd>
        {data.gaps.length > 0 && (
          <>
            <dt className="font-semibold">Gaps (no data)</dt>
            <dd>
              {data.gaps.length}:{" "}
              {data.gaps
                .slice(0, 10)
                .map((g) => `${formatTime(g.start)} → ${formatTime(g.end)} (${formatDuration(g.minutes)})`)
                .join("; ")}
              {data.gaps.length > 10 && ` and ${data.gaps.length - 10} more`}
            </dd>
          </>
        )}
        {failed.length > 0 && (
          <>
            <dt className="font-semibold">Failed readings</dt>
            <dd>
              {failed.length} (logger wrote ERR, no temperature known): {failed.slice(0, 10).map((r) => formatTime(r.ts)).join(", ")}
              {failed.length > 10 && ` and ${failed.length - 10} more`}
            </dd>
          </>
        )}
      </dl>

      <h3 className="mt-6 mb-2 text-lg font-bold">Times above {limit} °C</h3>
      {data.readings.length === 0 ? (
        <p>No readings in this period, so nothing can be said about the temperature.</p>
      ) : data.excursions.length === 0 ? (
        <p className="font-semibold text-green-800">
          ✓ {data.brief_spikes.length === 0 ? `Never above ${limit} °C in this period.` : "None that count in this period."}
        </p>
      ) : (
        <>
          <p className="mb-2">
            Above {limit} °C <strong>{data.excursions.length === 1 ? "once" : `${data.excursions.length} times`}</strong>,{" "}
            <strong>{formatExcursionDuration(totalMinutes, totalMaxMinutes)}</strong>{" "}
            in total.
          </p>
          <table className="w-full border-collapse text-left text-sm">
            <thead>
              <tr className="border-b-2 border-slate-400">
                <th className="py-1.5 pr-2">#</th>
                <th className="py-1.5 pr-2">Start</th>
                <th className="py-1.5 pr-2">End</th>
                <th className="py-1.5 pr-2">Duration</th>
                <th className="py-1.5 text-right">Highest</th>
              </tr>
            </thead>
            <tbody>
              {data.excursions.map((x, i) => (
                <tr key={x.start} className="border-b border-slate-200">
                  <td className="py-1.5 pr-2">{i + 1}</td>
                  <td className="py-1.5 pr-2">{formatTime(x.start)}</td>
                  <td className="py-1.5 pr-2">
                    {formatTime(x.end)}
                    {!x.ended && " *"}
                  </td>
                  <td className="py-1.5 pr-2">{formatExcursionDuration(x.duration_minutes, x.max_duration_minutes)}</td>
                  <td className="py-1.5 text-right">{x.max_temp} °C</td>
                </tr>
              ))}
            </tbody>
          </table>
          {someOpen && <p className="mt-1 text-xs">* Still above {limit} °C at the last reading in this period.</p>}
        </>
      )}

      {data.brief_spikes.length > 0 && (
        <>
          <h3 className="mt-6 mb-1 text-lg font-bold">Brief spikes (not counted)</h3>
          <p className="text-sm">
            {data.brief_spikes.length === 1 ? "1 single reading" : `${data.brief_spikes.length} single readings`} above{" "}
            {limit} °C, back at or below it by the next reading (e.g. a door opening):{" "}
            {data.brief_spikes
              .slice(0, 10)
              .map((x) => `${formatTime(x.start)} (${x.max_temp} °C)`)
              .join(", ")}
            {data.brief_spikes.length > 10 && ` and ${data.brief_spikes.length - 10} more`}.
          </p>
        </>
      )}

      {data.readings.length > 0 && (
        <figure className="mt-6 break-inside-avoid">
          <TemperatureChart data={data} height={220} />
          <figcaption className="mt-1 text-xs text-slate-600">
            Temperature (°C) every reading; dashed line = {limit} °C limit; shaded = above the limit
            {data.gaps.length > 0 && "; grey = no data"}
            {failed.length > 0 && "; ERR = failed reading"}.
          </figcaption>
        </figure>
      )}

      <footer className="mt-6 border-t border-slate-300 pt-2 text-xs text-slate-600">
        <p>
          An excursion starts at the first reading above {limit} °C and ends at the first reading back at or below it, so
          times are accurate to one reading interval. It counts only when at least {data.min_excursion_readings} readings
          in a row are above the limit, or when data is missing next to it; a single reading above with readings at or
          below on both sides is a brief spike (e.g. a door opening) and is listed but not counted.{" "}
          {data.gap_limit_minutes} minutes or more between good readings is a gap: it
          is never filled in, and a time above the limit next to one is given as "at least … up to …". Times are the
          logger's local time.
        </p>
        <p className="mt-1">Generated {generatedAt} by Cool Fridges.</p>
      </footer>
    </article>
  );
}
