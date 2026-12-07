"""mk_source.py - build the WARGAMES SOURCE disk: every BASIC program from the game disk with its full comments
(LOAD it and LIST it on the Apple), the machine code sources as DOS text files, a HELLO menu and a SHOW pager.

Usage: python3 mk_source.py <clean_slave.dsk> <srcdir> <out.dsk>"""
import sys, os, io, struct, contextlib, importlib.util
HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location('mc', os.path.join(HERE, 'mk_clean.py'))
mc = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(mc)
mk = mc.mk

VERSION = 'V1.0 BETA (2026-12-06)'
PROGRAMS = ['TITLE', 'WARGAMES', 'SCHOOL', 'MAP', 'CHESS', 'POKER', 'HEARTS', 'BRIDGE', 'CHECKERS', 'GIN', 'WARZONE', 'TARGETS']
TEXTS = ['CLOCK.ASM', 'CHIRP.ASM']

HELLO = f'''1 REM WARGAMES {VERSION}: SOURCE DISK MENU
5 TEXT : HOME : IF  PEEK (64435) <  > 56 THEN  PRINT  CHR$ (21)
10 PRINT "WARGAMES {VERSION[:9]}: SOURCE DISK": PRINT
20 PRINT "EVERY PROGRAM FROM THE GAME DISK, WITH"
30 PRINT "ALL ITS COMMENTS.  PLAY FROM THE GAME"
40 PRINT "DISK; THESE ARE FOR READING.": PRINT
50 PRINT "TO READ ONE:   LOAD WARGAMES"
60 PRINT "               LIST 8000,8050"
70 PRINT "CTRL-C STOPS A LISTING.": PRINT
80 PRINT "PROGRAMS:"
90 PRINT "  TITLE     WARGAMES  SCHOOL    MAP"
100 PRINT "  CHESS     CHECKERS  POKER     HEARTS"
110 PRINT "  BRIDGE    GIN       WARZONE   TARGETS"
120 PRINT "  GAME.HELLO (THE GAME DISK'S HELLO)": PRINT
130 PRINT "MACHINE CODE (TEXT FILES):"
140 PRINT "  CLOCK.ASM  CHIRP.ASM": PRINT "  RUN SHOW TO PAGE THROUGH ONE.": PRINT
150 PRINT "CATALOG LISTS EVERYTHING."
160 END
'''

SHOW = f'''1 REM SHOW: PAGE THROUGH A DOS TEXT FILE, A SCREENFUL AT A TIME.  WARGAMES {VERSION} SOURCE DISK
10 D$ =  CHR$ (4): TEXT : HOME
20 PRINT : PRINT "FILE TO SHOW (CLOCK.ASM OR CHIRP.ASM;"
30 PRINT "RETURN ALONE QUITS): ";: CALL 54572:F$ = "":Q = 512
40 IF  PEEK (Q) THEN F$ = F$ +  CHR$ ( PEEK (Q)):Q = Q + 1: GOTO 40
50 IF F$ = "" THEN  END
60 ONERR  GOTO 200
70 PRINT D$;"VERIFY ";F$: PRINT D$;"OPEN ";F$: PRINT D$;"READ ";F$:N = 0
80 CALL 54572:A$ = "":Q = 512
90 IF  PEEK (Q) THEN A$ = A$ +  CHR$ ( PEEK (Q)):Q = Q + 1: GOTO 90
100 PRINT A$:L =  LEN (A$):N = N + 1: IF L > 40 THEN N = N +  INT ((L - 1) / 40)
105 IF N < 21 THEN  GOTO 80
110 PRINT D$: PRINT "-- ANY KEY FOR MORE, Q TO STOP --";: GET K$: PRINT
120 IF K$ = "Q" OR K$ = "q" OR K$ =  CHR$ (27) THEN  GOTO 210
130 PRINT D$;"READ ";F$:N = 0: GOTO 80
200 PRINT D$: IF  PEEK (222) <  > 5 THEN  PRINT "?NO FILE CALLED ";F$: GOTO 220
210 PRINT "(END OF ";F$;")"
220 POKE 216,0: PRINT D$;"CLOSE": GOTO 20
'''

def tok(text):
    with contextlib.redirect_stdout(io.StringIO()):
        prog = bytes(mk.tokenize_program(text))
    return struct.pack('<H', len(prog)) + prog

def text_file(path):
    t = open(path).read().replace('\t', '    ').upper()
    body = b''.join(bytes(ord(c) | 0x80 for c in line.rstrip()) + b'\x8d' for line in t.split('\n'))
    return body + b'\x00'

def build(clean, srcdir, out):
    disk = mc.Disk(clean); rep = []
    files = [('HELLO', 'A', tok(HELLO)), ('SHOW', 'A', tok(SHOW))]
    files += [(n, 'A', tok(open(os.path.join(srcdir, n + '.BAS')).read())) for n in PROGRAMS]
    files += [('GAME.HELLO', 'A', tok(open(os.path.join(srcdir, 'HELLO.BAS')).read()))]
    files += [(n, 'T', text_file(os.path.join(srcdir, n))) for n in TEXTS]
    for name, ft, payload in files:
        n = disk.write_file(name, ft, payload); rep.append((ft, name, n, len(payload)))
    open(out, 'wb').write(disk.d)
    r = mc.vscan.scan(out)
    if r['status'] != 'clean': raise SystemExit(f'BUILD OUTPUT FAILED VIRUS SCAN: {r}')
    return rep

if __name__ == '__main__':
    rep = build(*sys.argv[1:4])
    for ft, name, n, ln in rep: print(f' {ft} {n:03d} {name}  ({ln} bytes)')
    d = open(sys.argv[3], 'rb').read()
    free = sum(bin(d[mc.sec_off(17, 0) + 0x38 + t * 4]).count('1') + bin(d[mc.sec_off(17, 0) + 0x39 + t * 4]).count('1') for t in range(35))
    print(f'free sectors: {free}'); print('virus scan: clean')
