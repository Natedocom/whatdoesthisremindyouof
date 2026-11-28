// Eval loop. usage: node eval/run_eval.mjs [base=https://whatdoesthisremindyouof.com|local] [filter]
// Grades each URL on: profile vertical correct (+hint words), >=5 relevant analogues, >=5 insights, >=5 resolving links.
import fs from 'node:fs';
const base = process.argv[2] || 'https://whatdoesthisremindyouof.com';
const filt = process.argv[3] || '';
const urls = JSON.parse(fs.readFileSync(new URL('./urls.json', import.meta.url))).filter(u => u.url.includes(filt));
let local = null;
if (base === 'local') local = { analyze: (await import('../netlify/functions/analyze.mjs')).default, match: (await import('../netlify/functions/match.mjs')).default, synthesize: (await import('../netlify/functions/synthesize.mjs')).default };
async function call(ep, data) {
  if (local) { const r = await local[ep](new Request('http://x/api/' + ep, { method: 'POST', body: JSON.stringify(data), headers: { 'content-type': 'application/json' } })); return r.json(); }
  const r = await fetch(base + '/api/' + ep, { method: 'POST', body: JSON.stringify(data), headers: { 'content-type': 'application/json' }, signal: AbortSignal.timeout(30000) });
  const t = await r.text(); try { return JSON.parse(t); } catch { return { error: 'HTTP ' + r.status + ' ' + t.slice(0, 120) }; }
}
const linkCache = new Map();
async function resolves(u) {
  if (linkCache.has(u)) return linkCache.get(u);
  let ok = false;
  for (const m of ['HEAD', 'GET']) {
    try { const r = await fetch(u, { method: m, redirect: 'follow', signal: AbortSignal.timeout(12000), headers: { 'user-agent': 'Mozilla/5.0 (wdtrmo link check)' } }); if (r.status < 400 || r.status === 403 || r.status === 429) { ok = r.status < 400 || r.status === 429 || r.status === 403; } if (r.status < 400) break; } catch {}
  }
  linkCache.set(u, ok); return ok;
}
const rows = []; const detail = [];
for (const u of urls) {
  const t0 = Date.now(); const rec = { url: u.url, expect: u.v };
  try {
    const a = await call('analyze', { url: u.url, mode: 'all' });
    if (a.error) throw new Error('analyze: ' + a.error);
    const p = a.profile;
    const ptxt = JSON.stringify(p).toLowerCase();
    rec.vertical = p.vertical; rec.basis = a.basis; rec.engine = a.engine;
    rec.hint = u.hint.filter(h => ptxt.includes(h)).length;
    rec.profile_ok = [].concat(u.v).includes(p.vertical) && rec.hint >= 1;
    const m = await call('match', { profile: p, mode: 'all' });
    if (m.error) throw new Error('match: ' + m.error);
    const ids = m.results.map(e => e.id).slice(0, 24);
    const [sa, sb] = await Promise.all([call('synthesize', { profile: p, ids, part: 'a' }), call('synthesize', { profile: p, ids, part: 'b' })]);
    const an = sa.analogues || [];
    const pind = new Set([...(p.industries || []), ...(p.business_models || []), ...(p.gtm || []), ...(p.challenges || [])]);
    const relevant = an.filter(x => { const e = x.entry; return e && (e.vertical === p.vertical || [...(e.industries || []), ...(e.business_models || []), ...(e.gtm || []), ...(e.challenges || [])].some(f => pind.has(f))); });
    rec.analogues = an.length; rec.relevant = relevant.length;
    rec.insights = (sb.insights || []).length;
    const links = [...new Set([...an.map(x => x.entry?.sources?.[0]?.url), ...(sb.reading || []).map(x => x.entry?.sources?.[0]?.url), ...Object.values({ ...(sa.refs || {}), ...(sb.refs || {}) }).map(r => r.sources?.[0]?.url)].filter(Boolean))].slice(0, 10);
    const ok = await Promise.all(links.map(resolves));
    rec.links = links.length; rec.links_ok = ok.filter(Boolean).length;
    rec.pass = rec.profile_ok && rec.relevant >= 5 && rec.insights >= 5 && rec.links_ok >= 5;
    rec.sec = ((Date.now() - t0) / 1000).toFixed(1);
    detail.push({ url: u.url, profile: { one_liner: p.one_liner, vertical: p.vertical, industries: p.industries, business_models: p.business_models, gtm: p.gtm, challenges: p.challenges }, headline: sa.headline,
      analogues: an.slice(0, 7).map(x => x.entry.title + ' [' + x.entry.kind + '/' + x.entry.vertical + ']'), insights: (sb.insights || []).slice(0, 5).map(x => x.insight), reading: (sb.reading || []).slice(0, 5).map(x => x.entry.title + ' — ' + x.entry.sources[0].url), bad_links: links.filter((l, i) => !ok[i]) });
  } catch (e) { rec.pass = false; rec.error = String(e.message || e).slice(0, 160); }
  rows.push(rec);
  console.log(rec.pass ? 'PASS' : 'FAIL', u.url, JSON.stringify(rec));
}
const pass = rows.filter(r => r.pass).length;
const stamp = new Date().toLocaleString('en-US', { timeZone: 'America/Los_Angeles' }) + ' PT';
let md = `## Run ${stamp} — ${base} — ${pass}/${rows.length} pass\n\n| URL | expect | got | basis | profile | relevant analogues | insights | links ok | sec | result |\n|---|---|---|---|---|---|---|---|---|---|\n`;
for (const r of rows) md += `| ${r.url} | ${r.expect} | ${r.vertical || '-'} | ${r.basis || '-'} | ${r.profile_ok ? 'ok' : 'x'} | ${r.relevant ?? '-'} | ${r.insights ?? '-'} | ${r.links_ok ?? '-'}/${r.links ?? '-'} | ${r.sec || '-'} | ${r.pass ? 'PASS' : 'FAIL ' + (r.error || '')} |\n`;
fs.mkdirSync('/workspace/wdtrmo/eval', { recursive: true });
fs.appendFileSync('/workspace/wdtrmo/eval/results.md', md + '\n');
fs.writeFileSync('/workspace/wdtrmo/eval/last_detail.json', JSON.stringify(detail, null, 1));
console.log(`\n${pass}/${rows.length} pass`);
