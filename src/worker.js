// Worker for jacobbronstein.com: serves the built site from dist/ and
// handles the contact form at /api/contact.
// Spam checks: hidden honeypot field, minimum time on page, simple content
// rules, and Cloudflare Turnstile when TURNSTILE_SECRET is set.
// Sending: uses Resend when RESEND_API_KEY and CONTACT_TO are set.
// Rate limiting is a Cloudflare dashboard rule (about 5 sends per hour per address).

const SPAM_WORDS = /\b(viagra|casino|crypto|bitcoin|seo services|backlinks|loan offer)\b/i;

async function contact(request, env) {
  const f = await request.formData();
  const get = (k) => String(f.get(k) || "").trim();
  const name = get("name"), email = get("email"), subject = get("subject"), message = get("message");

  // Honeypot: people never see this field, bots fill it. Pretend success.
  if (get("website")) return ok();
    // Missing the timestamp (bots that skip the page) or sent too fast: pretend success.
  const t = Number(get("t"));
  if (!t || Date.now() - t < 3000) return ok();

  if (!name || !subject || !message || !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) {
    return new Response("Missing or invalid fields", { status: 400 });
  }

  if (env.TURNSTILE_SECRET) {
    const body = new FormData();
    body.append("secret", env.TURNSTILE_SECRET);
    body.append("response", get("cf-turnstile-response"));
    body.append("remoteip", request.headers.get("CF-Connecting-IP") || "");
    const r = await fetch("https://challenges.cloudflare.com/turnstile/v0/siteverify", { method: "POST", body });
    const j = await r.json();
    if (!j.success) console.error("Contact form: Turnstile failed", j);
    if (!j.success) return new Response("Verification failed", { status: 403 });
  }

  const links = (message.match(/https?:\/\//g) || []).length;
  const flagged = links >= 3 || SPAM_WORDS.test(message + " " + subject);
  const mailSubject = (flagged ? "[Possible spam] " : "") + "Website: " + subject;

  if (!env.RESEND_API_KEY || !env.CONTACT_TO) {
    console.error("Contact form: missing setting", { hasKey: !!env.RESEND_API_KEY, hasTo: !!env.CONTACT_TO });
    return new Response("Contact form is not set up yet", { status: 503 });
  }
  const send = await fetch("https://api.resend.com/emails", {
    method: "POST",
    headers: { Authorization: `Bearer ${env.RESEND_API_KEY}`, "Content-Type": "application/json" },
    body: JSON.stringify({
      from: env.CONTACT_FROM || "jacobbronstein.com Contact Form <contact@jacobbronstein.com>",
      to: [env.CONTACT_TO],
      reply_to: email,
      subject: mailSubject,
      text: `From: ${name} <${email}>\n\n${message}`,
    }),
  });
  if (!send.ok) {
    console.error("Contact form: Resend refused", send.status, await send.text());
    return new Response("Could not send", { status: 502 });
  }
  return ok();
}

function ok() {
  return new Response("OK", { status: 200 });
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    // Send the bare domain to www so every page has one address.
    if (url.hostname === "jacobbronstein.com") {
      url.hostname = "www.jacobbronstein.com";
      return Response.redirect(url.toString(), 301);
    }
    if (url.pathname === "/api/contact") {
      if (request.method !== "POST") return new Response("Method not allowed", { status: 405 });
      return contact(request, env);
    }
    return env.ASSETS.fetch(request);
  },
};
