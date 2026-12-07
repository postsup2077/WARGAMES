"""Find lines that can fall through into a subroutine entry (a GOSUB target), which ends in
?RETURN WITHOUT GOSUB at runtime.  REM-only lines are skipped over when finding the entry."""
import re, sys, glob, os
def stmts(body):
    b = re.sub(r'"[^"]*"', '""', body)
    out = []
    for st in b.split(':'):
        st = st.strip()
        if st.startswith('REM'): break
        out.append(st)
    return out
def exits(body):
    for st in stmts(body):
        if st.startswith('IF '): return False
        if re.match(r'^(GOTO\s*\d+|RETURN|END|STOP)$', st): return True
        if re.match(r'^ON\b', st): return False
    # DOS chain with nothing after it never returns
    return False
for f in sorted(glob.glob(sys.argv[1] + '/*.BAS')):
    lines = []
    for raw in open(f):
        m = re.match(r'^(\d+)\s*(.*)$', raw.strip())
        if m: lines.append((int(m.group(1)), m.group(2)))
    lines.sort(); body = dict(lines); nums = [l for l, _ in lines]
    text = open(f).read()
    subs = {int(x) for x in re.findall(r'GOSUB\s*(\d+)', text)}
    for i, (ln, b) in enumerate(lines[:-1]):
        if exits(b) or stmts(b) == []: continue
        j = i + 1
        while j < len(lines) and stmts(lines[j][1]) == [] : 
            if lines[j][0] in subs: break
            j += 1
        if j < len(lines) and (lines[j][0] in subs or lines[i + 1][0] in subs):
            tgt = lines[i + 1][0] if lines[i + 1][0] in subs else lines[j][0]
            print(f'{os.path.basename(f):13s} line {ln:5d} can fall into subroutine {tgt}   | {b[:70]}')
