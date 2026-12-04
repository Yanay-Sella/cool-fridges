import { useEffect, useState } from "react";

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

  if (error) return <p className="error">{error}</p>;
  if (!branches) return <p>Loading…</p>;

  return (
    <>
      {branches.map((branch) => (
        <section key={branch.id} className="branch">
          <h2>{branch.name}</h2>
          <div className="cards">
            {branch.fridges.map((fridge) => (
              <article key={fridge.id} className="card">
                <h3>{fridge.name}</h3>
                {fridge.current_logger ? (
                  <p className="muted">Logger {fridge.current_logger}</p>
                ) : (
                  <p className="warning">No logger assigned</p>
                )}
              </article>
            ))}
          </div>
        </section>
      ))}
    </>
  );
}
