import { Link, NavLink, Outlet } from "react-router-dom";
import { useEffect, useState } from "react";

function ThemeToggle() {
  const [dark, setDark] = useState(
    () => document.documentElement.classList.contains("dark"),
  );
  useEffect(() => {
    const root = document.documentElement;
    if (dark) root.classList.add("dark");
    else root.classList.remove("dark");
    localStorage.setItem("theme", dark ? "dark" : "light");
  }, [dark]);
  return (
    <button
      className="btn-ghost"
      onClick={() => setDark((d) => !d)}
      aria-label="Toggle theme"
      title="Toggle theme"
    >
      {dark ? "☾" : "☀"}
    </button>
  );
}

function Nav() {
  const link =
    "px-3 py-1.5 text-sm rounded-md hover:bg-slate-200/60 dark:hover:bg-slate-800";
  const active = "bg-slate-200 dark:bg-slate-800 font-medium";
  return (
    <header className="sticky top-0 z-20 border-b border-slate-200 dark:border-slate-800 bg-white/80 dark:bg-slate-950/80 backdrop-blur">
      <div className="mx-auto max-w-7xl px-4 h-14 flex items-center gap-4">
        <Link to="/" className="flex items-center gap-2">
          <span className="inline-block w-5 h-5 bg-swe-blue relative rounded-sm">
            <span className="absolute left-[6px] top-0 w-[4px] h-full bg-swe-yellow" />
            <span className="absolute top-[6px] left-0 w-full h-[4px] bg-swe-yellow" />
          </span>
          <span className="font-semibold tracking-tight">Swedish Grants</span>
        </Link>
        <nav className="flex items-center gap-1 ml-4">
          <NavLink
            end
            to="/"
            className={({ isActive }) => `${link} ${isActive ? active : ""}`}
          >
            Search
          </NavLink>
          <NavLink
            to="/bookmarks"
            className={({ isActive }) => `${link} ${isActive ? active : ""}`}
          >
            Bookmarks
          </NavLink>
          <NavLink
            to="/custom"
            className={({ isActive }) => `${link} ${isActive ? active : ""}`}
          >
            Custom calls
          </NavLink>
          <NavLink
            to="/sources"
            className={({ isActive }) => `${link} ${isActive ? active : ""}`}
          >
            Sources
          </NavLink>
        </nav>
        <div className="ml-auto flex items-center gap-2">
          <ThemeToggle />
        </div>
      </div>
    </header>
  );
}

export default function App() {
  return (
    <div className="min-h-screen flex flex-col">
      <Nav />
      <main className="mx-auto max-w-7xl w-full px-4 py-6 flex-1">
        <Outlet />
      </main>
      <footer className="border-t border-slate-200 dark:border-slate-800 py-4 text-center text-xs text-slate-500">
        Aggregates open data from Swedish funders. Not affiliated with any agency.
      </footer>
    </div>
  );
}
