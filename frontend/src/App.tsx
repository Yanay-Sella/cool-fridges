import { BrowserRouter, NavLink, Route, Routes } from "react-router-dom";
import Overview from "./pages/Overview";
import Upload from "./pages/Upload";

export default function App() {
  return (
    <BrowserRouter>
      <header className="app-header">
        <h1>Cool Fridges</h1>
        <nav>
          <NavLink to="/" end>
            Fridges
          </NavLink>
          <NavLink to="/upload">Upload</NavLink>
        </nav>
      </header>
      <main>
        <Routes>
          <Route path="/" element={<Overview />} />
          <Route path="/upload" element={<Upload />} />
        </Routes>
      </main>
    </BrowserRouter>
  );
}
