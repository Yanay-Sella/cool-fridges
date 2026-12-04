import { useEffect, useState } from "react";

export default function App() {
  const [apiStatus, setApiStatus] = useState("checking…");

  useEffect(() => {
    fetch("/api/health")
      .then((res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        return res.json();
      })
      .then((body: { status: string }) => setApiStatus(body.status))
      .catch((err: Error) => setApiStatus(`error (${err.message})`));
  }, []);

  return (
    <main>
      <h1>Cool Fridges</h1>
      <p>API: {apiStatus}</p>
    </main>
  );
}
