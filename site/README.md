# What does this remind you of? — static demo (v3)

Visual system adapted from the OpenLandingPage gallery template **VYRA** (cool paper, navy ink, system sans, one cyan accent). The wave-field studio and Georgia serif accents from that template are not used. Source is static HTML/CSS/JS; no build step.

- `index.html` — short landing page (hero, one input, example chips, section links, footer)
- `app.html` — matcher, index, playbooks, scripted chatbot
- `open.html` — licences, planned sources, what’s real vs mocked
- `styles.css`, `app.js`, `data.js`

A query on the landing form goes to `app.html?q=...` and auto-runs.

The previous editorial version is backed up at `/workspace/wdtrmo/demo-site-v2-editorial`.

Run locally: `python3 -m http.server` in this folder.
