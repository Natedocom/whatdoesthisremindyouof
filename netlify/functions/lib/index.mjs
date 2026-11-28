// Corpus + vector index, loaded once per warm function instance.
import fs from 'node:fs';
import path from 'node:path';
import zlib from 'node:zlib';
import { fileURLToPath } from 'node:url';

let DIM = 384; // set from the bundle at load()
let STATE = null;

function findDataDir() {
  const here = path.dirname(fileURLToPath(import.meta.url));
  const cands = [
    path.join(here, '..', 'data'), path.join(here, 'data'),
    path.join(process.cwd(), 'netlify', 'functions', 'data'),
    '/var/task/netlify/functions/data', path.join(process.env.LAMBDA_TASK_ROOT || '/var/task', 'netlify/functions/data'),
  ];
  for (const c of cands) { try { if (fs.existsSync(path.join(c, 'corpus.json.gz'))) return c; } catch {} }
  throw new Error('data dir not found: ' + cands.join(', '));
}

const STOP = new Set('the a an and or of to in on for with we our is are be it that this at as by from your you i my so but not all can will have has more than into who what how about just very their its was were been they them which when also how us new get'.split(' '));
export function tokenize(s) {
  return String(s || '').toLowerCase().replace(/[^a-z0-9\s]/g, ' ').split(/\s+/)
    .filter(w => w.length > 2 && !STOP.has(w)).map(w => w.replace(/(ings|ing|ers|ies|es|s)$/, (m) => (m === 'ies' ? 'y' : '')));
}

export function load() {
  if (STATE) return STATE;
  const dir = findDataDir();
  const corpus = JSON.parse(zlib.gunzipSync(fs.readFileSync(path.join(dir, 'corpus.json.gz'))).toString('utf8'));
  const vb = fs.readFileSync(path.join(dir, 'vectors.bin'));
  const vec = new Int8Array(vb.buffer, vb.byteOffset, vb.byteLength);
  const sb = fs.readFileSync(path.join(dir, 'scales.bin'));
  const scale = new Float32Array(sb.buffer.slice(sb.byteOffset, sb.byteOffset + sb.byteLength));
  const N = corpus.entries.length;
  DIM = Math.round(vec.length / N);
  // BM25 index
  const df = new Map(); const docs = new Array(N); let totalLen = 0;
  for (let i = 0; i < N; i++) {
    const e = corpus.entries[i];
    const toks = [...tokenize(e.t), ...tokenize(e.t), ...tokenize((e.kw || []).join(' ')), ...tokenize((e.kw || []).join(' ')),
      ...tokenize([...(e.ind || []), ...(e.bm || []), ...(e.gtm || []), ...(e.ch || [])].join(' ')), ...tokenize(e.s), ...tokenize((e.l || []).join(' '))];
    const tf = new Map(); for (const t of toks) tf.set(t, (tf.get(t) || 0) + 1);
    docs[i] = { tf, len: toks.length }; totalLen += toks.length;
    for (const t of tf.keys()) df.set(t, (df.get(t) || 0) + 1);
  }
  // tag document frequencies (for IDF-weighted facet overlap)
  const tagDf = {};
  for (const e of corpus.entries) for (const f of ['ind', 'bm', 'st', 'gtm', 'ch']) for (const t of (e[f] || [])) tagDf[f + ':' + t] = (tagDf[f + ':' + t] || 0) + 1;
  const byId = new Map(corpus.entries.map((e, i) => [e.id, i]));
  STATE = { corpus, entries: corpus.entries, vec, scale, N, df, docs, avgLen: totalLen / N, tagDf, byId, meta: corpus.meta };
  return STATE;
}

export function bm25(S, qtoks, k1 = 1.2, b = 0.75) {
  const scores = new Float32Array(S.N);
  const uniq = [...new Set(qtoks)];
  for (const t of uniq) {
    const n = S.df.get(t); if (!n) continue;
    const idf = Math.log(1 + (S.N - n + 0.5) / (n + 0.5));
    for (let i = 0; i < S.N; i++) {
      const f = S.docs[i].tf.get(t); if (!f) continue;
      scores[i] += idf * (f * (k1 + 1)) / (f + k1 * (1 - b + b * S.docs[i].len / S.avgLen));
    }
  }
  return scores;
}

export function dots(S, q) { // q: normalized Float32Array(768) -> cosine per doc
  const out = new Float32Array(S.N); const v = S.vec;
  for (let i = 0; i < S.N; i++) {
    let s = 0; const o = i * DIM;
    for (let d = 0; d < DIM; d++) s += q[d] * v[o + d];
    out[i] = s * S.scale[i];
  }
  return out;
}
export function docSim(S, i, j) {
  const v = S.vec; let s = 0; const a = i * DIM, b = j * DIM;
  for (let d = 0; d < DIM; d++) s += v[a + d] * v[b + d];
  return s * S.scale[i] * S.scale[j];
}
export function publicEntry(e, extra = {}) {
  return { id: e.id, title: e.t, kind: e.k, vertical: e.v, vc: !!e.vc, outcome: e.o, year: e.y || null, summary: e.s, story: e.w, lessons: e.l, contrarian: e.c || '',
    industries: e.ind, business_models: e.bm, stages: e.st, gtm: e.gtm, challenges: e.ch, keywords: e.kw, sources: e.src, source_type: e.sty, show: e.show, ...extra };
}
// Pseudo-relevance-feedback centroid: weighted mean of document vectors (no query-time embedding model needed).
export function centroid(S, idxs, weights) {
  const c = new Float32Array(DIM); const v = S.vec;
  for (let n = 0; n < idxs.length; n++) { const i = idxs[n], w = weights[n] * S.scale[i], o = i * DIM; for (let d = 0; d < DIM; d++) c[d] += w * v[o + d]; }
  let nn = 0; for (let d = 0; d < DIM; d++) nn += c[d] * c[d]; nn = Math.sqrt(nn) || 1; for (let d = 0; d < DIM; d++) c[d] /= nn;
  return c;
}
