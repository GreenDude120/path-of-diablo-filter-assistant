# PoD Loot Filter Editor: Syntax Highlighting Spec

*Built from the PoD Loot Filtering Documentation, KyvFilter 3.0 and PiLLLa 1.4.1\_S13. A reference tokenizer implementing these rules was run over every line of both filters (about 5,700 lines): 0 unclassified characters, 0 overlapping tokens, and exactly one flagged error, which is a genuine stray line in PiLLLa. Companion files: `pod_filter_tokenizer.py` (executable spec) and `pod_filter_lookups.json` (all tables, regexes, palette, plus 654 item codes seen in real filters).*

## 1. Key decisions

1. **Line-oriented lexing, no multi-line state.** Every construct, including `{notes}`, opens and closes on one line, so re-highlighting is one line at a time. Only EnableIf/EndIf pairing and name lookups look across lines.
2. **Lexer modes, not one flat regex list.** An `ItemDisplay` line holds three sub-languages (expression, name text, style) and the same characters (`%`, `<`, `(`, `{`) mean different things in each.
3. **Classify words by lookup, not by regex.** Variables, item codes and numeric families look alike lexically. Split into words, then run the ordered rule list in 4.3.
4. **Pre-pass symbol table.** TextMacro, ItemStyle, ItemDescription, Sound, SkillList and ItemList names can be defined anywhere (the doc says order does not matter), so collect them first and use them to validate references.
5. **Unknown identifiers are loud errors.** Per the doc, an invalid expression evaluates to *true* and an invalid line is silently dropped. A typo like `ETHE` makes a line match every item, so the editor is the only safety net.
6. **Colour by meaning.** Hue = role family, weight/italic = variant, quality flags use the D2 quality colours, and colour constants such as `%RED%` are drawn as pills in the colour they produce.
7. **Three kinds of comment:** banners (navigation), plain notes, and disabled code. Disabled code is 59% of PiLLLa's comments, so keep it readable as dimmed syntax colours rather than flat grey.

## 2. Shape of the language

| Line | Body | Lexer mode |
| --- | --- | --- |
| `ItemDisplay[expr]: text` | name text, optional `{note}`, optional `<<Style>>` or `<:Style: overrides>` | expression, then text |
| `EnableIf[expr]` and `EndIf[]` | no colon, no body | expression |
| `TextMacro[Name]: text` | text (may not contain `%!macros!%`) | text |
| `ItemDescription[Name]: text` | text | text |
| `FilterLevel[N]: text` | plain text, may hold D2 colour codes | text |
| `Attribute[Name]: text` | plain text, may hold D2 colour codes | text |
| `ItemStyle[Name]: a = v, ...` | style attributes | style |
| `Option[Name]: value` | True/False/number | simple |
| `Sound[Name]: "path"` or id | string or number | simple |
| `SkillList[Name]` / `ItemList[Name]` | space-separated ids, codes or quoted names | expression words |
| `// ...` | comment | none |

All 4,483 ItemDisplay lines in the two filters have the form `ItemDisplay[...]: ...` (an empty `[]` is valid). Inside the text, a `{note}` and a style may come in either order (note then style 225 times, style then note twice), and there is never more than one style per line. Maximum parenthesis depth in expressions is 2, so rainbow brackets are not worth the palette.

## 3. Where the real filters differ from the doc

These are the findings that change the implementation. Items marked *verify* should be confirmed in game.

| # | Finding | Evidence | Rule |
| --- | --- | --- | --- |
| 1 | `//` starts a comment anywhere on the line, not only at line start. *Verify.* | KyvFilter: `ItemDisplay[hp1 CLVL>9]: //- Hides Minor Healing Potions` (hides the item; otherwise that text would display). 73 such lines in Kyv, 9 in PiLLLa. | Comment starts at the first `//` after the `]`. |
| 2 | Item codes can start with a digit. | `9cs`, `7xf`, `r01`, `ci0`, `ma11` | Lowercase, 3 or 4 chars of `[0-9a-z]`, at least one letter. |
| 3 | Variables come in numeric families the doc only shows as `x`. | `STAT#` (118 distinct ids in PiLLLa), `SK#` (77), `TABSK#`, `OS#`, `CLSK#`, `EQ#`, `CL#`, `WP#` | Family table in section 5. |
| 4 | Identifiers used in real filters but absent from the doc. | `STORAGE(EQUIPPED)`, `STORAGE(SHOP)`, `%STR% %LIFE% %FCR%` (Kyv), `%CSKILLS(PAL,1)%` (doc lists `%CSKILL()%`), `Attribute[FilterLevels]` | Accept, with an info-level note. |
| 5 | Inline style override syntax `<:Name: Attr = v, ...>` | 42 uses in Kyv. The doc only describes `<<Name>>`. | Own token group (4.4, 4.5). |
| 6 | Backslash is **not** an escape inside strings. | `"@global\sfx\object\shrine\armorboost"` | String is `"[^"]*"`. |
| 7 | Negative numbers exist. | `STAT91=-10`, `STAT91<-8` | A `-` directly before a digit is part of the number. |
| 8 | `NAME(` vs `NAME (` matters. | Doc N.B. `SET`, `UNIQUE`, `PLRCLASS` are both a variable and a function. Kyv: `UNIQUE("Hemorrhage")`. | No space before `(` means function call. |
| 9 | A literal `%` can sit next to a colour constant. | Kyv: `%WHITE%%%RED%`, `-10% Req` | Substitutions must match `%[A-Z_]+%` exactly. Anything else is literal text. |
| 10 | Style names can contain digits. | `ItemStyle[UNIQUE2]`, `ItemStyle[RARE1]` (doc says list names are letters and underscores) | Definition names: `[A-Za-z0-9_]{1,32}`. |
| 11 | Legacy D2 colour codes appear in raw text. | PiLLLa `Attribute` and `FilterLevel` lines: `ÿc2`, `ÿc8` | `ÿc[0-9:;<]`, and render them in colour. |
| 12 | A stray invalid line exists. | PiLLLa line 3115: `Delirium+Dream` | The one real error in 5,700 lines. |
| 13 | Doc gaps. | Function descriptions, Options table, examples, Appendix A (map icons) and B (palette colours) are empty. The style example defines `FancyDrop` but uses `<<Fancy>>`. | This spec does not depend on them. Swatches for palette indices need outside data. |

## 4. Lexer design

**Implementation note.** A hand-written per-line tokenizer (CodeMirror 6 StreamLanguage, Monaco `setTokensProvider`, or your own) is a better fit than a TextMate grammar here, because `%FUNC(...)%` embeds the expression lexer inside the text lexer and the checks need the symbol table. If you do use TextMate or Monarch, generate the word alternations from the JSON file.

### 4.1 Pass 0: symbol table

For every line matching `^\s*(TextMacro|ItemStyle|ItemDescription|Sound|SkillList|ItemList)\[([^\]]*)\]`, store the name under that kind. Commented-out lines never count as definitions.

### 4.2 Line classifier

```
blank        ^\s*$
comment      ^\s*//.*$
directive    ^\s*(ItemDisplay|EnableIf|EndIf|FilterLevel|SkillList|ItemList|Option|Attribute|ItemDescription|ItemStyle|TextMacro|Sound)\[
anything else  -> error: invalid line (the game silently ignores it)
```

Find the closing `]` while skipping over `"..."` strings, then require `\s*:` (except EnableIf/EndIf), then the body. A trailing comment starts at the first `//` after the `]`. In expression, style, Sound and list bodies the scan skips quoted strings. In text bodies it does not, since `"` is just a character there.

Comment sub-kinds (check in this order):

```
disabled code  ^//\s*(ItemDisplay|EnableIf|EndIf|FilterLevel|SkillList|ItemList|Option|Attribute|ItemDescription|ItemStyle|TextMacro|Sound)\[
banner         ^//(\s*[-=*#~_]{4,}|\s{3,}\S.*\s{2,}//\s*$)
plain          everything else
```

Disabled code: scope the `//` as `comment.disabled`, tokenize the remainder with the normal rules, add a `dim` modifier to every token (about 45% opacity), and discard its diagnostics.

### 4.3 Expression zone (ItemDisplay and EnableIf in `[...]`)

Token regexes, tried in this order at each position:

```
\s+                    skip
"[^"]*"                string (backslash is NOT an escape)
<=|>=|!=|<|>|=        comparison
&&|[|][|]             logic aliases
!                      not
[(]   [)]   ,          punctuation
-(?=[0-9])             sign, merged into the following number
[A-Za-z0-9_]+          WORD -> classify below
\S                     anything else = error
```

WORD classification, first match wins:

1. Next character is `(` with no space: function if the word is in the function table, else error. If the word is a known *variable*, say "put a space before `(`" (the doc's N.B.).
2. `AND` or `OR`: logic.
3. All digits: number.
4. `^(TABSK|CHSK|CLSK|STAT|SK|OS|EQ|CL|WP)([0-9]+)$`: numeric family. Split into prefix and id for colouring. Range-check `EQ` 1-7, `CL` 1-7, `CLSK` 0-6, `WP` 1-16 (warning only).
5. In the variable table: scope from the table.
6. `^(?=[0-9a-z]*[a-z])[0-9a-z]{3,4}$`: item code.
7. Inside function parentheses and `^[A-Z][A-Z0-9_]*$`: named constant (validated per function, or a list name inside `ITEMLIST()` and `SKILLS()`).
8. Anything else: error "unknown identifier".

Matching is case-sensitive: all variables are uppercase and all item codes lowercase in both filters. The docs do not say whether the game is case-insensitive (see open questions).

### 4.4 Text zone (ItemDisplay, TextMacro, ItemDescription, FilterLevel, Attribute)

Alternatives tried at each position, first match wins:

```
[{][{][A-Za-z0-9_]+[}][}]       {{NoteRef}}
[{]   [}]                        note open / close (toggles note state)
<<[A-Za-z0-9_]+>>                <<StyleRef>>
<:[A-Za-z0-9_]+:[^>]*>           <:Style: Attr = v>   (body: 4.5)
%![A-Za-z0-9_]+!%                %!MacroRef!%
%[A-Z_]+[(][^()]*[)]%            %FUNC(args)%   (args: expression lexer, with FUNC as context)
%[A-Z_]+%                        %SUBSTITUTION%
ÿc[0-9:;<]                       D2 colour code
(anything else)                  literal
```

Rules:

- `{ } < >` are always structural (the game offers `%LBRACE%` and friends for literals). None appear bare in either filter.
- Literals inside `{...}` get the `note.text` scope, so the note region is visible at a glance.
- `%NAME%` lookup order: colour constants, layout constants, `HIDE`, `CONTINUE`, value substitutions (including the three probable ones), otherwise unknown. Unknown is a warning, because the game leaves the text unchanged.
- `%NAME(...)%`: deprecated actions (`NOTIFY MAPICON BORDER NOTIFYSOUND BGCOLOR`), substitution functions (`STAT SKILL OSKILL CSKILL CSKILLS SKILLNAME`), otherwise unknown.
- In a `TextMacro` body, a `%!macro!%` is an error (the doc forbids macros inside macros). A name referenced but never defined is an error everywhere.

### 4.5 Style bodies (`ItemStyle` lines and the inside of `<:...>`)

```
RGB[(] *[0-9]+ */ *[0-9]+ */ *[0-9]+ *[)]    colour literal (slash separated)
"[^"]*"                                       string (sound path)
-?[0-9]+                                      number
[A-Za-z_][A-Za-z0-9_]*                        attribute (left of =) or constant / Sound name (right of =)
=    ,
```

The left side must be one of the nine attributes. The right side is a number, string, `RGB(...)`, a constant (`ITEM LOW MEDIUM HIGH`) or a `Sound[...]` name. Numeric `BorderColor`, `BackgroundColor` and `MapIconColor` values are D2 palette indices (0-255).

### 4.6 Remaining bodies

- `Option`: name must be one of the three known options, value True, False or a number.
- `Attribute`: name is usually `Name Version Author Date`; other names (Kyv has `FilterLevels`) get an info note.
- `FilterLevel`: the id in `[]` is a definition name, the body is a text zone.
- `SkillList` and `ItemList`: words follow the expression word rules (codes, ids, quoted names).

## 5. Lookup tables

The JSON file is the source of truth. This is the summary. Grouping is by what the variable *tests*, because that drives colour.

| Scope | Members |
| --- | --- |
| `quality.unique` | `UNI UNIQUE` |
| `quality.set` | `SET` |
| `quality.rare` | `RARE` |
| `quality.magic` | `MAG MAGIC` |
| `quality.crafted` | `CRAFT CRAFTED` |
| `quality.plain` | `NMAG NONMAGIC SUP SUPERIOR INF INFERIOR` |
| `flag.kind` (what kind of item) | `ARMOR WEAPON AXE BOW DAGGER JAVELIN MACE POLEARM SCEPTER SPEAR STAFF SWORD THROWING WAND XBOW BAR DIN DRU NEC SIN SOR ZON BELT BOOTS CHEST CIRC GLOVES HELM SHIELD GEM MAP POTION QUEST RUNE SPECIAL GRAIL NORMAL NORM EXCEPTIONAL EXC ELITE ELT` |
| `flag.state` (a condition) | `CORRUPTED ETHEREAL ETH FOOLS GEMMED IDENTIFIED ID RUNEWORD RW SYNTH` |
| `ctx` (player or world) | `AREALVL CLVL DIFF DIFFICULTY FILTERLVL NOTIFYLVL IDSCROLLS TPSCROLLS LEVEL PLRCLASS HARDCORE CBF` |
| `stat.value` (numeric item property) | `ALLSK ALVL AR ARPER CRAFTALVL CRES DEF DEX DTM ED ENR FBR FCR FHR FRES FRW GEMGRADE GEMTYPE GEMTIER GFIND GOLD IAS ILVL LIFE LRES MAEK MANA MAPTIER MAXDMG MAXDUR MFIND MINDMG PERCENTILE POTIONTIER POTIONTYPE PRES PRICE QLVL QTY REPAIR REPLIFE REPQUANT REQLEVEL RES RUNETIER RUNETYPE SOCKETS SOCK STR VIT` |

Some groupings are judgement calls (for example `SYNTH` as a state, `QUEST` as a kind). Move them in the JSON if you disagree.

**Numeric families:** `STAT SK TABSK OS CHSK` are `stat.param` with a `stat.param.id` suffix and no upper bound. `CLSK` 0-6 is `stat.param`. `EQ` 1-7, `CL` 1-7 and `WP` 1-16 are `flag.kind`.

**Functions (called with no space before the paren):** `CHARSTAT COUNT CSKILLS CHARGES CTCSKILL ITEMLIST ITYPE OSKILL OSKILLS MAXSKILLS MAXOSKILLS PREFIX PLRCLASS REQCLASS SET SKILL SKILLS STAT STORAGE SUFFIX UNIQUE`. `COUNT` is marked \[DISABLED\] in the doc, so warn. Known named constants: `STORAGE` takes `EQUIPPED` or `SHOP`; `CSKILLS` takes a class code (`AMA`, `PAL` seen; the other five are inferred).

**Text substitutions:**

- Layout: `NEWLINE NL LBRACE RBRACE LANGLE RANGLE SPACE EMPTY`. Special: `HIDE`, and `CONTINUE` (the only non-deprecated action).
- Values: `PREVIOUS NAME NOTE ITEMNAME FULLNAME BASENAME RWNAME SOCKETS TIER RUNETIER RUNENAME GEMTIER GEMTYPE MAPTIER POTIONTIER ILVL ALVL QLVL CRAFTALVL LVLREQ REQLEVEL WPNSPD RANGE CODE PRICE PERCENTILE DEF EDAMAGE EDEFENSE RES TOTALRES QTY CLASS CL QUAL QUALITY QT GRADE`, plus `STR LIFE FCR` (undocumented, used by Kyv).
- Colours (28): `WHITE RED GREEN BLUE GOLD GRAY BLACK TAN ORANGE YELLOW PURPLE DGREEN DARK_GREEN LGRAY LIGHT_GRAY BOLD`, plus the D2GL-only `CORAL SAGE TEAL NAVY DBLUE DARK_BLUE COBALT DARK_PURPLE DPURPLE BROWN PINK`.

**Style attributes:** `MapIcon MapIconColor BorderColor BorderSize BackgroundColor NotificationColor NotificationPriority NotificationSound NotificationSoundPriority`. **Options:** `DefaultFilterLevel DefaultNotifyLevel IgnoreMissingSounds`.

## 6. Colour system

### 6.1 Principles

- **Frequency drives loudness.** PiLLLa has about 34,600 colour constants, 7,800 quality flags, 7,800 AND/OR, 5,500 item codes and 3,800 `!`. Colour constants must be low-noise, item codes must be the calm colour, and rare-but-important things (`!`, `%HIDE%`, errors) must pop.
- **Hue = role family, weight/italic = variant.** Violet for logic and control, coral for negation and hide, teal for "what item", sky blue for "numbers about the item", amber for named constants and definitions, pink for text macros and state flags.
- **Quality flags use the D2 quality colours** (gold unique, green set, yellow rare, blue magic, orange crafted, grey plain), so `UNI` and `RARE` read at a glance.
- **A hue can be reused across zones, never within one.** Classes that appear in the same position (bare words inside `[...]`) must be distinguishable. Position cues (after a comparison, inside quotes, inside `%...%`) let other classes share a hue safely.

### 6.2 Palette (dark theme, background `#1E1E1E`)

| Scope | Matches | Colour | Style |
| --- | --- | --- | --- |
| `comment` | `// ...` plain and trailing | `#6B7280` | italic |
| `comment.banner` | section headers | `#9AA5B5` | bold |
| `comment.disabled` | the `//` of disabled code | `#6B7280` | italic. The rest is normal tokens at 45% opacity. |
| `directive` | `ItemDisplay`, `EnableIf`, `EndIf`, `ItemStyle`, ... | `#C586C0` | bold |
| `punct` | `[ ] : , ( )` | `#8B93A1` |  |
| `decl.name` | name inside `[]` on definitions | `#E5C07B` | bold |
| `expr.logic` | `AND OR && \|\|` | `#C586C0` |  |
| `expr.not` | `!` | `#FF6B6B` | bold |
| `expr.cmp` | `< > = <= >= !=` (also `=` in styles) | `#E6E6E6` | bold |
| `expr.number` | numbers, including sign | `#F2F2F2` |  |
| `expr.string` | `"Blade Shield"` | `#98C379` |  |
| `expr.func` | `SKILL(`, `STAT(`, `STORAGE(` name | `#61AFEF` | bold |
| `expr.const` | `EQUIPPED`, `SHOP`, `AMA` | `#E5C07B` |  |
| `quality.unique` | `UNI UNIQUE` | `#C7B377` | bold |
| `quality.set` | `SET` | `#3DDC3D` | bold |
| `quality.rare` | `RARE` | `#FFE94D` | bold |
| `quality.magic` | `MAG MAGIC` | `#7C84FF` | bold |
| `quality.crafted` | `CRAFT CRAFTED` | `#FFA21F` | bold |
| `quality.plain` | `NMAG SUP INF ...` | `#A0A0A0` | bold |
| `flag.kind` | `WEAPON ARMOR EQ4 WP12 CL5 NORM ELT RUNE MAP` | `#4EC9B0` | bold |
| `flag.state` | `ID ETH RW SYNTH CORRUPTED` | `#F4A6C0` |  |
| `ctx` | `CLVL FILTERLVL AREALVL DIFFICULTY` | `#61AFEF` | italic |
| `stat.value` | `ILVL FCR IAS SOCK PRICE` | `#61AFEF` |  |
| `stat.param` and `stat.param.id` | `STAT` `360`, `SK` `58`, `TABSK` `2` | `#61AFEF` and `#9AA5B5` | prefix and id coloured separately |
| `itemcode` | `7wa 9cs r01` | `#4EC9B0` |  |
| `ref.list` | `ItemList` / `SkillList` / `Sound` names | `#E5C07B` |  |
| `text.literal` | plain name text | `#D4D4D4` |  |
| `text.color.NAME` | `%RED%` and friends | the colour itself | pill (6.3) |
| `text.value` | `%NAME% %ILVL% %BASENAME%` | `#61AFEF` |  |
| `text.func` | `%STAT(...)%` outer part | `#61AFEF` | bold |
| `text.layout` | `%NL% %SPACE% %EMPTY% %LBRACE%` | `#6F7F95` | italic |
| `text.hide` | `%HIDE%` | `#FF6B6B` | bold |
| `text.continue` | `%CONTINUE%` | `#C586C0` | bold |
| `text.deprecated` | `%NOTIFY()% %MAPICON()%` ... | `#8B93A1` | strikethrough |
| `text.macro` | `%!MACRO!%` | `#FF79C6` |  |
| `text.unknown` | `%FOO%` | `#FFA21F` | wavy underline |
| `ref.style` | `<<STYLE>>` and the name in `<:STYLE: ...>` | `#4EC9B0` | bold |
| `style.inline` | the `<:` and `>` | `#4EC9B0` |  |
| `ref.note` | `{{NoteName}}` | `#E5C07B` |  |
| `note.delim` | `{` `}` | `#8B93A1` | bold, with a faint background across the note |
| `note.text` | literals inside a note | `#B8BEC9` |  |
| `d2color` | `ÿc5` | `#FF79C6` | also render following text in that colour |
| `style.attr` | `MapIcon`, `BorderColor`, ... | `#9CDCFE` |  |
| `style.rgb` | `RGB(0/0/255)` | `#61AFEF` | plus a swatch |
| `style.const` | `ITEM HIGH MEDIUM LOW` | `#E5C07B` |  |
| `style.number` | numbers in styles | `#F2F2F2` | plus a swatch if a palette table is supplied |
| `style.string` | `"@global\sfx\..."` | `#98C379` |  |
| `error` | unknown identifier, invalid line, undefined reference | `#FF5555` | wavy underline |

For a light theme, re-map by role rather than inverting: darken each hue to about 35-40% lightness and keep the weight/italic variants.

### 6.3 Colour constants as pills

Draw `%RED%`, `%GOLD%` and the others with text in the colour they produce on a slightly lighter chip (`#2D2F36`, 3px radius). The chip is what separates "colour literal" from every other hue in the palette. Very dark constants (`BLACK NAVY DBLUE DARK_BLUE COBALT DPURPLE DARK_PURPLE BROWN DGREEN DARK_GREEN`) would vanish on a dark editor, so add a 1px outline. Approximate in-game colours (make these editable, since the doc says D2GL-only colours fall back to a nearby colour in other renderers):

```
WHITE #FFFFFF  RED #FF4D4D  GREEN #00FF00  BLUE #6969FF  GOLD #C7B377  GRAY #9A9A9A
BLACK #000000  TAN #D4C48E  ORANGE #FFA800  YELLOW #FFFF64  PURPLE #AE00FF
DGREEN #008000  LGRAY #C0C0C0  BOLD #FFFFFF  CORAL #FF7F50  SAGE #9CAF88
TEAL #00A5A5  NAVY #000080  DBLUE #00008B  COBALT #0047AB  DPURPLE #5B2A86
BROWN #8B5A2B  PINK #FFC0CB   (aliases: DARK_GREEN, LIGHT_GRAY, DARK_BLUE, DARK_PURPLE)
```

### 6.4 Optional in-game preview layer

The single most useful extra for a loot filter editor. Keep it as a toggle or a second render of the same line, separate from the syntax view:

- Reset the current colour at line start. A colour constant sets it, and following literal text (and note text) takes that colour.
- `%NL%` breaks the line, value substitutions show a placeholder such as `<name>`, and the `{note}` is drawn as a boxed block like the in-game item description.
- Show `ÿc#` codes the same way.

### 6.5 Modifiers

`dim` (disabled code, 45% opacity), wavy underline (errors in red, warnings in orange), strikethrough (deprecated actions), and an optional faint background on the whole `{note}` region.

## 7. Diagnostics (semantic pass, not highlighting)

| Condition | Severity | Note |
| --- | --- | --- |
| Unknown identifier or unknown function in an expression | error | The game treats the whole expression as true. |
| Variable directly followed by `(` | error | Add the space the doc requires. |
| Line is not blank, comment or a known directive | error | The game ignores it silently. |
| `<<X>>`, `<:X:...>`, `{{X}}` or `%!X!%` with no definition | error |  |
| `%!macro!%` inside a TextMacro body | error | Not allowed by the doc. |
| Unclosed `{`, `(`, `[`, or stray `}` or `)` | error |  |
| `EnableIf` without `EndIf` or the reverse | error | Match each EndIf to the nearest open EnableIf. |
| Unknown `%SUBST%` | warning | The game leaves it as literal text. |
| Family number out of range (`EQ9`, `CLSK7`, `WP17`) | warning |  |
| `COUNT()` used | warning | Marked disabled in the doc. |
| Unverified constant for a function | warning | The seen sets are small. |
| Unknown item code, if a full code table is loaded | warning | The game validates codes at load. |
| Unknown option name | warning |  |
| Non-standard attribute name, or undocumented `%STR%` style substitution | info |  |
| Deprecated action (`%NOTIFY()%` and friends) | info | Move to ItemStyle. |

Useful extras once highlighting works: a gutter marker on lines without `%CONTINUE%` (they terminate matching), fold and indent guides for EnableIf/EndIf, colour swatches for `RGB()` and palette indices, hover text from the doc tables, and an outline built from banner comments.

## 8. Test corpus and golden cases

Run both real filters and expect: 0 overlapping tokens, 0 non-space characters left unclassified, 0 errors on KyvFilter (8 info notes), and exactly 1 error on PiLLLa (line 3115). Every `<<Style>>` and `%!Macro!%` reference in both files resolves.

| Input | Expected |
| --- | --- |
| `STAT91=-10` | `STAT` stat.param, `91` stat.param.id, `=` expr.cmp, `-10` expr.number |
| `(7tw OR 9cs OR r01)` | three `itemcode`, two `expr.logic` |
| `SET (EQ1 OR EQ7)` | `SET` quality.set, then a group. `SET(EQ1)` instead gives `SET` as expr.func. |
| `ID(x)` | error: variable followed by `(` |
| `!STORAGE(EQUIPPED)` | expr.not, expr.func, punct, expr.const, punct |
| `%WHITE%%%RED%` | colour WHITE, literal `%`, colour RED |
| `ItemDisplay[hp1 CLVL>9]: //- Hides` | comment starts at `//`, the name is empty |
| `<:GEM: BackgroundColor = RGB(0/0/255)>` | style.inline, ref.style, punct, style.attr, expr.cmp, style.rgb, style.inline |
| `NotificationSound = "@global\sfx\x"` | one style.string (backslashes are literal) |
| `%CSKILLS(PAL,1)%` | text.func, punct, expr.const, punct, number, punct, text.func |
| `%!B!%` inside a TextMacro body | text.macro plus an error |
| `Delirium+Dream` | whole line is an error |
| `FilterLevel[3]: +ÿc5No Basic //FILTLVL>2` | d2color, then a trailing comment |
| `//ItemDisplay[x]: %NAME%` | comment.disabled, then dimmed normal tokens |

## 9. Open questions to confirm in game or with the PoD team

1. Is a mid-line `//` really a comment in every body type (finding 1)? If so, a URL inside an `Attribute` value would be cut off.
2. Are keywords, variables and item codes case-insensitive? This spec flags wrong case rather than hiding it.
3. Do `%STR%`, `%LIFE%` and `%FCR%` work as value substitutions, and does any integer variable work as one?
4. What is the full set of `STORAGE()` constants, and the class codes accepted by `CSKILLS()`?
5. What do `ITEMLIST()`, `ITYPE()`, `SKILLS()`, `REQCLASS()` and the other blank-described functions take as arguments?
6. Are arithmetic operators (`+ - * /`) supported in expressions? None appear in either filter, so they are not highlighted as valid.
7. Can `<<Style>>` and `<:Style:...>` combine on one line? Neither filter does it.
8. Exact in-game RGB for the colour constants, and the D2 palette table behind index values 0-255 (Appendix B is empty), if you want swatches for `BorderColor` and friends.
9. A complete item-code list. The JSON ships the 654 codes seen in the two filters as a seed. The PoD wiki page "Loot Filtration Codes" has the full set.
