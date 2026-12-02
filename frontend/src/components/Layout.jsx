import { useState } from "react";
import { Outlet } from "react-router-dom";
import { useHealth } from "../hooks/useHealth";
import Sidebar from "./Sidebar";

export default function Layout() {
  const [open, setOpen] = useState(false);
  const health = useHealth();
  return (
    <div className="shell">
      <Sidebar open={open} onNavigate={() => setOpen(false)} />
      <div className="main">
        <div className="topbar">
          <button className="menu-toggle" aria-label="Toggle navigation" onClick={() => setOpen((o) => !o)}>
            <span /><span /><span />
          </button>
          {health?.demo_mode && (
            <span className="mode-pill" title="Simulated outputs are labelled throughout the app">
              Demo Mode active
            </span>
          )}
        </div>
        <main className="content">
          <Outlet />
        </main>
        <footer className="app-foot">
          EmotiTrack offers AI-generated, informational insights. It is not a therapist and does not diagnose. In an
          emergency, contact local emergency services.
        </footer>
      </div>
      {open && <div className="scrim" onClick={() => setOpen(false)} />}
    </div>
  );
}
