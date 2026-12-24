// The insight algorithm, stages 2-4: hybrid retrieval -> scoring -> diversified selection.
// Documented in INSIGHT-ALGORITHM.md. Every number here is a tunable weight.
import { load, bm25, dots, docSim, tokenize, publicEntry, centroid } from './index.mjs';

export const WEIGHTS = { sem: 0.40, facet: 0.22, lex: 0.12, transfer: 0.08, quality: 0.08, vertical: 0.06, recency: 0.04 };
const FACETS = { ind: 0.30, bm: 0.24, ch: 0.20, gtm: 0.16, st: 0.10 };
const PFIELD = { ind: 'industries', bm: 'business_models', ch: 'challenges', gtm: 'gtm', st: 'stages' };
export const QUALITY = { wikipedia: 0.75, book: 0.85, fec: 0.9, podcast: 0.6, 'article:pg': 0.9, 'article:firstround': 0.85, 'article:nfx': 0.85, 'article:a16z': 0.8, 'article:yc': 0.85,
  'article:effie': 0.85, 'article:dandad': 0.8, 'article:twg': 0.72, 'article:wwp': 0.78, 'article:ami': 0.72, 'article:tubefilter': 0.62, 'article:passionfruit': 0.62, 'article:digiday': 0.65,
  'article:cande': 0.72, 'archive:lrc': 0.8, 'archive:adcouncil': 0.8, 'archive:duke_adviews': 0.72, 'archive:loc': 0.68, 'article:tfc': 0.8, exa: 0.65 };
const FAST = new Set(['creator economy', 'social media', 'AI & machine learning', 'crypto & web3', 'advertising & marketing services', 'political campaigns']);

function facetScore(S, profile, e) {
  let num = 0, den = 0; const hits = [];
  for (const [f, w] of Object.entries(FACETS)) {
    const P = profile[PFIELD[f]] || []; if (!P.length) continue;
    den += w; const D = new Set(e[f] || []); if (!D.size) continue;
    let s = 0, norm = 0;
    for (const t of P) { const idf = Math.log(1 + S.N / (1 + (S.tagDf[f + ':' + t] || 0))); norm += idf; if (D.has(t)) { s += idf; hits.push(t); } }
    num += w * (norm ? s / norm : 0) * Math.min(1, 1.6 / Math.sqrt(D.size));
  }
  return { score: den ? Math.min(1, (num / den) * 1.6) : 0, hits };
}

// Stage 2: hybrid retrieval. Lexical BM25 over the profile's keywords + analogue queries, then two rounds of
// pseudo-relevance feedback in embedding space (centroid of the best lexical hits), so semantically similar
// cases surface even when they share no words with the site.
export function queryText(profile, context = '') {
  return [...(profile.keywords || []), ...(profile.keywords || []), ...(profile.analog_queries || []), profile.one_liner || '', profile.offer || '', profile.customer || '', ...(profile.industries || []), ...(profile.business_models || []), context.slice(0, 1500)].join(' ');
}
export function semantic(S, qtext, allowedFn) {
  const lex = bm25(S, tokenize(qtext));
  const ord = [...Array(S.N).keys()].filter(i => lex[i] > 0 && allowedFn(S.entries[i])).sort((x, y) => lex[y] - lex[x]);
  const seeds = ord.slice(0, 20); const lmax = seeds.length ? lex[seeds[0]] : 1;
  if (!seeds.length) return { lex, sem: new Float32Array(S.N) };
  let c = centroid(S, seeds, seeds.map(i => Math.pow(lex[i] / lmax, 2)));
  let d1 = dots(S, c);
  // round 2: re-seed with the blend of dense + lexical
  let dmax = -1, dmin = 1; for (let i = 0; i < S.N; i++) { if (d1[i] > dmax) dmax = d1[i]; if (d1[i] < dmin) dmin = d1[i]; }
  const B = new Float32Array(S.N); for (let i = 0; i < S.N; i++) B[i] = 0.6 * (d1[i] - dmin) / Math.max(1e-6, dmax - dmin) + 0.4 * lex[i] / lmax;
  const seeds2 = [...Array(S.N).keys()].filter(i => allowedFn(S.entries[i])).sort((x, y) => B[y] - B[x]).slice(0, 12);
  c = centroid(S, seeds2, seeds2.map(i => B[i]));
  return { lex, sem: dots(S, c) };
}
export function retrieve(profile, { mode = 'all', k = 40, exclude = [], context = '' } = {}) {
  const S = load();
  const N = S.N;
  const allowed0 = (e) => mode === 'all' || e.v === mode || (mode === 'business' && e.vc);
  const { lex, sem } = semantic(S, queryText(profile, context), allowed0);
  const excl = new Set(exclude);
  const allowed = (e) => !excl.has(e.id) && (mode === 'all' || e.v === mode || (mode === 'business' && e.vc));
  const idx = [...Array(N).keys()].filter(i => allowed(S.entries[i]));
  const topSem = idx.slice().sort((x, y) => sem[y] - sem[x]).slice(0, 450);
  const topLex = idx.slice().sort((x, y) => lex[y] - lex[x]).slice(0, 150).filter(i => lex[i] > 0);
  const cand = [...new Set([...topSem, ...topLex])];
  let smax = -1, smin = 1, lmax = 1e-9;
  for (const i of cand) { smax = Math.max(smax, sem[i]); smin = Math.min(smin, sem[i]); lmax = Math.max(lmax, lex[i]); }
  const fast = (profile.industries || []).some(x => FAST.has(x));
  // --- Stage 3: scoring layer
  // open ad-archive entries are scored even when they fall outside the semantic/lexical candidate pool,
  // so the archive slot below can pick the most relevant one
  const isArchIdx = (i) => String(S.entries[i].sty || '').startsWith('archive:');
  const archExtra = idx.filter(i => isArchIdx(i) && !cand.includes(i));
  const scoredAll = [...cand, ...archExtra].map(i => {
    const e = S.entries[i];
    const semN = (sem[i] - smin) / Math.max(1e-6, smax - smin);
    const fs = facetScore(S, profile, e);
    const lexN = lex[i] / lmax;
    const transfer = Math.max(0, ((e.tr || 3) - 1) / 4);
    const quality = QUALITY[e.sty] ?? 0.65;
    const vertical = e.v === profile.vertical ? 1 : (profile.is_vc && e.vc ? 1 : 0.35);
    const recency = fast && e.y >= 2014 ? 1 : (e.y >= 2005 ? 0.5 : 0.2);
    let score = WEIGHTS.sem * semN + WEIGHTS.facet * fs.score + WEIGHTS.lex * lexN + WEIGHTS.transfer * transfer + WEIGHTS.quality * quality + WEIGHTS.vertical * vertical + WEIGHTS.recency * recency;
    if (e.k === 'person') score -= 0.04;
    if (e.x) score -= 0.025; // extractive (no derived lessons yet)
    if (e.k === 'concept' && fs.score < 0.2) score -= 0.02;
    return { i, score, parts: { sem: +semN.toFixed(3), cos: +sem[i].toFixed(3), facet: +fs.score.toFixed(3), lex: +lexN.toFixed(3), transfer, quality, vertical, recency }, hits: fs.hits };
  }).sort((x, y) => y.score - x.score);
  const scored = scoredAll.filter(x => !archExtra.includes(x.i)).slice(0, 220);
  // --- Stage 4: diversified selection (MMR + group caps + outcome/format slots)
  const picked = []; const groupCount = {}; const lambda = 0.78;
  const groupOf = (e) => e.show ? 'show:' + e.show : (e.sty || 'x');
  const pool = scored.slice();
  while (picked.length < k && pool.length) {
    let best = -1, bestVal = -1e9;
    for (let c = 0; c < pool.length; c++) {
      const it = pool[c]; const e = S.entries[it.i];
      const g = groupOf(e); const cap = e.show ? 2 : (e.sty === 'wikipedia' ? 99 : e.sty === 'fec' ? 2 : 4);
      if ((groupCount[g] || 0) >= cap && picked.length < 24) continue;
      let maxSim = 0; for (const pk of picked) { const s = docSim(S, it.i, pk.i); if (s > maxSim) maxSim = s; }
      const val = lambda * it.score - (1 - lambda) * maxSim * 0.6;
      if (val > bestVal) { bestVal = val; best = c; }
    }
    if (best < 0) break;
    const it = pool.splice(best, 1)[0]; picked.push(it); const g = groupOf(S.entries[it.i]); groupCount[g] = (groupCount[g] || 0) + 1;
  }
  // slot guarantees inside the top 14: a success, a failure, a contrarian lesson, a book, a podcast, an essay/article
  const TOP = 14;
  const need = [
    ['failure', e => e.o === 'failure' || e.o === 'mixed'], ['success', e => e.o === 'success'], ['contrarian', e => (e.c || '').length > 20],
    ['book', e => e.k === 'book'], ['podcast', e => e.k === 'podcast'], ['essay', e => /^article:/.test(e.sty || '')],
  ];
  for (const [label, fn] of need) {
    if (picked.slice(0, TOP).some(it => fn(S.entries[it.i]))) continue;
    const j = picked.findIndex((it, n) => n >= TOP && fn(S.entries[it.i]));
    let it = j >= 0 ? picked.splice(j, 1)[0] : scored.find(s => fn(S.entries[s.i]) && !picked.includes(s));
    if (!it) continue;
    it.slot = label; picked.splice(Math.min(TOP - 1, picked.length), 0, it);
  }
  // case guarantee: at least 7 real organisations / campaigns / ads in the top 24 (the analogue pool)
  const CASEK = new Set(['company', 'case_study', 'ad_campaign', 'campaign', 'election', 'ballot', 'agency', 'vc_firm']);
  const isCase = (it) => CASEK.has(S.entries[it.i].k);
  let nCase = picked.slice(0, 24).filter(isCase).length;
  const extra = scored.filter(s => isCase(s) && !picked.slice(0, 24).includes(s));
  while (nCase < 7 && extra.length) {
    const it = extra.shift(); const j = picked.indexOf(it); if (j >= 0) picked.splice(j, 1);
    it.slot = it.slot || 'case'; picked.splice(Math.min(14 + nCase, picked.length), 0, it); nCase++;
  }
  // archive slot: surface up to 2 open ad-archive entries (Library of Congress, Duke AdViews, Living Room
  // Candidate, Ad Council) in the top 24 when they fit the profile's vertical or share a specific industry tag.
  const ARCH_GENERIC = new Set(['advertising & marketing services', 'political campaigns', 'advocacy & nonprofits']);
  const isArch = (it) => isArchIdx(it.i);
  const pInd = new Set((profile.industries || []).filter(x => !ARCH_GENERIC.has(x)));
  const archFits = (it) => { const e = S.entries[it.i];
    if (e.v === profile.vertical) return true;
    if (profile.vertical === 'business' && e.v === 'advertising') return (e.ind || []).some(x => pInd.has(x));
    return false; };
  const archHave = picked.slice(0, 24).filter(isArch).length;
  if (archHave < 2) {
    const sharedInd = (it) => (S.entries[it.i].ind || []).filter(x => pInd.has(x)).length;
    const pool = scoredAll.filter(it => isArch(it) && !picked.slice(0, 24).includes(it) && archFits(it))
      .sort((a, b) => (sharedInd(b) > 0) - (sharedInd(a) > 0) || b.score - a.score); // category match first, then score
    const chosen = pool.slice(0, 2 - archHave);
    if (chosen.length === 2 && S.entries[chosen[0].i].sty === S.entries[chosen[1].i].sty) {
      const alt = pool.find(o => S.entries[o.i].sty !== S.entries[chosen[0].i].sty);
      if (alt) chosen[1] = alt; // prefer two different archives when both fit
    }
    const spots = [17, 21];
    for (const it of chosen) {
      const j = picked.indexOf(it); if (j >= 0) picked.splice(j, 1);
      it.slot = it.slot || 'archive';
      picked.splice(Math.min(spots.shift() ?? 21, picked.length), 0, it);
    }
  }
  return picked.slice(0, k).map((it, n) => publicEntry(S.entries[it.i], { rank: n + 1, score: +it.score.toFixed(4), parts: it.parts, matched_tags: [...new Set(it.hits)], slot: it.slot || null }));
}

export function searchText(qtext, { mode = 'all', k = 30 } = {}) {
  const S = load();
  const allowed = (e) => mode === 'all' || e.v === mode;
  const { lex, sem } = semantic(S, qtext, allowed);
  let lmax = 1e-9; for (let i = 0; i < S.N; i++) if (lex[i] > lmax) lmax = lex[i];
  const res = [];
  for (let i = 0; i < S.N; i++) { const e = S.entries[i]; if (!allowed(e)) continue; res.push([i, 0.55 * sem[i] + 0.45 * lex[i] / lmax - (e.x ? 0.02 : 0)]); }
  res.sort((x, y) => y[1] - x[1]);
  // diversity caps: <=3 per FEC/publication group, <=2 per podcast show
  const cnt = {}; const out = [];
  for (const r of res) { const e = S.entries[r[0]]; const g = e.show ? 'show:' + e.show : e.sty === 'wikipedia' ? null : e.sty; const cap = e.show ? 2 : 3;
    if (g) { if ((cnt[g] || 0) >= cap) continue; cnt[g] = (cnt[g] || 0) + 1; } out.push(r); if (out.length >= k) break; }
  return out.map(([i, s], n) => publicEntry(S.entries[i], { rank: n + 1, score: +s.toFixed(4) }));
}
