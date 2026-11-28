// Grounded chat: answers only from retrieved archive entries (the current matches + a fresh search on the question).
import { json, body, clampStr } from './lib/http.mjs';
import { generate, MODELS, llmStatus } from './lib/gemini.mjs';
import { searchText } from './lib/rank.mjs';
import { load, publicEntry } from './lib/index.mjs';
import { profileText } from './lib/profile.mjs';
const SCHEMA = { type: 'OBJECT', properties: { answer: { type: 'STRING' }, cited_ids: { type: 'ARRAY', items: { type: 'STRING' } } }, required: ['answer', 'cited_ids'] };
export default async (req) => {
  const b = await body(req);
  const msgs = (Array.isArray(b.messages) ? b.messages : []).slice(-8).map(m => ({ role: m.role === 'assistant' ? 'model' : 'user', text: clampStr(m.text, 2000) }));
  const last = msgs.filter(m => m.role === 'user').pop();
  if (!last) return json({ error: 'message required' }, 400);
  try {
    const S = load();
    const fresh = searchText(last.text + (b.profile ? ' ' + clampStr(b.profile.one_liner, 300) + ' ' + (b.profile.keywords || []).slice(0, 5).join(' ') : ''), { k: 10 });
    const ctxIds = [...new Set([...(Array.isArray(b.ids) ? b.ids.slice(0, 10) : []), ...fresh.map(f => f.id)])].filter(id => S.byId.has(id)).slice(0, 18);
    const ents = ctxIds.map(id => S.entries[S.byId.get(id)]);
    const ctx = ents.map(e => `[${e.id}] ${e.t} (${e.k}, ${e.v}${e.y ? ', ' + e.y : ''}, ${e.o}): ${e.s} ${e.w} Lessons: ${(e.l || []).join(' / ')}`).join('\n');
    if (!llmStatus().available) return json(fallback(fresh, S));
    const sys = `You are the advisor inside "What does this remind you of?". Answer the user's question about their business, campaign or brief using ONLY the archive entries below as evidence, citing them inline like [e12]. If the archive doesn't cover something, say so briefly and give your best general reasoning, clearly labeled as such. Be concrete and practical; 120-220 words; use short paragraphs or bullets. Not legal or financial advice.\n${b.profile ? 'USER ORGANIZATION:\n' + profileText(b.profile) + '\n' : ''}ARCHIVE ENTRIES:\n${ctx}`;
    let r;
    try { r = await generate({ model: MODELS.fast, system: sys, schema: SCHEMA, prompt: msgs.map(m => ({ role: m.role, parts: [{ text: m.text }] })), timeoutMs: 20000, temperature: 0.4 }); } catch (e) { return json(fallback(fresh, S)); }
    const valid = new Set(ctxIds);
    const cited = (r.data.cited_ids || []).filter(id => valid.has(id));
    const inline = [...String(r.data.answer).matchAll(/\[(e[0-9a-f]{8})\]/g)].map(m => m[1]).filter(id => valid.has(id));
    const refs = Object.fromEntries([...new Set([...cited, ...inline])].map(id => { const e = S.entries[S.byId.get(id)]; return [id, { title: e.t, kind: e.k, sources: e.src }]; }));
    return json({ answer: r.data.answer, refs });
  } catch (e) { return json({ error: e.message || String(e) }, 500); }
};
function fallback(fresh, S) {
  const top = fresh.filter(e => (e.lessons || []).length).slice(0, 5);
  const answer = top.length ? 'The AI advisor is offline right now, so here are the closest cases in the archive and their lessons:\n\n' + top.map(e => `- **${e.title}**: ${e.lessons[0]} [${e.id}]`).join('\n')
    : 'The AI advisor is offline right now and the archive has no close match for that question. Try rephrasing with more specifics.';
  const refs = Object.fromEntries(top.map(e => [e.id, { title: e.title, kind: e.kind, sources: e.sources }]));
  return { answer, refs, mode: 'heuristic' };
}
export const config = { path: '/api/chat' };
