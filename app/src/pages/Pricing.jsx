import { Link } from "react-router";
import { CtaBand, SectionHead, TickList } from "../components/ui";
import { PLANS } from "../data/content";

export default function Pricing() {
  return (
    <>
      <section className="bg-white py-16 sm:py-24">
        <div className="wrap">
          <SectionHead center eyebrow="Pricing" title="Simple plans that grow with your business" text="Start free. Upgrade when you want more help. Cancel any time." />
        </div>
      </section>
      <section className="bg-white py-16 sm:py-24">
        <div className="wrap">
          <ul className="grid items-stretch gap-6 lg:grid-cols-3">
            {PLANS.map((p) => {
              const sub = p.popular ? "text-navy-200" : "text-muted";
              const shell = p.popular ? "on-dark bg-navy-900 text-white shadow-[0_30px_60px_-30px_rgba(19,122,16,.7)] lg:-my-4" : "card";
              return (
              <li key={p.name} className={`relative flex flex-col rounded-3xl p-7 sm:p-8 ${shell}`}>
                {p.popular && <span className="pill absolute -top-3.5 left-7 bg-mint-400 text-ink">Most popular</span>}
                <h2 className="text-2xl font-bold">{p.name}</h2>
                <p className={`mt-2 ${p.popular ? "text-navy-200" : "text-muted"}`}>{p.blurb}</p>
                <p className="mt-6 flex items-baseline gap-1.5">
                  <span className="num font-display text-5xl font-bold">{p.price}</span>
                  <span className={sub}>{p.price === "£0" ? "forever" : "/ month"}</span>
                </p>
                <Link to="/signup" className={`btn mt-6 ${p.popular ? "btn-mint" : "btn-primary"}`}>{p.cta}</Link>
                <div className="mt-8 border-t border-current/10 pt-6">
                  <TickList items={p.features} light={p.popular} />
                </div>
              </li>
              );
            })}
          </ul>
          <p className="mx-auto mt-12 max-w-2xl text-center text-muted">Every plan keeps your documents private behind your own login. Questions about which plan suits you? <Link to="/contact" className="font-semibold text-ink underline underline-offset-4">Get in touch</Link>.</p>
        </div>
      </section>
      <CtaBand />
    </>
  );
}
