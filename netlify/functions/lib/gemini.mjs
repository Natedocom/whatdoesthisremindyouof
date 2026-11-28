// Minimal Gemini REST client (server-side only; key comes from env GEMINI_API_KEY).
const BASE = 'https://generativelanguage.googleapis.com/v1beta/models/';
export const MODELS = {
  fast: process.env.WDTRMO_MODEL_FAST || 'gemini-3.5-flash-lite',
  smart: process.env.WDTRMO_MODEL_SMART || 'gemini-3.5-flash',
  embed: 'gemini-embedding-001',
};
function key() {
  const k = process.env.GEMINI_API_KEY;
  if (!k) throw new Error('GEMINI_API_KEY missing');
  return k;
}
// Availability tracking: when the key is out of credit / rate limited, skip the model for a while and
// let callers fall back to the LLM-free path instead of making users wait for a failing call.
let downUntil = 0, downReason = '';
export function llmStatus() { return { available: !!process.env.GEMINI_API_KEY && Date.now() > downUntil && process.env.WDTRMO_LLM !== 'off', reason: downReason }; }
function markDown(status, msg) { if ([401, 402, 403, 429].includes(status)) { downUntil = Date.now() + (status === 429 ? 60_000 : 600_000); downReason = `${status} ${msg}`.slice(0, 160); } }
async function post(url, body, timeoutMs) {
  const ctl = new AbortController();
  const t = setTimeout(() => ctl.abort(), timeoutMs);
  try {
    const r = await fetch(url, { method: 'POST', headers: { 'content-type': 'application/json', 'x-goog-api-key': key() }, body: JSON.stringify(body), signal: ctl.signal });
    const j = await r.json().catch(() => ({}));
    if (!r.ok) { const m = (j.error && j.error.message || '').slice(0, 200); markDown(r.status, m); throw Object.assign(new Error(`gemini ${r.status}: ${m}`), { llm: true }); }
    return j;
  } finally { clearTimeout(t); }
}
export async function generate({ prompt, system, schema, model = MODELS.fast, temperature = 0.3, timeoutMs = 20000, tools, json = true, thinking = 'minimal', maxTokens = 8192 }) {
  const body = {
    contents: Array.isArray(prompt) ? prompt : [{ role: 'user', parts: [{ text: prompt }] }],
    generationConfig: { temperature, maxOutputTokens: maxTokens },
  };
  if (json) body.generationConfig.responseMimeType = 'application/json';
  if (schema) body.generationConfig.responseSchema = schema;
  if (thinking && model.startsWith('gemini-3')) body.generationConfig.thinkingConfig = { thinkingLevel: thinking };
  if (system) body.systemInstruction = { parts: [{ text: system }] };
  if (tools) body.tools = tools;
  const j = await post(`${BASE}${model}:generateContent`, body, timeoutMs);
  const cand = j.candidates && j.candidates[0];
  const text = cand && cand.content && cand.content.parts ? cand.content.parts.map(p => p.text || '').join('') : '';
  const grounding = cand && cand.groundingMetadata;
  if (!json) return { text, grounding, usage: j.usageMetadata };
  let data = null;
  try { data = JSON.parse(text); } catch {
    const m = text.match(/[\[{][\s\S]*[\]}]/); if (m) { try { data = JSON.parse(m[0]); } catch {} }
  }
  if (data == null) throw new Error('gemini returned non-JSON');
  return { data, grounding, usage: j.usageMetadata };
}
export async function embed(texts, task = 'RETRIEVAL_QUERY', timeoutMs = 8000) {
  const body = { requests: texts.map(t => ({ model: 'models/' + MODELS.embed, content: { parts: [{ text: String(t).slice(0, 6000) }] }, taskType: task, outputDimensionality: 768 })) };
  const j = await post(`${BASE}${MODELS.embed}:batchEmbedContents`, body, timeoutMs);
  return j.embeddings.map(e => {
    const v = Float32Array.from(e.values); let n = 0; for (const x of v) n += x * x; n = Math.sqrt(n) || 1;
    for (let i = 0; i < v.length; i++) v[i] /= n; return v;
  });
}
