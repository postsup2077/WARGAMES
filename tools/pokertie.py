import sys; sys.path.insert(0,'tools')
import play, scenarios, storyboard as sb
def cd(r, s):  # r 2..14, s 1..4
    return (s - 1) * 13 + (1 if r == 14 else r)
CASES = [
 ('K high vs A high', [(13,1),(9,2),(7,3),(5,4),(3,1)], [(14,1),(11,2),(7,1),(4,2),(2,3)], 'DEALER WINS'),
 ('pair 3s kicker A vs K', [(3,1),(3,2),(14,3),(9,4),(5,1)], [(3,3),(3,4),(13,1),(9,2),(5,2)], 'YOU WIN'),
 ('pair 8s vs pair 3s', [(8,1),(8,2),(4,3),(6,4),(2,1)], [(3,3),(3,4),(14,1),(13,2),(12,2)], 'YOU WIN'),
 ('two pair KK44 vs KK33', [(13,1),(13,2),(3,3),(3,4),(14,1)], [(13,3),(13,4),(4,1),(4,2),(2,2)], 'DEALER WINS'),
 ('wheel vs 6-high straight', [(14,1),(2,2),(3,3),(4,4),(5,1)], [(6,1),(5,2),(4,1),(3,2),(2,3)], 'DEALER WINS'),
 ('full house 999-22 vs 888-AA', [(9,1),(9,2),(9,3),(2,4),(2,1)], [(8,1),(8,2),(8,3),(14,4),(14,1)], 'YOU WIN'),
 ('exact tie', [(13,1),(9,2),(7,3),(5,4),(3,1)], [(13,2),(9,3),(7,4),(5,1),(3,2)], 'SPLIT POT'),
]
dsk = sys.argv[1]; ok = 0
for name, ph, dh, want in CASES:
    s = play.Session(dsk, seed=7, skip_title=True); scenarios.launch(s, 'POKER', 'POKER')
    ans = ['0', 'C', 'C', 'C']
    for _ in range(80):
        st = s.m.run_to_line(280)
        if 0: print('dbg', st, s.prog(), repr(s.text()[-80:]))
        if st == 'LINE' and s.prog() == 'POKER': break
        if st == 'LINE': s.m.run(20_000); continue
        tx = s.text()
        try: s.m.set_real('CH', 500); s.m.set_real('BK', 500)
        except Exception: pass
        if s.prog() != 'POKER': raise SystemExit('left poker: ' + tx[-400:])
        last = tx.rstrip().splitlines()[-4:]
        if any('DISCARD' in l or 'KEEP ALL' in l for l in last): s.m.key('0\r')
        elif any('ANOTHER HAND' in l for l in last): s.m.key('Y\r')
        else: s.m.key('C\r')
    else: raise SystemExit('no showdown: ' + s.text()[-300:])
    s.m.set_int1d('PH%', [0] + [cd(*c) for c in ph]); s.m.set_int1d('DH%', [0] + [cd(*c) for c in dh])
    sb.stop_in(s, 'POKER', 400); txt = s.text()
    got = 'SPLIT POT' if 'SPLIT POT' in txt else 'YOU WIN' if 'YOU WIN' in txt else 'DEALER WINS' if 'DEALER WINS' in txt else '?'
    ok += got == want; print(('PASS ' if got == want else 'FAIL ') + name, '->', got)
print(ok, 'of', len(CASES))
