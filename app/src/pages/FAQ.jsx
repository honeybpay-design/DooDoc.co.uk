import { Link } from "react-router";
import { CtaBand, FaqList, SectionHead } from "../components/ui";
import { FAQS } from "../data/content";

export default function FAQ() {
  return (
    <>
      <section className="bg-white py-16 sm:py-24">
        <div className="wrap">
          <SectionHead eyebrow="FAQ" title="Questions, answered simply" text="If you can't find what you need, just ask." />
        </div>
      </section>
      <section className="bg-white py-16 sm:py-24">
        <div className="wrap max-w-3xl">
          <FaqList items={FAQS} />
          <p className="mt-10 text-center text-muted">Still wondering about something? <Link to="/contact" className="font-semibold text-ink underline underline-offset-4">Send us a message</Link>.</p>
        </div>
      </section>
      <CtaBand />
    </>
  );
}
