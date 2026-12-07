"""Marathon: enter and leave every program many times; check memory pointers and page-3 flags at the menu each time.
Usage: A2MODEL=iie python3 tools/sierra_marathon.py DISK [rounds]"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import play, sierra
PLACES = ['warzone', 'chess', 'checkers', 'gin', 'hearts', 'bridge', 'poker', 'maze', 'blackjack']
def w(m, a): return m.peek(a) | m.peek(a + 1) << 8
def leave(s):
    for i in range(25):
        if s.prog() == 'WARGAMES' and s.at_prompt('GAMES:', 1): return True
        t = s.tail(1)
        if s.last_status != 'WAIT': return False
        if '(Y/N)' in t or 'ANOTHER' in t or 'AGAIN' in t: s.send('N')
        elif 'ANY KEY' in t or 'PRESS' in t: s.key(' ')
        else: s.send('Q')
    return False
def main():
    dsk = sys.argv[1]; rounds = int(sys.argv[2]) if len(sys.argv) > 2 else 3
    s = play.Session(dsk, seed=77); s.deadline = None; s.to_menu()
    base = None; fails = 0
    for r in range(rounds):
        for p in PLACES:
            sierra.ENTRY[p](s)
            ok = leave(s); m = s.m
            snap = dict(txttab=w(m, 0x67), memsiz=w(m, 0x73), himem=w(m, 0x73), p768=m.peek(768), p770=m.peek(770),
                        p775=m.peek(775), p778=m.peek(778), p779=m.peek(779), p780=m.peek(780), p781=m.peek(781), p782=m.peek(782),
                        clock=m.peek(36880), gap=w(m, 0x6f) - w(m, 0x6d))
            if base is None: base = snap
            diffs = {k: (base[k], v) for k, v in snap.items() if k != 'gap' and v != base[k]}
            bad = (not ok) or snap['txttab'] != 0x801 or snap['memsiz'] != 0x8C00 or diffs or s.m.err()
            fails += bool(bad)
            print(('FAIL' if bad else 'ok  '), f'round {r + 1} {p:10s} back={ok} txttab={snap["txttab"]:04x} memsiz={snap["memsiz"]:04x} gap={snap["gap"]} diffs={diffs}',
                  '' if ok else repr(s.tail(3)[-120:]), flush=True)
            if not ok: s = play.Session(dsk, seed=77); s.deadline = None; s.to_menu(); base = None
    print('marathon:', fails, 'failures')
main()
