# What does this remind you of?

**Live site:** [whatdoesthisremindyouof.com](https://whatdoesthisremindyouof.com)

Paste a website (or a one-line description) of a business, VC firm, political campaign, or ad agency. The engine reads the site, profiles it in a controlled vocabulary, and retrieves the companies, campaigns, ads, essays, books, and podcast episodes it rhymes with from a ~15,600-entry archive. It then ranks analogues, risks, insights, a dated playbook, and further reading — every claim linked to its source.

## How matching works

1. **Profile** the pasted site (or a fallback description / Wikipedia lead).
2. **Retrieve** similar archive entries with hybrid search: BM25 keywords plus two rounds of pseudo-relevance feedback over bundled embeddings (no query-time model required).
3. **Score** each candidate (semantic, tag overlap, lexical, transferability, source quality, vertical, recency).
4. **Diversify** the list (MMR, source caps, guaranteed success/failure/book/podcast/essay slots).
5. **Synthesize** ranked insights and a playbook. If a Gemini key is set server-side, an LLM writes the synthesis and may cite only retrieved entries; otherwise lessons from those entries are ranked by retrieval strength and overlap with the profile.

The weights, stages, and fallbacks are documented in [INSIGHT-ALGORITHM.md](INSIGHT-ALGORITHM.md).

## Licences

- **Code:** MIT ([LICENSE](LICENSE))
- **Derived summaries, lessons, and tags:** CC BY 4.0 (see [DATA-LICENSE.md](DATA-LICENSE.md)). Wikipedia excerpts remain CC BY-SA 4.0 with attribution. Copyrighted works are cited and linked; no full text or transcripts are stored.

## Run it locally

```bash
npm i -g netlify-cli
netlify dev                      # site + functions
node eval/run_eval.mjs local     # in-process eval (36 URLs)
```

`GEMINI_API_KEY` is optional and must stay server-side (Netlify function env). Without it, or when the key is out of quota, the LLM-free path runs automatically.

Rebuild the index: `pip install fastembed numpy`, then `python3 pipeline/build_index.py` (embeds with `BAAI/bge-small-en-v1.5`, cached). Raw harvest text lives in `data/raw/` and is gitignored.
