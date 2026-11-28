# What does this remind you of?

**Live:** https://whatdoesthisremindyouof.com

Paste a website (or a one-line description) of a business, VC firm, political campaign or ad agency. The engine reads the
site, profiles it in a controlled vocabulary, and retrieves the companies, campaigns, ads, essays, books and podcast
episodes it rhymes with from a ~15,600-entry archive — then ranks analogues, risks, insights, a dated playbook and
further reading, every claim linked to its source.

* How ranking works: [INSIGHT-ALGORITHM.md](INSIGHT-ALGORITHM.md)
* Eval loop (36 URLs across business/VC, politics, advertising): `eval/urls.json`, `node eval/run_eval.mjs <base|local>`

## Layout

| Path | What |
|---|---|
| `site/` | Static frontend (index, app = Match / Explore / Ask, open source page) |
| `netlify/functions/*.mjs` | `/api/analyze`, `/api/match`, `/api/synthesize`, `/api/search`, `/api/chat` |
| `netlify/functions/lib/` | site reader, profile (LLM + heuristic), retrieval & scoring (`rank.mjs`), synthesis |
| `netlify/functions/data/` | bundled corpus (gzipped JSON) + int8 vectors — loaded once per warm function |
| `pipeline/` | harvesters (Wikipedia, podcasts, essays/trade press, books, FEC), enrichment, index build |
| `data/enriched/` | normalised entries (derived text, CC BY 4.0) |
| `data/vocab.json` | the controlled vocabulary |

## Run it

```bash
npm i -g netlify-cli
netlify dev                      # site + functions locally
node eval/run_eval.mjs local     # in-process eval
```

`GEMINI_API_KEY` (optional, server-side only) enables the model path for profiles, synthesis and chat. Without it — or if
the key is out of quota — everything falls back to the LLM-free path (rules + archive neighbours for the profile,
lesson ranking for synthesis, retrieval-only chat).

Rebuild the index: `pip install fastembed numpy` then `python3 pipeline/build_index.py` (embeds with `BAAI/bge-small-en-v1.5`, cached).

## Licences

Code MIT ([LICENSE](LICENSE)). Data: see [DATA-LICENSE.md](DATA-LICENSE.md).
