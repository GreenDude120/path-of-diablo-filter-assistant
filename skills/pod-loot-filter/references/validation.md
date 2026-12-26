# Validating a generated filter

Static checks before delivery (testing in game is manual — the user drops the file in `<game>/filter/` and loads it; in-game load messages are green = clean, orange = errors/warnings; "Print filter errors" setting logs details to the message log).

## Bundled tooling

`tools/` (relative to this skill's root) holds:

- `pod_filter_tokenizer.py` — executable tokenizer spec for the filter language (zones: expressions, text, styles, macros).
- `pod_filter_lookups.json` — all lookup tables: keyword/variable/function sets, color constants, substitutions, style attributes, plus `item_codes_seen_in_real_filters` (654 codes) as a seed list.
- `PoD Loot Filter Editor Syntax Highlighting Spec.md` — the rules doc, error/warning taxonomy (§7), golden cases (§8), and 9 open questions (§9).

Run the tokenizer over a generated file when Python is available; expect 0 overlapping tokens, 0 unclassified characters, and resolve every `<<Style>>`/`%!Macro!%`/`%SUBST%` reference. The 654-code seed is not the full item-code table (wiki Codes page + gmstemple link are broader) — an unknown code is a *warning* to verify, not proof of error.

## Manual checklist (always)

1. **Every `%SUBST%`/`%COLOR%` resolves** against the constants table — catch transpositions (`%ORANEG%`) and near-misses; unknown ones render as literal text in game.
2. **Every item code exists** (case-sensitive, lowercase) and every variable/function is in the documented sets.
3. **Parentheses balanced**; every OR/AND group parenthesized; no arithmetic (`+ - * /`) — unsupported/unverified.
4. **Ordering audit**: for each hide rule, list what it can swallow from rules below; specific-before-general; catch-alls last; `%CONTINUE%` chains terminate.
5. **Style/macro/note references resolve**: every `<<X>>`, `<:X:...>`, `{{X}}`, `%!X!%` has a definition above or beside its use.
6. **`EnableIf`/`EndIf` balanced** and properly nested.
7. **Fail-open awareness**: a typo'd expression evaluates true — so a broken *hide* rule shows junk (loud, noticeable) while a broken *show/style* rule silently under-shows. Prioritize auditing hide rules.
8. **Notes**: `{`/`}` balanced in the text portion; `{note}` and style may come in either order, one style max per line (observed convention).

## Known-unverified (from spec §9 — ask the user / test in game before relying on)

Mid-line `//` comments in all body types; case-insensitivity (assume sensitive); `%STR%`-style integer substitutions; full `STORAGE()` constant set; `CSKILLS()` class codes; args of `ITEMLIST()/ITYPE()/SKILLS()/REQCLASS()`; arithmetic ops; combining `<<Style>>` + `<:Style:...>` on one line; exact palette RGB values.