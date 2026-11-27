import { useState } from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router";
import AuthShell from "../components/AuthShell";
import { Field, Notice, TextInput } from "../components/ui";
import { useAuth } from "../lib/auth";

export default function Login() {
  const { user, login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const to = location.state?.from || "/dashboard";
  const [form, setForm] = useState({ email: "", password: "" });
  const [errors, setErrors] = useState({});
  const [busy, setBusy] = useState(false);
  const [formError, setFormError] = useState("");

  if (user) return <Navigate to={to} replace />;

  const set = (k) => (e) => setForm((f) => ({ ...f, [k]: e.target.value }));

  async function submit(e) {
    e.preventDefault();
    const errs = {};
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(form.email)) errs.email = "Please enter a valid email address.";
    if (!form.password) errs.password = "Please enter your password.";
    setErrors(errs);
    setFormError("");
    if (Object.keys(errs).length) return;
    setBusy(true);
    try {
      await login(form.email.trim(), form.password);
      navigate(to, { replace: true });
    } catch {
      setFormError("That email and password don't match. Please check and try again.");
      setBusy(false);
    }
  }

  return (
    <AuthShell
      title="Welcome back"
      subtitle="Log in to see your income, expenses and estimated tax."
      footer={<>New to DooDoc? <Link to="/signup" className="font-semibold text-ink underline underline-offset-4">Create a free account</Link></>}
    >
      <form onSubmit={submit} noValidate className="space-y-5">
        <Field label="Email" id="email" error={errors.email}>
          <TextInput id="email" type="email" autoComplete="email" value={form.email} onChange={set("email")} error={errors.email} />
        </Field>
        <Field label="Password" id="password" error={errors.password}>
          <TextInput id="password" type="password" autoComplete="current-password" value={form.password} onChange={set("password")} error={errors.password} />
        </Field>
        <div className="flex justify-end"><Link to="/forgot-password" className="text-sm font-semibold text-navy-800 underline underline-offset-4">Forgot password?</Link></div>
        {formError && <Notice tone="error">{formError}</Notice>}
        <button type="submit" className="btn btn-primary w-full" disabled={busy}>{busy ? "Logging in…" : "Log in"}</button>
      </form>
    </AuthShell>
  );
}
