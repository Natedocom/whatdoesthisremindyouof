// LLM-free fallbacks: a profile built from the page text + archive neighbours, and a synthesis assembled from
// the ranked entries' own derived lessons. Used automatically when the model is unavailable.
import { load, tokenize, publicEntry } from './index.mjs';
import { semantic } from './rank.mjs';
import VOCAB from '../data/vocab.json' with { type: 'json' };

const RX = {
  politics: /\b(paid for by|for congress|for senate|for mayor|for governor|for state|for city council|campaign|candidate|vote|voters|elect(ed|ion)?|donate|volunteer|congress(ional)?|senate|mayor|council|district|ballot|super ?pac|pac\b|political|politics|democrat(ic)?|republican|think tank|conservative|right-wing|left-wing|liberal|progressive|public policy|policy (research|analysis)|lobby\w*|advocacy|legislat\w+|caucus|primary|constituents|grassroots|organizing)\b/gi,
  advertising: /\b(agency|agencies|advertis\w*|ad campaigns?|creative (studio|agency|work|director)|for brands|brand partners|our clients|clients include|marketing (agency|services|platform)|influencer\w*|creators?|ugc|social media marketing|media buying|programmatic|public relations|talent management|production company|tv commercials|ad spots|storytelling|case studies|our work)\b/gi,
  commerce: /\b(add to cart|shop now|shop all|free shipping|checkout|our products|buy now|in stock|sign up free|get started|pricing|book (a|an) (appointment|service)|schedule service|locations?|near you|order online|menu|franchise|bank(ing)?|accounts?|loans?|apply now|download the app|jobs?|freelanc\w+|hire|plumb\w*|hvac|drain|repair|roofing|electrician|dental|clinic|bakery|restaurant|cafe|salon|real estate)\b/gi,
  vc: /\b(venture|portfolio|founders|invest(ing|ors|ment|s)?|fund\b|funds\b|seed|series a|limited partners|\blps?\b|capital|backed)\b/gi,
};
const MODEL_RULES = [
  [/no retainer|fixed[- ]price|from \$\d|packages?\b|flat fee|per video/i, 'productized service'], [/(?<!no |without |zero )retainers?\b(?! required)/i, 'agency retainer'],
  [/subscription|per month|\/mo\b|monthly plan|annual plan/i, 'subscription'], [/free plan|free tier|freemium|start for free/i, 'freemium'],
  [/marketplace|take rate|creators apply|sellers on|vendors on/i, 'marketplace take rate'], [/\b(locations|visit us|our (stores|shops|cafes|bakeries))\b/i, 'retail stores'], [/pre-?order|order online|national shipping|ships nationwide/i, 'DTC ecommerce'], [/donate|contribut(e|ion)|chip in/i, 'donations & small-dollar fundraising'],
  [/franchis/i, 'franchise'], [/shop now|add to cart|free shipping|our products/i, 'DTC ecommerce'], [/book a demo|request a demo|contact sales/i, 'direct sales'],
  [/talent management|we manage|roster|represent(s|ing)? creators/i, 'talent management commission'], [/portfolio companies|we invest|our fund/i, 'management fees & carry'],
  [/brand deals|sponsorship/i, 'sponsorships & brand deals'], [/api\b|developers|sdk/i, 'platform & API'], [/open source|github/i, 'open source + paid'],
];
const GTM_RULES = [
  [/influencer|creator|ugc/i, 'influencers & creators'], [/volunteer|organiz|door/i, 'grassroots organizing'], [/case stud|our work|clients include|trusted by/i, 'network & relationships'],
  [/blog|newsletter|podcast|guide/i, 'content & inbound'], [/refer|invite friends/i, 'referral programs'], [/tiktok|instagram|reels|shorts|youtube/i, 'platform algorithms'],
  [/stores|retailers|available at/i, 'retail distribution'], [/events|rally|meetup/i, 'events & field'], [/local|near you|serving (the )?[A-Z]/i, 'local & geographic focus'],
];
const IND_RULES = [
  [/\b(bakery|bakeries|pastr(y|ies)|bread|cafe|coffee|restaurants?|dining|chef|catering|reservations)\b/i, 'restaurants & hospitality'], [/\b(bakery|food|snacks?|beverages?|drinks|bottled water|canned water|coffee|tea|wine|beer|spirits)\b/i, 'food & beverage'],
  [/\b(plumb\w*|hvac|drain|roofing|electrician|remodel\w*|home services|garage door|pest control|landscap\w*)\b/i, 'construction & home services'], [/\b(franchise|locations near|find (my|a) local|near you)\b/i, 'local services'],
  [/\b(bank(ing)?|checking account|savings account|debit card|credit card|fdic)\b/i, 'banking & financial services'], [/\b(payments?|payouts|invoic\w+|spend management|corporate card|fintech)\b/i, 'fintech & payments'],
  [/\b(skincare|skin care|makeup|cosmetics|beauty|fragrance)\b/i, 'beauty & personal care'], [/\b(eyewear|glasses|apparel|clothing|sneakers|fashion)\b/i, 'fashion & apparel'],
  [/\b(saas|software|workspace|platform for teams|api|developers|dashboard|integrations)\b/i, 'software & SaaS'], [/\b(\bai\b|artificial intelligence|machine learning|llm)\b/i, 'AI & machine learning'],
  [/\b(venture capital|portfolio companies|we invest|seed fund|growth fund)\b/i, 'venture capital & investing'], [/\b(freelanc\w+|gigs?|job board|hiring|recruit\w*|staffing|talent management)\b/i, 'talent & staffing'],
  [/\b(creators?|influencers?|ugc)\b/i, 'creator economy'], [/\b(agency|ad campaigns?|advertising|brand strategy)\b/i, 'advertising & marketing services'],
  [/\b(public relations|\bpr agency\b|press relations)\b/i, 'public relations'], [/\b(nonprofit|non-profit|advocacy|grassroots|volunteers?)\b/i, 'advocacy & nonprofits'],
  [/\b(think tank|policy research|public policy)\b/i, 'government & public sector'], [/\b(candidates?|campaigns? for office|elect\w*|voters?|ballot)\b/i, 'political campaigns'],
  [/\b(health|clinic|patients?|telehealth|medical)\b/i, 'health & healthtech'], [/\b(fitness|gym|workout|wellness)\b/i, 'fitness & wellness'], [/\b(real estate|homes for sale|property|mortgage)\b/i, 'real estate & proptech'],
  [/\b(shop now|add to cart|free shipping|online store)\b/i, 'ecommerce & DTC'], [/\b(programmatic|demand-side|dsp\b|ad tech|adtech|advertisers)\b/i, 'advertising & marketing services'],
];
const POL_CH = new Set(['name recognition', 'voter turnout', 'message discipline', 'coalition building', 'negative campaigning', 'polling & targeting']);
const AD_CH = new Set(['creative quality', 'winning new clients & pitching', 'creator burnout & dependence', 'client concentration', 'talent retention']);
function surfaceWords(text) {
  const map = new Map();
  for (const w of String(text).match(/[A-Za-z][A-Za-z0-9'&-]{2,}/g) || []) { const t = tokenize(w)[0]; if (!t) continue; const m = map.get(t) || new Map(); m.set(w, (m.get(w) || 0) + 1); map.set(t, m); }
  return (t) => { const m = map.get(t); if (!m) return t; return [...m.entries()].sort((a, b) => b[1] - a[1])[0][0]; };
}
export function heuristicProfile({ site, description, mode, host }) {
  const S = load();
  const seenL = new Set();
  const pageText = site && site.pages ? site.pages.map(p => String(p.text).split('\n').filter(l => { const k = l.trim().toLowerCase(); if (!k || seenL.has(k) || /cookie|privacy|consent|opt[- ]out|do not sell|terms of (use|service)|targeted ads|personali[sz]ed ads/.test(k)) return false; seenL.add(k); return true; }).join('\n')).join('\n') : '';
  const head = [description || '', site ? site.title : '', site ? site.description : '', ...(site ? site.headings || [] : [])].join('\n');
  const text = (head + '\n' + pageText).slice(0, 12000);
  // keywords: TF x IDF against the archive vocabulary
  const toks = tokenize(text); const tf = new Map(); for (const t of toks) tf.set(t, (tf.get(t) || 0) + 1);
  const headToks = new Set(tokenize(head));
  const surf = surfaceWords(text);
  const kws = [...tf.entries()].filter(([t]) => { const df = S.df.get(t) || 0; return df >= 2 && df < S.N * 0.12 && t.length > 3 && !/^\d+$/.test(t); })
    .map(([t, f]) => [t, (Math.log(1 + f) + (headToks.has(t) ? 1.5 : 0)) * Math.log(S.N / (1 + (S.df.get(t) || 0)))]).sort((a, b) => b[1] - a[1]).slice(0, 12).map(([t]) => surf(t).toLowerCase());
  // vertical: rule density + archive neighbour vote
  const words = Math.max(200, toks.length);
  const dens = {}; for (const [v, rx] of Object.entries(RX)) dens[v] = (((text.match(rx) || []).length + 3 * (head.match(rx) || []).length) * 1000) / words;
  const q = [head, kws.join(' '), pageText.slice(0, 2500)].join(' ');
  const { lex, sem } = semantic(S, q, () => true);
  const nb = [...Array(S.N).keys()].sort((a, b) => (sem[b] + 0.3 * lex[b] / 50) - (sem[a] + 0.3 * lex[a] / 50)).slice(0, 30);
  const vote = { business: 0, politics: 0, advertising: 0 }; let vcVote = 0;
  nb.forEach((i, r) => { const e = S.entries[i]; const w = 1 / (1 + r * 0.15); vote[e.v] += w; if (e.vc) vcVote += w; });
  const tot = vote.business + vote.politics + vote.advertising || 1;
  const sc = { business: vote.business / tot + dens.vc / 40, politics: vote.politics / tot + dens.politics / 25 + (/paid for by/i.test(text) ? 1 : 0), advertising: vote.advertising / tot + dens.advertising / 22 - Math.max(0, dens.commerce - dens.advertising) / 40 };
  sc.business += dens.commerce / 60;
  const indSc = new Map();
  for (const [rx, t] of IND_RULES) { const sc = (rx.test(head) ? 4 : 0) + (pageText.match(new RegExp(rx.source, 'gi')) || []).length; if (sc >= (t === 'political campaigns' ? 8 : 3)) indSc.set(t, Math.max(indSc.get(t) || 0, sc)); }
  const ruleInd = [...indSc.entries()].sort((a, b) => b[1] - a[1]).map(x => x[0]);
  const PRODUCT = new Set(['food & beverage', 'restaurants & hospitality', 'beauty & personal care', 'fashion & apparel', 'banking & financial services', 'fintech & payments', 'construction & home services', 'health & healthtech', 'fitness & wellness', 'real estate & proptech', 'ecommerce & DTC', 'local services']);
  const adHead = /\b(agency|ads|advertis\w*|creators?|ugc|influencer\w*|brands? (partners|deals)|for brands|talent|marketing|commercials?|video production|campaigns for)\b/i.test(head);
  if (ruleInd.length && PRODUCT.has(ruleInd[0]) && !adHead) sc.business += 0.6;
  let vertical = Object.entries(sc).sort((a, b) => b[1] - a[1])[0][0];
  if (mode && VOCAB.verticals.includes(mode)) vertical = mode;
  const isVc = vertical === 'business' && (dens.vc > 12 || vcVote / tot > 0.45) && /\b(venture|portfolio|we invest|fund)\b/i.test(text);
  // facets: neighbour vote (same vertical first) + rules
  const facet = (f, n) => { const c = new Map(); nb.forEach((i, r) => { const e = S.entries[i]; const w = (e.v === vertical ? 1 : 0.4) / (1 + r * 0.1); for (const t of e[f] || []) c.set(t, (c.get(t) || 0) + w); }); return [...c.entries()].sort((a, b) => b[1] - a[1]).slice(0, n).map(x => x[0]); };
  let bm = [...new Set([...MODEL_RULES.filter(([rx]) => rx.test(text)).map(x => x[1]), ...facet('bm', MODEL_RULES.filter(([rx]) => rx.test(text)).length >= 2 ? 0 : 1)])].filter(x => VOCAB.business_models.includes(x)).slice(0, 4);
  let gtm = [...new Set([...GTM_RULES.filter(([rx]) => rx.test(text)).map(x => x[1]), ...facet('gtm', 2)])].filter(x => VOCAB.gtm.includes(x)).slice(0, 4);
  if (vertical === 'advertising') {
    const SVC = ['agency retainer', 'productized service', 'project-based services', 'marketplace take rate', 'talent management commission', 'platform & API', 'subscription', 'usage-based'];
    bm = bm.filter(x => !['wholesale', 'retail stores', 'DTC ecommerce', 'franchise'].includes(x) || MODEL_RULES.some(([rx, t]) => t === x && rx.test(head)));
    if (!bm.some(x => SVC.includes(x))) bm.unshift(/\b(platform|software|dashboard|self-serve)\b/i.test(head) ? 'platform & API' : 'agency retainer');
  }
  if (/\b(no|without|zero) retainers?\b/i.test(text)) bm = bm.filter(x => x !== 'agency retainer');
  if (vertical !== 'politics') gtm = gtm.filter(x => !['grassroots organizing', 'door-to-door & canvassing', 'digital organizing'].includes(x));
  let industries = [...new Set([...ruleInd.slice(0, 3), ...facet('ind', 3)])].slice(0, 4); if (vertical === 'politics' && !industries.includes('political campaigns')) industries = ['political campaigns', ...industries].slice(0, 3);
  if (vertical === 'advertising' && !industries.some(x => /advertising|creator|social|public relations/.test(x))) industries = ['advertising & marketing services', ...industries].slice(0, 3);
  if (isVc && !industries.includes('venture capital & investing')) industries = ['venture capital & investing', ...industries].slice(0, 3);
  const name = (site && site.site_name) || (site && site.title ? site.title.split(/\s[|\u2013\u2014:-]\s|\s\|\s/)[0].trim() : '') || host || 'Your organization';
  const firstSentence = (pageText.match(/[A-Z][^.!?\n]{30,180}[.!?]/) || [''])[0];
  const missionS = (pageText.replace(/\n/g, ' . ').match(/[A-Z][^.!?]{0,40}\b(we are|we're|our mission|we (build|help|make|design|believe|develop|formulate|promote|serve|manage|connect|turn)|is (a|an|the) )[^.!?]{20,200}[.!?]/) || [''])[0].trim();
  const generic = (t) => !t || t.length < 25 || /^(home|homepage|welcome)\b|homepage$/i.test(t.trim());
  const heads1 = site && site.headings ? site.headings.find(h => !generic(h)) : '';
  const one = (site && site.description) || (description || '').slice(0, 200) || missionS || (site && site.title && !generic(site.title) && site.title.length > 30 ? site.title : '') || heads1 || firstSentence;
  const offer = [site && site.headings ? site.headings.slice(0, 3).join(' · ') : '', description || ''].filter(Boolean).join(' — ').slice(0, 260) || one;
  return {
    name: name.slice(0, 80), one_liner: (one || name).slice(0, 260), vertical, is_vc: isVc, offer, customer: '', pricing: (text.match(/\$\s?\d[\d,]*(\.\d+)?\s*(\/\s?\w+|per \w+)?/) || [''])[0],
    industries, business_models: bm, stages: facet('st', 2), gtm, challenges: facet('ch', 8).filter(c => (vertical === 'politics' || !POL_CH.has(c)) && (vertical === 'advertising' || !AD_CH.has(c) || c === 'client concentration')).slice(0, 4), keywords: kws,
    analog_queries: [one, ...(site && site.headings ? site.headings.slice(0, 4) : [])].filter(Boolean).slice(0, 5), confidence: 0.45,
    evidence: 'Profiled without the AI model: keywords and tags inferred from the page text and its nearest archive neighbours.', heuristic: true,
  };
}

// ---- synthesis without the model ----
const jacc = (a, b) => { const A = new Set(a), B = new Set(b); let n = 0; for (const x of A) if (B.has(x)) n++; return n / Math.max(1, A.size + B.size - n); };
const CASE = new Set(['company', 'case_study', 'ad_campaign', 'campaign', 'election', 'ballot', 'agency', 'vc_firm', 'framework', 'concept']);
export function heuristicSynth({ profile, ids, part = 'all' }) {
  const S = load();
  const ents = ids.map((id, n) => ({ e: S.entries[S.byId.get(id)], n })).filter(x => x.e);
  const ptoks = new Set(tokenize([profile.one_liner, profile.offer, ...(profile.keywords || []), ...(profile.challenges || []), ...(profile.business_models || [])].join(' ')));
  const pTags = new Set([...(profile.industries || []), ...(profile.business_models || []), ...(profile.gtm || []), ...(profile.challenges || []), ...(profile.stages || [])]);
  const shared = (e) => [...(e.ind || []), ...(e.bm || []), ...(e.gtm || []), ...(e.ch || []), ...(e.st || [])].filter(t => pTags.has(t));
  const strength = (n) => 1 - n / Math.max(ids.length, 1);
  const out = { mode: 'heuristic', refs: {} };
  const cite = (e) => { out.refs[e.id] = { title: e.t, kind: e.k, sources: e.src }; return e.id; };
  if (part === 'all' || part === 'a') {
    // analogues: other organisations/campaigns first; skip entries about the org itself, near-duplicate titles,
    // and cap podcast episodes (max 3, one per show) so the list is a spread of real cases.
    const nm = String(profile.name || '').toLowerCase().replace(/[^a-z0-9]/g, '');
    const selfish = (e) => nm.length >= 4 && String(e.t).toLowerCase().replace(/[^a-z0-9]/g, '').includes(nm);
    const an = []; const shows = new Set(); let pods = 0;
    const tryAdd = (x) => { const e = x.e; if (an.length >= 7 || an.includes(x) || selfish(e) || e.k === 'book') return;
      const tt = tokenize(e.t); if (an.some(y => jacc(tokenize(y.e.t), tt) > 0.5)) return;
      if (e.k === 'podcast') { if (pods >= 3 || (e.show && shows.has(e.show))) return; pods++; if (e.show) shows.add(e.show); }
      an.push(x); };
    ents.filter(x => CASE.has(x.e.k)).forEach(tryAdd);
    if (an.length < 7) ents.forEach(tryAdd);
    an.sort((p, q) => p.n - q.n);
    out.about_you = ents.filter(x => selfish(x.e)).slice(0, 3).map(({ e }) => ({ id: cite(e), entry: publicEntry(e) }));
    out.headline = `This reminds us of ${an.slice(0, 3).map(x => x.e.t).join(', ').replace(/, ([^,]*)$/, ' and $1')}.`;
    out.analogues = an.map(({ e, n }) => {
      const sh = shared(e); const diff = [...(e.ind || []), ...(e.bm || []), ...(e.gtm || [])].filter(t => !pTags.has(t)).slice(0, 3);
      return { id: cite(e), applicability: Math.round(55 + 40 * strength(n)),
        why_similar: sh.length ? `Shares ${sh.slice(0, 4).join(', ')} with ${profile.name}.` : `Close semantic match to what ${profile.name} describes.`,
        why_different: `${e.y ? `A ${e.y} story` : 'A different context'}${e.o && e.o !== 'neutral' ? ` that ${e.o === 'failure' ? 'ended badly' : e.o === 'success' ? 'worked' : 'had mixed results'}` : ''}${diff.length ? `, centred on ${diff.join(', ')}` : ''}.`,
        takeaway: (e.l && e.l[0]) || e.s, entry: publicEntry(e) };
    });
    const fails = ents.filter(x => (x.e.o === 'failure' || x.e.o === 'mixed') && (x.e.l || []).length).slice(0, 5);
    out.risks = fails.slice(0, 4).map(({ e }) => ({ risk: `${(e.ch || [])[0] ? (e.ch[0][0].toUpperCase() + e.ch[0].slice(1)) : 'Execution risk'}: what went wrong at ${e.t}`, history: (e.w || e.s).split(/(?<=[.!?])\s/).slice(0, 2).join(' '),
      warning_sign: (e.ch || []).length ? `Watch for ${e.ch.slice(0, 3).join(', ')}.` : 'Watch the same early signals.', mitigation: e.l[e.l.length > 1 ? 1 : 0], evidence_ids: [cite(e)] }));
  }
  if (part === 'all' || part === 'b') {
    const pool = [];
    ents.slice(0, 26).forEach(({ e, n }) => (e.l || []).forEach((l, j) => {
      const lt = tokenize(l); let ov = 0; for (const t of lt) if (ptoks.has(t)) ov++;
      pool.push({ l, e, lt, s: strength(n) * (0.6 + 0.1 * (e.tr || 3)) * (1 - j * 0.08) + Math.min(0.3, ov * 0.06) });
    }));
    pool.sort((a, b) => b.s - a.s);
    const pick = []; for (const p of pool) { if (pick.some(q => jacc(q.lt, p.lt) > 0.35 || (q.e.id === p.e.id && pick.filter(z => z.e.id === p.e.id).length >= 1))) continue; pick.push(p); if (pick.length >= 7) break; }
    const smax = pick.length ? pick[0].s : 1;
    out.insights = pick.map(p => ({ insight: p.l, why_it_applies: `From ${p.e.t}${p.e.o && p.e.o !== 'neutral' ? ` (${p.e.o})` : ''}${shared(p.e).length ? `, which shares ${shared(p.e).slice(0, 3).join(', ')} with you` : ''}.`, action: '', applicability: Math.round(50 + 45 * p.s / smax), evidence_ids: [cite(p.e)], rank_score: +(p.s / smax).toFixed(3) }));
    const buckets = ['This week', 'This week', 'Next 30 days', 'Next 30 days', 'Next 90 days', 'Next 90 days', 'This year'];
    const contr = ents.find(x => x.e.c && x.e.c.length > 20);
    const steps = pick.slice(0, 6).map((p, i) => ({ when: buckets[i], step: p.l.split(/[,;:—]/)[0].slice(0, 90), detail: p.l, evidence_ids: [p.e.id] }));
    if (contr) steps.push({ when: 'This year', step: 'Test one contrarian bet', detail: contr.e.c, evidence_ids: [cite(contr.e)] });
    out.playbook = steps;
    const want = [['book', 2], ['podcast', 2], ['essay', 1], ['article', 2]];
    const rd = []; for (const [k, n] of want) ents.filter(x => x.e.k === k).slice(0, n).forEach(x => rd.push(x));
    out.reading = rd.slice(0, 7).map(({ e }) => ({ id: cite(e), why: e.s, entry: publicEntry(e) }));
  }
  return out;
}
