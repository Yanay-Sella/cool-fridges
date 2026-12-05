import { BrowserRouter, Link, NavLink, Route, Routes } from "react-router-dom";
import headerSnow from "./art/header-snow.svg";
import FridgeIcon from "./FridgeIcon";
import Fridge from "./pages/Fridge";
import Overview from "./pages/Overview";
import Report from "./pages/Report";
import Upload from "./pages/Upload";

const navLinkClass = ({ isActive }: { isActive: boolean }) =>
  isActive ? "text-white underline underline-offset-4" : "text-sky-100 hover:text-white";

export default function App() {
  return (
    <BrowserRouter>
      <header className="relative overflow-hidden border-b-2 border-sky-300/40 bg-linear-to-r from-brand to-sky-800 text-white print:hidden">
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-0 bg-repeat-x"
          style={{ backgroundImage: `url("${headerSnow}")` }}
        />
        <div className="relative flex items-center justify-between gap-4 px-4 py-2.5">
          <Link to="/" className="group flex items-center gap-2.5">
            <FridgeIcon palette="logo" className="w-9" />
            <div>
              <h1 className="text-xl font-bold tracking-tight">Cool Fridges</h1>
              <p className="hidden text-xs text-sky-200 sm:block">Squanchy Bakery · keeping it cool</p>
            </div>
          </Link>
          <nav className="flex gap-4 font-semibold">
            <NavLink to="/" end className={navLinkClass}>
              Fridges
            </NavLink>
            <NavLink to="/upload" className={navLinkClass}>
              Upload
            </NavLink>
          </nav>
        </div>
      </header>
      <main className="mx-auto max-w-5xl p-4 print:p-0">
        <Routes>
          <Route path="/" element={<Overview />} />
          <Route path="/fridges/:id" element={<Fridge />} />
          <Route path="/fridges/:id/report" element={<Report />} />
          <Route path="/upload" element={<Upload />} />
        </Routes>
      </main>
    </BrowserRouter>
  );
}
