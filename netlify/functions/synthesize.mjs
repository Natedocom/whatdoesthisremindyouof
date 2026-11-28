import { json, body } from './lib/http.mjs';
import { synthesize } from './lib/synth.mjs';
export default async (req) => {
  const b = await body(req);
  if (!b.profile || !Array.isArray(b.ids)) return json({ error: 'profile and ids required' }, 400);
  try {
    const t0 = Date.now();
    const r = await synthesize({ profile: b.profile, ids: b.ids.map(String).slice(0, 26), part: ['a', 'b'].includes(b.part) ? b.part : 'all' });
    return json({ ...r, ms: Date.now() - t0 });
  } catch (e) { return json({ error: e.message || String(e) }, e.status || 500); }
};
export const config = { path: '/api/synthesize' };
