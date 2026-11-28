# The insight algorithm

How *What does this remind you of?* turns a URL into ranked analogues, risks, insights, a playbook and reading.
All code lives in `netlify/functions/lib/`. Every weight below is a named constant you can tune.

```
URL ──▶ 1 profile ──▶ 2 hybrid retrieval ──▶ 3 scoring ──▶ 4 diversified selection ──▶ 5 synthesis + insight rank
        (site.mjs,      (rank.mjs:            (rank.mjs:     (rank.mjs: MMR, caps,       (synth.mjs / heuristic.mjs)
        profile.mjs)     BM25 + dense PRF)     7 signals)     outcome/format slots)
```

## 0. The archive

~15k entries across **business & VC**, **politics** and **advertising**: Wikipedia company/campaign/ad pages,
founder & investor essays (Paul Graham, First Round, YC, NFX, a16z), ad-industry case studies (D&AD, Effie, Campaign/AMI,
Digiday, Tubefilter, Passionfruit, The Wing/TWG, Cannes), 48 business/marketing/politics podcasts (5k+ episodes),
350 books validated against Open Library, and FEC presidential fundraising data.

Every entry is normalised to one schema: title, kind, vertical, summary, story, 2–4 derived lessons, contrarian lesson,
outcome (success / failure / mixed), year, transferability 1–5, and tags from a **controlled vocabulary**
(`data/vocab.json`): industries, business models, stages, go-to-market channels, challenges. Entries enriched by the
model carry derived lessons; "extractive" entries (Wikipedia lead + salient sentences, article snippets) carry
regex-inferred tags and are slightly penalised until they are enriched.

Each entry has a 384-d `bge-small-en-v1.5` embedding, int8-quantised and bundled with the function (`vectors.bin`,
`scales.bin`, `corpus.json.gz`, ~10 MB total) — no database round-trip, ~5 ms search.

## 1. Profile (`profile.mjs`, `site.mjs`, `heuristic.mjs`)

Server-side we fetch the homepage plus up to two internal pages (about / pricing / work), with an SSRF guard and a
`www.` retry. The page text becomes a structured profile in the same vocabulary as the archive:
name, one-liner, offer, customer, pricing, vertical, is_vc, industries, business models, stage, GTM, challenges,
keywords and 3–5 "analogue queries".

* **Model path** (Gemini, JSON schema): reads the pages; if the fetch fails it uses search grounding on the domain.
* **No-model path** (automatic when the model is unavailable): keywords by TF-IDF against the archive vocabulary;
  vertical = rule density (e.g. "paid for by", "donate", "agency", "creators", "portfolio") + a vote of the 30 nearest
  archive neighbours; facets = neighbour votes (same vertical weighted 2.5×) plus pattern rules
  (`from $1,999` / `no retainer` → productized service, `creators apply` → marketplace, …).

## 2. Hybrid retrieval (`semantic()`)

1. **BM25** over the profile's keywords (×2), analogue queries, one-liner, offer, customer and tags.
2. **Pseudo-relevance feedback in embedding space**: the 20 best lexical hits form a weighted centroid
   (weights = (bm25/max)²); every document's cosine to it is the dense score.
3. Round 2: re-seed with the 12 best of `0.6·dense + 0.4·lexical`, recompute the centroid.

This finds conceptually similar cases that share no words with the site (e.g. a street-interview ad studio →
Dove Real Beauty, man-on-the-street ad formats, UGC creator marketplaces) without needing an embedding model at
query time. Candidates = top 450 dense ∪ top 150 lexical.

## 3. Scoring

```
score = 0.40·semantic + 0.22·facet + 0.12·lexical + 0.08·transferability
      + 0.08·source quality + 0.06·vertical match + 0.04·recency
      − 0.04 (person page) − 0.025 (extractive entry) − 0.02 (generic concept with weak facet match)
```

* **facet** = IDF-weighted overlap per facet — industries .30, business model .24, challenges .20, GTM .16, stage .10 —
  damped for entries with many tags (`min(1, 1.6/√|tags|)`), so rare, specific shared tags count most.
* **source quality** priors: Paul Graham / FEC .9, books/First Round/YC/NFX/Effie .85, D&AD/a16z .8, Wikipedia .75,
  trade press .62–.72, podcasts .6.
* **vertical** 1.0 same vertical (or VC↔VC), 0.35 otherwise — cross-vertical analogues are allowed, just discounted.
* **recency** favours post-2014 cases for fast-moving industries (creator economy, social, AI, crypto, ad services,
  political campaigns).

## 4. Diversified selection

* **MMR** (λ = 0.78) using document-document cosine, so the list isn't ten versions of one story.
* **Group caps** in the first 24: ≤ 2 episodes per podcast show, ≤ 4 per non-Wikipedia source.
* **Slot guarantees** in the top 14: at least one failure, one success, one contrarian lesson, one book, one podcast
  episode and one essay/article — history that worked *and* history that didn't.

## 5. Synthesis and the insight rank

* **Model path**: the top 24 entries go to the model in two parallel calls (A: headline, 7 analogues with
  why-similar / why-different / takeaway / applicability, 4–5 risks; B: 7 insights with action and evidence ids,
  a dated playbook, reading). The model may cite **only retrieved ids**; anything else is dropped.
  **Final insight rank = 0.7 × model-judged applicability + 0.3 × retrieval strength of its evidence.**
* **No-model path**: analogues = top case-type entries with shared-tag explanations; risks = failure/mixed entries'
  stories and lessons; insights = every lesson from the top 26 entries scored by
  `retrieval strength × (0.6 + 0.1·transferability) × position decay + token overlap with the profile`, deduplicated
  by Jaccard > 0.35 and one per entry; playbook buckets the top insights by horizon and adds one contrarian bet;
  reading = books, podcasts, essays and articles from the ranked set.

Every claim on the page links to the entry it came from, and every entry links to its source.

## Ask (chat)

`/api/chat` retrieves with the same pipeline (profile context + the question), then answers only from retrieved entries
with `[eXXXXXXXX]` citations; without the model it returns the ranked entries and their lessons.

## Licensing

Code MIT. Derived summaries/lessons CC BY 4.0. Wikipedia excerpts CC BY-SA 4.0 with attribution. For copyrighted
works (books, essays, podcasts, trade articles) we store only a citation, a short derived insight and a link.
