import {
  CartesianGrid,
  Line,
  LineChart,
  ReferenceArea,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { FridgeData } from "./api";
import { formatDay, formatTime } from "./format";

/** A fridge's temperature line over whole days: limit line, excursions shaded, gaps greyed and ERR readings marked. */
export default function TemperatureChart({ data, height }: { data: FridgeData; height: number }) {
  // The line breaks at each gap (a null point right after the gap's start), so no data is never drawn as a line.
  const gapStarts = new Set(data.gaps.map((g) => g.start));
  const points: { t: number; temp: number | null }[] = [];
  for (const r of data.readings) {
    if (r.temp_c === null) continue;
    const t = new Date(r.ts).getTime();
    points.push({ t, temp: r.temp_c });
    if (gapStarts.has(r.ts)) points.push({ t: t + 1, temp: null });
  }
  // An ERR reading has no temperature to plot, so it gets a marker at its time instead of a made-up value.
  const errorTimes = data.readings.filter((r) => r.temp_c === null).map((r) => new Date(r.ts).getTime());

  // One x tick at midnight of each day in the range; the axis spans whole days, so missing data stays visible.
  const dayTicks: number[] = [];
  const day = new Date(`${data.from}T00:00:00`);
  const end = new Date(`${data.to}T00:00:00`);
  end.setDate(end.getDate() + 1);
  for (; day < end; day.setDate(day.getDate() + 1)) dayTicks.push(day.getTime());

  return (
    <ResponsiveContainer width="100%" height={height}>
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
        {data.excursions.map((x) => (
          <ReferenceArea
            key={x.start}
            x1={new Date(x.start).getTime()}
            x2={new Date(x.end).getTime()}
            fill="#b91c1c"
            fillOpacity={0.12}
          />
        ))}
        {data.gaps.map((g) => (
          <ReferenceArea
            key={g.start}
            x1={new Date(g.start).getTime()}
            x2={new Date(g.end).getTime()}
            fill="#94a3b8"
            fillOpacity={0.25}
            label={{ value: "no data", position: "insideBottom", fontSize: 11, fill: "#475569" }}
          />
        ))}
        <ReferenceLine
          y={data.limit_c}
          stroke="#b91c1c"
          strokeDasharray="6 4"
          strokeWidth={1.5}
          ifOverflow="extendDomain"
          label={{ value: `${data.limit_c}°C limit`, position: "insideTopRight", fontSize: 12, fill: "#b91c1c" }}
        />
        {errorTimes.map((t) => (
          <ReferenceLine
            key={t}
            x={t}
            stroke="#b45309"
            strokeDasharray="2 3"
            label={{ value: "ERR", position: "insideTopLeft", fontSize: 11, fill: "#b45309" }}
          />
        ))}
        <Line dataKey="temp" stroke="#0f3d5e" strokeWidth={2} dot={false} isAnimationActive={false} />
        <Tooltip
          labelFormatter={(t) => formatTime(Number(t))}
          formatter={(value) => [`${value} °C`, "Temperature"]}
          itemStyle={{ color: "#1e293b" }}
        />
      </LineChart>
    </ResponsiveContainer>
  );
}
