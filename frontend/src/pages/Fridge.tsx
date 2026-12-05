import { useEffect, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { CartesianGrid, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

// The Ministry of Health limit for chilled food.
const LIMIT_C = 5;

type Reading = { ts: string; temp_c: number; logger_id: string };
type FridgeReadings = {
  fridge: { id: number; name: string; branch: string };
  from: string | null;
  to: string | null;
  readings: Reading[];
};

// Times are the logger's local wall-clock time ("2026-09-14T06:15:00"); without an offset JS reads them as local.
const formatDay = (t: number) => new Date(t).toLocaleDateString("en-GB", { weekday: "short", day: "numeric", month: "short" });
const formatTime = (t: number) =>
  new Date(t).toLocaleString("en-GB", { weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });

export default function Fridge() {
  const { id } = useParams();
  const [searchParams, setSearchParams] = useSearchParams();
  const [data, setData] = useState<FridgeReadings | null>(null);
  const [error, setError] = useState<string | null>(null);

  // No from/to in the URL: the API picks the last week with data and tells us which days it used.
  useEffect(() => {
    setError(null);
    fetch(`/api/fridges/${id}/readings?${searchParams}`)
      .then(async (res) => {
        if (!res.ok) throw new Error((await res.json().catch(() => null))?.detail ?? `HTTP ${res.status}`);
        return res.json();
      })
      .then((body: FridgeReadings) => setData(body))
      .catch((err: Error) => setError(`Could not load readings (${err.message}).`));
  }, [id, searchParams]);

  function setRange(from: string, to: string) {
    if (from && to) setSearchParams({ from, to });
  }

  if (!data) return error ? <p className="text-red-700">{error}</p> : <p>Loading…</p>;

  const points = data.readings.map((r) => ({ t: new Date(r.ts).getTime(), temp: r.temp_c }));
  const loggers = [...new Set(data.readings.map((r) => r.logger_id))];

  // One x tick at midnight of each day in the range; the axis spans whole days, so missing data stays visible.
  const dayTicks: number[] = [];
  const day = new Date(`${data.from}T00:00:00`);
  const end = new Date(`${data.to}T00:00:00`);
  end.setDate(end.getDate() + 1);
  for (; day < end; day.setDate(day.getDate() + 1)) dayTicks.push(day.getTime());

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
            value={data.from ?? ""}
            max={data.to ?? undefined}
            onChange={(e) => setRange(e.target.value, data.to ?? e.target.value)}
            className="rounded-md border border-slate-300 bg-white px-2 py-1.5 font-normal"
          />
        </label>
        <label className="flex flex-col gap-1 font-semibold">
          To
          <input
            type="date"
            value={data.to ?? ""}
            min={data.from ?? undefined}
            onChange={(e) => setRange(data.from ?? e.target.value, e.target.value)}
            className="rounded-md border border-slate-300 bg-white px-2 py-1.5 font-normal"
          />
        </label>
      </div>

      {error && <p className="mb-3 text-red-700">{error}</p>}

      {points.length === 0 ? (
        <p className="text-slate-600">
          {data.from ? "No readings for this fridge in these dates." : "No readings for this fridge yet."}
        </p>
      ) : (
        <figure className="rounded-xl border border-slate-200 bg-white p-2 pt-4">
          <figcaption className="sr-only">
            Temperature in °C from {data.from} to {data.to}, with the {LIMIT_C}°C limit marked.
          </figcaption>
          <ResponsiveContainer width="100%" height={320}>
            <LineChart data={points} margin={{ top: 8, right: 16, bottom: 0, left: -16 }}>
              <CartesianGrid stroke="#e2e8f0" vertical={false} />
              <XAxis
                dataKey="t"
                type="number"
                scale="time"
                domain={[dayTicks[0], end.getTime()]}
                ticks={dayTicks}
                tickFormatter={formatDay}
                minTickGap={24}
                tick={{ fontSize: 12, fill: "#475569" }}
                stroke="#cbd5e1"
              />
              <YAxis unit="°" tick={{ fontSize: 12, fill: "#475569" }} stroke="#cbd5e1" allowDecimals={false} />
              <ReferenceLine
                y={LIMIT_C}
                stroke="#b91c1c"
                strokeDasharray="6 4"
                strokeWidth={1.5}
                ifOverflow="extendDomain"
                label={{ value: `${LIMIT_C}°C limit`, position: "insideTopRight", fontSize: 12, fill: "#b91c1c" }}
              />
              <Line dataKey="temp" stroke="#0f3d5e" strokeWidth={2} dot={false} isAnimationActive={false} />
              <Tooltip
                labelFormatter={(t) => formatTime(Number(t))}
                formatter={(value) => [`${value} °C`, "Temperature"]}
                itemStyle={{ color: "#1e293b" }}
              />
            </LineChart>
          </ResponsiveContainer>
        </figure>
      )}
    </>
  );
}
