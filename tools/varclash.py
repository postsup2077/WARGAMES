"""Find distinct identifiers that Applesoft treats as the same variable (first 2 chars + type suffix)."""
import re, sys
for p in sys.argv[1:]:
    seen = {}
    for line in open(p):
        body = line.split(' ', 1)[1] if ' ' in line else ''
        body = re.sub(r'"[^"]*"?', '""', body)
        m = re.search(r'\bREM\b', body)
        if m: body = body[:m.start()]
        if body.lstrip().startswith('DATA'): continue
        for name, suf in re.findall(r'\b([A-Z][A-Z0-9]*)([$%]?)', body):
            if len(name) > 2 and name in ('THEN','GOTO','GOSUB','PRINT','RETURN','INPUT','NEXT','HOME','POKE','PEEK','LEFT','RIGHT','CHR','STR','VAL','ASC','LEN','MID','INT','RND','ABS','HTAB','VTAB','TEXT','NORMAL','INVERSE','FLASH','STEP','CALL','RESTORE','READ','DATA','END','POP','GET','DIM','SPEED','HGR','HPLOT','HCOLOR','NOT','AND','SGN','SQR','FRE','POS','TAB','SPC','STOP','DRAW','XDRAW','SCALE','ROT','WAIT','PDL','LOG','EXP','COS','SIN','TAN','ATN','RUN','ONERR','RESUME','TRACE','NOTRACE','LET','DEF','HGR2','COLOR','PLOT','HLIN','VLIN','SCRN','USR','CLEAR','NEW','LIST','CONT','LOMEM','HIMEM','STORE','RECALL','SHLOAD','LOAD','SAVE','DEL','IN','PR'): continue
            key = name[:2] + suf
            seen.setdefault(key, set()).add(name + suf)
    for k, v in sorted(seen.items()):
        if len(v) > 1: print(f'{p}: {k} <- {sorted(v)}')
