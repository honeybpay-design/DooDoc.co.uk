import { useState } from "react";
import { Field, Notice, SectionHead, TextInput } from "../components/ui";
import { pb } from "../lib/pb";
import Clock from "icon:clock";
import LifeBuoy from "icon:life-buoy";

export default function Contact() {
  const [form, setForm] = useState({ name: "", email: "", message: "" });
  const [errors, setErrors] = useState({});
  const [busy, setBusy] = useState(false);
  const [sent, setSent] = useState(false);
  const [formError, setFormError] = useState("");
  const set = (k) => (e) => setForm((f) => ({ ...f, [k]: e.target.value }));

  async function submit(e) {
    e.preventDefault();
    const errs = {};
    if (!form.name.trim()) errs.name = "Please tell us your name.";
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(form.email)) errs.email = "Please enter a valid email address.";
    if (!form.message.trim()) errs.message = "Please write a short message.";
    setErrors(errs);
    setFormError("");
    if (Object.keys(errs).length) return;
    setBusy(true);
    try {
      await pb.collection("enquiries").create(
        { name: form.name.trim().slice(0, 100), email: form.email.trim(), message: form.message.trim().slice(0, 5000) },
        { requestKey: null },
      );
      setSent(true);
      setForm({ name: "", email: "", message: "" });
    } catch {
      setFormError("Something went wrong sending your message. Please try again in a moment.");
    }
    setBusy(false);
  }

  return (
    <>
      <section className="bg-white py-16 sm:py-24">
        <div className="wrap">
          <SectionHead eyebrow="Contact" title="Talk to a real person" text="Questions about DooDoc, your account or which plan fits? Send us a note." />
        </div>
      </section>
      <section className="bg-white py-16 sm:py-24">
        <div className="wrap grid gap-10 lg:grid-cols-[1.2fr_0.8fr]">
          <div className="card p-6 sm:p-9">
            {sent ? (
              <div role="status" className="py-6 text-center">
                <p className="font-display text-3xl font-bold">Thank you — message received.</p>
                <p className="mx-auto mt-3 max-w-sm text-muted">We've got your message and will reply to the email address you gave us.</p>
                <button type="button" className="btn btn-ghost mt-6" onClick={() => setSent(false)}>Send another message</button>
              </div>
            ) : (
              <form onSubmit={submit} noValidate className="space-y-5">
                <Field label="Name" id="name" error={errors.name}>
                  <TextInput id="name" autoComplete="name" value={form.name} onChange={set("name")} error={errors.name} />
                </Field>
                <Field label="Email" id="email" error={errors.email}>
                  <TextInput id="email" type="email" autoComplete="email" value={form.email} onChange={set("email")} error={errors.email} />
                </Field>
                <Field label="Message" id="message" error={errors.message}>
                  <textarea id="message" rows={6} className="input" value={form.message} onChange={set("message")} aria-invalid={errors.message ? "true" : undefined} aria-describedby={errors.message ? "message-err" : undefined} />
                </Field>
                {formError && <Notice tone="error">{formError}</Notice>}
                <button type="submit" className="btn btn-primary w-full sm:w-auto" disabled={busy}>{busy ? "Sending…" : "Send message"}</button>
              </form>
            )}
          </div>
          <div className="space-y-6">
            <div className="rounded-3xl bg-mint-50 p-7">
              <LifeBuoy width={28} height={28} className="text-mint-800" aria-hidden="true" />
              <h2 className="mt-4 text-xl font-bold">Need help with your account?</h2>
              <p className="mt-2 text-navy-700">Use the email address you signed up with so we can find you quickly.</p>
              <p className="mt-4 text-navy-700">Prefer email? Write to <a className="font-semibold text-ink underline underline-offset-4 hover:text-mint-800" href="mailto:Hello@DooDoc.co.uk">Hello@DooDoc.co.uk</a></p>
            </div>
            <div className="rounded-3xl bg-navy-50 p-7">
              <Clock width={28} height={28} className="text-navy-800" aria-hidden="true" />
              <h2 className="mt-4 text-xl font-bold">Simple questions, simple answers</h2>
              <p className="mt-2 text-navy-700">We keep our replies in plain English. No jargon, no sales pressure.</p>
            </div>
          </div>
        </div>
      </section>
    </>
  );
}
