// Account emails (welcome, password reset code) and confirmation emails for receipts and invoices.
// Every send is wrapped so a mail problem never breaks saving; the records are saved first.

onRecordAfterCreateSuccess((e) => {
  try {
    const esc = (v) => String(v ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
    const s = e.app.settings();
    const name = e.record.getString("name") || "there";
    e.app.newMailClient().send(new MailerMessage({
      from: { address: s.meta.senderAddress, name: s.meta.senderName },
      to: [{ address: e.record.getString("email") }],
      subject: "Welcome to DooDoc",
      html: "<p>Hi " + esc(name) + ",</p><p>Welcome to DooDoc. Your account is ready. You can upload receipts, record your income and expenses and see your estimated tax as you go.</p><p>A good first step: upload one receipt and watch your dashboard update.</p><p style=\"color:#555;font-size:13px\">DooDoc gives estimates only and does not constitute tax advice.</p>",
    }));
  } catch (err) {
    e.app.logger().error("welcome mail not sent", "error", String(err));
  }
  e.next();
}, "members");

onRecordAfterCreateSuccess((e) => {
  try {
    if (e.record.getString("type") !== "expense" || !e.record.getString("document")) return;
    const esc = (v) => String(v ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
    const member = e.app.findRecordById("members", e.record.getString("owner"));
    const s = e.app.settings();
    const amount = Number(e.record.get("amount") || 0).toFixed(2);
    e.app.newMailClient().send(new MailerMessage({
      from: { address: s.meta.senderAddress, name: s.meta.senderName },
      to: [{ address: member.getString("email") }],
      subject: "Receipt saved: " + e.record.getString("description"),
      html: "<p>Your receipt has been uploaded and saved as an expense.</p><ul><li><strong>" + esc(e.record.getString("description")) + "</strong></li><li>Date: " + esc(e.record.getString("date").slice(0, 10)) + "</li><li>Total: £" + amount + "</li><li>Category: " + esc(e.record.getString("category")) + "</li></ul><p>It is already included in your dashboard and tax estimate.</p>",
    }));
  } catch (err) {
    e.app.logger().error("receipt mail not sent", "error", String(err));
  }
  e.next();
}, "transactions");

onRecordAfterCreateSuccess((e) => {
  try {
    const esc = (v) => String(v ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
    const member = e.app.findRecordById("members", e.record.getString("owner"));
    const s = e.app.settings();
    e.app.newMailClient().send(new MailerMessage({
      from: { address: s.meta.senderAddress, name: s.meta.senderName },
      to: [{ address: member.getString("email") }],
      subject: "Invoice " + e.record.getString("number") + " created",
      html: "<p>Your invoice has been created and saved.</p><ul><li>Invoice: <strong>" + esc(e.record.getString("number")) + "</strong></li><li>Client: " + esc(e.record.getString("client")) + "</li><li>Amount: £" + Number(e.record.get("amount") || 0).toFixed(2) + "</li><li>Due: " + esc(e.record.getString("due_date").slice(0, 10)) + "</li></ul><p>You can download it as a PDF from your Invoices page.</p>",
    }));
  } catch (err) {
    e.app.logger().error("invoice mail not sent", "error", String(err));
  }
  e.next();
}, "invoices");

// Step 1 of a password reset: email a 6-digit code. Always answers the same, so nobody can
// use this to find out which emails have accounts.
routerAdd("POST", "/api/solotax/reset-request", (e) => {
  const data = e.requestInfo().body;
  const email = String(data.email ?? "").trim().toLowerCase().slice(0, 254);
  if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) return e.json(400, { ok: false, error: "Please enter a valid email address." });
  try {
    const member = $app.findAuthRecordByEmail("members", email);
    const now = Date.now();
    let recent = [];
    try { recent = $app.findRecordsByFilter("reset_codes", "email = {:e} && requested > {:t}", "", 1, 0, { e: email, t: now - 60000 }); } catch (_) {}
    if (recent.length === 0) {
      let old = [];
      try { old = $app.findRecordsByFilter("reset_codes", "email = {:e}", "", 50, 0, { e: email }); } catch (_) {}
      old.forEach((r) => $app.delete(r));
      const code = String(100000 + Math.floor(Math.random() * 900000));
      const rec = new Record($app.findCollectionByNameOrId("reset_codes"));
      rec.set("email", email);
      rec.set("code_hash", $security.sha256(code + email));
      rec.set("expires", now + 15 * 60000);
      rec.set("attempts", 0);
      rec.set("requested", now);
      $app.save(rec);
      const s = $app.settings();
      $app.newMailClient().send(new MailerMessage({
        from: { address: s.meta.senderAddress, name: s.meta.senderName },
        to: [{ address: member.email() }],
        subject: "Your DooDoc password reset code",
        html: "<p>Use this code to choose a new password for DooDoc:</p><p style=\"font-size:28px;letter-spacing:6px;font-weight:bold\">" + code + "</p><p>It works for 15 minutes. If you didn't ask for this, you can ignore this email and your password stays the same.</p>",
      }));
    }
  } catch (err) {
    $app.logger().error("reset request", "error", String(err));
  }
  return e.json(200, { ok: true });
});

// Step 2: check the code and set the new password.
routerAdd("POST", "/api/solotax/reset-confirm", (e) => {
  const data = e.requestInfo().body;
  const email = String(data.email ?? "").trim().toLowerCase().slice(0, 254);
  const code = String(data.code ?? "").replace(/\s/g, "").slice(0, 12);
  const password = String(data.password ?? "");
  const fail = (msg) => e.json(400, { ok: false, error: msg });
  if (password.length < 8 || password.length > 72) return fail("Please choose a password of 8 to 72 characters.");
  let rec = null;
  try { rec = $app.findFirstRecordByFilter("reset_codes", "email = {:e}", { e: email }); } catch (_) {}
  if (!rec || Number(rec.get("expires")) < Date.now()) return fail("That code has expired. Please ask for a new one.");
  if (Number(rec.get("attempts")) >= 5) { $app.delete(rec); return fail("Too many tries. Please ask for a new code."); }
  if (rec.getString("code_hash") !== $security.sha256(code + email)) {
    rec.set("attempts", Number(rec.get("attempts")) + 1);
    $app.save(rec);
    return fail("That code isn't right. Please check it and try again.");
  }
  try {
    const member = $app.findAuthRecordByEmail("members", email);
    member.setPassword(password);
    $app.save(member);
    $app.delete(rec);
  } catch (err) {
    return fail("We couldn't change the password. Please ask for a new code.");
  }
  return e.json(200, { ok: true });
});
