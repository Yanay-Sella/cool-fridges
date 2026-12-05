import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import FridgeIcon from "../FridgeIcon";

// One fridge as /api/overview returns it; from/to are its last 7 days with data (null when it has none).
type FridgeStatus = {
  id: number;
  name: string;
  branch_id: number;
  branch: string;
  current_logger: string | null;
  from: string | null;
  to: string | null;
  last_reading: { ts: string; temp_c: number | null } | null; // temp_c null: the logger wrote ERR
  last_good_reading_ts: string | null; // the last reading that wasn't ERR
  excursions: number;
  status: "problem" | "ok" | "no_data"; // no_data: no temperatures to judge
  missing_data: ("stale" | "no_logger" | "no_readings")[]; // separate from status: a fridge can have both
};

const formatDay = (day: string) => new Date(`${day}T00:00:00`).toLocaleDateString("en-GB", { day: "numeric", month: "short" });
const formatTime = (ts: string) =>
  new Date(ts).toLocaleString("en-GB", { weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });

function FridgeCard({ fridge, showBranch }: { fridge: FridgeStatus; showBranch: boolean }) {
  const missing = fridge.missing_data.length > 0;
  const border =
    fridge.status === "problem" ? "border-red-700 border-l-4" : missing ? "border-orange-600 border-l-4" : "border-slate-200";
  return (
    <Link
      to={`/fridges/${fridge.id}`}
      className={`group flex items-center gap-3 rounded-xl border bg-white px-4 py-3.5 hover:border-slate-400 ${border}`}
    >
      <FridgeIcon palette={fridge.status !== "problem" && missing ? "missing" : fridge.status} />
      <div className="flex min-w-0 flex-col gap-1">
        <h3 className="text-lg font-bold">
          {showBranch && <span className="text-slate-500">{fridge.branch} · </span>}
          {fridge.name}
        </h3>

        {fridge.status === "problem" && (
          <p className="font-semibold text-red-800">
            ⚠ Above 5°C {fridge.excursions === 1 ? "once" : `${fridge.excursions} times`}, {formatDay(fridge.from!)} –{" "}
            {formatDay(fridge.to!)}
          </p>
        )}
        {fridge.status === "ok" && (
          <p className="font-semibold text-green-800">
            ✓ OK, {formatDay(fridge.from!)} – {formatDay(fridge.to!)}
          </p>
        )}
        {fridge.missing_data.map((kind) => (
          <p key={kind} className="font-semibold text-orange-700">
            {kind === "no_readings" && "⚠ No readings yet"}
            {kind === "no_logger" && "⚠ No logger assigned"}
            {kind === "stale" &&
              (fridge.last_good_reading_ts
                ? `⚠ No data since ${formatTime(fridge.last_good_reading_ts)}`
                : "⚠ No temperatures yet, only failed readings (ERR)")}
          </p>
        ))}

        {fridge.last_reading && (
          <p className="text-sm text-slate-600">
            Last reading{" "}
            <span className="font-semibold text-slate-900">
              {fridge.last_reading.temp_c === null ? "failed (ERR)" : `${fridge.last_reading.temp_c} °C`}
            </span>{" "}
            on{" "}
            {formatTime(fridge.last_reading.ts)}
          </p>
        )}
        {fridge.current_logger && <p className="text-sm text-slate-500">Logger {fridge.current_logger}</p>}
      </div>
    </Link>
  );
}

export default function Overview() {
  const [fridges, setFridges] = useState<FridgeStatus[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  // The period the Excel export covers; empty until the overview has loaded.
  const [exportFrom, setExportFrom] = useState("");
  const [exportTo, setExportTo] = useState("");

  useEffect(() => {
    fetch("/api/overview")
      .then((res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        return res.json();
      })
      .then((body: FridgeStatus[]) => {
        setFridges(body);
        // Default export period: the 7 days ending on the latest day any fridge has data.
        const latest = body.map((f) => f.to ?? "").sort().at(-1);
        if (latest) {
          const from = new Date(`${latest}T00:00:00`);
          from.setDate(from.getDate() - 6);
          setExportFrom(from.toLocaleDateString("en-CA")); // en-CA formats as YYYY-MM-DD
          setExportTo(latest);
        }
      })
      .catch((err: Error) => setError(`Could not load fridges (${err.message}).`));
  }, []);

  if (error) return <p className="text-red-700">{error}</p>;
  if (!fridges) return <p>Loading…</p>;

  // Problem and missing-data fridges are repeated on top as shortcuts; every fridge also stays under its branch (A–Z).
  const problems = fridges.filter((f) => f.status === "problem");
  const missingData = fridges.filter((f) => f.missing_data.length > 0);
  const byBranch = [...fridges].sort((a, b) => a.branch.localeCompare(b.branch) || a.name.localeCompare(b.name));
  const branches = [...new Map(fridges.map((f) => [f.branch_id, f.branch])).entries()].sort((a, b) =>
    a[1].localeCompare(b[1]),
  );
  const canExport = exportFrom !== "" && exportTo !== "";

  return (
    <>
      <div className="mb-5 flex flex-wrap items-end gap-3 rounded-xl border border-slate-200 bg-white px-4 py-3 text-sm">
        <p className="w-full font-semibold">
          Excel export <span className="font-normal text-slate-500">· pick the dates, then Export next to a branch</span>
        </p>
        <label className="flex flex-col gap-1 font-semibold">
          From
          <input
            type="date"
            value={exportFrom}
            max={exportTo || undefined}
            onChange={(e) => setExportFrom(e.target.value)}
            className="rounded-md border border-slate-300 bg-white px-2 py-1.5 font-normal"
          />
        </label>
        <label className="flex flex-col gap-1 font-semibold">
          To
          <input
            type="date"
            value={exportTo}
            min={exportFrom || undefined}
            onChange={(e) => setExportTo(e.target.value)}
            className="rounded-md border border-slate-300 bg-white px-2 py-1.5 font-normal"
          />
        </label>
      </div>

      {problems.length > 0 && (
        <section className="mb-6">
          <h2 className="mb-2 text-base font-bold uppercase tracking-wide text-red-800">Needs attention</h2>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {problems.map((fridge) => (
              <FridgeCard key={fridge.id} fridge={fridge} showBranch />
            ))}
          </div>
        </section>
      )}

      {missingData.length > 0 && (
        <section className="mb-6">
          <h2 className="mb-2 text-base font-bold uppercase tracking-wide text-orange-700">Missing data</h2>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {missingData.map((fridge) => (
              <FridgeCard key={fridge.id} fridge={fridge} showBranch />
            ))}
          </div>
        </section>
      )}

      {branches.map(([branchId, branch]) => {
        const branchFridges = byBranch.filter((f) => f.branch_id === branchId);
        return (
          <section key={branchId} className="mb-6">
            <div className="mb-2 flex items-center justify-between gap-3">
              <h2 className="text-base font-bold uppercase tracking-wide text-slate-600">{branch}</h2>
              {canExport ? (
                <a
                  href={`/api/branches/${branchId}/export.xlsx?from=${exportFrom}&to=${exportTo}`}
                  download
                  className="rounded-md border border-slate-300 bg-white px-3 py-1 text-sm font-semibold text-slate-700 hover:border-slate-500"
                >
                  ⤓ Export
                </a>
              ) : (
                <span className="text-sm text-slate-400">Export (pick dates)</span>
              )}
            </div>
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              {branchFridges.map((fridge) => (
                <FridgeCard key={fridge.id} fridge={fridge} showBranch={false} />
              ))}
            </div>
          </section>
        );
      })}
    </>
  );
}
