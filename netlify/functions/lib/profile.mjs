// Stage 1 of the insight algorithm: build a structured profile of the pasted business / campaign / agency.
import { generate, MODELS, llmStatus } from './gemini.mjs';
import { heuristicProfile } from './heuristic.mjs';
import { readSite } from './site.mjs';
import VOCAB from '../data/vocab.json' with { type: 'json' };

const arr = (en) => ({ type: 'ARRAY', items: en ? { type: 'STRING', enum: en } : { type: 'STRING' } });
export const PROFILE_SCHEMA = { type: 'OBJECT', properties: {
  name: { type: 'STRING' }, one_liner: { type: 'STRING' }, vertical: { type: 'STRING', enum: VOCAB.verticals }, is_vc: { type: 'BOOLEAN' },
  offer: { type: 'STRING' }, customer: { type: 'STRING' }, pricing: { type: 'STRING' }, geography: { type: 'STRING' },
  industries: arr(VOCAB.industries), business_models: arr(VOCAB.business_models), stages: arr(VOCAB.stages), gtm: arr(VOCAB.gtm), challenges: arr(VOCAB.challenges),
  keywords: arr(), analog_queries: arr(), differentiators: arr(), confidence: { type: 'NUMBER' }, evidence: { type: 'STRING' } },
  required: ['name', 'one_liner', 'vertical', 'is_vc', 'offer', 'customer', 'industries', 'business_models', 'stages', 'gtm', 'challenges', 'keywords', 'analog_queries', 'confidence'] };

const SYS = `You profile organizations for "What does this remind you of?", a tool that matches a business, VC firm, political campaign or advertising/creator agency to historical analogues.
Read the website text (or research notes) and return a precise profile.
- vertical: "politics" for candidates, campaigns, PACs, parties, ballot measures, advocacy groups and political consultancies; "advertising" for ad/creative/media/PR/social/influencer/creator agencies, UGC and creator marketplaces, talent management for creators, ad-tech and marketing services; otherwise "business". VC firms, angels, accelerators are business with is_vc=true.
- Tags must come from the enums. stages = the org's current stage (guess from signals: team size, clients, funding, "founded" dates); challenges = the 3-5 problems this kind of org most likely faces right now.
- keywords: 6-10 specific terms (formats, channels, customer types, tactics).
- analog_queries: 5-6 short descriptive phrases (6-14 words) that would find HISTORICAL ANALOGUES in an archive: describe the model, the customer, the channel, the core tactic and the main risk in generic terms, e.g. "testimonial advertising using real people instead of actors", "productized fixed-price creative service sold without retainers". Avoid the org's own name.
- confidence 0-1: how sure you are about what the org does.
- evidence: one sentence quoting what on the site told you this.`;

function siteDigest(s) {
  return [`URL host: ${s.host}`, `Title: ${s.title || ''}`, `Meta description: ${s.description || ''}`, `Headings: ${(s.headings || []).join(' | ')}`,
    ...s.pages.map(p => `--- Page ${p.url}\n${p.text}`)].join('\n').slice(0, 14000);
}
async function research(url, description) {
  // Fallback when the site can't be fetched: Gemini + Google Search grounding produces research notes.
  try {
    const r = await generate({ model: MODELS.fast, json: false, tools: [{ google_search: {} }], timeoutMs: 4500, temperature: 0.2,
      prompt: `Research the organization at ${url}${description ? ` (the user describes it as: ${description})` : ''}. In 8-12 factual sentences explain what it does, who it serves, how it makes money (or raises money), its size/stage, location, and channels. If you can't find it, say so plainly.` });
    const sources = ((r.grounding && r.grounding.groundingChunks) || []).map(c => c.web && { title: c.web.title, url: c.web.uri }).filter(Boolean).slice(0, 5);
    return { text: r.text, sources };
  } catch (e) { return { text: '', sources: [], error: String(e.message || e) }; }
}
// No-model fallback when the site can't be read: find the organisation's Wikipedia article via pages that link
// to its domain (official-website links) or a title search on the domain stem, and use its lead as the description.
export const WIKI_LOG = [];
const WIKI_CACHE = new Map();
export async function wikiIdentity(host) {
  if (WIKI_LOG.length > 40) WIKI_LOG.splice(0, WIKI_LOG.length - 20); const ck = String(host || '').toLowerCase(); if (WIKI_CACHE.has(ck)) return WIKI_CACHE.get(ck);
  const r = await wikiIdentity0(host); if (r) WIKI_CACHE.set(ck, r); return r;
}
async function wikiIdentity0(host) {
  host = String(host || '').replace(/^https?:\/\//, '').replace(/^www\./, '').split('/')[0].toLowerCase(); if (!host) return null;
  const stem = host.split('.')[0].replace(/[^a-z0-9]/g, '');
  const norm = (t) => t.toLowerCase().replace(/\(.*?\)/g, '').replace(/^the\s+/, '').replace(/[^a-z0-9]/g, '');
  const api = async (q) => { const ctl = new AbortController(); const t = setTimeout(() => ctl.abort(), 6500);
    try { const r = await fetch('https://en.wikipedia.org/w/api.php?format=json&origin=*&' + q, { headers: { 'user-agent': 'whatdoesthisremindyouof/1.0 (https://whatdoesthisremindyouof.com/open.html)' }, signal: ctl.signal }); if (!r.ok) WIKI_LOG.push(r.status); return r.ok ? r.json() : null; } catch (e) { WIKI_LOG.push(String(e.name || e).slice(0, 40)); return null; } finally { clearTimeout(t); } };
  let [ex, exw, sr, sq] = await Promise.all([
    api('action=query&list=exturlusage&euprotocol=https&eunamespace=0&eulimit=50&euquery=' + encodeURIComponent(host)),
    api('action=query&list=exturlusage&euprotocol=https&eunamespace=0&eulimit=50&euquery=' + encodeURIComponent('www.' + host)),
    api('action=query&list=search&srlimit=6&srsearch=' + encodeURIComponent(stem)),
    api('action=query&list=search&srlimit=6&srsearch=' + encodeURIComponent('"' + host + '"'))]);
  if (!(sr && sr.query && (sr.query.search.length || sr.query.searchinfo?.suggestion))) { await new Promise(r => setTimeout(r, 250)); const again = await api('action=query&list=search&srlimit=6&srinfo=suggestion|totalhits&srsearch=' + encodeURIComponent(stem)); if (again) sr = again; }
  const linked = new Set([...(ex && ex.query ? ex.query.exturlusage : []), ...(exw && exw.query ? exw.query.exturlusage : []), ...(sq && sq.query ? sq.query.search : [])].map(x => x.title));
  let titles = [...linked];
  if (sr && sr.query) titles.push(...sr.query.search.map(x => x.title));
  if (!(sr && sr.query && sr.query.search.length)) { // e.g. "wiedenkennedy" -> "Wieden+Kennedy": prefix search still finds it
    const os = await api('action=opensearch&limit=6&search=' + encodeURIComponent(stem));
    if (Array.isArray(os) && Array.isArray(os[1])) titles.push(...os[1].filter(t => !/^List of/i.test(t)));
  }
  const sug = sr && sr.query && sr.query.searchinfo && sr.query.searchinfo.suggestion;
  if (sug) { const s2 = await api('action=query&list=search&srlimit=5&srsearch=' + encodeURIComponent(sug)); if (s2 && s2.query) titles.push(...s2.query.search.map(x => x.title)); }
  const score = (t) => { const n = norm(t); let sc = 0; if (n === stem) sc = 3; else if (n.startsWith(stem) || (stem.startsWith(n) && n.length > 3)) sc = 2; else if (n.includes(stem) || (stem.includes(n) && n.length > 4)) sc = 1; return sc ? sc + (linked.has(t) ? 1.5 : 0) : 0; };
  const cands = [...new Set(titles)].map(t => [t, score(t)]).filter(x => x[1] > 0).sort((a, b) => b[1] - a[1]).slice(0, 4).map(x => x[0]);
  WIKI_LOG.push('t' + titles.length + ' c' + cands.length + ' s' + (sug || '-'));
  if (!cands.length) return null;
  const pg = await api('action=query&prop=extracts|pageprops&ppprop=disambiguation&exintro=1&explaintext=1&exlimit=4&redirects=1&titles=' + encodeURIComponent(cands.join('|')));
  const pages = pg && pg.query ? Object.values(pg.query.pages) : [];
  const redir = new Map(((pg && pg.query && pg.query.redirects) || []).map(r => [r.from, r.to]));
  let out = [];
  for (const c of cands) {
    const page = pages.find(x => x.title === (redir.get(c) || c));
    if (!page || !page.extract || page.extract.length < 80 || (page.pageprops && 'disambiguation' in page.pageprops) || /may refer to/i.test(page.extract.slice(0, 200)) || out.some(o => o.title === page.title)) continue;
    const isLinked = linked.has(c) || linked.has(page.title);
    const orgish = /\b(advertising|agency|company|corporation|organi[sz]ation|campaign|committee|foundation|think tank|firm|startup|brand|platform|non-?profit|political|bank|fund|retailer|restaurant|bakery|chain|franchise)\b/i.test(page.extract.slice(0, 400));
    const placeish = /\b(village|municipality|river|mountain|album|song|film|novel|species|genus|car manufacturer)\b/i.test(page.extract.slice(0, 300));
    if (!isLinked && (!orgish || placeish)) continue;
    out.push({ title: page.title, text: page.extract.slice(0, 3000), url: 'https://en.wikipedia.org/wiki/' + encodeURIComponent(page.title.replace(/ /g, '_')) });
  }
  WIKI_LOG.push('o' + out.length + ' p' + pages.length);
  if (!out.length) return null;
  if (out.length > 1) {
    // several same-stem candidates (e.g. heritage.org: Heritage New Zealand vs The Heritage Foundation):
    // prefer the article whose external links include this exact domain (archive.org snapshots count)
    const el = await api('action=query&prop=extlinks&ellimit=500&redirects=1&titles=' + encodeURIComponent(out.map(o => o.title).join('|')));
    const pages2 = el && el.query ? Object.values(el.query.pages) : [];
    const linksHost = (t) => { const pg2 = pages2.find(x => x.title === t); return ((pg2 && pg2.extlinks) || []).some(l => {
      let u = String(l['*'] || ''); const m = u.match(/web\.archive\.org\/web\/[0-9*]+\/(https?:\/\/.+)$/); if (m) u = m[1];
      try { return new URL(u).hostname.replace(/^www\./, '').toLowerCase() === host; } catch { return false; } }); };
    const official = out.filter(o => linksHost(o.title));
    if (official.length) { const rest = out.filter(o => !official.includes(o)); out = [...official, ...rest]; WIKI_LOG.push('official:' + official.map(o => o.title).join('/')); }
  }
  const best = out[0]; best.alts = out; return best;
}
export async function buildProfile({ url, description, mode }) {
  const t0 = Date.now();
  let site = null, notes = null, basis = 'description';
  if (url) {
    const wikiP = wikiIdentity(url).catch(() => null); // started in parallel; used only if the site can't be read
    site = await readSite(url, { budgetMs: 6000 });
    if (site.ok) {
      basis = 'website';
      // thin homepages (no meta description): borrow the org's Wikipedia lead if it clearly describes the same org
      if (!site.description && site.via !== 'wikipedia') {
        const w = await Promise.race([wikiP, new Promise(r => setTimeout(() => r(null), Math.max(300, 7500 - (Date.now() - t0))))]);
        if (w) {
          const tok = (x) => String(x).toLowerCase().match(/[a-z]{5,}/g) || [];
          const freq = new Map(); for (const t of tok(site.pages.map(p => p.text).join(' '))) freq.set(t, (freq.get(t) || 0) + 1);
          const top = new Set([...freq.entries()].sort((a, b) => b[1] - a[1]).slice(0, 60).map(x => x[0]));
          const scored = (w.alts || [w]).map(c => [c, new Set(tok(c.text).filter(t => top.has(t))).size]).sort((a, b) => b[1] - a[1]);
          const ov = scored[0][1]; const wb = scored[0][0];
          if (ov >= 4) { const w = wb; site.description = w.text.split(/(?<=\.)\s/).slice(0, 2).join(' ').slice(0, 300); site.pages.push({ url: w.url, title: w.title, text: w.text }); site.wiki = w.url; }
        }
      }
    }
    else {
      const w = await Promise.race([wikiP, new Promise(r => setTimeout(() => r(null), Math.max(800, 8000 - (Date.now() - t0))))]);
      if (w) { basis = 'wikipedia'; notes = { text: `${w.title} (Wikipedia): ${w.text}`, sources: [w.url] };
        site = { ok: true, via: 'wikipedia', host: String(url).replace(/^https?:\/\//, '').replace(/^www\./, '').split('/')[0], title: w.title, site_name: w.title, description: w.text.split(/(?<=\.)\s/)[0], headings: [], pages: [{ url: w.url, title: w.title, text: w.text }] }; }
      else if (llmStatus().available && Date.now() - t0 < 4000) { notes = await research(url, description); if (notes.text && notes.text.length > 120) basis = 'web_research'; }
    }
  }
  const parts = [];
  if (description) parts.push(`User's own description: ${description}`);
  if (site && site.ok && site.via !== 'wikipedia') parts.push(siteDigest(site));
  if (notes && notes.text) parts.push(`Research notes (web search):\n${notes.text}`);
  if (mode && mode !== 'all') parts.push(`The user selected the "${mode}" section.`);
  if (!parts.length) throw Object.assign(new Error(site && site.reason === 'bad_url' ? 'That URL doesn\'t look valid.' : `We couldn't read ${url}. Add a one-line description and try again.`), { status: 422, detail: { site: site && site.reason, wiki: WIKI_LOG.slice(-6) } });
  let p = null, engine = 'gemini';
  if (llmStatus().available) {
    try {
      const r = await generate({ model: MODELS.fast, system: SYS, schema: PROFILE_SCHEMA, prompt: parts.join('\n\n'), temperature: 0.2, timeoutMs: Math.max(2500, 9300 - (Date.now() - t0)) });
      p = r.data;
    } catch (e) { p = null; var llmErr = String(e.message || e).slice(0, 160); }
  }
  if (!p) { engine = 'heuristic'; p = heuristicProfile({ site: site && site.ok ? site : null, description, mode, host: site && site.host }); }
  // guard: brand-facing marketing businesses (creator/UGC marketplaces, agencies, adtech, PR) belong to the advertising section
  { const I = p.industries || [], B = p.business_models || [];
    const adInd = ['advertising & marketing services', 'creator economy', 'public relations'];
    if (p.vertical === 'business' && !p.is_vc && (adInd.includes(I[0]) || (I.includes('creator economy') && (B.includes('marketplace take rate') || B.includes('talent management commission'))) || (I.filter(x => adInd.includes(x)).length >= 2))) p.vertical = 'advertising'; }
  if (mode && mode !== 'all' && VOCAB.verticals.includes(mode)) p.vertical = mode;
  for (const [f, en] of [['industries', VOCAB.industries], ['business_models', VOCAB.business_models], ['stages', VOCAB.stages], ['gtm', VOCAB.gtm], ['challenges', VOCAB.challenges]])
    p[f] = (p[f] || []).filter(x => en.includes(x)).slice(0, 6);
  p.analog_queries = (p.analog_queries || []).slice(0, 6); p.keywords = (p.keywords || []).slice(0, 12);
  return { profile: p, engine, llm: llmStatus(), basis, url: site && site.pages ? site.pages[0].url : url || null, pages_read: site && site.pages ? site.pages.map(x => x.url) : [],
    fetch_error: site && !site.ok ? site.reason : null, research_sources: notes ? notes.sources : [], llm_error: typeof llmErr === 'undefined' ? null : llmErr, ms: Date.now() - t0 };
}
export function profileText(p) {
  p = p || {};
  return [`${p.name}: ${p.one_liner}`, `Offer: ${p.offer}`, `Customer: ${p.customer}`, p.pricing ? `Pricing: ${p.pricing}` : '', `Vertical: ${p.vertical}${p.is_vc ? ' (venture capital)' : ''}`,
    `Industries: ${(p.industries || []).join(', ')}`, `Business model: ${(p.business_models || []).join(', ')}`, `Go-to-market: ${(p.gtm || []).join(', ')}`,
    `Stage: ${(p.stages || []).join(', ')}`, `Challenges: ${(p.challenges || []).join(', ')}`, `Keywords: ${(p.keywords || []).join(', ')}`].filter(Boolean).join('\n');
}
