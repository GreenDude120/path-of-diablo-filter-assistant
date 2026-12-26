# Path of Diablo Filter Assistant

A plugin that teaches AI assistants to create, edit, review, and troubleshoot **Path of Diablo** loot filters (`.filter`) from plain-language requests.

Works on three platforms from a single repository:

- **ChatGPT / Codex** — discovered via the root `plugin.json`, `.codex-plugin/plugin.json`, and `agents/openai.yaml`
- **Claude** — discovered via `.claude-plugin/plugin.json` (skills auto-detected from `skills/`)
- **DeepSeek Harness (DSH)** — a bundle registered by the root `package.json` + `cordis.patch.yml` + `locale/`; `index.js` registers the skill from this package's `skills/` directory.

## What's inside

| Path | Purpose |
|---|---|
| `skills/pod-loot-filter/SKILL.md` | The skill: workflow for understanding requests, editing filters, validating, and delivering for import |
| `skills/pod-loot-filter/references/language.md` | Filter language reference (syntax, expressions, text side, `EnableIf`/`EndIf` gating blocks) |
| `skills/pod-loot-filter/references/idioms.md` | Structure idioms distilled from community filters |
| `skills/pod-loot-filter/references/validation.md` | Static validation checklist and bundled tooling guide |
| `skills/pod-loot-filter/examples/` | Example filters (KyvFilter, EndgameFilter) |
| `skills/pod-loot-filter/tools/` | `pod_filter_tokenizer.py` — approximate syntax-highlighting/reference validator (not the game engine), lookup tables, and the editor highlighting spec |