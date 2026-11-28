// Fetch a pasted URL (plus up to 2 informative internal pages) and extract readable text. No dependencies.
const UA = 'Mozilla/5.0 (compatible; whatdoesthisremindyouof/1.0; +https://whatdoesthisremindyouof.com/open.html)';
export function normalizeUrl(raw) {
  raw = String(raw || '').trim(); if (!raw) return null;
  try { const u = new URL(/^[a-z]+:\/\//i.test(raw) ? raw : 'https://' + raw); if (!u.hostname.includes('.')) return null; if (!/^https?:$/.test(u.protocol)) return null;
    const h = u.hostname.toLowerCase();
    if (/^(localhost|127\.|10\.|192\.168\.|169\.254\.|0\.)/.test(h) || /^172\.(1[6-9]|2\d|3[01])\./.test(h) || h.endsWith('.internal') || h.endsWith('.local')) return null;
    return u; } catch { return null; }
}
const BROWSER_UA = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36';
async function get(url, ms, ua = UA) {
  const ctl = new AbortController(); const t = setTimeout(() => ctl.abort(), ms);
  try {
    const r = await fetch(url, { headers: { 'user-agent': ua, 'accept-language': 'en-US,en;q=0.9', accept: 'text/html,application/xhtml+xml' }, redirect: 'follow', signal: ctl.signal });
    const ct = r.headers.get('content-type') || '';
    if (!r.ok || !/html|xml|text/.test(ct)) return { ok: false, status: r.status, url: r.url };
    const reader = r.body.getReader(); let size = 0; const chunks = [];
    while (true) { const { done, value } = await reader.read(); if (done) break; size += value.length; chunks.push(value); if (size > 1_500_000) { ctl.abort(); break; } }
    const html = new TextDecoder().decode(Buffer.concat(chunks.map(c => Buffer.from(c))));
    return { ok: true, status: r.status, url: r.url, html };
  } catch (e) { return { ok: false, status: 0, error: String(e.name || e) }; } finally { clearTimeout(t); }
}
const ENT = { amp: '&', lt: '<', gt: '>', quot: '"', apos: "'", nbsp: ' ', '#39': "'", rsquo: '’', lsquo: '‘', ldquo: '“', rdquo: '”', mdash: '—', ndash: '–', hellip: '…' };
const dec = (s) => s.replace(/&(#x?[0-9a-f]+|[a-z0-9]+);/gi, (m, g) => g[0] === '#' ? String.fromCodePoint(g[1] === 'x' || g[1] === 'X' ? parseInt(g.slice(2), 16) : parseInt(g.slice(1), 10)) : (ENT[g.toLowerCase()] ?? m));
export function extract(html) {
  const meta = (name) => { const m = html.match(new RegExp(`<meta[^>]+(?:name|property)=["']${name}["'][^>]*>`, 'i')); if (!m) return ''; const c = m[0].match(/content=["']([^"']*)["']/i); return c ? dec(c[1]) : ''; };
  const title = dec((html.match(/<title[^>]*>([\s\S]*?)<\/title>/i) || [])[1] || '').trim();
  const desc = meta('description') || meta('og:description');
  const ogt = meta('og:title'); const site = meta('og:site_name');
  let body = html.replace(/<(script|style|noscript|svg|template|iframe)[\s\S]*?<\/\1>/gi, ' ').replace(/<!--[\s\S]*?-->/g, ' ');
  const heads = [...body.matchAll(/<h[1-3][^>]*>([\s\S]*?)<\/h[1-3]>/gi)].map(m => dec(m[1].replace(/<[^>]+>/g, ' ')).replace(/\s+/g, ' ').trim()).filter(Boolean).slice(0, 25);
  const text = dec(body.replace(/<br\s*\/?>/gi, '\n').replace(/<\/(p|div|li|h\d|section|article|tr)>/gi, '\n').replace(/<[^>]+>/g, ' ')).replace(/[ \t\f\r]+/g, ' ').replace(/\n\s*\n+/g, '\n').trim();
  const links = [...html.matchAll(/<a[^>]+href=["']([^"'#]+)["'][^>]*>([\s\S]*?)<\/a>/gi)].map(m => ({ href: m[1], text: dec(m[2].replace(/<[^>]+>/g, ' ')).replace(/\s+/g, ' ').trim() }));
  return { title, desc, ogt, site, heads, text, links };
}
const GOOD = /(about|story|mission|who-we-are|company|services|what-we-do|work|case|clients|pricing|product|platform|how-it-works|solutions|team|issues|platform|priorities|meet|portfolio|thesis|approach)/i;
// Last resort for JS-only or bot-walled sites: a public reader that renders the page and returns markdown.
async function viaReader(u, ms = 4500) {
  const ctl = new AbortController(); const t = setTimeout(() => ctl.abort(), ms);
  try {
    const r = await fetch('https://r.jina.ai/' + u.href, { headers: { accept: 'text/plain', 'x-timeout': String(Math.max(2, Math.floor(ms / 1000) - 1)) }, signal: ctl.signal });
    if (!r.ok) return null; const md = await r.text();
    const title = (md.match(/^Title:\s*(.*)$/m) || [])[1] || '';
    if (/just a moment|attention required|access denied|enable javascript/i.test(title + md.slice(0, 600))) return null;
    const body = md.split(/Markdown Content:\s*/)[1] || md;
    const text = body.replace(/!\[[^\]]*\]\([^)]*\)/g, ' ').replace(/\[([^\]]*)\]\([^)]*\)/g, '$1').replace(/[#*_>`|]+/g, ' ').replace(/[ \t]+/g, ' ').replace(/\n\s*\n+/g, '\n').trim();
    const heads = [...body.matchAll(/^#{1,3}\s+(.+)$/gm)].map(m => m[1].replace(/\[([^\]]*)\]\([^)]*\)/g, '$1').trim()).filter(Boolean).slice(0, 25);
    if (text.length < 200) return null;
    return { ok: true, host: u.hostname.replace(/^www\./, ''), title, description: '', site_name: '', headings: heads, pages: [{ url: u.href, title, text: text.slice(0, 8000) }], via: 'reader' };
  } catch { return null; } finally { clearTimeout(t); }
}
// Time-boxed: all strategies race so the whole read stays well under the function time limit (~6s worst case).
export async function readSite(raw, { budgetMs = 6500 } = {}) {
  const u = normalizeUrl(raw); if (!u) return { ok: false, reason: 'bad_url' };
  const t0 = Date.now();
  const www = !/^www\./i.test(u.hostname) ? new URL(u.href.replace('://' + u.hostname, '://www.' + u.hostname)) : null;
  const tries = [get(u.href, 4500, UA), get(u.href, 4500, BROWSER_UA)]; if (www) tries.push(get(www.href, 4500, BROWSER_UA));
  const good = (r) => r && r.ok && r.html && r.html.length > 1500;
  let home = await new Promise((res) => { let left = tries.length; const all = [];
    tries.forEach(p => p.then(r => { all.push(r); if (good(r) && r.html.length > 6000) res(r); if (--left === 0) res(all.filter(x => x.ok).sort((a, b) => b.html.length - a.html.length)[0] || all[0]); })); });
  const remain = () => budgetMs - (Date.now() - t0);
  if (!home || !home.ok) { const rd = remain() > 1500 ? await viaReader(u, Math.min(4500, remain())) : null; return rd || { ok: false, reason: 'fetch_failed', status: home && home.status, host: u.hostname }; }
  const h = extract(home.html);
  const base = new URL(home.url || u.href);
  const seen = new Set(); const internal = [];
  for (const l of h.links) {
    try { const x = new URL(l.href, base); if (x.hostname.replace(/^www\./, '') !== base.hostname.replace(/^www\./, '')) continue;
      const p = x.pathname.replace(/\/$/, ''); if (!p || p === '' || seen.has(p) || /\.(pdf|jpg|png|zip|mp4)$/i.test(p)) continue; seen.add(p);
      if (GOOD.test(p) || GOOD.test(l.text)) internal.push(x.origin + x.pathname); } catch {}
  }
  const extra = await Promise.all(internal.slice(0, 2).map(href => remain() > 1200 ? get(href, Math.min(2500, remain() - 300), BROWSER_UA) : Promise.resolve({ ok: false })));
  const pages = [{ url: home.url || u.href, title: h.title, text: h.text.slice(0, 7000) }];
  for (let i = 0; i < extra.length; i++) if (extra[i].ok) { const e = extract(extra[i].html); pages.push({ url: extra[i].url, title: e.title, text: e.text.slice(0, 3500) }); }
  const total = pages.reduce((s, p) => s + p.text.length, 0);
  if (total < 400 && remain() > 1500) { const rd = await viaReader(u, Math.min(4000, remain())); if (rd) { rd.description = h.desc; rd.site_name = h.site; if (h.title) rd.title = h.title; return rd; } }
  const metaLen = (h.title || '').length + (h.desc || '').length + h.heads.join(' ').length;
  if (total < 150 && metaLen > 90) { pages[0].text = [h.title, h.desc, ...h.heads, pages[0].text].filter(Boolean).join('\n'); return { ok: true, via: 'meta', host: base.hostname.replace(/^www\./, ''), title: h.title || h.ogt, description: h.desc, site_name: h.site, headings: h.heads, pages }; }
  return { ok: total > 150, reason: total > 150 ? null : 'too_little_text', host: base.hostname.replace(/^www\./, ''), title: h.title || h.ogt, description: h.desc, site_name: h.site, headings: h.heads, pages };
}
