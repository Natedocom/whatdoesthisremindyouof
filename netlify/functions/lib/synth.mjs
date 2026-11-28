// Stage 5 of the insight algorithm: LLM re-rank + grounded synthesis. The model may only cite entries we retrieved.
import { generate, MODELS, llmStatus } from './gemini.mjs';
import { heuristicSynth } from './heuristic.mjs';
import { load, publicEntry } from './index.mjs';
import { profileText } from './profile.mjs';

const IDS = { type: 'ARRAY', items: { type: 'STRING' } };
const SCHEMA_A = { type: 'OBJECT', properties: {
  headline: { type: 'STRING' },
  analogues: { type: 'ARRAY', items: { type: 'OBJECT', properties: { id: { type: 'STRING' }, why_similar: { type: 'STRING' }, why_different: { type: 'STRING' }, takeaway: { type: 'STRING' }, applicability: { type: 'INTEGER' } }, required: ['id', 'why_similar', 'why_different', 'takeaway', 'applicability'] } },
  risks: { type: 'ARRAY', items: { type: 'OBJECT', properties: { risk: { type: 'STRING' }, history: { type: 'STRING' }, warning_sign: { type: 'STRING' }, mitigation: { type: 'STRING' }, evidence_ids: IDS }, required: ['risk', 'history', 'warning_sign', 'mitigation', 'evidence_ids'] } } },
  required: ['headline', 'analogues', 'risks'] };
const SCHEMA_B = { type: 'OBJECT', properties: {
  insights: { type: 'ARRAY', items: { type: 'OBJECT', properties: { insight: { type: 'STRING' }, why_it_applies: { type: 'STRING' }, action: { type: 'STRING' }, applicability: { type: 'INTEGER' }, evidence_ids: IDS }, required: ['insight', 'why_it_applies', 'action', 'applicability', 'evidence_ids'] } },
  playbook: { type: 'ARRAY', items: { type: 'OBJECT', properties: { when: { type: 'STRING', enum: ['This week', 'Next 30 days', 'Next 90 days', 'This year'] }, step: { type: 'STRING' }, detail: { type: 'STRING' }, evidence_ids: IDS }, required: ['when', 'step', 'detail', 'evidence_ids'] } },
  reading: { type: 'ARRAY', items: { type: 'OBJECT', properties: { id: { type: 'STRING' }, why: { type: 'STRING' } }, required: ['id', 'why'] } } },
  required: ['insights', 'playbook', 'reading'] };

const SYS = `You are the synthesis stage of "What does this remind you of?". You receive a profile of an organization and a numbered set of RETRIEVED ENTRIES from a historical archive (companies, campaigns, ads, essays, books, podcasts).
Rules:
- Use ONLY the retrieved entries as evidence. Cite them by their exact id (e.g. "e123"). Never invent companies, numbers, quotes or links.
- Be specific to THIS organization: name its offer, customer and channel when explaining relevance. No generic platitudes.
- Prefer entries whose model, customer, channel or challenge truly match; skip weak matches even if they are famous.
- Mix outcomes: show what worked and what failed.
- Plain, direct English. Short sentences.`;

function card(e) {
  return `[${e.id}] ${e.t} | ${e.k}${e.k === 'podcast' && e.show ? ' (' + e.show + ')' : ''} | ${e.v}${e.y ? ' | ' + e.y : ''} | outcome: ${e.o}\nSummary: ${e.s}\nStory: ${e.w}\nLessons: ${(e.l || []).join(' / ')}${e.c ? '\nContrarian: ' + e.c : ''}`;
}
export async function synthesize({ profile, ids, part = 'all' }) {
  if (!llmStatus().available) return heuristicSynth({ profile, ids, part });
  try { return await synthesizeLLM({ profile, ids, part }); } catch (e) { const h = heuristicSynth({ profile, ids, part }); h.llm_error = String(e.message || e).slice(0, 160); return h; }
}
async function synthesizeLLM({ profile, ids, part }) {
  const S = load();
  const ents = ids.map(id => S.byId.get(id)).filter(i => i != null).map(i => S.entries[i]).slice(0, 26);
  if (!ents.length) throw Object.assign(new Error('no entries'), { status: 400 });
  const ctx = `ORGANIZATION PROFILE\n${profileText(profile)}\n\nRETRIEVED ENTRIES (ranked by our retrieval score)\n${ents.map(card).join('\n\n')}`;
  const valid = new Set(ents.map(e => e.id));
  const jobs = [];
  if (part === 'all' || part === 'a') jobs.push(generate({ model: MODELS.fast, system: SYS, schema: SCHEMA_A, timeoutMs: 22000, temperature: 0.3,
    prompt: ctx + `\n\nTASK A: 1) headline: one sentence "This reminds us of …" naming the 2-3 closest analogues. 2) analogues: pick the 7 most instructive entries (companies, campaigns, ads or case studies — not books/podcasts) with why_similar, why_different, takeaway and applicability 0-100 for this organization, ordered best first. 3) risks: the 4-5 biggest risks history warns about for this organization, each with what happened in the cited entries, an early warning sign, and a mitigation.` }).then(r => ({ a: r.data })));
  if (part === 'all' || part === 'b') jobs.push(generate({ model: MODELS.fast, system: SYS, schema: SCHEMA_B, timeoutMs: 22000, temperature: 0.3,
    prompt: ctx + `\n\nTASK B: 1) insights: the 7 most applicable insights for this organization, each with why it applies here, one concrete action, applicability 0-100 and 1-3 evidence_ids. 2) playbook: 7 concrete next steps ordered by time (This week / Next 30 days / Next 90 days / This year), each grounded in evidence_ids. 3) reading: 6 entries to read or listen to next, preferring books, podcasts, essays and articles, with why.` }).then(r => ({ b: r.data })));
  const res = Object.assign({}, ...(await Promise.all(jobs)));
  const out = { mode: 'gemini' };
  const fixIds = (a) => (a || []).filter(x => valid.has(x)).slice(0, 4);
  const score = new Map(ids.map((id, n) => [id, 1 - n / Math.max(ids.length, 1)]));
  if (res.a) {
    out.headline = res.a.headline;
    out.analogues = (res.a.analogues || []).filter(a => valid.has(a.id)).map(a => ({ ...a, entry: publicEntry(S.entries[S.byId.get(a.id)]) }));
    out.risks = (res.a.risks || []).map(r => ({ ...r, evidence_ids: fixIds(r.evidence_ids) }));
  }
  if (res.b) {
    // Final insight rank = 70% model-judged applicability + 30% retrieval strength of its evidence.
    out.insights = (res.b.insights || []).map(x => {
      const ev = fixIds(x.evidence_ids); const strength = ev.length ? ev.reduce((s, id) => s + (score.get(id) || 0), 0) / ev.length : 0;
      return { ...x, evidence_ids: ev, rank_score: +(0.7 * Math.min(100, x.applicability || 0) / 100 + 0.3 * strength).toFixed(3) };
    }).filter(x => x.evidence_ids.length).sort((p, q) => q.rank_score - p.rank_score);
    out.playbook = (res.b.playbook || []).map(p => ({ ...p, evidence_ids: fixIds(p.evidence_ids) }));
    out.reading = (res.b.reading || []).filter(r => valid.has(r.id)).map(r => ({ ...r, entry: publicEntry(S.entries[S.byId.get(r.id)]) }));
  }
  const cited = new Set([...(out.analogues || []).map(a => a.id), ...(out.risks || []).flatMap(r => r.evidence_ids), ...(out.insights || []).flatMap(r => r.evidence_ids), ...(out.playbook || []).flatMap(r => r.evidence_ids), ...(out.reading || []).map(r => r.id)]);
  out.refs = Object.fromEntries([...cited].map(id => { const e = S.entries[S.byId.get(id)]; return [id, { title: e.t, kind: e.k, sources: e.src }]; }));
  return out;
}
