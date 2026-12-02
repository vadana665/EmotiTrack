import { NavLink } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

const USER_LINKS = [
  { to: "/", label: "Overview", end: true },
  { to: "/journal/new", label: "Write" },
  { to: "/journal", label: "History", end: true },
  { to: "/trends", label: "Trends" },
  { to: "/triggers", label: "Themes" },
  { to: "/chat", label: "Assistant" },
  { to: "/shared", label: "Sharing" },
  { to: "/profile", label: "Profile" },
];

const THERAPIST_LINKS = [
  { to: "/shared", label: "Shared with me" },
  { to: "/profile", label: "Profile" },
];

export default function Sidebar({ open, onNavigate }) {
  const { user, logout, isTherapist } = useAuth();
  const links = isTherapist ? THERAPIST_LINKS : USER_LINKS;
  return (
    <aside className={`sidebar ${open ? "is-open" : ""}`}>
      <div className="brand">
        <img src="/favicon.svg" alt="" width="30" height="30" />
        <span>EmotiTrack</span>
      </div>
      <nav aria-label="Main">
        {links.map((link) => (
          <NavLink key={link.to} to={link.to} end={link.end} onClick={onNavigate}
            className={({ isActive }) => `nav-link ${isActive ? "active" : ""}`}>
            {link.label}
          </NavLink>
        ))}
      </nav>
      <div className="sidebar-foot">
        <div className="who">
          <span className="who-name">{user?.username}</span>
          <span className="who-role">{isTherapist ? "Therapist account" : "Private journal"}</span>
        </div>
        <button className="btn-quiet" onClick={logout}>Log out</button>
      </div>
    </aside>
  );
}
