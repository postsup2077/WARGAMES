"""Press Ctrl-C while programs are busy and at their prompts.  Usage: A2MODEL=iie python3 tools/sierra_ctrlc.py DISK"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import play, sierra
def busy_ctrlc(s, label, prep, delay=300_000):
    prep(s); s.m.run(delay); s.m.key('\x03'); st = s.wait(600)
    t = s.text(); bad = bool(st != "WAIT" or "BREAK" in t or s.m.err())
    print(('FAIL' if bad else 'ok  '), f'{label:22s}', st, s.prog(), s.line(), s.m.err(), repr(s.tail(2)[-90:]), flush=True)
    return bad
def main():
    dsk = sys.argv[1]; fails = 0
    cases = [
        ('menu prompt', lambda s: None, 0),
        ('chess: Joshua thinking', lambda s: (sierra.ENTRY['chess'](s), s.m.key('E2E4\r')), 2_000_000),
        ('warzone: end turn', lambda s: (sierra.ENTRY['warzone'](s), s.m.key('\r')), 1_000_000),
        ('maze: running', lambda s: sierra.ENTRY['maze'](s), 200_000),
        ('gin: dealing', lambda s: s.m.key('GIN\r'), 1_500_000),
        ('gtw: to targets', lambda s: (s.send('GLOBAL THERMONUCLEAR WAR'), s.send('N'), s.m.key('1\r')), 1_500_000),
        ('blackjack', lambda s: s.m.key('BLACKJACK\r'), 800_000),
    ]
    for label, prep, delay in cases:
        s = play.Session(dsk, seed=9); s.deadline = None; s.to_menu()
        try: fails += busy_ctrlc(s, label, prep, delay)
        except Exception as e: fails += 1; print('FAIL', label, 'EXC', str(e)[:200])
    print('ctrl-c:', fails, 'failures')
main()
