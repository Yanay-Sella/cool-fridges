import { useState } from "react";

type UploadResult =
  | { filename: string; ok: true; logger_id: string; rows_read: number; rows_added: number; error_readings: number }
  | { filename: string; ok: false; error: string };

export default function Upload() {
  const [files, setFiles] = useState<File[]>([]);
  const [uploading, setUploading] = useState(false);
  const [results, setResults] = useState<UploadResult[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function uploadFiles() {
    const body = new FormData();
    for (const file of files) body.append("files", file);

    setUploading(true);
    setResults(null);
    setError(null);
    try {
      const res = await fetch("/api/uploads", { method: "POST", body });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      setResults(await res.json());
    } catch (err) {
      setError(`Upload failed (${(err as Error).message}).`);
    } finally {
      setUploading(false);
    }
  }

  return (
    <>
      <h2 className="mb-2 text-xl font-bold">Upload logger files</h2>
      <p className="text-slate-600">
        CSV or Excel (<code>.xlsx</code>, first sheet) files with <code>time</code> and <code>temperature</code> columns.
        The file name must include the logger number, e.g. <code>TL-0417_week38.csv</code>. Uploading a file again is
        safe: readings already stored are skipped. A temperature of <code>ERR</code> is kept as a failed reading.
      </p>

      <div className="my-4 flex flex-col gap-3">
        <input
          type="file"
          multiple
          accept=".csv,text/csv,.xlsx,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
          className="text-sm file:mr-3 file:cursor-pointer file:rounded-md file:border-0 file:bg-slate-200 file:px-3 file:py-2 file:font-semibold"
          onChange={(e) => setFiles(Array.from(e.target.files ?? []))}
        />
        <button
          type="button"
          disabled={files.length === 0 || uploading}
          onClick={uploadFiles}
          className="cursor-pointer rounded-lg bg-brand px-4 py-3 font-semibold text-white disabled:cursor-default disabled:bg-slate-400"
        >
          {uploading ? "Uploading…" : `Upload ${files.length || ""} file${files.length === 1 ? "" : "s"}`}
        </button>
      </div>

      {error && <p className="text-red-700">{error}</p>}

      {results && (
        <ul className="grid gap-2">
          {results.map((r, i) => (
            <li
              key={i}
              className={`flex flex-col gap-0.5 break-words rounded-lg border-l-4 bg-white px-3 py-2.5 ${
                r.ok ? "border-green-700" : "border-red-700"
              }`}
            >
              <strong>{r.filename}</strong>
              {r.ok ? (
                <span>
                  Logger {r.logger_id}: {r.rows_read} readings, {r.rows_added} new
                  {r.rows_added === 0 && " (already uploaded)"}
                  {r.error_readings > 0 &&
                    `; ${r.error_readings} of them failed (ERR)`}
                </span>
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
