import { json, body } from './lib/http.mjs';
import { retrieve } from './lib/rank.mjs';
import { load } from './lib/index.mjs';
export default async (req) => {
  const b = await body(req);
  const p = b.profile;
  if (!p || !p.one_liner) return json({ error: 'profile required' }, 400);
  try {
    const t0 = Date.now();
    const S = load();
    const results = retrieve(p, { mode: ['business', 'politics', 'advertising'].includes(b.mode) ? b.mode : 'all', k: 40 });
    return json({ results, corpus_size: S.N, ms: Date.now() - t0 });
  } catch (e) { return json({ error: e.message || String(e) }, 500); }
};
export const config = { path: '/api/match' };
