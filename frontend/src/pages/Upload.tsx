import { useState } from "react";

type UploadResult =
  | { filename: string; ok: true; logger_id: string; rows_read: number; rows_added: number }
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
      <h2 className="page-title">Upload logger files</h2>
      <p className="muted">
        CSV files with <code>time</code> and <code>temperature</code> columns. The file name must include the logger
        number, e.g. <code>TL-0417_week38.csv</code>. Uploading a file again is safe: readings already stored are skipped.
      </p>

      <div className="upload-form">
        <input
          type="file"
          multiple
          accept=".csv,text/csv"
          onChange={(e) => setFiles(Array.from(e.target.files ?? []))}
        />
        <button type="button" disabled={files.length === 0 || uploading} onClick={uploadFiles}>
          {uploading ? "Uploading…" : `Upload ${files.length || ""} file${files.length === 1 ? "" : "s"}`}
        </button>
      </div>

      {error && <p className="error">{error}</p>}

      {results && (
        <ul className="upload-results">
          {results.map((r, i) => (
            <li key={i} className={r.ok ? "result-ok" : "result-error"}>
              <strong>{r.filename}</strong>
              {r.ok ? (
                <span>
                  Logger {r.logger_id}: {r.rows_read} readings, {r.rows_added} new
                  {r.rows_added === 0 && " (already uploaded)"}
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
