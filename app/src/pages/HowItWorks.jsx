import { CtaBand, SectionHead, StepBall } from "../components/ui";
import { STEPS } from "../data/content";

export default function HowItWorks() {
  return (
    <>
      <section className="bg-white py-16 sm:py-24">
        <div className="wrap">
          <SectionHead eyebrow="How it works" title="From a crumpled receipt to a clear tax picture" text="Five simple steps. Most take seconds." />
        </div>
      </section>
      <section className="bg-white py-16 sm:py-24">
        <div className="wrap max-w-3xl">
          <ol className="relative space-y-4 before:absolute before:bottom-6 before:left-[2.2rem] before:top-6 before:w-0.5 before:bg-mint-200 sm:before:left-[2.9rem]">
            {STEPS.map((s, i) => (
              <li key={s.title} className="relative flex gap-5 sm:gap-7">
                <StepBall n={i + 1} />
                <div className="card flex-1 p-6">
                  <h2 className="text-xl font-bold sm:text-2xl"><span className="sr-only">Step {i + 1}: </span>{s.title}</h2>
                  <p className="mt-2 text-muted">{s.text}</p>
                </div>
              </li>
            ))}
          </ol>
        </div>
      </section>
      <CtaBand />
    </>
  );
}
