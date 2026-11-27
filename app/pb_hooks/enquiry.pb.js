// Sends the site owner a copy of each new enquiry. The enquiry itself is already saved.
onRecordAfterCreateSuccess((e) => {
  const esc = (v) => String(v ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  try {
    const owner = e.app.findFirstRecordByFilter("site_settings", "key = 'contact_email'");
    const to = owner.getString("value");
    if (to) {
      const settings = e.app.settings();
      const name = e.record.getString("name");
      e.app.newMailClient().send(new MailerMessage({
        from: { address: settings.meta.senderAddress, name: settings.meta.senderName },
        to: [{ address: to }],
        subject: "New DooDoc enquiry from " + name,
        html: "<p><strong>" + esc(name) + "</strong> (" + esc(e.record.getString("email")) + ")</p><p>" + esc(e.record.getString("message")).replace(/\n/g, "<br>") + "</p>",
        headers: { "Reply-To": e.record.getString("email") },
      }));
    }
  } catch (err) {
    e.app.logger().error("enquiry mail not sent", "error", String(err));
  }
  e.next();
}, "enquiries");
