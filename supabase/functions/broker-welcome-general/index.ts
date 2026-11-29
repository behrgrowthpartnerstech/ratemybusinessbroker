// ---- shared Broker Index email design (profile-card template) ----
const SITE = "https://ratemybusinessbroker.com";
const NAVY = "#14293f", GOLD = "#dfa920", CREAM = "#f2ede2", PAPER = "#faf8f4";
const SANS = "font-family:Arial,Helvetica,sans-serif;";
const FREEMAIL = new Set(["gmail.com","googlemail.com","yahoo.com","outlook.com","hotmail.com","aol.com","icloud.com",
  "me.com","proton.me","protonmail.com","msn.com","live.com","comcast.net","att.net","verizon.net"]);
const SUFFIX = new Set(["jr","sr","ii","iii","iv","cbi","mba","cpa","cfa","mami",""]);

function esc(s: unknown) {
  return String(s ?? "").replace(/[&<>"']/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]!));
}
function domainOf(url: string) {
  return (url || "").toLowerCase().replace(/^https?:\/\/(www\.)?/, "").split("/")[0];
}
function lastName(name: string) {
  const words = (name || "").trim().split(/\s+/).map((w) => w.toLowerCase().replace(/[^a-z]/g, ""));
  for (let i = words.length - 1; i >= 0; i--) if (!SUFFIX.has(words[i])) return words[i];
  return "";
}
function firstName(name: string) {
  const nick = (name || "").match(/[‘'"“]([A-Za-z][A-Za-z.\-]+)[’'"”]/);
  if (nick) return nick[1];
  return (name || "").trim().split(/\s+/)[0] || "there";
}
function initials(name: string) {
  const f = firstName(name), l = lastName(name);
  return ((f[0] || "") + (l[0] || "")).toUpperCase() || "B";
}

function profileCard(b: any, pill: string, stats: string) {
  const loc = [b.city, b.state].filter((x: string) => x && x !== "—").map(esc).join(", ");
  const chips = String(b.specialty || "").split("|").map((s: string) => s.trim()).filter((s: string) => s && s !== "—").slice(0, 6)
    .map((s: string) => `<span style="background:${CREAM};color:${NAVY};border-radius:20px;padding:4px 10px;margin-right:4px;white-space:nowrap;">${esc(s)}</span>`).join(" ");
  return `
  <tr><td style="padding:10px 32px 4px;">
    <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#ffffff;border:1px solid #e4dccb;border-radius:12px;">
      <tr><td style="padding:20px 22px 16px;">
        <table role="presentation" cellpadding="0" cellspacing="0" width="100%"><tr>
          <td width="58" valign="top"><table role="presentation" cellpadding="0" cellspacing="0"><tr><td style="background:${NAVY};border-radius:29px;width:58px;height:58px;text-align:center;font-size:21px;font-weight:bold;color:${GOLD};">${esc(initials(b.name))}</td></tr></table></td>
          <td valign="top" style="padding-left:16px;">
            <div style="font-size:19px;font-weight:bold;color:${NAVY};line-height:1.3;">${esc(b.name)}</div>
            ${b.firm ? `<div style="${SANS}font-size:14px;color:#3d4a5c;margin-top:3px;">${esc(b.firm)}</div>` : ""}
            <div style="${SANS}font-size:13px;color:#7a7260;margin-top:2px;">${loc ? loc + " &middot; " : ""}Business broker</div>
          </td>
        </tr></table>
        ${chips ? `<div style="margin-top:14px;${SANS}font-size:12px;line-height:2.1;">${chips}</div>` : ""}
      </td></tr>
      <tr><td style="border-top:1px solid #efe8da;padding:12px 22px;${SANS}font-size:13px;color:#3d4a5c;">
        <table role="presentation" cellpadding="0" cellspacing="0" width="100%"><tr>
          <td>${pill}</td><td align="right" style="color:#7a7260;">${stats}</td>
        </tr></table>
      </td></tr>
    </table>
  </td></tr>
  <tr><td style="padding:6px 32px 0;${SANS}font-size:13px;">
    <a href="${SITE}/broker-${esc(b.slug)}.html" style="color:${NAVY};">View your public page &rarr;</a>
  </td></tr>`;
}

const PILL_UNCLAIMED = `<span style="background:#fbf1d6;color:#8a6510;border-radius:20px;padding:3px 10px;font-weight:bold;font-size:12px;">Not yet claimed</span>`;
const PILL_REVIEW = `<span style="background:#fbf1d6;color:#8a6510;border-radius:20px;padding:3px 10px;font-weight:bold;font-size:12px;">Claim under review</span>`;
const PILL_VERIFIED = `<span style="background:#e3f1e6;color:#1f6b35;border-radius:20px;padding:3px 10px;font-weight:bold;font-size:12px;">&#10003; Verified</span>`;

function statsLine(reviews: number, stateCount: number, state: string) {
  const r = reviews > 0 ? `${reviews} published review${reviews === 1 ? "" : "s"}` : "No reviews yet";
  return stateCount > 0 && state ? `${r} &middot; 1 of ${stateCount} brokers in ${esc(state)}` : r;
}

function emailShell(o: { headline: string; intro: string; card: string; ctaUrl: string; ctaText: string; steps?: string[]; stepsTitle?: string; box: string; }) {
  const steps = (o.steps || []).map((s, i) =>
    `<tr><td width="26" valign="top" style="color:${GOLD};font-weight:bold;">${i + 1}</td><td style="padding-bottom:8px;">${s}</td></tr>`).join("");
  return `<!DOCTYPE html><html><body style="margin:0;padding:0;background:${CREAM};">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:${CREAM};padding:24px 0;"><tr><td align="center">
<table role="presentation" width="560" cellpadding="0" cellspacing="0" style="max-width:560px;width:100%;background:${PAPER};border-radius:14px;overflow:hidden;font-family:Georgia,'Times New Roman',serif;">
  <tr><td style="background:${NAVY};padding:22px 32px;">
    <table role="presentation" cellpadding="0" cellspacing="0"><tr>
      <td style="background:${GOLD};border-radius:8px;width:34px;height:34px;text-align:center;font-size:20px;font-weight:bold;color:${NAVY};">B</td>
      <td style="padding-left:12px;color:${CREAM};font-size:18px;font-weight:bold;">The Broker Index</td>
    </tr></table>
  </td></tr>
  <tr><td style="padding:32px 32px 8px;color:${NAVY};">
    <h1 style="margin:0 0 14px;font-size:24px;line-height:1.25;">${o.headline}</h1>
    ${o.intro}
  </td></tr>
  ${o.card}
  <tr><td align="center" style="padding:26px 32px 8px;">
    <a href="${o.ctaUrl}" style="display:inline-block;background:${GOLD};color:${NAVY};${SANS}font-weight:bold;font-size:16px;text-decoration:none;padding:14px 32px;border-radius:9px;">${o.ctaText}</a>
  </td></tr>
  ${steps ? `<tr><td style="padding:18px 32px 4px;${SANS}color:#3d4a5c;">
    <div style="font-size:13px;font-weight:bold;letter-spacing:.06em;text-transform:uppercase;color:#7a7260;margin-bottom:8px;">${o.stepsTitle || "Next steps"}</div>
    <table role="presentation" cellpadding="0" cellspacing="0" width="100%" style="font-size:14px;line-height:1.55;">${steps}</table>
  </td></tr>` : ""}
  <tr><td style="padding:12px 32px 30px;">
    <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:${CREAM};border-radius:10px;"><tr><td style="padding:16px 18px;${SANS}font-size:13.5px;line-height:1.6;color:#3d4a5c;">${o.box}</td></tr></table>
    <p style="margin:18px 0 0;font-size:13px;line-height:1.6;${SANS}color:#7a7260;">Questions? Just reply to this email and we&rsquo;ll sort it out personally.</p>
  </td></tr>
  <tr><td style="background:${NAVY};padding:16px 32px;color:#8fa0b5;${SANS}font-size:12px;">
    The Broker Index &middot; <a href="${SITE}" style="color:${GOLD};text-decoration:none;">ratemybusinessbroker.com</a> &mdash; independent ratings of M&amp;A business brokers
  </td></tr>
</table></td></tr></table></body></html>`;
}

function para(t: string, mb = 14) {
  return `<p style="margin:0 0 ${mb}px;font-size:15px;line-height:1.6;${SANS}color:#3d4a5c;">${t}</p>`;
}

async function countOf(url: string, hdr: Record<string, string>) {
  try {
    const r = await fetch(url, { headers: { ...hdr, Prefer: "count=exact", Range: "0-0" } });
    const cr = r.headers.get("content-range");
    return cr?.includes("/") ? parseInt(cr.split("/")[1]) || 0 : 0;
  } catch (_) { return 0; }
}

async function sendEmail(to: string, subject: string, html: string) {
  const key = Deno.env.get("RESEND_API_KEY");
  if (!key) return "RESEND_API_KEY not set; email skipped";
  const from = Deno.env.get("FROM_EMAIL") || "The Broker Index <hello@ratemybusinessbroker.com>";
  const notify = Deno.env.get("NOTIFY_EMAIL");
  const r = await fetch("https://api.resend.com/emails", {
    method: "POST",
    headers: { Authorization: `Bearer ${key}`, "Content-Type": "application/json" },
    body: JSON.stringify({ from, to: [to], ...(notify && notify !== to ? { bcc: [notify] } : {}),
      reply_to: "hello@ratemybusinessbroker.com", subject, html }),
  });
  return r.ok ? "sent" : `resend error: ${await r.text()}`;
}
// ---- end shared ----

// ===== broker-welcome-general =====
// Database Webhook on UPDATE of public.profiles. Fires when a NEW member picks
// their first username with role = 'broker' AND their email does NOT match a
// listing (those already got the profile-card email from broker-welcome).
// Sends a short branded welcome pointing them to find & claim their listing.
const CUTOFF = "2026-11-29T09:00:00Z"; // accounts created before go-live are excluded

Deno.serve(async (req) => {
  try {
    const p = await req.json();
    const rec = p?.record, old = p?.old_record;
    if (p?.type !== "UPDATE" || !rec?.id) return new Response("ignored");
    if (old?.username || !rec.username || rec.role !== "broker") return new Response("ignored: not a first-time broker signup");

    const supaUrl = Deno.env.get("SUPABASE_URL")!;
    const sk = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!;
    const hdr = { apikey: sk, Authorization: `Bearer ${sk}` };

    const user = await (await fetch(`${supaUrl}/auth/v1/admin/users/${rec.id}`, { headers: hdr })).json();
    const email = String(user?.email || "").toLowerCase();
    if (!email || !user?.email_confirmed_at) return new Response("ignored: no confirmed email");
    if (String(user.created_at || "") < CUTOFF) return new Response("ignored: pre-cutoff account");

    // already claimed something? nothing to welcome them to
    const claims = await countOf(`${supaUrl}/rest/v1/broker_claims?user_id=eq.${rec.id}&select=id`, hdr);
    if (claims > 0) return new Response("ignored: already has a claim");

    // matched a listing? broker-welcome already sent them the profile-card email
    const [localRaw, dom] = email.split("@");
    const free = FREEMAIL.has(dom);
    if (!free) {
      const cands = await (await fetch(
        `${supaUrl}/rest/v1/brokers?website=ilike.*${encodeURIComponent(dom)}*&claimed_by=is.null&select=name,website&limit=200`,
        { headers: hdr })).json();
      const local = localRaw.replace(/[^a-z]/g, "");
      const matched = (Array.isArray(cands) ? cands : []).filter((b: any) => {
        const site = domainOf(b.website), last = lastName(b.name);
        return (site === dom || site.endsWith("." + dom) || dom.endsWith("." + site)) && last.length >= 3 && local.includes(last);
      });
      if (matched.length === 1) return new Response("ignored: matched listing (profile-card email already sent)");
    }

    const hello = `Welcome to The Broker Index`;
    const freeNote = free
      ? para(`You signed up with <strong>${esc(email)}</strong>. If you have an email at your firm&rsquo;s own domain, sign in with that one when you claim &mdash; you&rsquo;ll be verified instantly instead of waiting for a review.`)
      : "";

    const html = emailShell({
      headline: hello,
      intro: para("Thanks for joining as a business broker. Sellers and buyers rate brokers here on six parameters &mdash; and your listing may already be waiting for you. Claim it to take ownership of your page.")
           + freeNote,
      card: "",
      ctaUrl: `${SITE}/claim.html`, ctaText: "Find and claim your listing",
      stepsTitle: "How it works",
      steps: ["Click <strong>Find and claim your listing</strong> and search for your name or firm.",
              "Claim it while signed in with your <strong>firm email</strong> (for example you@yourfirm.com) and you&rsquo;re verified instantly. Other emails are reviewed by a person within two business days.",
              "Not listed yet? Just reply to this email with your name, firm and city &mdash; listing is always free."],
      box: `<strong style="color:${NAVY};">Once verified you can</strong> correct your details, add a bio and listings, show the &#10003; Verified mark, and get a monthly report of how clients rate you. Claiming never changes reviews or scores &mdash; that&rsquo;s what makes the mark worth having.`,
    });
    return new Response(await sendEmail(email, "Welcome to The Broker Index — claim your listing", html));
  } catch (e) {
    return new Response(`error: ${e}`, { status: 200 });
  }
});
