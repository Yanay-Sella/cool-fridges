import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

type Fridge = { id: number; name: string; current_logger: string | null };
type Branch = { id: number; name: string; fridges: Fridge[] };

export default function Overview() {
  const [branches, setBranches] = useState<Branch[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetch("/api/fridges")
      .then((res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        return res.json();
      })
      .then((body: Branch[]) => setBranches(body))
      .catch((err: Error) => setError(`Could not load fridges (${err.message}).`));
  }, []);

  if (error) return <p className="text-red-700">{error}</p>;
  if (!branches) return <p>Loading…</p>;

  return (
    <>
      {branches.map((branch) => (
        <section key={branch.id} className="mb-6">
          <h2 className="mb-2 text-base font-bold uppercase tracking-wide text-slate-600">{branch.name}</h2>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {branch.fridges.map((fridge) => (
              <Link
                key={fridge.id}
                to={`/fridges/${fridge.id}`}
                className="rounded-xl border border-slate-200 bg-white px-4 py-3.5 hover:border-slate-400"
              >
                <h3 className="mb-1 text-lg font-bold">{fridge.name}</h3>
                {fridge.current_logger ? (
                  <p className="text-sm text-slate-500">Logger {fridge.current_logger}</p>
                ) : (
                  <p className="text-sm font-semibold text-amber-700">No logger assigned</p>
                )}
              </Link>
            ))}
          </div>
        </section>
      ))}
    </>
  );
}
