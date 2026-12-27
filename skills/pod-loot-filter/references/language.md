# PoD filter language reference

Condensed from the official wiki pages (Loot Filtration, Advanced Loot Filtration, Loot Filtration Codes), retrieved 2026-12-25. UTF-8 text file, `.filter` extension. Comments: `//` to end of line. Blank lines ignored. Invalid lines are ignored at parse; invalid expressions evaluate **true** (fail-open — never accidentally hide).

## File structure (top-level definitions)

| Syntax | Purpose |
|---|---|
| `ItemDisplay[expr]: text` | Filtering rule: expr decides the match, text is the produced name/note/style |
| `FilterLevel[id]: name` | Names a filter level (shown in game via H menu) |
| `SkillList[name]: skill ids` | Named skill-id group for expressions |
| `ItemList[name]: item codes` | Named item-code group for expressions |
| `Option[name]: value` | Load-time defaults: `DefaultFilterLevel`, `DefaultNotifyLevel`, `IgnoreMissingSounds` |
| `Attribute[name]: value` | Metadata shown on load: `Name`, `Version`, `Author`, `Date` (plus custom ones like `FilterLevels`) |
| `ItemDescription[name]: text` | Reusable note (`{{name}}` to use) |
| `ItemStyle[name]: attrs` | Reusable style (`<<name>>` to use, `<:name: attr = val>` to override inline) |
| `TextMacro[name]: text` | Reusable text (`%!name!%` to use; no nested macros) |
| `Sound[name]: path\|id` | Reusable sound reference |
| `EnableIf[expr]` … `EndIf[]` | Gating block; same expression syntax; nestable; each EndIf matches nearest open EnableIf — see "EnableIf / EndIf gating blocks" below |

**Evaluation order:** top to bottom. Entries evaluate until a *terminating* match; non-terminating matches accrue name/note/style changes for rules below. Most general first, most specific last. If nothing terminates, accrued changes still apply. Ordering does not affect levels, macros, or code/skill lists.

## Expressions

- Sub-expressions joined by `OR` (`||`), `AND` (`&&`), or implicit AND (a space).
- Parentheses group; `!` negates a sub-expression or group.
- Comparisons: `< > = <= >= !=` on integer values.
- A value used without a comparison is truthy when nonzero.
- Always space between a parameterless function and `(` (e.g. `ID (` vs — actually write `ID` bare or `STAT(x,y)` with args; the doc rule is: parameterless function + `(` needs a space).
- Names (quoted strings, e.g. `"Super Healing Potion"`) match item bases by name.

## EnableIf / EndIf gating blocks

An `EnableIf[expr] ... EndIf[]` pair is a **gating region**, not a rule itself — it produces no output of its own:

- If `expr` is false for an item → every rule between the `EnableIf` and its matching `EndIf` is **skipped entirely** (as if they weren't in the filter).
- If true → the region's rules evaluate normally, in file order.
- The expression uses the **same condition grammar as `ItemDisplay[...]`** — every keyword in the ParseTable works (`DIFF`, `PLRCLASS`, `ILVL`, `SKILLS(...)`, `&&`, `||`, `!`, parens…).
- **Nesting works** — scope counting in `FindBlockEnd` pairs inner `EndIf[]`s correctly.
- Ordering is by line number, so the block must physically surround the rules it gates.

Usage example:

```
// Only bother highlighting class-specific gear for a Sorceress
EnableIf[PLRCLASS(SORCERESS)]
    ItemDisplay[ORB]: %BLUE%Nice orb!
    ItemDisplay[CL1 => CL3]: %BLUE%+1 skill orbs are gold here
EndIf[]

// Hell-only region: show high-end chase items only in Hell difficulty
EnableIf[DIFFICULTY == 2]
    ItemDisplay[RUNE:33]: %GOLD%Lo rune!
EndIf[]
```

## Key variables (full list on the wiki Codes page)

- Item codes: 3–4 lowercase letters (`tsc`, `rvs`, `r01`–`r33` runes, `amu`, `rin`, `jew`, `cm1`–`cm3` charms, `box`, `GOLD`). The full code→name table (747 codes from the game's Weapons/Armor/Misc files, names resolved from the ENG string tables with a name-column fallback) is in `tools/item_list.json`.
- Quality: `NMAG MAG RARE SET UNI SYNTH CRAFT INF SUP ETH CORRUPTED RW`.
- Grade: `NORM EXC ELT`. Classes: `BAR DIN DRU NEC SIN SOR ZON`.
- Slots: `WEAPON ARMOR HELM CHEST SHIELD WEAPON BELT BOOTS CIRC GLOVES`.
- Groups: `WP1`–`WP16` (weapons: 1 Axe … 13 Scepter, 14 OneHanded, 15 TwoHanded, 16 Ambihanded), `EQ1`–`EQ7` (1 Helm 2 Chest 3 Shield 4 Gloves 5 Boots 6 Belt 7 Circlet), `CL1`–`CL7` class-specific.
- Values: `CLVL DIFF ILVL ALVL QLVL SOCK GOLD PRICE RES TOTALRES PERCENTILE DEF ED LIFE MANA STR DEX VIT ENR AR IAS FCR FHR FRW MFIND GFIND RUNETIER GEMTIER GEMGRADE MAPTIER POTIONTIER QTY TPSCROLLS IDSCROLLS AREALVL LEVEL NOTIFYLVL FILTERLVL PLRCLASS`.
- Booleans: `ID ARMOR WEAPON POTION RUNE GEM MAP QUEST SPECIAL ETH ETHEREAL CRAFTED RARE MAG NMAG UNI SET SUP INF NORM EXC ELT HARDCORE GEMMED FOOLS SYNTH`.
- Skills: `ALLSK`, `CLSK0`–`CLSK6` (class skills), `TABSK<id>` (tab skills; ids on wiki), `SK<id>` or `SKILL("Name")`, `OSKILL()`, `CHSK<id>`/`CHARGES()`, `CSKILLS(<class>[,tab])`, `CTCSKILL()`, `MAXSKILLS()`, `MAXOSKILLS()`.
- Stat access: `STAT(<statid>,<param>)` for item stats (e.g. `STAT(7,0)` = +life, `STAT(39,0)` = fire res, `STAT(91,0)` = req%, `STAT(105,0)` = FCR); `CHARSTAT(<id>)` for character stats. The full ID→name table (340 stats, resolved from the game's `ItemStatCost.txt` plus the ENG string tables) is in `tools/stat_list.json`: each entry has `id`, `stat` (key), and resolved `name`; two-part strings are joined with a single space and `%d`/`%s` placeholders are kept as-is. Common item stat ids: 0 str, 1 en, 2 dex, 3 vit, 7 maxhp, 9 maxmana, 19 tohit, 21/22 min/max damage, 39–46 resistances, 68 attack rate, 79 gold bonus, 80 magic find, 86 life on kill, 91 req%, 93 FBR(?), 96 FRW, 99 FHR, 102 FBR, 105 FCR, 110 poison resist len, 114 damage to mana.
- `STORAGE(<where>)`: `INV EQUIPPED STASH CUBE TRADE BELT MERC SHOP GAMBLE GROUND` (where the item is).
- `FILTERLVL` / `NOTIFYLVL`: current in-game filter/notify level. `UNIQUE("Name")` matches a specific unique.

## Text (name/note) side

- `%NAME%` current name; `%FULLNAME%`, `%BASENAME%`, `%ITEMNAME%`, `%RWNAME%`, `%PREVIOUS%`.
- Values: `%PRICE% %ILVL% %SOCKETS% %CODE% %RUNENAME% %RUNETIER% %GEMTIER% %GEMTYPE% %MAPTIER% %POTIONTIER% %ALVL% %QLVL% %QTY% %DEF% %RES% %TOTALRES% %PERCENTILE% %LVLREQ% %REQLEVEL% %WPNSPD% %RANGE% %CLASS% %CL% %QUAL% %GRADE% %STAT(n,p)% %SKILL(n)% %OSKILL(n)% %SKILLNAME(n)%`.
- Colors: `%WHITE% %RED% %GREEN% %DGREEN% %BLUE% %GOLD% %GRAY% %BLACK% %TAN% %ORANGE% %YELLOW% %PURPLE% %BOLD%` (all modes) plus `%CORAL% %SAGE% %TEAL% %LIGHT_GRAY%` (-3dfx/-d2gl) and `%NAVY% %DBLUE% %COBALT% %DPURPLE% %BROWN% %PINK%` (D2GL only).
- Formatting: `%NL%`/`%NEWLINE%` `%LBRACE%` `%RBRACE%` `%LANGLE%` `%RANGLE%` `%SPACE%` `%EMPTY%` `%HIDE%`.
- Note: `{text}` in the text portion attaches an item-description note.
- `%CONTINUE%`: keep matching (non-terminating) so subsequent rules append.
- Deprecated actions (still functional): `%NOTIFY(type,prio)% %MAPICON(i,color)% %BORDER()% %NOTIFYSOUND(id,prio)% %BGCOLOR()%`.

## ItemStyle attributes

`MapIcon`, `MapIconColor`, `BorderColor`, `BorderSize`, `BackgroundColor`, `NotificationColor`, `NotificationPriority` (HIGH/MEDIUM/LOW), `NotificationSound` (path in quotes, `@global\...` for game sounds, or sounds.txt id), `NotificationSoundPriority`. Colors accept palette indices or `RGB(r/g/b)`.

## Hiding

Empty text after `:` hides on ground / grays in vendor / "(Filtered)" in inventory. If the name is empty after all matching lines run, the item is hidden.