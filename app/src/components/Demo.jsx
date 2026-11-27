import { useEffect, useRef, useState } from "react";
import { Link } from "react-router";
import Pause from "icon:pause";
import Play from "icon:play";
import Check from "icon:check";
import Camera from "icon:camera";
import ScanLine from "icon:scan-line";
import ListChecks from "icon:list-checks";
import Calculator from "icon:calculator";
import { Ball } from "./ui";

const STEPS = [
  { icon: Camera, title: "Snap or upload a receipt", text: "Take a photo on your phone or drop in a PDF." },
  { icon: ScanLine, title: "DooDoc reads the details", text: "The shop, date, total and VAT are filled in for you to check." },
  { icon: ListChecks, title: "It's saved to your records", text: "One tap and it sits in your transactions, with the receipt attached." },
  { icon: Calculator, title: "Your tax estimate updates", text: "See roughly how much to set aside, as you go." },
];

const INTERVAL = 5200;

function CountUp({ from, to, decimals = 0, prefix = "£", duration = 1300, delay = 300 }) {
  const [v, setV] = useState(from);
  useEffect(() => {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) { setV(to); return undefined; }
    let raf; let t0;
    const timer = setTimeout(() => {
      const tick = (t) => {
        t0 ??= t;
        const p = Math.min(1, (t - t0) / duration);
        const e = 1 - Math.pow(1 - p, 3);
        setV(from + (to - from) * e);
        if (p < 1) raf = requestAnimationFrame(tick);
      };
      raf = requestAnimationFrame(tick);
    }, delay);
    return () => { clearTimeout(timer); cancelAnimationFrame(raf); };
  }, [from, to, duration, delay]);
  return <>{prefix}{v.toLocaleString("en-GB", { minimumFractionDigits: decimals, maximumFractionDigits: decimals })}</>;
}

function Scene({ step }) {
  if (step === 0) {
    return (
      <div className="relative mx-auto w-52 rotate-[-2deg] rounded-md bg-white p-5 shadow-[0_20px_40px_-20px_rgba(10,42,9,.45)] ring-1 ring-navy-200 sm:w-60">
        <p className="text-center font-display text-sm font-bold tracking-widest">SCREWFIX</p>
        <p className="mt-0.5 text-center text-[10px] text-muted">Leeds · 14/11/2026</p>
        <div className="my-3 border-t border-dashed border-navy-200" />
        {[["Cordless drill", "39.37"], ["Drill bits", "8.83"], ["VAT 20%", "8.03"]].map(([a, b]) => (
          <p key={a} className="num flex justify-between py-0.5 text-xs"><span>{a}</span><span>{b}</span></p>
        ))}
        <div className="my-3 border-t border-dashed border-navy-200" />
        <p className="num flex justify-between font-display text-base font-bold"><span>TOTAL</span><span>£48.20</span></p>
        <span className="scan-line" />
        {["left-1 top-1 border-l-4 border-t-4", "right-1 top-1 border-r-4 border-t-4", "left-1 bottom-1 border-b-4 border-l-4", "right-1 bottom-1 border-b-4 border-r-4"].map((c) => (
          <span key={c} className={`absolute h-5 w-5 rounded-sm border-mint-500 ${c}`} />
        ))}
      </div>
    );
  }
  if (step === 1) {
    const rows = [["Shop", "Screwfix"], ["Date", "14 Nov 2026"], ["Total", "£48.20"], ["VAT", "£8.03"], ["Category", "Equipment & tools"]];
    return (
      <div className="mx-auto w-full max-w-xs rounded-2xl bg-white p-5 shadow-[0_20px_40px_-20px_rgba(10,42,9,.4)] ring-1 ring-navy-100">
        <p className="mb-3 flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-mint-700"><ScanLine width={16} height={16} aria-hidden="true" /> Check the details</p>
        <ul className="space-y-2.5">
          {rows.map(([k, v], i) => (
            <li key={k} className="pop-in flex items-center justify-between gap-3 rounded-xl bg-navy-50 px-3.5 py-2.5 text-sm" style={{ animationDelay: `${0.25 + i * 0.4}s` }}>
              <span className="text-muted">{k}</span>
              <span className="flex items-center gap-2 font-semibold">{v}<span className="flex h-5 w-5 items-center justify-center rounded-full bg-navy-900 text-white"><Check width={12} height={12} strokeWidth={4} aria-hidden="true" /></span></span>
            </li>
          ))}
        </ul>
        <p className="pop-in mt-4 rounded-full bg-navy-900 py-2.5 text-center text-sm font-semibold text-white" style={{ animationDelay: "2.5s" }}>Save as expense</p>
      </div>
    );
  }
  if (step === 2) {
    const rest = [["Client payment", "Income", "+£650.00"], ["Fuel", "Travel & fuel", "−£62.40"], ["Invoice 0012", "Income", "+£820.00"]];
    return (
      <div className="mx-auto w-full max-w-sm rounded-2xl bg-white p-5 shadow-[0_20px_40px_-20px_rgba(10,42,9,.4)] ring-1 ring-navy-100">
        <p className="mb-3 font-display text-sm font-bold">Transactions</p>
        <ul className="space-y-2.5 text-sm">
          <li className="slide-row glow-once flex items-center justify-between gap-3 rounded-xl bg-mint-100 px-3.5 py-3 ring-1 ring-mint-500/40">
            <span><span className="block font-semibold">Screwfix</span><span className="block text-xs text-muted">Equipment & tools · receipt attached</span></span>
            <span className="num font-bold">−£48.20</span>
          </li>
          {rest.map(([a, b, c], i) => (
            <li key={a} className="pop-in flex items-center justify-between gap-3 rounded-xl bg-navy-50 px-3.5 py-3" style={{ animationDelay: `${0.5 + i * 0.12}s` }}>
              <span><span className="block font-semibold">{a}</span><span className="block text-xs text-muted">{b}</span></span>
              <span className="num font-bold">{c}</span>
            </li>
          ))}
        </ul>
      </div>
    );
  }
  return (
    <div className="mx-auto w-full max-w-sm rounded-2xl bg-white p-5 shadow-[0_20px_40px_-20px_rgba(10,42,9,.4)] ring-1 ring-navy-100">
      <div className="flex items-center justify-between"><p className="font-display text-sm font-bold">Tax estimate</p><span className="pill pill-green">Example figures</span></div>
      <div className="mt-4 grid grid-cols-2 gap-3">
        <div className="rounded-2xl bg-navy-50 p-4"><p className="text-xs font-semibold text-muted">Income</p><p className="num mt-1 font-display text-xl font-bold">£4,890</p></div>
        <div className="rounded-2xl bg-navy-50 p-4"><p className="text-xs font-semibold text-muted">Expenses</p><p className="num mt-1 font-display text-xl font-bold"><CountUp from={812} to={860.2} decimals={2} /></p></div>
      </div>
      <div className="mt-3 rounded-2xl bg-navy-900 p-5 text-white">
        <p className="text-xs font-semibold text-navy-100">Estimated tax to set aside</p>
        <p className="num mt-1 font-display text-4xl font-bold text-mint-300"><CountUp from={386} to={373} /></p>
        <div className="mt-4 h-2 overflow-hidden rounded-full bg-white/20"><div className="grow-x h-full w-[58%] rounded-full bg-mint-400" /></div>
        <p className="mt-2 text-xs text-navy-100">Down £13 because of the new receipt</p>
      </div>
    </div>
  );
}

export default function Demo() {
  const reduced = useRef(typeof window !== "undefined" && window.matchMedia("(prefers-reduced-motion: reduce)").matches);
  const [step, setStep] = useState(0);
  const [playing, setPlaying] = useState(!reduced.current);

  useEffect(() => {
    if (!playing) return undefined;
    const id = setTimeout(() => setStep((s) => (s + 1) % STEPS.length), INTERVAL);
    return () => clearTimeout(id);
  }, [playing, step]);

  const go = (i) => { setStep(i); setPlaying(false); };

  return (
    <section aria-labelledby="demo-title" className="relative overflow-hidden bg-navy-50 py-20 sm:py-28">
      <Ball size={110} className="absolute -left-8 top-10 hidden sm:block" spin delay={.4} />
      <div className="wrap relative">
        <div className="mx-auto max-w-2xl text-center">
          <p className="eyebrow mb-4">See it in action</p>
          <h2 id="demo-title" className="text-3xl font-bold sm:text-4xl">From a crumpled receipt to your tax estimate</h2>
          <p className="mt-4 text-lg text-muted">Watch what happens when you add one receipt. It takes under a minute.</p>
        </div>

        <div className="mt-12 grid items-center gap-8 lg:grid-cols-[0.9fr_1.1fr] lg:gap-14">
          <div>
            <ol className="space-y-3">
              {STEPS.map((s, i) => {
                const on = i === step;
                return (
                  <li key={s.title}>
                    <button
                      type="button"
                      onClick={() => go(i)}
                      aria-current={on ? "step" : undefined}
                      className={`flex w-full items-start gap-4 rounded-2xl border p-4 text-left transition ${on ? "border-mint-500 bg-white shadow-[0_14px_30px_-18px_rgba(19,122,16,.55)]" : "border-transparent bg-white/60 hover:bg-white"}`}
                    >
                      <span className={`flex h-11 w-11 shrink-0 items-center justify-center rounded-full ${on ? "bg-navy-900 text-white" : "bg-mint-100 text-mint-800"}`}><s.icon width={20} height={20} aria-hidden="true" /></span>
                      <span className="min-w-0">
                        <span className="block font-display text-lg font-bold"><span className="sr-only">Step {i + 1}: </span>{s.title}</span>
                        <span className="mt-0.5 block text-[0.95rem] text-muted">{s.text}</span>
                        {on && playing && <span aria-hidden="true" className="mt-3 block h-1 overflow-hidden rounded-full bg-mint-100"><span key={step} className="block h-full rounded-full bg-mint-500" style={{ animation: `grow-x ${INTERVAL}ms linear both` }} /></span>}
                      </span>
                    </button>
                  </li>
                );
              })}
            </ol>
            <div className="mt-5 flex flex-wrap items-center gap-3">
              <button type="button" onClick={() => setPlaying((p) => !p)} className="btn btn-ghost btn-sm">
                {playing ? <Pause width={16} height={16} aria-hidden="true" /> : <Play width={16} height={16} aria-hidden="true" />}
                {playing ? "Pause demo" : "Play demo"}
              </button>
              <Link to="/signup" className="btn btn-primary btn-sm">Try it with your own receipt</Link>
            </div>
          </div>

          <div className="relative">
            <div aria-hidden="true" className="absolute -inset-4 rounded-[2.5rem] bg-mint-200/60 blur-2xl" />
            <div className="relative flex min-h-[26rem] items-center justify-center overflow-hidden rounded-[2rem] border border-navy-100 bg-white p-4 sm:p-8" role="img" aria-label={`Demo, step ${step + 1} of ${STEPS.length}: ${STEPS[step].title}`}>
              <div key={step} className="w-full" aria-hidden="true"><Scene step={step} /></div>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
