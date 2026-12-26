#!/usr/bin/env python3
"""
Reference tokenizer for Path of Diablo (PoD) loot filters.

Purpose: executable spec for the syntax-highlighting design. Port the lookup
tables, regexes and classification order to your editor's language.
Run `python pod_filter_tokenizer.py file.filter ...` for a coverage report,
or `--json` to dump the lookup tables.

Design: strictly LINE-ORIENTED (no cross-line lexer state). The only
cross-line data is the symbol table (names of TextMacro/ItemStyle/...), built in
a cheap pre-pass because the doc says definition order does not matter.
"""
import re, sys, json, collections

# --------------------------------------------------------------------------
# LOOKUP TABLES
# --------------------------------------------------------------------------
DIRECTIVES_EXPR = ["ItemDisplay", "EnableIf"]
DIRECTIVES_DEF = ["FilterLevel", "SkillList", "ItemList", "Option", "Attribute",
                  "ItemDescription", "ItemStyle", "TextMacro", "Sound"]
DIRECTIVE_END = "EndIf"

OPTION_NAMES = ["DefaultFilterLevel", "DefaultNotifyLevel", "IgnoreMissingSounds"]
ATTRIBUTE_NAMES = ["Name", "Version", "Author", "Date"]   # Kyv also uses "FilterLevels" -> warn only
STYLE_ATTRS = ["MapIcon", "MapIconColor", "BorderColor", "BorderSize", "BackgroundColor",
               "NotificationColor", "NotificationPriority", "NotificationSound",
               "NotificationSoundPriority"]
STYLE_CONSTS = ["ITEM", "LOW", "MEDIUM", "HIGH"]          # seen in real filters

# ---- expression variables, grouped by what they TEST (drives colour) -----
VARS = {
  "quality.unique":  "UNI UNIQUE".split(),
  "quality.set":     "SET".split(),
  "quality.rare":    "RARE".split(),
  "quality.magic":   "MAG MAGIC".split(),
  "quality.crafted": "CRAFT CRAFTED".split(),
  "quality.plain":   "NMAG NONMAGIC SUP SUPERIOR INF INFERIOR".split(),
  "flag.kind": ("ARMOR WEAPON AXE BOW DAGGER JAVELIN MACE POLEARM SCEPTER SPEAR STAFF SWORD "
                "THROWING WAND XBOW BAR DIN DRU NEC SIN SOR ZON BELT BOOTS CHEST CIRC GLOVES "
                "HELM SHIELD GEM MAP POTION QUEST RUNE SPECIAL GRAIL "
                "NORMAL NORM EXCEPTIONAL EXC ELITE ELT").split(),
  "flag.state": "CORRUPTED ETHEREAL ETH FOOLS GEMMED IDENTIFIED ID RUNEWORD RW SYNTH".split(),
  "ctx": ("AREALVL CLVL DIFF DIFFICULTY FILTERLVL NOTIFYLVL IDSCROLLS TPSCROLLS LEVEL "
          "PLRCLASS HARDCORE CBF").split(),
  "stat.value": ("ALLSK ALVL AR ARPER CRAFTALVL CRES DEF DEX DTM ED ENR FBR FCR FHR FRES FRW "
                 "GEMGRADE GEMTYPE GEMTIER GFIND GOLD IAS ILVL LIFE LRES MAEK MANA MAPTIER MAXDMG "
                 "MAXDUR MFIND MINDMG PERCENTILE POTIONTIER POTIONTYPE PRES PRICE QLVL QTY REPAIR "
                 "REPLIFE REPQUANT REQLEVEL RES RUNETIER RUNETYPE SOCKETS SOCK STR VIT").split(),
}
VAR_TO_SCOPE = {v: s for s, vs in VARS.items() for v in vs}

# numeric-suffix families: prefix -> (scope, min, max) ; max None = open ended
FAMILIES = {
  "STAT":  ("stat.param", 0, None), "SK":    ("stat.param", 0, None),
  "TABSK": ("stat.param", 0, None), "OS":    ("stat.param", 0, None),
  "CHSK":  ("stat.param", 0, None), "CLSK":  ("stat.param", 0, 6),
  "EQ":    ("flag.kind",  1, 7),    "CL":    ("flag.kind",  1, 7),
  "WP":    ("flag.kind",  1, 16),
}
# longest prefix first so TABSK/CLSK/CHSK win over SK, STAT over nothing, etc.
FAMILY_RE = re.compile(r"^(TABSK|CHSK|CLSK|STAT|SK|OS|EQ|CL|WP)(\d+)$")

FUNCTIONS = ("CHARSTAT COUNT CSKILLS CHARGES CTCSKILL ITEMLIST ITYPE OSKILL OSKILLS MAXSKILLS "
             "MAXOSKILLS PREFIX PLRCLASS REQCLASS SET SKILL SKILLS STAT STORAGE SUFFIX UNIQUE").split()
FUNC_DISABLED = {"COUNT"}
# named constants (unquoted) allowed inside function args; per-function where known
FUNC_CONSTS = {"STORAGE": ["EQUIPPED", "SHOP"],
               "CSKILLS": ["AMA", "SOR", "NEC", "PAL", "BAR", "DRU", "ASN"]}   # AMA, PAL seen; rest inferred

ITEM_CODE_RE = re.compile(r"^(?=[0-9a-z]*[a-z])[0-9a-z]{3,4}$")   # 3-4 chars, lowercase, >=1 letter

# ---- text-zone substitutions --------------------------------------------
# approximate in-game colours (renderer dependent; editable). flag: d2gl-only
COLORS = {
 "WHITE":"#FFFFFF","RED":"#FF4D4D","GREEN":"#00FF00","BLUE":"#6969FF","GOLD":"#C7B377",
 "GRAY":"#9A9A9A","BLACK":"#000000","TAN":"#D4C48E","ORANGE":"#FFA800","YELLOW":"#FFFF64",
 "PURPLE":"#AE00FF","DGREEN":"#008000","DARK_GREEN":"#008000","LGRAY":"#C0C0C0",
 "LIGHT_GRAY":"#C0C0C0","BOLD":"#FFFFFF",
 # D2GL / Glide-wrapper only (doc: fall back to a nearby colour elsewhere)
 "CORAL":"#FF7F50","SAGE":"#9CAF88","TEAL":"#00A5A5",
 "NAVY":"#000080","DBLUE":"#00008B","DARK_BLUE":"#00008B","COBALT":"#0047AB",
 "DARK_PURPLE":"#5B2A86","DPURPLE":"#5B2A86","BROWN":"#8B5A2B","PINK":"#FFC0CB"}
LAYOUT = "NEWLINE NL LBRACE RBRACE LANGLE RANGLE SPACE EMPTY".split()
SUBST_HIDE = "HIDE"
SUBST_CONTINUE = "CONTINUE"
SUBST_VALUES = ("PREVIOUS NAME NOTE ITEMNAME FULLNAME BASENAME RWNAME SOCKETS TIER RUNETIER RUNENAME "
                "GEMTIER GEMTYPE MAPTIER POTIONTIER ILVL ALVL QLVL CRAFTALVL LVLREQ REQLEVEL WPNSPD "
                "RANGE CODE PRICE PERCENTILE DEF EDAMAGE EDEFENSE RES TOTALRES QTY CLASS CL QUAL "
                "QUALITY QT GRADE").split()
# undocumented but used by KyvFilter: variable names work as value substitutions
SUBST_VALUES_PROBABLE = ["STR", "LIFE", "FCR"]
SUBST_FUNCS = "STAT SKILL OSKILL CSKILL CSKILLS SKILLNAME".split()  # CSKILLS: seen in PiLLLa, not in doc
ACTIONS_DEPRECATED = "NOTIFY MAPICON BORDER NOTIFYSOUND BGCOLOR".split()   # take (args), doc: deprecated

D2_INLINE_COLOR_RE = re.compile(r"ÿc[0-9:;<]")   # legacy colour code, seen in Attribute/FilterLevel text

# ---- PALETTE (dark theme). scope -> (hex, font-style) -----------------------
PALETTE_DARK = {
 "comment":("#6B7280","italic"), "comment.banner":("#9AA5B5","bold"), "comment.disabled":("#6B7280","italic"), "punct":("#8B93A1",""), "directive":("#C586C0","bold"),
 "decl.name":("#E5C07B","bold"),
 "expr.logic":("#C586C0",""), "expr.not":("#FF6B6B","bold"), "expr.cmp":("#E6E6E6","bold"),
 "expr.number":("#F2F2F2",""), "expr.string":("#98C379",""), "expr.func":("#61AFEF","bold"),
 "expr.const":("#E5C07B",""),
 "quality.unique":("#C7B377","bold"), "quality.set":("#3DDC3D","bold"), "quality.rare":("#FFE94D","bold"),
 "quality.magic":("#7C84FF","bold"), "quality.crafted":("#FFA21F","bold"), "quality.plain":("#A0A0A0","bold"),
 "flag.kind":("#4EC9B0","bold"), "flag.state":("#F4A6C0",""), "ctx":("#61AFEF","italic"),
 "stat.value":("#61AFEF",""), "stat.param":("#61AFEF",""), "stat.param.id":("#9AA5B5",""),
 "itemcode":("#4EC9B0",""), "ref.list":("#E5C07B",""),
 "text.literal":("#D4D4D4",""), "text.value":("#61AFEF",""), "text.func":("#61AFEF","bold"),
 "text.layout":("#6F7F95","italic"), "text.hide":("#FF6B6B","bold"), "text.continue":("#C586C0","bold"),
 "text.deprecated":("#8B93A1","strikethrough"), "text.macro":("#FF79C6",""), "text.unknown":("#FFA21F","wavy"),
 "ref.style":("#4EC9B0","bold"), "style.inline":("#4EC9B0",""), "ref.note":("#E5C07B",""),
 "note.delim":("#8B93A1","bold"), "note.text":("#B8BEC9",""), "d2color":("#FF79C6",""),
 "style.attr":("#9CDCFE",""), "style.rgb":("#61AFEF",""), "style.const":("#E5C07B",""),
 "style.number":("#F2F2F2",""), "style.string":("#98C379",""),
 "error":("#FF5555","wavy"),
}

# --------------------------------------------------------------------------
# PASS 1: symbol table
# --------------------------------------------------------------------------
DEF_RE = re.compile(r"^\s*(TextMacro|ItemStyle|ItemDescription|Sound|SkillList|ItemList)\[([^\]]*)\]")
def build_symbols(lines):
    sym = collections.defaultdict(set)
    for l in lines:
        m = DEF_RE.match(l)
        if m: sym[m.group(1)].add(m.group(2))
    return sym

# --------------------------------------------------------------------------
# LINE CLASSIFIER + ZONE SPLITTER
# --------------------------------------------------------------------------
HEAD_RE = re.compile(r"^(?P<ws>\s*)(?P<kw>[A-Za-z]+)\[")
def find_close_bracket(s, i):
    """index of the `]` closing the one opened at i-1; string-aware (expressions hold "names")."""
    depth, instr = 1, False
    while i < len(s):
        c = s[i]
        if c == '"': instr = not instr
        elif not instr:
            if c == "[": depth += 1
            elif c == "]":
                depth -= 1
                if depth == 0: return i
        i += 1
    return -1

def find_comment(s, quote_aware):
    """'//' starts a comment ANYWHERE on the line (see Kyv: 'ItemDisplay[x]: //- hides ...')."""
    instr = False
    for i in range(len(s) - 1):
        if quote_aware and s[i] == '"': instr = not instr
        if not instr and s[i] == "/" and s[i+1] == "/": return i
    return -1

# --------------------------------------------------------------------------
# TOKENISERS (each returns list of (start, end, scope)) -- offsets are absolute
# --------------------------------------------------------------------------
WORD_RE = re.compile(r"[A-Za-z0-9_]+")
EXPR_RE = re.compile(r"""
   (?P<ws>\s+)
 | (?P<string>"[^"\n]*")                    # NB: backslash is NOT an escape (sound paths)
 | (?P<cmp><=|>=|!=|<|>|=)
 | (?P<logic>&&|\|\|)
 | (?P<not>!)
 | (?P<lp>\() | (?P<rp>\)) | (?P<comma>,)
 | (?P<neg>-(?=\d))
 | (?P<word>[A-Za-z0-9_]+)
 | (?P<bad>\S)
""", re.X)

def classify_word(w, next_ch, func_stack, sym):
    """ordered rules; first match wins. Returns (scope, diagnostic|None)"""
    if next_ch == "(":                                   # NAME( -> function (no space!)
        if w in FUNCTIONS: return ("expr.func", "deprecated-disabled" if w in FUNC_DISABLED else None)
        if w in VAR_TO_SCOPE or FAMILY_RE.match(w):
            return ("error", f"{w} is a variable, not a function: put a space before '(' (e.g. {w} (...))")
        return ("error", f"unknown function {w}")
    if w in ("AND", "OR"): return ("expr.logic", None)
    if w.isdigit(): return ("expr.number", None)
    m = FAMILY_RE.match(w)
    if m:
        scope, lo, hi = FAMILIES[m.group(1)]
        n = int(m.group(2))
        return (scope, None if (n >= lo and (hi is None or n <= hi)) else f"{m.group(1)}{n} out of range {lo}-{hi}")
    if w in VAR_TO_SCOPE: return (VAR_TO_SCOPE[w], None)
    if ITEM_CODE_RE.match(w): return ("itemcode", None)
    if func_stack:                                       # inside FUNC( ... )
        f = func_stack[-1]
        if f in ("ITEMLIST", "SKILLS", "OSKILLS", "MAXSKILLS", "MAXOSKILLS") and (w in sym["ItemList"] or w in sym["SkillList"]):
            return ("ref.list", None)
        if re.fullmatch(r"[A-Z][A-Z0-9_]*", w):
            ok = FUNC_CONSTS.get(f)
            return ("expr.const", None if (ok is None or w in ok) else f"unverified constant {w} for {f}()")
    return ("error", f"unknown identifier {w}")

def lex_expr(s, base, sym, diags, lineno, func=None):
    """func: enclosing function name when lexing the args of %FUNC(...)% in text"""
    toks, func_stack, depth, prev = [], ([func] if func else []), 0, None
    i = 0
    while i < len(s):
        m = EXPR_RE.match(s, i)
        kind, txt = m.lastgroup, m.group(0)
        a, b = base + i, base + m.end()
        if kind == "ws": pass
        elif kind == "string": toks.append((a, b, "expr.string"))
        elif kind == "cmp": toks.append((a, b, "expr.cmp"))
        elif kind == "logic": toks.append((a, b, "expr.logic"))
        elif kind == "not": toks.append((a, b, "expr.not"))
        elif kind == "lp":
            toks.append((a, b, "punct"))
            func_stack.append(prev if prev in FUNCTIONS else None); depth += 1
        elif kind == "rp":
            toks.append((a, b, "punct")); depth -= 1
            if func_stack: func_stack.pop()
            if depth < 0: diags.append((lineno, a, "error", "unbalanced )"))
        elif kind == "comma": toks.append((a, b, "punct"))
        elif kind == "neg":
            toks.append((a, b, "expr.number"))
        elif kind == "word":
            nxt = s[m.end()] if m.end() < len(s) else ""
            fs = [f for f in func_stack if f]
            scope, d = classify_word(txt, nxt, fs, sym)
            fm = FAMILY_RE.match(txt)
            if fm and scope == "stat.param":             # split STAT360 -> STAT + 360
                p = len(fm.group(1))
                toks.append((a, a+p, "stat.param")); toks.append((a+p, b, "stat.param.id"))
            else:
                toks.append((a, b, scope))
            if d: diags.append((lineno, a, "error" if scope == "error" else "warning", d))
        else:
            toks.append((a, b, "error")); diags.append((lineno, a, "error", f"unexpected {txt!r}"))
        if kind != "ws": prev = txt if kind in ("word",) else prev
        i = m.end()
    if depth > 0: diags.append((lineno, base + len(s), "error", "unclosed ("))
    return toks

# ---- text zone ---------------------------------------------------------
TEXT_RE = re.compile(r"""
   (?P<noteref>\{\{[A-Za-z0-9_]+\}\})
 | (?P<nopen>\{) | (?P<nclose>\})
 | (?P<styleref><<[A-Za-z0-9_]+>>)
 | (?P<inline><:[A-Za-z0-9_]+:[^>]*>)
 | (?P<macro>%![A-Za-z0-9_]+!%)
 | (?P<func>%[A-Z_]+\([^()]*\)%)
 | (?P<subst>%[A-Z_]+%)
 | (?P<d2>ÿc[0-9:;<])
 | (?P<lit>[^{}<%ÿ]+|.)
""", re.X)

STYLE_TOK_RE = re.compile(r"""
   (?P<ws>\s+) | (?P<rgb>RGB\(\s*\d+\s*/\s*\d+\s*/\s*\d+\s*\)) | (?P<string>"[^"\n]*")
 | (?P<num>-?\d+) | (?P<eq>=) | (?P<comma>,) | (?P<word>[A-Za-z_][A-Za-z0-9_]*) | (?P<bad>\S)""", re.X)

def lex_style_body(s, base, sym, diags, lineno):
    toks, expect_value, attr = [], False, None
    for m in STYLE_TOK_RE.finditer(s):
        k, t = m.lastgroup, m.group(0); a, b = base+m.start(), base+m.end()
        if k == "ws": continue
        if k == "eq": toks.append((a,b,"expr.cmp")); expect_value = True
        elif k == "comma": toks.append((a,b,"punct")); expect_value = False
        elif k == "rgb": toks.append((a,b,"style.rgb"))
        elif k == "string": toks.append((a,b,"style.string"))
        elif k == "num": toks.append((a,b,"style.number"))
        elif k == "word":
            if not expect_value:
                attr = t
                toks.append((a,b,"style.attr" if t in STYLE_ATTRS else "error"))
                if t not in STYLE_ATTRS: diags.append((lineno,a,"error",f"unknown style attribute {t}"))
            elif t in sym["Sound"]: toks.append((a,b,"ref.list"))
            elif t in STYLE_CONSTS: toks.append((a,b,"style.const"))
            else:
                toks.append((a,b,"error")); diags.append((lineno,a,"error",f"unknown style value {t}"))
        else: toks.append((a,b,"error"))
    return toks

def lex_text(s, base, sym, diags, lineno, in_macro_body=False):
    toks, in_note = [], False
    for m in TEXT_RE.finditer(s):
        k, t = m.lastgroup, m.group(0); a, b = base+m.start(), base+m.end()
        lit_scope = "note.text" if in_note else "text.literal"
        if k == "lit": toks.append((a,b,lit_scope))
        elif k == "nopen":
            if in_note: diags.append((lineno,a,"error","nested {"))
            in_note = True; toks.append((a,b,"note.delim"))
        elif k == "nclose":
            if not in_note: diags.append((lineno,a,"error","stray }"))
            in_note = False; toks.append((a,b,"note.delim"))
        elif k == "noteref":
            n = t[2:-2]; toks.append((a,b,"ref.note"))
            if n not in sym["ItemDescription"]: diags.append((lineno,a,"error",f"undefined ItemDescription {n}"))
        elif k == "styleref":
            n = t[2:-2]; toks.append((a,b,"ref.style"))
            if n not in sym["ItemStyle"]: diags.append((lineno,a,"error",f"undefined ItemStyle {n}"))
        elif k == "inline":
            name_end = t.index(":", 2)
            n = t[2:name_end]
            toks.append((a, a+2, "style.inline")); toks.append((a+2, a+name_end, "ref.style"))
            if n not in sym["ItemStyle"]: diags.append((lineno,a,"error",f"undefined ItemStyle {n}"))
            toks.append((a+name_end, a+name_end+1, "punct"))
            toks += lex_style_body(t[name_end+1:-1], a+name_end+1, sym, diags, lineno)
            toks.append((b-1, b, "style.inline"))
        elif k == "macro":
            n = t[2:-2]; toks.append((a,b,"text.macro"))
            if in_macro_body: diags.append((lineno,a,"error","TextMacro bodies may not contain macros"))
            elif n not in sym["TextMacro"]: diags.append((lineno,a,"error",f"undefined TextMacro {n}"))
        elif k == "func":
            nm = t[1:t.index("(")]
            if nm in ACTIONS_DEPRECATED:
                toks.append((a,b,"text.deprecated")); diags.append((lineno,a,"info",f"%{nm}()% is deprecated; use ItemStyle"))
            elif nm in SUBST_FUNCS:
                p = t.index("(")
                toks.append((a,a+p,"text.func")); toks.append((a+p,a+p+1,"punct"))
                toks += lex_expr(t[p+1:-2], a+p+1, sym, diags, lineno, func=nm)
                toks.append((b-2,b-1,"punct")); toks.append((b-1,b,"text.func"))
            else:
                toks.append((a,b,"text.unknown")); diags.append((lineno,a,"warning",f"unknown substitution function {nm}"))
        elif k == "subst":
            n = t[1:-1]
            if n in COLORS: toks.append((a,b,"text.color." + n))
            elif n in LAYOUT: toks.append((a,b,"text.layout"))
            elif n == SUBST_HIDE: toks.append((a,b,"text.hide"))
            elif n == SUBST_CONTINUE: toks.append((a,b,"text.continue"))
            elif n in SUBST_VALUES: toks.append((a,b,"text.value"))
            elif n in SUBST_VALUES_PROBABLE:
                toks.append((a,b,"text.value")); diags.append((lineno,a,"info",f"%{n}% undocumented (works as value in KyvFilter)"))
            else:
                toks.append((a,b,"text.unknown")); diags.append((lineno,a,"warning",f"unknown substitution %{n}% (game leaves it as literal text)"))
        elif k == "d2": toks.append((a,b,"d2color"))
    if in_note: diags.append((lineno, base+len(s), "error", "unclosed {"))
    return toks

# --------------------------------------------------------------------------
# COMMENT SUB-KINDS: banner / disabled code / plain note
BANNER_RE   = re.compile(r"^//(?:\s*[-=*#~_]{4,}|\s{3,}\S.*\s{2,}//\s*$)")      # //-----  TITLE   or   //     Title     //
DISABLED_RE = re.compile(r"^//\s*(?:%s)\[" % "|".join(DIRECTIVES_EXPR + DIRECTIVES_DEF + [DIRECTIVE_END]))
def lex_comment_line(line, off, lineno, sym):
    st = line[off:]
    if DISABLED_RE.match(st):
        # keep the code readable: tokenise it normally, but mark every scope with the '~dim' modifier
        inner_off = off + 2
        scratch = []                                   # diagnostics from disabled code are discarded
        inner = tokenize_line(" " * inner_off + line[inner_off:], lineno, sym, scratch)
        return [(off, off + 2, "comment.disabled")] + [(a, b, sc + "~dim") for a, b, sc in inner]
    return [(off, len(line), "comment.banner" if BANNER_RE.match(st) else "comment")]

# --------------------------------------------------------------------------
# WHOLE-LINE TOKENISER
# --------------------------------------------------------------------------
def tokenize_line(line, lineno, sym, diags):
    toks = []
    if not line.strip(): return toks
    st = line.lstrip()
    off = len(line) - len(st)
    if st.startswith("//"): return lex_comment_line(line, off, lineno, sym)
    m = HEAD_RE.match(line)
    kw = m.group("kw") if m else None
    known = DIRECTIVES_EXPR + DIRECTIVES_DEF + [DIRECTIVE_END]
    if not m or kw not in known:
        diags.append((lineno, off, "error", "not a comment or a recognised directive (game silently ignores this line)"))
        return [(off, len(line), "error")]
    close = find_close_bracket(line, m.end())
    if close < 0:
        diags.append((lineno, off, "error", "missing ]")); return [(off, len(line), "error")]
    arg = line[m.end():close]
    rest_start = close + 1
    toks.append((off, off+len(kw), "directive"))
    toks.append((off+len(kw), off+len(kw)+1, "punct"))
    # trailing comment: quote-aware in the expression & style zones, raw in text zones
    text_kinds = {"ItemDisplay", "TextMacro", "ItemDescription", "FilterLevel", "Attribute"}
    after = line[rest_start:]
    cm = find_comment(after, kw not in text_kinds)
    body_end = len(line) if cm < 0 else rest_start + cm
    # ---- argument zone
    if kw in ("ItemDisplay", "EnableIf"):
        toks += lex_expr(arg, m.end(), sym, diags, lineno)
    elif kw == "EndIf":
        if arg.strip(): diags.append((lineno, m.end(), "warning", "EndIf[] takes no expression"))
    else:
        nm = arg.strip()
        toks.append((m.end(), close, "decl.name"))
        if kw == "Option" and nm not in OPTION_NAMES: diags.append((lineno, m.end(), "warning", f"unknown option {nm}"))
        if kw == "Attribute" and nm not in ATTRIBUTE_NAMES: diags.append((lineno, m.end(), "info", f"non-standard attribute {nm}"))
        if kw in ("TextMacro","ItemStyle","ItemDescription","Sound","SkillList","ItemList") and not re.fullmatch(r"[A-Za-z0-9_]{1,32}", nm):
            diags.append((lineno, m.end(), "warning", "name should be <=32 chars of [A-Za-z0-9_]"))
    toks.append((close, close+1, "punct"))
    # ---- colon + value zone
    if kw in ("EnableIf", "EndIf"):
        if after.strip() and cm != 0: diags.append((lineno, rest_start, "warning", "unexpected text after ]"))
    else:
        cm_ = re.match(r"\s*:", after)
        if not cm_:
            diags.append((lineno, rest_start, "error", "missing ':' after ]"))
        else:
            toks.append((rest_start+cm_.end()-1, rest_start+cm_.end(), "punct"))
            vs = rest_start + cm_.end()
            val = line[vs:body_end]
            if kw in ("ItemDisplay", "TextMacro", "ItemDescription", "FilterLevel", "Attribute"):
                toks += lex_text(val, vs, sym, diags, lineno, in_macro_body=(kw == "TextMacro"))
            elif kw == "ItemStyle":
                toks += lex_style_body(val, vs, sym, diags, lineno)
            elif kw == "Sound":
                toks.append((vs, body_end, "style.string"))      # "path" | id | name
            elif kw == "Option":
                toks.append((vs, body_end, "style.const"))
            else:                                            # SkillList / ItemList
                toks += lex_expr(val, vs, sym, diags, lineno)
    if cm >= 0:
        toks.append((rest_start+cm, len(line), "comment"))
    return sorted(toks)

def tokenize_file(text):
    lines = text.splitlines()
    sym = build_symbols(lines)
    diags, out = [], []
    for n, l in enumerate(lines, 1):
        out.append(tokenize_line(l, n, sym, diags))
    return lines, out, diags, sym

# --------------------------------------------------------------------------
if __name__ == "__main__":
    if "--json" in sys.argv:
        print(json.dumps({k: v for k, v in globals().items() if k.isupper() and not k.endswith("_RE")}, indent=1, default=str)); sys.exit()
    for fn in [a for a in sys.argv[1:] if not a.startswith("--")]:
        text = open(fn, encoding="utf-8-sig").read()
        lines, toks, diags, sym = tokenize_file(text)
        c = collections.Counter(); chars = 0; covered = 0
        for l, ts in zip(lines, toks):
            for a, b, s in ts: c[s.split(".")[0] if s.startswith("text.color") else s] += 1
            covered += sum(b - a for a, b, s in ts); chars += len(l.strip())
        print(f"=== {fn}: {len(lines)} lines, {sum(len(t) for t in toks)} tokens")
        print("scopes:", dict(c.most_common()))
        sev = collections.Counter(d[2] for d in diags)
        print("diagnostics:", dict(sev))
        shown = collections.Counter()
        for d in diags:
            key = (d[2], re.sub(r"\d+", "#", d[3]))
            shown[key] += 1
        for (sv, msg), n in shown.most_common(25): print(f"  {sv:8} x{n:<5} {msg}")
