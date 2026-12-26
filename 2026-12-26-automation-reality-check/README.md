# Automation Reality Check

[Live calculator](https://automation-reality-check.fruitypeach16.chatgpt.site) · English / Español

A free, browser-local calculator of the economics of a workflow automation. It counts human review, expected failure rework, variable cash cost, fixed monthly cost and setup. Separate capacity released (hours), actual recurring cash expense and estimated economic value. Break-even is not a guarantee of savings or revenue.

## Quick start

Open the live calculator, or serve `dist/` locally with `python3 -m http.server 8000 --directory dist`. No dependencies, account, model calls, or tracking. The page never transmits inputs.

`node test.mjs` exercises the deterministic formula and input bounds. `dist/calc.mjs` can be imported directly by an agent or script; see `dist/example.json` and `dist/llms.txt`.

Example: 100 tasks/month, manual 20 min, review 5 min, 15% failed with 20 min extra rework, €30/hour, €0.25 per task, €20 fixed and eight setup hours. The inputs are synthetic: 20 human hours released, €45 cash cost, €555 estimated monthly value, €240 setup, about 0.43 months economic payback. It is not necessarily €555 cash saved.

MIT license (repository root).

The hosted version includes an installable web-app manifest and caches its own static assets for offline use after initial load. The local mirror contains the PWA files as well.
