import { useState } from "react";
import { Link, useNavigate } from "react-router";
import AuthShell from "../components/AuthShell";
import { Field, Notice, TextInput } from "../components/ui";
import { pb } from "../lib/pb";

const post = (path, body) => pb.send(path, { method: "POST", body, requestKey: null });
const message = (err, fallback) => err?.response?.error || fallback;

export default function ForgotPassword() {
  const navigate = useNavigate();
  const [step, setStep] = useState(1);
  const [email, setEmail] = useState("");
  const [code, setCode] = useState("");
  const [password, setPassword] = useState("");
  const [errors, setErrors] = useState({});
  const [formError, setFormError] = useState("");
  const [busy, setBusy] = useState(false);
  const [resent, setResent] = useState(false);

  async function requestCode(e) {
    e?.preventDefault();
    setFormError("");
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email.trim())) return setErrors({ email: "Please enter a valid email address." });
    setErrors({});
    setBusy(true);
    try {
      await post("/api/solotax/reset-request", { email: email.trim() });
      setStep(2);
      if (e === undefined) setResent(true);
    } catch (err) {
      setFormError(message(err, "We couldn't send that just now. Please try again."));
    }
    setBusy(false);
  }

  async function resetPassword(e) {
    e.preventDefault();
    setFormError("");
    const errs = {};
    if (!/^\d{6}$/.test(code.replace(/\s/g, ""))) errs.code = "Enter the 6-digit code from the email.";
    if (password.length < 8) errs.password = "Use at least 8 characters.";
    setErrors(errs);
    if (Object.keys(errs).length) return;
    setBusy(true);
    try {
      await post("/api/solotax/reset-confirm", { email: email.trim(), code, password });
      setStep(3);
    } catch (err) {
      setFormError(message(err, "We couldn't change your password. Please try again."));
    }
    setBusy(false);
  }

  if (step === 3) {
    return (
      <AuthShell title="Password changed" subtitle="You can now log in with your new password.">
        <button type="button" className="btn btn-primary w-full" onClick={() => navigate("/login")}>Go to log in</button>
      </AuthShell>
    );
  }

  if (step === 2) {
    return (
      <AuthShell title="Check your email" subtitle={`If there's a DooDoc account for ${email.trim()}, we've sent it a 6-digit code. It can take a minute or two, and it may land in spam.`}>
        <form onSubmit={resetPassword} noValidate className="space-y-5">
          <Field label="6-digit code" id="code" error={errors.code}>
            <TextInput id="code" inputMode="numeric" autoComplete="one-time-code" maxLength={7} value={code} onChange={(e) => setCode(e.target.value)} error={errors.code} />
          </Field>
          <Field label="New password" id="new-password" error={errors.password} help="At least 8 characters.">
            <TextInput id="new-password" type="password" autoComplete="new-password" value={password} onChange={(e) => setPassword(e.target.value)} error={errors.password} />
          </Field>
          {formError && <Notice tone="error">{formError}</Notice>}
          {resent && <Notice>We've sent a new code.</Notice>}
          <button type="submit" className="btn btn-primary w-full" disabled={busy}>{busy ? "Saving…" : "Set new password"}</button>
          <div className="flex flex-col gap-2 text-center sm:flex-row sm:justify-between">
            <button type="button" className="min-h-11 font-semibold underline underline-offset-4" onClick={() => requestCode()} disabled={busy}>Send a new code</button>
            <button type="button" className="min-h-11 font-semibold underline underline-offset-4" onClick={() => { setStep(1); setCode(""); setFormError(""); }}>Use a different email</button>
          </div>
        </form>
      </AuthShell>
    );
  }

  return (
    <AuthShell title="Forgotten your password?" subtitle="Enter your email and we'll send you a code to choose a new one." footer={<Link to="/login" className="font-semibold text-ink underline underline-offset-4">Back to log in</Link>}>
      <form onSubmit={requestCode} noValidate className="space-y-5">
        <Field label="Email" id="email" error={errors.email}>
          <TextInput id="email" type="email" autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} error={errors.email} />
        </Field>
        {formError && <Notice tone="error">{formError}</Notice>}
        <button type="submit" className="btn btn-primary w-full" disabled={busy}>{busy ? "Sending…" : "Send reset code"}</button>
      </form>
    </AuthShell>
  );
}
