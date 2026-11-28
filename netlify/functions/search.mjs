import { json, body, clampStr } from './lib/http.mjs';
import { searchText } from './lib/rank.mjs';
import { load } from './lib/index.mjs';
import { llmStatus } from './lib/gemini.mjs';
export default async (req) => {
  const b = await body(req);
  const q = clampStr(b.q, 300).trim();
  const S = load();
  if (!q) return json({ corpus_size: S.N, meta: S.meta, llm: llmStatus() });
  try {
    return json({ results: searchText(q, { mode: ['business', 'politics', 'advertising'].includes(b.mode) ? b.mode : 'all', k: Math.min(60, +b.k || 30) }), corpus_size: S.N });
  } catch (e) { return json({ error: e.message || String(e) }, 500); }
};
export const config = { path: '/api/search' };
