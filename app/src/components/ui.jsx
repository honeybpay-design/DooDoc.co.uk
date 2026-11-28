import { Link } from "react-router";
import Check from "icon:check";

export function Logo({ className = '' }) {
  return (
    <span className={`logo-lockup gap-2 sm:gap-3 ${className}`}>
      <img src="/static/doodoc-ball.png" alt="DooDoc.co.uk" width="76" height="76" className="logo-ball h-16 w-16 shrink-0 sm:h-[4.75rem] sm:w-[4.75rem]" />
      <span className="logo-wordmark" aria-hidden="true">Doo<span className="text-mint-500">Doc</span></span>
    </span>
  );
}

export function Ball({ size = 96, className = '', delay = 0, spin = false }) {
  return (
    <img
      src="/static/doodoc-ball.png"
      alt=""
      aria-hidden="true"
      width={size}
      height={size}
      loading={size >= 104 ? "eager" : "lazy"}
      decoding="async"
      style={{ width: size, height: size, animationDelay: delay + 's' }}
      className={`ball pointer-events-none select-none ${spin ? 'ball-sway' : 'ball-bob'} ${className}`}
    />
  );
}


export function Field({ label, id, error, help, children }) {
  return (
    <div>
      <label className="label" htmlFor={id}>{label}</label>
      {children}
      {help && !error && <p className="help" id={`${id}-help`}>{help}</p>}
      {error && <p className="err" id={`${id}-err`}>{error}</p>}
    </div>
  );
}

export function TextInput({ id, error, help, ...rest }) {
  const described = error ? `${id}-err` : help ? `${id}-help` : undefined;
  return <input id={id} className="input" aria-invalid={error ? "true" : undefined} aria-describedby={described} {...rest} />;
}

export function Notice({ tone = "info", children }) {
  const tones = {
    info: "bg-navy-50 text-ink border-navy-100",
    success: "bg-mint-50 text-mint-800 border-mint-200",
    error: "bg-red-50 text-red-900 border-red-200",
  };
  return (
    <div role={tone === "error" ? "alert" : "status"} className={`rounded-xl border px-4 py-3 text-sm font-medium ${tones[tone]}`}>
      {children}
    </div>
  );
}

export function SectionHead({ eyebrow, title, text, center = false, className = "" }) {
  return (
    <div className={`${center ? "mx-auto text-center" : ""} max-w-2xl ${className}`}>
      {eyebrow && <p className="eyebrow mb-4">{eyebrow}</p>}
      <h2 className="text-4xl font-extrabold sm:text-5xl lg:text-6xl">{title}</h2>
      {text && <p className="mt-4 text-lg text-muted">{text}</p>}
    </div>
  );
}

export function TickList({ items, light = false }) {
  return (
    <ul className="space-y-3">
      {items.map((it) => (
        <li key={it} className="flex gap-3 text-[0.97rem]">
          <span className={`mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full ${light ? "bg-mint-400 text-ink" : "bg-mint-100 text-mint-800"}`}>
            <Check width={12} height={12} strokeWidth={3.5} aria-hidden="true" />
          </span>
          <span>{it}</span>
        </li>
      ))}
    </ul>
  );
}

export function FaqList({ items }) {
  return (
    <div className="divide-y divide-navy-100 rounded-2xl border border-navy-100 bg-white">
      {items.map((f) => (
        <details key={f.q} className="group px-5 sm:px-7">
          <summary className="flex min-h-14 cursor-pointer list-none items-center justify-between gap-4 py-4 font-display text-lg font-bold [&::-webkit-details-marker]:hidden">
            {f.q}
            <span aria-hidden="true" className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-mint-100 text-xl leading-none text-mint-800 transition-transform group-open:rotate-45">+</span>
          </summary>
          <p className="pb-5 pr-10 text-muted">{f.a}</p>
        </details>
      ))}
    </div>
  );
}

export function CtaBand() {
  return (
    <section className="relative overflow-hidden border-y border-mint-200 bg-mint-50 py-20 text-ink">
      <Ball size={150} className="absolute -left-10 bottom-4 hidden opacity-95 sm:block" />
      <Ball size={96} delay={1.2} className="absolute -top-4 right-6 hidden sm:block lg:right-16" spin />
      <div aria-hidden="true" className="absolute -right-24 -top-24 h-72 w-72 rounded-full bg-mint-300/40 blur-3xl" />
      <div className="wrap relative text-center">
        <h2 className="mx-auto max-w-2xl text-3xl font-bold sm:text-5xl">Know where you stand before January does.</h2>
        <p className="mx-auto mt-5 max-w-xl text-lg text-navy-700">Create your free account and add your first receipt in about a minute. No card needed.</p>
        <div className="mt-8 flex flex-col items-center justify-center gap-3 sm:flex-row">
          <Link to="/signup" className="btn btn-mint">Get started free</Link>
          <Link to="/pricing" className="btn btn-ghost">See pricing</Link>
        </div>
      </div>
    </section>
  );
}

export function StepBall({ n, className = '' }) {
  return (
    <span
      aria-hidden="true"
      className={`relative z-10 flex h-[4.5rem] w-[4.5rem] shrink-0 flex-col items-center justify-center rounded-full font-display leading-none sm:h-24 sm:w-24 ${className}`}
      style={{
        background: 'radial-gradient(circle at 32% 24%, #ffffff 0%, #f6f6f6 38%, #dcdcdc 78%, #c4c4c4 100%)',
        boxShadow: '0 8px 14px rgba(10,42,9,.22), inset 0 -6px 10px rgba(0,0,0,.08), 0 0 0 6px #fff',
      }}
    >
      <span className="text-3xl font-bold text-ink sm:text-4xl">{n}</span>
      <span className="mt-1 text-[0.7rem] font-bold tracking-tight text-ink sm:text-xs">Doo<span className="text-mint-800">Doc</span></span>
    </span>
  );
}
