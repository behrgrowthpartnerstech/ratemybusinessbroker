// ===== unsubscribe =====
// Marks an address as unsubscribed from optional emails (welcome, review alerts).
// Called two ways, both POST with ?t=<token>:
//   1. unsubscribe.html on the site (fetch, CORS)
//   2. Gmail / Apple Mail one-click unsubscribe (List-Unsubscribe-Post header)
// Deploy with "Verify JWT" OFF: mail apps send no auth header. The token is a
// random UUID from public.email_prefs, so it can only unsubscribe its own address.
const CORS = {
  "Access-Control-Allow-Origin": "https://ratemybusinessbroker.com",
  "Access-Control-Allow-Methods": "POST, OPTIONS",
  "Access-Control-Allow-Headers": "content-type",
};
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

Deno.serve(async (req) => {
  if (req.method === "OPTIONS") return new Response(null, { headers: CORS });
  if (req.method !== "POST") return Response.json({ ok: false, error: "use POST" }, { status: 405, headers: CORS });
  const t = new URL(req.url).searchParams.get("t") || "";
  if (!UUID.test(t)) return Response.json({ ok: false, error: "bad link" }, { status: 400, headers: CORS });

  const supaUrl = Deno.env.get("SUPABASE_URL")!;
  const sk = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!;
  const r = await fetch(`${supaUrl}/rest/v1/email_prefs?token=eq.${t}&unsubscribed_at=is.null&select=email`, {
    method: "PATCH",
    headers: { apikey: sk, Authorization: `Bearer ${sk}`, "Content-Type": "application/json", Prefer: "return=representation" },
    body: JSON.stringify({ unsubscribed_at: new Date().toISOString() }),
  });
  if (!r.ok) return Response.json({ ok: false, error: "server error" }, { status: 500, headers: CORS });
  // Already unsubscribed or unknown token: still report success (nothing more to do).
  return Response.json({ ok: true }, { headers: CORS });
});
