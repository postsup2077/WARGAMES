"""Applesoft lint: (1) keywords hidden inside identifiers, (2) FOR variables clobbered by subroutines called in the loop."""
import re, sys, glob, os
KW = ["END","FOR","NEXT","DATA","INPUT","DEL","DIM","READ","GR","TEXT","PR#","IN#","CALL","PLOT","HLIN","VLIN","HGR2","HGR",
"HCOLOR=","HPLOT","DRAW","XDRAW","HTAB","HOME","ROT=","SCALE=","SHLOAD","TRACE","NOTRACE","NORMAL","INVERSE","FLASH","COLOR=",
"POP","VTAB","HIMEM:","LOMEM:","ONERR","RESUME","RECALL","STORE","SPEED=","LET","GOTO","RUN","IF","RESTORE","GOSUB","RETURN",
"REM","STOP","ON","WAIT","LOAD","SAVE","DEF","POKE","PRINT","CONT","LIST","CLEAR","GET","NEW","TAB(","TO","FN","SPC(","THEN",
"AT","NOT","STEP","AND","OR","SGN","INT","ABS","USR","FRE","SCRN(","PDL","POS","SQR","RND","LOG","EXP","COS","SIN","TAN","ATN",
"PEEK","LEN","STR$","VAL","ASC","CHR$","LEFT$","RIGHT$","MID$"]
WORDKW = sorted([k for k in KW if k.isalpha()], key=len, reverse=True)
def code_part(body):
    b = re.sub(r'"[^"]*"?', '""', body)
    m = re.search(r'\bREM\b', b)
    if m: b = b[:m.start()]
    if b.strip().startswith('DATA'): return ''
    return b
def tokenize_greedy(word):
    """Mimic Applesoft: scan left to right, at each position take the longest keyword match."""
    i, toks = 0, []
    while i < len(word):
        for k in WORDKW:
            if word.startswith(k, i):
                # Applesoft special case: 'AT' followed by 'N' is ATN, 'A TO' handled by spaces
                toks.append(k); i += len(k); break
        else:
            toks.append(word[i]); i += 1
    return toks
def lint(fn):
    probs = []
    lines = []
    for raw in open(fn):
        m = re.match(r'^(\d+)\s*(.*)$', raw.strip())
        if m: lines.append((int(m.group(1)), m.group(2)))
    lines.sort()
    for ln, body in lines:
        code = code_part(body).replace(' ', '')
        # find identifiers: letter-runs not starting with a keyword
        i = 0
        while i < len(code):
            if code[i].isalpha():
                j = i
                while j < len(code) and (code[j].isalnum() or code[j] in '$%'): j += 1
                word = code[i:j].rstrip('$%')
                toks = tokenize_greedy(word)
                # an identifier is a run of single chars at the start; a keyword appearing after
                # 1+ plain chars that is then followed by more plain chars or '=' means it was split
                plain = 0
                for t in toks:
                    if len(t) == 1: plain += 1
                    else:
                        if plain >= 1 and t not in ('TO', 'STEP', 'THEN', 'AND', 'OR', 'AT') or (plain >= 2):
                            probs.append(f'line {ln}: identifier-like "{word}" contains keyword {t}')
                        elif plain >= 1 and t in ('AT', 'OR', 'AND', 'TO') and len(word) > len(t) + plain:
                            probs.append(f'line {ln}: "{word}" contains keyword {t}')
                        break
                i = j
            else: i += 1
    return probs, lines
def for_clobber(lines):
    """FOR V ... NEXT V spanning lines: does any subroutine called inside (transitively) assign V?"""
    body = dict(lines); nums = [l for l, _ in lines]
    def sub_assigns(start, seen=None):
        seen = seen if seen is not None else set(); out = set()
        if start not in nums or start in seen: return out
        seen.add(start); idx = nums.index(start)
        for ln in nums[idx:idx + 80]:
            c = code_part(body[ln])
            for st in c.split(':'):
                st = st.strip()
                m = re.match(r'^(?:FOR\s+)?([A-Z][A-Z0-9]*)[%$]?\s*=', st.replace('IF ', '', 1) if False else st)
                if m and not st.startswith('IF'): out.add(m.group(1)[:2])
                for m2 in re.finditer(r'THEN\s+([A-Z][A-Z0-9]*)[%$]?\s*=', st): out.add(m2.group(1)[:2])
                for m3 in re.finditer(r':\s*([A-Z][A-Z0-9]*)[%$]?\s*=', ':' + st): out.add(m3.group(1)[:2])
            for g in re.findall(r'GOSUB\s*(\d+)', c): out |= sub_assigns(int(g), seen)
            if re.search(r'(^|:)\s*RETURN\s*$', c): break
        return out
    probs = []
    for i, ln in enumerate(nums):
        c = code_part(body[ln])
        for fm in re.finditer(r'FOR\s+([A-Z][A-Z0-9]*)\s*=', c):
            v = fm.group(1)[:2]; rest = c[fm.end():]
            region = [(ln, rest)]
            if not re.search(r'NEXT\s*' + v, rest):
                for ln2 in nums[i + 1:i + 120]:
                    c2 = code_part(body[ln2]); region.append((ln2, c2))
                    if re.search(r'NEXT\s*' + v + r'\b', c2) or re.search(r'NEXT\s*[A-Z]*\s*,\s*' + v, c2): break
            for lnr, txt in region:
                cut = re.split(r'NEXT\s*' + v + r'\b', txt)[0]
                for g in re.findall(r'GOSUB\s*(\d+)', cut):
                    if v in sub_assigns(int(g)): probs.append(f'line {ln}: FOR {v} loop calls GOSUB {g} at line {lnr}, and that subroutine assigns {v}')
    return probs
for fn in sorted(glob.glob(sys.argv[1] + '/*.BAS')):
    p1, lines = lint(fn); p2 = for_clobber(lines)
    for p in sorted(set(p2)): print(f'{os.path.basename(fn):13s} {p}')
