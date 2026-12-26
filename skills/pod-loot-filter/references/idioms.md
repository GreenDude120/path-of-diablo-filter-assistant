# Structure idioms from real community filters

Distilled from KyvFilter 3.0, PiLLLa, South Park, Beavis.PTR, mac (community filters; KyvFilter and EndgameFilter are bundled, in `examples/`). KyvFilter is the richest feature showcase but no single filter is the language bible.

## Canonical file layout (top to bottom)

1. **Header**: `//---- FilterName vX` banner, `Attribute[Author/Name/Version/Date]`, optional `Attribute[FilterLevels]` blurb, `FilterLevel[n]: name` lines, `Option[IgnoreMissingSounds]: True`.
2. **ItemStyle block**: every notification style defined up front (border color/size, background, notification color/priority/sound, map icon). Real filters define ~10–15 named tiers (e.g. `HUNIQUE`, `UNIQUE`, `SET`, `BASE`, `HRUNE`, `RUNE`, `MRUNE`, `MAGIC`, `SPECIAL`, `CRAFT`, `GEM`, `GAMBLING`) and reference them everywhere with `<<NAME>>`.
3. **TextMacro block**: decorative tier banners (`%!TOPTIER!%` rainbow `O` rows), common suffixes (`%!ILVL!%`, `%!SOCK!%`, `%!PRICE!%`, `%!BASENAME!%`), and affix display macros (`%!LIFE!%` = `Life%RED%[%WHITE%%STAT(7,0)%%RED%]`).
4. **Rules**, general → specific, grouped by banner comments (`//-------------------------------------------------------- RUNES`).
5. **Catch-alls last**: e.g. `ItemDisplay[UNI ID]: %NAME%`, graded unique catch-alls (`NORM/EXC/ELT UNI !ID FILTERLVL<3`).

## Patterns worth copying

- **Tiered value via styles + macros**: one `ItemStyle` per value tier; rules pick a tier by condition. Rune tiers: low runes plain, mid runes `<<MRUNE>>`, high `<<RUNE>>`, top `<<HRUNE>>` with `%!TOPTIER!%` banners.
- **Affix chaining with `%CONTINUE%`**: for charms/rings/amulets, a first line sets the base name (`%BLUE%Small Charm%CONTINUE%`), then one line per affix appends (`%!LIFE!% %BLUE%%NL%%NAME%%CONTINUE%`), terminated by a later general rule. Every chained line must end in `%CONTINUE%` or the chain dies.
- **Hide-by-empty-name with a comment marker**: `ItemDisplay[gcg CLVL>29]: //- HIDES` — the empty name hides; the comment documents intent. Prefer an explicit `%HIDE%`-style comment over a mystery blank.
- **Inline note = recipe/crafting info**: `{%ORANGE%SPIRIT: %SAGE%TAL+THUL+ORT+AMN}` on crafting-base rules so the player sees the runeword recipe in the item tooltip.
- **Crafting bases**: `NMAG !ETH !ID/ID MAG <code> ILVL>71 FILTERLVL<3` pairs (unidentified + identified variants), with `MapIcon` via `<:CRAFT: MapIcon = 74>` inline override of the global `CRAFT` style.
- **Gated by level/progression**: `CLVL<30` show / `CLVL>29` hide pairs for early gems; `FILTERLVL` conditions so strict levels drop potions/low runes.
- **Level-scaled gold**: `ItemDisplay[GOLD>2500]: %NAME%` then hides scaled by CLVL bands.
- **Gaming-related shopping rules**: gambling targets (`EQ7 !ID ILVL=1`), BO sticks (`TABSK34=3`), class gloves with `IAS=20 AND TABSKx=3`.
- **Enlarged clickable label** (no font-size attribute exists): pad `%NAME%` with `%NL%`, runs of spaces, and decorative glyphs (e.g. benzene/hexagon `⌬`) on one or more lines — the label grows and stays clickable. Example from a real filter: `ItemDisplay[SYNTH !ETH SOCK>0]: %NL% %GRAY%⌬ %LIGHT_GRAY%⌬ %GOLD%⌬       %NAME%%CORAL%[%SOCKETS%]       %GOLD%⌬%LIGHT_GRAY% ⌬ %GRAY%⌬ <<Synth>>`. Pair with a border/notification `ItemStyle`. The glyphs are arbitrary Unicode; copy them verbatim from a real filter rather than retyping.
- **Deprecated actions still seen** (Beavis/mac): `%MAPICON(50,0)%%NOTIFY(ITEM,HIGH)% %NOTIFYSOUND(2664,HIGH)%` inline. Prefer `ItemStyle` + `<<>>` for new filters, but don't flag these as errors when auditing old ones.
- **`UNIQUE("Name")` / `SKILL("Name")`** quoted-name matching for specific uniques/skills; `SK44>1` numeric skill ids also work.
- **`!SOCK=1 !SOCK=2`** style negation chains (implicit AND of negations) are idiomatic for "sockets not in {1,2}".

## Ordering rules (the #1 audit target)

- Specific before general within a group; catch-alls (`UNI`, `MAG ID jew`, `RARE rin`) only at the end.
- A hide rule placed *above* a show rule for the same items kills the show rule. Check every hide's blast radius against rules below it.
- `%CONTINUE%` chains must terminate; an unterminated chain leaks accrual into later rules.
- `EnableIf` blocks: group a category's progressive rules inside one block (runes example in the wiki) for both clarity and performance.

## Performance notes (from wiki "Optimizing")

- Short-circuit evaluation: cheapest/most specific checks first (`WP8` before `SOCK>3`; item code before expensive stat functions).
- Start style blocks with a base-type check; keep a rule's chain close to its terminator.
- Ensure each group has a terminating rule so evaluation stops early.