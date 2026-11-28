import { json, body, clampStr } from './lib/http.mjs';
import { buildProfile } from './lib/profile.mjs';
export default async (req) => {
  if (req.method === 'OPTIONS') return new Response(null, { status: 204 });
  const b = await body(req);
  try {
    const r = await buildProfile({ url: clampStr(b.url, 500).trim(), description: clampStr(b.description, 2000).trim(), mode: clampStr(b.mode, 20) });
    return json(r);
  } catch (e) { return json({ error: e.message || String(e), detail: e.detail || null }, e.status || 500); }
};
export const config = { path: '/api/analyze' };
