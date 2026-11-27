import { useEffect, useState } from "react";
import { Link, NavLink, Navigate, Outlet, useLocation } from "react-router";
import Home from "icon:layout-dashboard";
import Upload from "icon:upload";
import Receipt from "icon:receipt-text";
import FileText from "icon:file-text";
import Calculator from "icon:calculator";
import Download from "icon:download";
import Menu from "icon:menu";
import X from "icon:x";
import LogOut from "icon:log-out";
import { Logo } from "../components/ui";
import { useAuth } from "../lib/auth";

const ITEMS = [
  ["/dashboard", "Dashboard", Home],
  ["/upload", "Upload document", Upload],
  ["/transactions", "Transactions", Receipt],
  ["/invoices", "Invoices", FileText],
  ["/tax-estimate", "Tax estimate", Calculator],
  ["/export", "Export", Download],
];

function NavItems({ onNavigate }) {
  return (
    <ul className="space-y-1">
      {ITEMS.map(([to, label, Ico]) => (
        <li key={to}>
          <NavLink
            to={to}
            onClick={onNavigate}
            className={({ isActive }) =>
              `flex min-h-11 items-center gap-3 rounded-xl px-3.5 py-2.5 font-semibold transition-colors ${isActive ? "bg-navy-900 text-white" : "text-navy-800 hover:bg-navy-50"}`
            }
          >
            <Ico width={20} height={20} aria-hidden="true" />
            {label}
          </NavLink>
        </li>
      ))}
    </ul>
  );
}

export default function AppLayout() {
  const { user, logout } = useAuth();
  const { pathname } = useLocation();
  const [open, setOpen] = useState(false);

  useEffect(() => {
    setOpen(false);
    window.scrollTo(0, 0);
  }, [pathname]);

  if (!user) return <Navigate to="/login" replace state={{ from: pathname }} />;

  const who = user.name || user.email;

  return (
    <div className="min-h-screen bg-white lg:grid lg:grid-cols-[17rem_1fr]">
      <a href="#app-main" className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:z-50 focus:rounded-lg focus:bg-navy-900 focus:px-4 focus:py-2 focus:text-white">Skip to content</a>

      <aside className="hidden border-r border-navy-100 bg-white lg:sticky lg:top-0 lg:flex lg:h-screen lg:flex-col lg:p-5">
        <Link to="/" aria-label="DooDoc home" className="px-2 py-2"><Logo /></Link>
        <nav aria-label="App" className="mt-8 flex-1"><NavItems /></nav>
        <div className="rounded-2xl bg-navy-50 p-4">
          <p className="truncate text-sm font-bold">{who}</p>
          <p className="truncate text-xs text-muted">{user.email}</p>
          <button type="button" onClick={logout} className="mt-3 flex min-h-10 items-center gap-2 text-sm font-semibold text-navy-800 underline-offset-4 hover:underline">
            <LogOut width={16} height={16} aria-hidden="true" /> Log out
          </button>
        </div>
      </aside>

      <div className="min-w-0">
        <header className="sticky top-0 z-30 border-b border-navy-100 bg-white lg:hidden">
          <div className="flex h-16 items-center justify-between px-4">
            <Link to="/dashboard" aria-label="DooDoc dashboard"><Logo /></Link>
            <button
              type="button"
              className="flex h-11 w-11 items-center justify-center rounded-full border border-navy-200"
              aria-expanded={open}
              aria-controls="app-menu"
              onClick={() => setOpen((o) => !o)}
            >
              {open ? <X width={22} height={22} aria-hidden="true" /> : <Menu width={22} height={22} aria-hidden="true" />}
              <span className="sr-only">{open ? "Close menu" : "Open menu"}</span>
            </button>
          </div>
          {open && (
            <div id="app-menu" className="border-t border-navy-100 bg-white p-4">
              <nav aria-label="App mobile"><NavItems onNavigate={() => setOpen(false)} /></nav>
              <button type="button" onClick={logout} className="mt-3 flex min-h-11 w-full items-center gap-2 rounded-xl px-3.5 font-semibold text-navy-800 hover:bg-navy-50">
                <LogOut width={20} height={20} aria-hidden="true" /> Log out
              </button>
            </div>
          )}
        </header>
        <main id="app-main" className="mx-auto w-full max-w-5xl px-4 py-8 sm:px-8 sm:py-10">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
