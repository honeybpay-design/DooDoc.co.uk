import { useState } from "react";
import { Link, Navigate, useNavigate } from "react-router";
import AuthShell from "../components/AuthShell";
import { Field, Notice, TextInput } from "../components/ui";
import { useAuth } from "../lib/auth";

export function SocialButtons() {
  return (
    <div>
      <div className="grid gap-3 sm:grid-cols-2">
        <button type="button" className="btn btn-ghost" disabled>Google (coming soon)</button>
        <button type="button" className="btn btn-ghost" disabled>Apple (coming soon)</button>
      </div>
      <p className="my-5 flex items-center gap-3 text-sm font-semibold text-muted"><span className="h-px flex-1 bg-navy-100" />or use your email<span className="h-px flex-1 bg-navy-100" /></p>
    </div>
  );
}

export default function Signup() {
  const { user, signup } = useAuth();
  const navigate = useNavigate();
  const [form, setForm] = useState({ name: "", email: "", password: "" });
  const [errors, setErrors] = useState({});
  const [busy, setBusy] = useState(false);
  const [formError, setFormError] = useState("");

  if (user) return <Navigate to="/dashboard" replace />;

  const set = (k) => (e) => setForm((f) => ({ ...f, [k]: e.target.value }));

  async function submit(e) {
    e.preventDefault();
    const errs = {};
    if (!form.name.trim()) errs.name = "Please tell us your name.";
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(form.email)) errs.email = "Please enter a valid email address.";
    if (form.password.length < 8) errs.password = "Use at least 8 characters.";
    setErrors(errs);
    setFormError("");
    if (Object.keys(errs).length) return;
    setBusy(true);
    try {
      await signup({ name: form.name.trim(), email: form.email.trim(), password: form.password });
      navigate("/dashboard", { replace: true });
    } catch (err) {
      const fieldMsg = err?.response?.data?.email?.message;
      setFormError(fieldMsg ? "That email already has an account. Try logging in instead." : "We couldn't create your account just now. Please try again.");
      setBusy(false);
    }
  }

  return (
    <AuthShell
      title="Create your free account"
      subtitle="Start tracking receipts and tax in about a minute."
      footer={<>Already have an account? <Link to="/login" className="font-semibold text-ink underline underline-offset-4">Log in</Link></>}
    >
      <SocialButtons />
      <form onSubmit={submit} noValidate className="space-y-5">
        <Field label="Your name" id="name" error={errors.name}>
          <TextInput id="name" autoComplete="name" value={form.name} onChange={set("name")} error={errors.name} />
        </Field>
        <Field label="Email" id="email" error={errors.email}>
          <TextInput id="email" type="email" autoComplete="email" value={form.email} onChange={set("email")} error={errors.email} />
        </Field>
        <Field label="Password" id="password" error={errors.password} help="At least 8 characters.">
          <TextInput id="password" type="password" autoComplete="new-password" value={form.password} onChange={set("password")} error={errors.password} help="At least 8 characters." />
        </Field>
        {formError && <Notice tone="error">{formError}</Notice>}
        <button type="submit" className="btn btn-primary w-full" disabled={busy}>{busy ? "Creating account…" : "Create free account"}</button>
      </form>
    </AuthShell>
  );
}
