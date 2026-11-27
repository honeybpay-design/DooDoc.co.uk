import { Link } from "react-router";
import ShieldCheck from "icon:shield-check";
import { Ball, Logo } from "./ui";

export default function AuthShell({ title, subtitle, children, footer }) {
  return (
    <div className="grid min-h-[calc(100vh-4.25rem)] lg:grid-cols-[0.9fr_1.1fr]">
      <aside className="relative hidden overflow-hidden border-r border-navy-100 bg-mint-50 p-12 text-ink lg:flex lg:flex-col lg:justify-between">
        <div aria-hidden="true" className="absolute -bottom-32 -left-20 h-96 w-96 rounded-full bg-mint-300/40 blur-3xl" />
        <Ball size={190} className="absolute -right-10 top-24" spin />
        <Link to="/" aria-label="DooDoc home" className="relative"><Logo /></Link>
        <div className="relative">
          <h2 className="text-4xl font-bold leading-tight">Upload your receipts. Track your income and expenses. See your estimated tax in real time.</h2>
          <p className="mt-6 flex items-center gap-2 text-navy-700"><ShieldCheck width={20} height={20} className="text-mint-700" aria-hidden="true" /> Private by design. Only you can see your documents.</p>
        </div>
      </aside>
      <div className="flex items-center justify-center bg-white px-4 py-12 sm:px-8">
        <div className="card w-full max-w-md p-7 sm:p-9">
          <h1 className="text-3xl font-bold">{title}</h1>
          {subtitle && <p className="mt-2 text-muted">{subtitle}</p>}
          <div className="mt-7">{children}</div>
          {footer && <p className="mt-7 text-center text-muted">{footer}</p>}
        </div>
      </div>
    </div>
  );
}
