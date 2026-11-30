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
function plainName(name: string) {
  return (name || "").replace(/\s*[‘'"“][A-Za-z.\-]+[’'"”]\s*/, " ").replace(/\s+/g, " ").trim();
}
function initials(name: string) {
  const f = firstName(name), l = lastName(name);
  return ((f[0] || "") + (l[0] || "")).toUpperCase() || "B";
}

function avatar(b: any) {
  const photo = String(b.photo || "");
  if (/^https:\/\//.test(photo)) {
    // alt text shows the initials if the email app blocks images
    return `<img src="${esc(photo)}" width="64" height="64" alt="${esc(initials(b.name))}" style="display:block;width:64px;height:64px;border-radius:32px;object-fit:cover;background:${NAVY};color:${GOLD};font-family:Georgia,serif;font-size:21px;font-weight:bold;text-align:center;line-height:64px;border:0;">`;
  }
  return `<table role="presentation" cellpadding="0" cellspacing="0"><tr><td style="background:${NAVY};border-radius:32px;width:64px;height:64px;text-align:center;font-size:22px;font-weight:bold;color:${GOLD};">${esc(initials(b.name))}</td></tr></table>`;
}
function profileCard(b: any, pill: string, stats: string, showLink = true) {
  const loc = [b.city, b.state].filter((x: string) => x && x !== "—").map(esc).join(", ");
  const chips = String(b.specialty || "").split("|").map((s: string) => s.trim()).filter((s: string) => s && s !== "—").slice(0, 6)
    .map((s: string) => `<span style="background:${CREAM};color:${NAVY};border-radius:20px;padding:4px 10px;margin-right:4px;white-space:nowrap;">${esc(s)}</span>`).join(" ");
  return `
  <tr><td style="padding:10px 32px 4px;">
    <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#ffffff;border:1px solid #e4dccb;border-radius:12px;">
      <tr><td style="padding:20px 22px 16px;">
        <table role="presentation" cellpadding="0" cellspacing="0" width="100%"><tr>
          <td width="64" valign="top">${avatar(b)}</td>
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
  ${showLink ? `<tr><td style="padding:6px 32px 0;${SANS}font-size:13px;">
    <a href="${SITE}/broker-${esc(b.slug)}.html" style="color:${NAVY};">See your page &rarr;</a>
  </td></tr>` : ""}`;
}

const PILL_UNCLAIMED = `<span style="background:#fbf1d6;color:#8a6510;border-radius:20px;padding:3px 10px;font-weight:bold;font-size:12px;">Not yet claimed</span>`;
const PILL_REVIEW = `<span style="background:#fbf1d6;color:#8a6510;border-radius:20px;padding:3px 10px;font-weight:bold;font-size:12px;">Claim under review</span>`;
const PILL_VERIFIED = `<span style="background:#e3f1e6;color:#1f6b35;border-radius:20px;padding:3px 10px;font-weight:bold;font-size:12px;">&#10003; Verified</span>`;

const STATE_NAMES: Record<string, string> = {AL:"Alabama",AK:"Alaska",AZ:"Arizona",AR:"Arkansas",CA:"California",CO:"Colorado",CT:"Connecticut",DE:"Delaware",DC:"Washington, D.C.",FL:"Florida",GA:"Georgia",HI:"Hawaii",ID:"Idaho",IL:"Illinois",IN:"Indiana",IA:"Iowa",KS:"Kansas",KY:"Kentucky",LA:"Louisiana",ME:"Maine",MD:"Maryland",MA:"Massachusetts",MI:"Michigan",MN:"Minnesota",MS:"Mississippi",MO:"Missouri",MT:"Montana",NE:"Nebraska",NV:"Nevada",NH:"New Hampshire",NJ:"New Jersey",NM:"New Mexico",NY:"New York",NC:"North Carolina",ND:"North Dakota",OH:"Ohio",OK:"Oklahoma",OR:"Oregon",PA:"Pennsylvania",RI:"Rhode Island",SC:"South Carolina",SD:"South Dakota",TN:"Tennessee",TX:"Texas",UT:"Utah",VT:"Vermont",VA:"Virginia",WA:"Washington",WV:"West Virginia",WI:"Wisconsin",WY:"Wyoming"};
function statsLine(reviews: number, stateCount: number, state: string) {
  const r = reviews > 0 ? `${reviews} published review${reviews === 1 ? "" : "s"}` : "No reviews yet";
  return stateCount > 0 && state ? `${r} &middot; 1 of ${stateCount} ${esc(STATE_NAMES[state] || state)} brokers` : r;
}

function emailShell(o: { headline: string; intro: string; card: string; ctaUrl: string; ctaText: string; steps?: string[]; stepsTitle?: string; box: string; signoff?: string; }) {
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
    <p style="margin:18px 0 0;font-size:13px;line-height:1.6;${SANS}color:#7a7260;">${o.signoff || "Questions? Just reply to this email."}</p>
  </td></tr>
  <tr><td style="background:${NAVY};padding:16px 32px;color:#8fa0b5;${SANS}font-size:12px;">
    The Broker Index &middot; <a href="${SITE}" style="color:${GOLD};text-decoration:none;">ratemybusinessbroker.com</a> &middot; Independent ratings of M&amp;A business brokers<!--UNSUB-->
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

// opts.optional = welcome / notification emails (not about something the
// recipient just did). Those honor the unsubscribe list and carry an
// unsubscribe link + one-click List-Unsubscribe headers.
async function sendEmail(to: string, subject: string, html: string, opts: { optional?: boolean } = {}) {
  const key = Deno.env.get("RESEND_API_KEY");
  if (!key) return "RESEND_API_KEY not set; email skipped";
  const from = Deno.env.get("FROM_EMAIL") || "The Broker Index <hello@ratemybusinessbroker.com>";
  const notify = Deno.env.get("NOTIFY_EMAIL");
  let headers: Record<string, string> | undefined;
  if (opts.optional) {
    const supaUrl = Deno.env.get("SUPABASE_URL")!;
    const sk = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!;
    const pr = await fetch(`${supaUrl}/rest/v1/email_prefs?on_conflict=email&select=token,unsubscribed_at`, {
      method: "POST",
      headers: { apikey: sk, Authorization: `Bearer ${sk}`, "Content-Type": "application/json",
                 Prefer: "resolution=merge-duplicates,return=representation" },
      body: JSON.stringify({ email: to.toLowerCase() }),
    });
    if (!pr.ok) return `email_prefs error: ${await pr.text()}`;
    const pref = (await pr.json())?.[0];
    if (!pref?.token) return "email_prefs: no token; email skipped";
    if (pref.unsubscribed_at) return "skipped: recipient unsubscribed";
    const pageUrl = `${SITE}/unsubscribe.html?t=${pref.token}`;
    html = html.replace("<!--UNSUB-->",
      `<br><br>Don&rsquo;t want these emails? <a href="${pageUrl}" style="color:#8fa0b5;">Unsubscribe</a>`);
    headers = {
      "List-Unsubscribe": `<${supaUrl}/functions/v1/unsubscribe?t=${pref.token}>, <mailto:hello@ratemybusinessbroker.com?subject=unsubscribe>`,
      "List-Unsubscribe-Post": "List-Unsubscribe=One-Click",
    };
  }
  html = html.replace("<!--UNSUB-->", "");
  const r = await fetch("https://api.resend.com/emails", {
    method: "POST",
    headers: { Authorization: `Bearer ${key}`, "Content-Type": "application/json" },
    body: JSON.stringify({ from, to: [to], ...(notify && notify !== to ? { bcc: [notify] } : {}),
      reply_to: "hello@ratemybusinessbroker.com", subject, html, ...(headers ? { headers } : {}) }),
  });
  return r.ok ? "sent" : `resend error: ${await r.text()}`;
}
// ---- end shared ----

// ===== claim-received v2 =====
// Database Webhook on INSERT into public.broker_claims. Re-reads the claim (the
// auto-approve trigger may already have approved it) and sends either the
// "you're verified" or the "claim under review" email, with the profile card.
const METHOD_NEXT: Record<string, string> = {
  email:    "Your email doesn&rsquo;t match your firm&rsquo;s website, so we&rsquo;ll check it by hand. If you have a work email, sign in with that and claim again to be verified right away.",
  linkedin: "Send us a quick message from your LinkedIn profile so we can match it to this claim.",
  phone:    "We&rsquo;ll call the number on your firm&rsquo;s website and ask for you.",
  other:    "We&rsquo;ll review what you sent and reach out if we need anything else.",
};

Deno.serve(async (req) => {
  try {
    const payload = await req.json();
    const rec = payload?.record;
    if (payload?.type !== "INSERT" || !rec?.broker_id || !rec?.work_email) return new Response("ignored");

    const supaUrl = Deno.env.get("SUPABASE_URL")!;
    const sk = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!;
    const hdr = { apikey: sk, Authorization: `Bearer ${sk}` };

    const claim = (await (await fetch(`${supaUrl}/rest/v1/broker_claims?id=eq.${rec.id}&select=status,method,work_email`, { headers: hdr })).json())?.[0] || rec;
    const b = (await (await fetch(`${supaUrl}/rest/v1/brokers?id=eq.${rec.broker_id}&select=slug,name,firm,city,state,specialty,photo`, { headers: hdr })).json())?.[0];
    if (!b) return new Response("broker not found; email skipped");

    const reviews = await countOf(`${supaUrl}/rest/v1/reviews?broker_id=eq.${rec.broker_id}&status=eq.published&select=id`, hdr);
    const stateCount = b.state ? await countOf(`${supaUrl}/rest/v1/brokers?state=eq.${encodeURIComponent(b.state)}&select=id`, hdr) : 0;
    const first = esc(firstName(b.name));
    const name = esc(b.name);
    const approved = claim.status === "approved";

    const firmBit = b.firm ? ` at ${esc(String(b.firm).replace(/\.+$/, ""))}` : "";
    const html = approved
      ? emailShell({
          headline: `You&rsquo;re verified, ${first}`,
          intro: para(`Your page now has a Verified badge. Your work email matched your firm&rsquo;s website, so we approved it right away.`, 6),
          card: profileCard(b, PILL_VERIFIED, statsLine(reviews, stateCount, b.state)),
          ctaUrl: `${SITE}/broker-dashboard.html`, ctaText: "Manage your page",
          stepsTitle: "Next steps",
          steps: ["Check your details and add a short bio.",
                  "Post up to five active listings.",
                  "Share your page with past clients and ask them for a review."],
          box: `We&rsquo;ll send you a monthly summary of your ratings. Reviews always stay exactly as clients wrote them.`,
        })
      : emailShell({
          headline: `Claim received, ${first}`,
          intro: para(`We&rsquo;re checking that you&rsquo;re ${esc(plainName(b.name))}${firmBit}. You&rsquo;ll hear back within two business days.`)
               + para(METHOD_NEXT[claim.method] || METHOD_NEXT.other, 6),
          card: profileCard(b, PILL_REVIEW, statsLine(reviews, stateCount, b.state), false),
          ctaUrl: `${SITE}/broker-${b.slug}.html`, ctaText: "View your page",
          box: `After you&rsquo;re verified, you can fix your details, add a bio and post listings. Your page also gets a Verified badge, and we&rsquo;ll send you a monthly summary of your ratings. Reviews always stay exactly as clients wrote them.`,
          signoff: "Didn&rsquo;t make this claim? Reply to this email and we&rsquo;ll cancel it.",
        });

    const subject = approved
      ? `You're verified on The Broker Index, ${firstName(b.name)}`
      : `We got your claim for ${plainName(b.name)}'s profile`;
    return new Response(await sendEmail(claim.work_email || rec.work_email, subject, html));
  } catch (e) {
    return new Response(`error: ${e}`, { status: 200 });
  }
});
