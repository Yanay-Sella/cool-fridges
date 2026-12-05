import { BrowserRouter, NavLink, Route, Routes } from "react-router-dom";
import Fridge from "./pages/Fridge";
import Overview from "./pages/Overview";
import Upload from "./pages/Upload";

const navLinkClass = ({ isActive }: { isActive: boolean }) =>
  isActive ? "text-white underline underline-offset-4" : "text-sky-100 hover:text-white";

export default function App() {
  return (
    <BrowserRouter>
      <header className="flex items-center justify-between gap-4 bg-brand px-4 py-3 text-white">
        <h1 className="text-xl font-bold">Cool Fridges</h1>
        <nav className="flex gap-4 font-semibold">
          <NavLink to="/" end className={navLinkClass}>
            Fridges
          </NavLink>
          <NavLink to="/upload" className={navLinkClass}>
            Upload
          </NavLink>
        </nav>
      </header>
      <main className="mx-auto max-w-5xl p-4">
        <Routes>
          <Route path="/" element={<Overview />} />
          <Route path="/fridges/:id" element={<Fridge />} />
          <Route path="/upload" element={<Upload />} />
        </Routes>
      </main>
    </BrowserRouter>
  );
}
