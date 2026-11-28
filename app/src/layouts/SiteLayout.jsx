import { useEffect, useState } from "react";
import { Link, NavLink, Outlet, useLocation } from "react-router";
import Menu from "icon:menu";
import X from "icon:x";
import { Logo } from "../components/ui";
import { useAuth } from "../lib/auth";

const NAV = [
  ["/features", "Features"],
  ["/how-it-works", "How it works"],
  ["/pricing", "Pricing"],
  ["/faq", "FAQ"],
  ["/contact", "Contact"],
];

const linkClass = ({ isActive }) =>
  `rounded-full px-3.5 py-2 text-[0.95rem] font-semibold transition-colors ${isActive ? "bg-mint-100 text-ink" : "text-navy-700 hover:bg-navy-50"}`;

function Header() {
  const [open, setOpen] = useState(false);
  const { pathname } = useLocation();
  const { user } = useAuth();

  useEffect(() => {
    setOpen(false);
  }, [pathname]);

  return (
    <header className="sticky top-0 z-40 border-b border-navy-100 bg-white/90 backdrop-blur">
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:z-50 focus:rounded-lg focus:bg-navy-900 focus:px-4 focus:py-2 focus:text-white">Skip to content</a>
      <div className="wrap flex min-h-[5.25rem] items-center justify-between">
        <Link to="/" aria-label="DooDoc home"><Logo /></Link>
        <nav aria-label="Main" className="hidden items-center gap-1 lg:flex">
          {NAV.map(([to, label]) => (
            <NavLink key={to} to={to} className={linkClass}>{label}</NavLink>
          ))}
        </nav>
        <div className="hidden items-center gap-2 lg:flex">
          {user ? (
            <Link to="/dashboard" className="btn btn-primary btn-sm">Go to dashboard</Link>
          ) : (
            <>
              <Link to="/login" className="rounded-full px-4 py-2 font-semibold text-navy-800 hover:bg-navy-50">Log in</Link>
              <Link to="/signup" className="btn btn-primary btn-sm">Get started free</Link>
            </>
          )}
        </div>
        <button
          type="button"
          className="flex h-11 w-11 items-center justify-center rounded-full border border-navy-200 text-ink lg:hidden"
          aria-expanded={open}
          aria-controls="mobile-menu"
          onClick={() => setOpen((o) => !o)}
        >
          {open ? <X width={22} height={22} aria-hidden="true" /> : <Menu width={22} height={22} aria-hidden="true" />}
          <span className="sr-only">{open ? "Close menu" : "Open menu"}</span>
        </button>
      </div>
      {open && (
        <div id="mobile-menu" className="border-t border-navy-100 bg-white lg:hidden">
          <nav aria-label="Mobile" className="wrap flex flex-col gap-1 py-4">
            {NAV.map(([to, label]) => (
              <NavLink key={to} to={to} className={({ isActive }) => `rounded-xl px-4 py-3 text-lg font-semibold ${isActive ? "bg-mint-100" : "hover:bg-navy-50"}`}>{label}</NavLink>
            ))}
            <div className="mt-3 grid grid-cols-2 gap-3">
              {user ? (
                <Link to="/dashboard" className="btn btn-primary col-span-2">Go to dashboard</Link>
              ) : (
                <>
                  <Link to="/login" className="btn btn-ghost">Log in</Link>
                  <Link to="/signup" className="btn btn-primary">Get started free</Link>
                </>
              )}
            </div>
          </nav>
        </div>
      )}
    </header>
  );
}

function Footer() {
  const col = "space-y-3 text-[0.95rem]";
  const a = "text-navy-700 hover:text-ink underline-offset-4 hover:underline";
  return (
    <footer className="border-t border-navy-100 bg-white text-ink">
      <div className="wrap grid gap-10 py-14 md:grid-cols-[1.5fr_1fr_1fr_1fr]">
        <div>
          <Logo />
          <p className="mt-4 max-w-xs text-navy-700">Receipts, income, expenses and estimated tax for UK self-employed people, in one simple place.</p>
        </div>
        <nav aria-label="Product">
          <h2 className="mb-4 font-display text-base font-bold">Product</h2>
          <ul className={col}>
            <li><Link className={a} to="/features">Features</Link></li>
            <li><Link className={a} to="/how-it-works">How it works</Link></li>
            <li><Link className={a} to="/pricing">Pricing</Link></li>
          </ul>
        </nav>
        <nav aria-label="Help">
          <h2 className="mb-4 font-display text-base font-bold">Help</h2>
          <ul className={col}>
            <li><Link className={a} to="/faq">FAQ</Link></li>
            <li><Link className={a} to="/contact">Contact us</Link></li>
            <li><a className={a} href="mailto:Hello@DooDoc.co.uk">Hello@DooDoc.co.uk</a></li>
          </ul>
        </nav>
        <nav aria-label="Account">
          <h2 className="mb-4 font-display text-base font-bold">Account</h2>
          <ul className={col}>
            <li><Link className={a} to="/login">Log in</Link></li>
            <li><Link className={a} to="/signup">Create free account</Link></li>
          </ul>
        </nav>
      </div>
      <div className="border-t border-navy-100">
        <div className="wrap py-6 text-sm text-navy-700">
          <p>DooDoc gives estimates to help you plan. It isn't tax advice and doesn't replace an accountant. Estimates use England, Wales and Northern Ireland rates.</p>
          <p className="mt-2">© {new Date().getFullYear()} DooDoc. Made for the UK's self-employed.</p>
        </div>
      </div>
    </footer>
  );
}

export default function SiteLayout() {
  const { pathname } = useLocation();
  useEffect(() => {
    window.scrollTo(0, 0);
  }, [pathname]);
  return (
    <div className="flex min-h-screen flex-col">
      <Header />
      <main id="main" className="flex-1">
        <Outlet />
      </main>
      <Footer />
    </div>
  );
}
