export function json(data, status = 200, extra = {}) {
  return new Response(JSON.stringify(data), { status, headers: { 'content-type': 'application/json; charset=utf-8', 'cache-control': 'no-store', ...extra } });
}
export async function body(req) {
  if (req.method === 'GET') return Object.fromEntries(new URL(req.url).searchParams);
  try { return await req.json(); } catch { return {}; }
}
export function clampStr(s, n) { return String(s || '').slice(0, n); }
