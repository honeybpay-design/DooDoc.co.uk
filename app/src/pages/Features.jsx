import { Link } from "react-router";
import { Icon } from "../components/icons";
import { CtaBand, SectionHead } from "../components/ui";
import { FEATURES } from "../data/content";

export default function Features() {
  return (
    <>
      <section className="bg-white py-16 sm:py-24">
        <div className="wrap">
          <SectionHead eyebrow="Features" title="Everything a one-person business needs to stay on top of tax" text="Simple tools, plain English, and no accounting jargon." />
        </div>
      </section>
      <section className="bg-white py-16 sm:py-24">
        <div className="wrap">
          <ul className="grid gap-6 sm:grid-cols-2">
            {FEATURES.map((f) => (
              <li key={f.title} className="card flex gap-5 p-6 sm:p-7">
                <span className="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl bg-navy-900 text-mint-300"><Icon name={f.icon} /></span>
                <div>
                  <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
                    <h2 className="text-xl font-bold">{f.title}</h2>
                    <span className={`pill ${f.plan === "Free" ? "pill-green" : "pill-navy"}`}>{f.plan === "Free" ? "In Free" : `From ${f.plan}`}</span>
                  </div>
                  <p className="mt-2 text-muted">{f.text}</p>
                </div>
              </li>
            ))}
          </ul>
          <p className="mt-8 text-center text-muted">Not sure which plan fits? <Link to="/pricing" className="font-semibold text-ink underline underline-offset-4">Compare plans</Link></p>
        </div>
      </section>
      <CtaBand />
    </>
  );
}
