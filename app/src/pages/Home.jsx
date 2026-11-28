import { Link } from "react-router";
import { Icon } from "../components/icons";
import { Ball, CtaBand, FaqList, SectionHead, TickList } from "../components/ui";
import Demo from "../components/Demo";
import { AUDIENCE, FAQS, FEATURES } from "../data/content";
import Receipt from "icon:receipt-text";
import Wallet from "icon:wallet";
import FileCheck from "icon:file-check-2";
import ShieldCheck from "icon:shield-check";
import MapPin from "icon:map-pin";
import EyeOff from "icon:eye-off";
import Camera from "icon:camera";
import ListChecks from "icon:list-checks";
import PiggyBank from "icon:piggy-bank";
import Check from "icon:check";

function HeroMock() {
  return (
    <div className="relative mx-auto w-full max-w-md" aria-label="Example of the DooDoc dashboard" role="img">
      <div aria-hidden="true" className="absolute -inset-6 rounded-[2.5rem] bg-mint-100/70 blur-2xl" />
      <Ball size={104} className="absolute -right-6 -top-20 z-10 sm:-right-14 sm:-top-24 sm:h-32 sm:w-32" spin />
      <Ball size={72} delay={1.5} className="absolute -bottom-8 -left-5 z-10 sm:-left-12" />
      <div aria-hidden="true" className="floaty relative rounded-[1.75rem] border border-navy-100 bg-white p-5 shadow-[0_30px_60px_-30px_rgba(19,122,16,.45)]">
        <div className="flex items-center justify-between">
          <p className="font-display text-sm font-bold">This month</p>
          <span className="pill pill-navy">Example figures</span>
        </div>
        <div className="mt-4 grid grid-cols-2 gap-3">
          <div className="rounded-2xl bg-navy-50 p-4">
            <p className="text-xs font-semibold text-muted">Income</p>
            <p className="num mt-1 font-display text-2xl font-bold">£3,420</p>
          </div>
          <div className="rounded-2xl bg-navy-50 p-4">
            <p className="text-xs font-semibold text-muted">Expenses</p>
            <p className="num mt-1 font-display text-2xl font-bold">£812</p>
          </div>
        </div>
        <div className="mt-3 rounded-2xl bg-navy-900 p-5 text-white">
          <p className="text-xs font-semibold text-navy-100">Estimated tax to set aside</p>
          <p className="num mt-1 font-display text-4xl font-bold text-mint-300">£386</p>
          <div className="mt-4 h-2 overflow-hidden rounded-full bg-white/15"><div className="h-full w-[62%] rounded-full bg-mint-400" /></div>
          <p className="mt-2 text-xs text-navy-100">Updates as you add receipts and income</p>
        </div>
        <ul className="mt-4 space-y-2.5 text-sm">
          {[["Screwfix receipt", "Equipment & tools", "−£48.20"], ["Client payment", "Income", "+£650.00"]].map(([a, b, c]) => (
            <li key={a} className="flex items-center justify-between gap-3">
              <span className="flex items-center gap-3"><span className="flex h-9 w-9 items-center justify-center rounded-xl bg-mint-100 text-mint-800"><Check width={16} height={16} strokeWidth={3} /></span><span><span className="block font-semibold">{a}</span><span className="block text-xs text-muted">{b}</span></span></span>
              <span className="num font-bold">{c}</span>
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}

const BENEFITS = [
  { icon: Receipt, title: "Every receipt, one place", text: "No more shoeboxes, screenshots or lost paper. Snap it, save it, find it in seconds." },
  { icon: PiggyBank, title: "Know your tax as you go", text: "See roughly what to set aside while you earn, not in a panic the week before January." },
  { icon: FileCheck, title: "Ready for your accountant", text: "Export tidy records for any date range and hand over everything in one go." },
];

const MINI_STEPS = [
  { icon: Camera, title: "Upload or snap", text: "Add a receipt from your phone or computer." },
  { icon: ListChecks, title: "Confirm the details", text: "Check the amount and pick a category." },
  { icon: Wallet, title: "See your tax", text: "Income, expenses and estimated tax, updated." },
];

export default function Home() {
  return (
    <>
      <section className="grid-bg relative overflow-hidden">
        <div className="absolute inset-0 bg-gradient-to-b from-white via-white/80 to-white" aria-hidden="true" />
        <Ball size={250} className="hero-center-ball absolute left-1/2 top-[54%] z-0 hidden -translate-x-1/2 -translate-y-1/2 opacity-95 lg:block" spin />
        <div className="wrap relative grid items-center gap-14 py-14 sm:py-20 lg:grid-cols-[1.1fr_0.9fr] lg:py-28">
          <div className="relative z-10">
            <p className="rise pill pill-green mb-6">Made for the UK's self-employed</p>
            <h1 className="rise rise-2 max-w-5xl text-[3rem] font-extrabold leading-[1.02] sm:text-7xl lg:text-[5.25rem]">
              Manage your self-employed tax and documents in <span className="relative whitespace-nowrap"><span className="relative z-10">one simple app.</span><span aria-hidden="true" className="absolute inset-x-0 bottom-1 z-0 h-3 rounded-full bg-mint-300/70 sm:h-4" /></span>
            </h1>
            <p className="rise rise-3 mt-6 max-w-xl text-lg text-muted sm:text-xl">
              Upload receipts, track income and expenses, and see your estimated tax in real time.
            </p>
            <div className="rise rise-4 mt-9 flex flex-col gap-3 sm:flex-row">
              <Link to="/signup" className="btn btn-primary">Get started free</Link>
              <Link to="/how-it-works" className="btn btn-ghost">See how it works</Link>
            </div>
            <p className="mt-5 text-sm font-medium text-muted">Free to start. No card needed.</p>
          </div>
          <div className="relative z-10"><HeroMock /></div>
        </div>
      </section>

      <Demo />

      <section aria-label="Who DooDoc is for" className="border-y border-navy-100 bg-white">
        <div className="wrap py-8">
          <p className="mb-5 text-center text-sm font-bold uppercase tracking-wider text-muted">Built for</p>
          <ul className="flex flex-wrap items-center justify-center gap-x-8 gap-y-4">
            {AUDIENCE.map((a) => (
              <li key={a.label} className="flex items-center gap-2.5 font-display text-lg font-bold text-navy-800">
                <span className="flex h-9 w-9 items-center justify-center rounded-full bg-mint-100 text-mint-800"><Icon name={a.icon} size={18} /></span>
                {a.label}
              </li>
            ))}
          </ul>
        </div>
      </section>

      <section className="relative overflow-hidden bg-white py-20 sm:py-28">
        <Ball size={170} className="absolute -right-16 top-1/2 hidden -translate-y-1/2 opacity-90 xl:block" delay={.8} />
        <div className="wrap relative grid gap-12 lg:grid-cols-2 lg:items-center">
          <SectionHead eyebrow="The problem" title="Tax shouldn't mean a shoebox of receipts." />
          <div className="space-y-5 text-lg text-muted">
            <p>When you work for yourself, you're the boss, the bookkeeper and the tax department. Receipts end up in your glovebox, your inbox and your camera roll.</p>
            <p>Then January arrives, and you're left wondering what you earned, what you spent, and how much you owe.</p>
            <p className="font-semibold text-ink">DooDoc keeps it all tidy as you go, so there are no surprises.</p>
          </div>
        </div>
      </section>

      <section className="bg-white py-20 sm:py-28">
        <div className="wrap">
          <SectionHead center eyebrow="Why DooDoc" title="Three things that make self-employed life easier" />
          <ul className="mt-14 grid gap-6 md:grid-cols-3">
            {BENEFITS.map((b, i) => (
              <li key={b.title} className="card p-7">
                <span className="flex h-12 w-12 items-center justify-center rounded-2xl bg-navy-900 text-mint-300"><b.icon width={24} height={24} aria-hidden="true" /></span>
                <h3 className="mt-6 text-2xl font-bold">{b.title}</h3>
                <p className="mt-3 text-muted">{b.text}</p>
                <p className="mt-6 font-display text-5xl font-bold text-navy-100" aria-hidden="true">0{i + 1}</p>
              </li>
            ))}
          </ul>
        </div>
      </section>

      <section className="bg-white py-20 sm:py-28">
        <div className="wrap">
          <div className="flex flex-col justify-between gap-6 sm:flex-row sm:items-end">
            <SectionHead eyebrow="Feature highlights" title="Everything you need, nothing you don't" />
            <Link to="/features" className="btn btn-ghost self-start sm:self-auto">See all features</Link>
          </div>
          <ul className="mt-12 grid gap-x-8 gap-y-10 sm:grid-cols-2 lg:grid-cols-3">
            {FEATURES.filter((f) => ["upload", "tags", "calculator", "file-text", "send", "calendar-clock"].includes(f.icon)).map((f) => (
              <li key={f.title} className="flex gap-4">
                <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-mint-100 text-mint-800"><Icon name={f.icon} /></span>
                <div>
                  <h3 className="text-xl font-bold">{f.title}</h3>
                  <p className="mt-1.5 text-muted">{f.text}</p>
                </div>
              </li>
            ))}
          </ul>
        </div>
      </section>

      <section className="bg-white py-20 sm:py-28">
        <div className="wrap">
          <SectionHead center eyebrow="How it works" title="From receipt to tax estimate in three steps" />
          <ol className="mt-14 grid gap-6 md:grid-cols-3">
            {MINI_STEPS.map((s, i) => (
              <li key={s.title} className="relative rounded-3xl border border-navy-100 bg-mint-50 p-7">
                <span className="font-display text-6xl font-bold text-mint-700" aria-hidden="true">{i + 1}</span>
                <h3 className="mt-4 text-2xl font-bold"><span className="sr-only">Step {i + 1}: </span>{s.title}</h3>
                <p className="mt-2 text-navy-700">{s.text}</p>
                <s.icon width={28} height={28} className="absolute right-6 top-7 text-mint-700" aria-hidden="true" />
              </li>
            ))}
          </ol>
          <div className="mt-10 text-center"><Link to="/how-it-works" className="btn btn-ghost">See all the steps</Link></div>
        </div>
      </section>

      <section className="bg-white py-20 sm:py-28">
        <div className="wrap">
          <SectionHead center eyebrow="Trust" title="Simple, secure and private" text="Your money details are personal. We treat them that way." />
          <ul className="mt-12 grid gap-6 md:grid-cols-3">
            {[
              { icon: MapPin, title: "UK-based, UK-focused", text: "Built around UK self-employment: Self Assessment dates, Income Tax and Class 4 National Insurance." },
              { icon: ShieldCheck, title: "Secure by design", text: "Your documents and figures sit behind your own login. Only you can see them." },
              { icon: EyeOff, title: "Privacy-focused", text: "Your records are yours. Export them whenever you like and take them wherever you want." },
            ].map((t) => (
              <li key={t.title} className="rounded-3xl border border-mint-200 bg-mint-50 p-7">
                <t.icon width={30} height={30} className="text-mint-800" aria-hidden="true" />
                <h3 className="mt-5 text-xl font-bold">{t.title}</h3>
                <p className="mt-2 text-navy-700">{t.text}</p>
              </li>
            ))}
          </ul>
        </div>
      </section>

      <section className="bg-white py-20 sm:py-28">
        <div className="wrap grid gap-12 lg:grid-cols-[0.8fr_1.2fr]">
          <div>
            <SectionHead eyebrow="Questions" title="Quick answers" text="The things people ask us most." />
            <Link to="/faq" className="btn btn-ghost mt-8">Read all FAQs</Link>
          </div>
          <FaqList items={FAQS.slice(0, 4)} />
        </div>
      </section>

      <CtaBand />
    </>
  );
}
