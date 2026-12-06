import { useEffect, useState } from "react";
import { formatDate } from "../format";

// A logger and its latest fridge (until is null while it's still there; fridge_id null if it never had one).
type Logger = {
  id: string;
  unit: "C" | "F";
  date_order: "YMD" | "DMY";
  fridge_id: number | null;
  fridge: string | null;
  branch: string | null;
  since: string | null;
  until: string | null;
};
type Branch = { id: number; name: string; fridges: { id: number; name: string }[] };

type UploadResult =
  | {
      filename: string;
      ok: true;
      logger_id: string;
      fridge: string;
      branch: string;
      new_logger: boolean;
      moved_since: string | null;
      replaced_logger: string | null;
      // Which fridge the file's days ended up in: more than one when the file spans a move.
      placements: { fridge: string; branch: string; from: string; to: string }[];
      rows_read: number;
      rows_added: number;
      error_readings: number;
      unassigned_readings: number;
    }
  | { filename: string; ok: false; error: string };

const DATE_EXAMPLES = { YMD: "2026-09-14 06:00", DMY: "14/09/2026 06:00" };
const inputClass = "rounded-md border border-slate-300 bg-white px-2 py-1.5 font-normal";

export default function Upload() {
  const [loggers, setLoggers] = useState<Logger[]>([]);
  const [branches, setBranches] = useState<Branch[]>([]);
  const [file, setFile] = useState<File | null>(null);
  const [fileInputKey, setFileInputKey] = useState(0); // bumped to clear the file picker after an upload
  const [loggerId, setLoggerId] = useState("");
  const [fridgeId, setFridgeId] = useState("");
  const [since, setSince] = useState("");
  const [unit, setUnit] = useState("");
  const [dateOrder, setDateOrder] = useState("");
  const [uploading, setUploading] = useState(false);
  const [results, setResults] = useState<UploadResult[]>([]);
  const [error, setError] = useState<string | null>(null);

  function loadSetup() {
    Promise.all([fetch("/api/loggers").then((r) => r.json()), fetch("/api/fridges").then((r) => r.json())])
      .then(([l, b]) => {
        setLoggers(l);
        setBranches(b);
      })
      .catch(() => setError("Couldn't load the loggers and fridges. Is the API running?"));
  }
  useEffect(loadSetup, []);

  const logger = loggers.find((l) => l.id === loggerId.trim().toUpperCase());
  // A different fridge than the logger's latest one (or any fridge for a new logger) records a move.
  const moving = fridgeId !== "" && fridgeId !== String(logger?.fridge_id ?? "");
  const ready = file && loggerId.trim() && fridgeId && (logger || (unit && dateOrder)) && !uploading;

  // Picking a logger preselects the fridge it was last in.
  function chooseLogger(id: string) {
    setLoggerId(id);
    const known = loggers.find((l) => l.id === id.trim().toUpperCase());
    setFridgeId(known?.fridge_id ? String(known.fridge_id) : "");
    setSince("");
  }

  function chooseFile(picked: File | null) {
    setFile(picked);
    chooseLogger(picked?.name.match(/TL-\d{4}/i)?.[0].toUpperCase() ?? "");
  }

  async function uploadFile() {
    if (!file) return;
    const body = new FormData();
    body.append("file", file);
    body.append("logger_id", loggerId);
    body.append("fridge_id", fridgeId);
    if (moving && since) body.append("since", since);
    if (!logger) {
      body.append("unit", unit);
      body.append("date_order", dateOrder);
    }

    setUploading(true);
    setError(null);
    try {
      const res = await fetch("/api/uploads", { method: "POST", body });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const result: UploadResult = await res.json();
      setResults((previous) => [result, ...previous]);
      if (result.ok) {
        // Cleared for the next file; the loggers are reloaded because a move or a new logger changes them.
        chooseFile(null);
        setFileInputKey((k) => k + 1);
        setUnit("");
        setDateOrder("");
        loadSetup();
      }
    } catch (err) {
      setError(`Upload failed (${(err as Error).message}).`);
    } finally {
      setUploading(false);
    }
  }

  return (
    <>
      <h2 className="mb-2 text-xl font-bold">Upload a logger file</h2>
      <div className="rounded-lg border border-slate-200 bg-white px-4 py-3 text-slate-700">
        <p className="mb-1 font-semibold">What a file needs</p>
        <ul className="list-disc space-y-1 pl-5">
          <li>
            A CSV or Excel file (<code>.xlsx</code>, first sheet only). Files go in one at a time, and the form below
            says which logger wrote it and which fridge that logger is in. If the file name has the logger number (
            <code>TL-0417_week38.csv</code>), the form fills it in.
          </li>
          <li>
            A first row with the column names <code>time</code> and <code>temperature</code>, in any order and any
            letter case. Other columns are ignored. Other names, like <code>Temp</code>, are refused: rename the header
            and upload again.
          </li>
          <li>
            Times like <code>2026-09-14 06:00</code>. Day/month dates (<code>14/09/2026 06:00</code>) and °F are fine
            for loggers set up that way, like Haifa's TL-0231.
          </li>
          <li>
            Temperatures as numbers. <code>ERR</code> is kept as a failed reading.
          </li>
        </ul>
        <p className="mt-2 text-sm text-slate-500">
          Uploading a file again is safe: readings already stored, or repeated in the file, are counted once.
        </p>
      </div>

      <div className="my-4 flex flex-col gap-4 rounded-lg border border-slate-200 bg-white px-4 py-4">
        <label className="flex flex-col gap-1 font-semibold">
          File
          <input
            key={fileInputKey}
            type="file"
            accept=".csv,text/csv,.xlsx,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            className="text-sm font-normal file:mr-3 file:cursor-pointer file:rounded-md file:border-0 file:bg-slate-200 file:px-3 file:py-2 file:font-semibold"
            onChange={(e) => chooseFile(e.target.files?.[0] ?? null)}
          />
        </label>

        <label className="flex flex-col gap-1 font-semibold">
          Logger number
          <input
            type="text"
            value={loggerId}
            placeholder="e.g. TL-0417"
            onChange={(e) => chooseLogger(e.target.value)}
            className={inputClass}
          />
          {loggerId.trim() && (
            <span className="text-sm font-normal text-slate-600">
              {logger ? (
                <>
                  {logger.unit === "F" ? "°F" : "°C"}, times like {DATE_EXAMPLES[logger.date_order]}.{" "}
                  {logger.fridge &&
                    (logger.until
                      ? `Was in ${logger.fridge} · ${logger.branch} until ${formatDate(logger.until)}.`
                      : `In ${logger.fridge} · ${logger.branch} since ${formatDate(logger.since!)}.`)}
                </>
              ) : (
                "A new logger: tell us how it writes its files, below."
              )}
            </span>
          )}
        </label>

        {loggerId.trim() && !logger && (
          <div className="flex flex-wrap gap-4">
            <label className="flex flex-col gap-1 font-semibold">
              Unit
              <select value={unit} onChange={(e) => setUnit(e.target.value)} className={inputClass}>
                <option value="">Choose…</option>
                <option value="C">°C</option>
                <option value="F">°F</option>
              </select>
            </label>
            <label className="flex flex-col gap-1 font-semibold">
              Times written like
              <select value={dateOrder} onChange={(e) => setDateOrder(e.target.value)} className={inputClass}>
                <option value="">Choose…</option>
                <option value="YMD">{DATE_EXAMPLES.YMD}</option>
                <option value="DMY">{DATE_EXAMPLES.DMY} (day/month)</option>
              </select>
            </label>
          </div>
        )}

        <label className="flex flex-col gap-1 font-semibold">
          Fridge
          <select value={fridgeId} onChange={(e) => setFridgeId(e.target.value)} className={inputClass}>
            <option value="">Choose the fridge…</option>
            {branches.map((b) => (
              <optgroup key={b.id} label={b.name}>
                {b.fridges.map((f) => (
                  <option key={f.id} value={f.id}>
                    {f.name} · {b.name}
                  </option>
                ))}
              </optgroup>
            ))}
          </select>
        </label>

        {moving && (
          <label className="flex flex-col gap-1 font-semibold">
            In this fridge since
            <input type="date" value={since} onChange={(e) => setSince(e.target.value)} className={`${inputClass} self-start`} />
            <span className="text-sm font-normal text-slate-600">
              {logger?.fridge
                ? `Its latest fridge is ${logger.fridge} · ${logger.branch}: this records the day it was in this one from. `
                : "This sets up where the logger is. "}
              Leave it empty if it was in this fridge for the whole file. Older files can come in any order.
            </span>
          </label>
        )}

        <button
          type="button"
          disabled={!ready}
          onClick={uploadFile}
          className="cursor-pointer rounded-lg bg-brand px-4 py-3 font-semibold text-white disabled:cursor-default disabled:bg-slate-400"
        >
          {uploading ? "Uploading…" : "Upload"}
        </button>
      </div>

      {error && <p className="text-red-700">{error}</p>}

      {results.length > 0 && (
        <ul className="grid gap-2">
          {results.map((r, i) => (
            <li
              key={results.length - i}
              className={`flex flex-col gap-0.5 break-words rounded-lg border-l-4 bg-white px-3 py-2.5 ${
                r.ok ? "border-green-700" : "border-red-700"
              }`}
            >
              <strong>{r.filename}</strong>
              {r.ok ? (
                <>
                  <span>
                    Logger {r.logger_id}
                    {r.placements.length === 1 && ` in ${r.placements[0].fridge} · ${r.placements[0].branch}`}:{" "}
                    {r.rows_read} readings, {r.rows_added} new
                    {r.rows_added === 0 && " (already uploaded)"}
                    {r.error_readings > 0 && `; ${r.error_readings} of them failed (ERR)`}
                  </span>
                  {r.placements.length > 1 &&
                    r.placements.map((p) => (
                      <span key={p.from}>
                        {formatDate(p.from)}
                        {p.to !== p.from && ` – ${formatDate(p.to)}`}: in {p.fridge} · {p.branch}
                      </span>
                    ))}
                  {r.new_logger && <span>New logger set up.</span>}
                  {r.moved_since && (
                    <span>
                      Recorded: {r.logger_id} in {r.fridge} · {r.branch} from {formatDate(r.moved_since)}.
                    </span>
                  )}
                  {r.replaced_logger && r.moved_since && (
                    <span>
                      Logger {r.replaced_logger} is no longer in {r.fridge} from {formatDate(r.moved_since)}.
                    </span>
                  )}
                  {r.unassigned_readings > 0 && (
                    <span className="text-orange-800">
                      ⚠ {r.unassigned_readings} readings are from days {r.logger_id} wasn't in any fridge: stored, but
                      not shown on a fridge yet. Uploading a file from those days with its fridge places them.
                    </span>
                  )}
                </>
              ) : (
                <span>{r.error}</span>
              )}
            </li>
          ))}
        </ul>
      )}
    </>
  );
}
