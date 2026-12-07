"""Sierra-style QA attacks: adversarial play that tries to break the game.  Each attack returns (ok, note).
Usage: A2MODEL=iie python3 tools/sierra.py DISK [attack-prefix ...]"""
import sys, os, json, random, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import play, scenarios, a2
P = a2._lib.emu_poke_main

def clock_running(s):
    """Start the war clock (GTW side choice), then cancel targeting so we are back at the game list with it running."""
    s.to_menu(); s.send('GTW'); s.send('NO'); s.expect('FINE.'); s.key(' ')
    s.expect('WHICH SIDE'); s.send('1')
    if s.prog() == 'TARGETS': s.key(' ')
    s.expect('LIST PRIMARY'); s.send('1'); s.send('')
    if s.has('NO TARGETS SELECTED'): s.key(' ')
    s.expect('GAMES:')

def expire_now(s, secs=8):
    s.hold_clock = False
    for a, v in ((36885, 0), (36886, 0), (36887, secs)): P(a, v)

def run_until_map(s, limit=240):
    t0 = s.secs()
    while s.secs() - t0 < limit and s.prog() != 'MAP' and not s.m.err(): s.m.run(500_000)
    st = s.wait(900)
    v = s.vars(); e = s.m.err()
    ok = s.prog() == 'MAP' and v.get('XP', 0) == 1 and not e and s.has('JOHN BADHAM') is not None
    return ok, f'prog={s.prog()} status={st} err={e} TI$={v.get("TI$", "")!r} TXTTAB={s.m.peek16(0x67):04X} HIMEM={s.m.peek16(0x73):04X}'

ENTRY = {  # how to get into each place with the clock running
    'warzone': lambda s: (s.send('9'), s.expect('DEPLOY'), s.key(' ')),
    'chess': lambda s: (s.send('CHESS'), s.key(' ')),
    'checkers': lambda s: (s.send('CHECKERS'), s.key(' ')),
    'gin': lambda s: (s.send('GIN'),),
    'hearts': lambda s: (s.send('HEARTS'),),
    'bridge': lambda s: (s.send('BRIDGE'),),
    'poker': lambda s: (s.send('POKER'),),
    'maze': lambda s: (s.send('1'),),
    'blackjack': lambda s: (s.send('BLACKJACK'),),
    'menu': lambda s: (),
}

def attack_expire(s, where):
    if where == 'targets':
        s.to_menu(); s.send('GTW'); s.send('NO'); s.expect('FINE.'); s.key(' '); s.expect('WHICH SIDE'); s.send('2')
        expire_now(s, 3); return run_until_map(s)
    if where == 'warroom':
        s.to_menu(); s.send('GTW'); s.send('NO'); s.expect('FINE.'); s.key(' '); s.expect('WHICH SIDE'); s.send('1'); s.key(' ')
        s.send('1'); s.send('MOSCOW'); s.send(''); s.key(' '); s.expect('COMMAND:')
        expire_now(s, 3); return run_until_map(s)
    clock_running(s); ENTRY[where](s); s.wait(60)
    expire_now(s, 3); return run_until_map(s)

if __name__ == '__main__':
    dsk = sys.argv[1]; which = sys.argv[2:] or ['expire']
    results = []
    for where in ['targets', 'warroom', 'warzone', 'chess', 'checkers', 'gin', 'hearts', 'bridge', 'poker', 'maze', 'blackjack', 'menu']:
        if not any(f'expire:{where}'.startswith(w) for w in which): continue
        s = play.Session(dsk, seed=7)
        try: ok, note = attack_expire(s, where)
        except Exception as e: ok, note = False, f'EXC {str(e)[:300]}'
        print(('PASS' if ok else 'FAIL'), f'expire:{where:10s}', note, flush=True)

# ------------------------------------------------------------------ monkey: hostile random play in every program
BAD_TEXT = ('?SYNTAX', '?OUT OF', '?ILLEGAL', '?EXTRA IGNORED', '?REENTER', '?BAD SUBSCRIPT', '?TYPE MISMATCH',
            '?DIVISION', '?OVERFLOW', '?UNDEF', '?NEXT WITHOUT', '?RETURN WITHOUT', '?STRING', '?FORMULA', '?CAN\'T',
            'BREAK IN', 'I/O ERROR', 'FILE NOT FOUND', 'SYNTAX ERROR', 'NO BUFFERS', 'PROGRAM TOO LARGE', 'FILE LOCKED')
CORPUS = ['', ' ', 'Q', 'q', 'Y', 'N', 'y', 'n', '0', '1', '2', '3', '5', '8', '9', '10', '15', '99', '-1', '1E99', '.5', '1.5',
          'A', 'Z', 'HELLO, JOSHUA', 'E2E4', 'E2-E4', 'e2e4', 'C3-D4', '2 D3', '1 A1', 'LIST', 'HELP', '?', 'H', 'S', 'C', 'R', 'F',
          'D', 'U', 'K', 'P', 'X', 'O-O', '"', ',', ':', ';', '""', 'A,B:C"D', '\x07', '\x08X', 'ABC\x18', 'MOSCOW', 'NEW YORK',
          '1 2 3', '12345', '0 0 0', 'X' * 239, '9' * 60, 'LIST GAMES', 'GTW', 'TTT', 'REALIZE']

def monkey(s, game, steps, rng):
    """Enter GAME from the menu and feed it hostile input until it returns to the menu or STEPS run out."""
    anomalies = []
    def check(where):
        t = s.text(); e = s.m.err()
        for b in BAD_TEXT:
            if b in t: anomalies.append(f'{where}: screen shows {b!r}'); return True
        if e: anomalies.append(f'{where}: BASIC error {e}'); return True
        if s.last_status == 'END': anomalies.append(f'{where}: dropped to ] prompt'); return True
        if s.last_status == 'TIMEOUT': anomalies.append(f'{where}: no input request for 600s (hang?) prog={s.prog()} line={s.line()}'); return True
        return False
    s.to_menu(); s.send(game); n = 0
    for n in range(steps):
        if check(f'step {n} {s.prog()}'): break
        if s.prog() == 'WARGAMES' and s.at_prompt('GAMES:', 1) and n > 2: break
        r = rng.random()
        if r < 0.06:   # pause and resume
            s.m.key('\x1b'); s.m.run(400_000); s.m.key(' '); st = s.wait(600)
        elif r < 0.25:  # a single key, as at GET prompts
            s._clock_hold(); s.m.key(rng.choice(['\r', ' ', 'Q', 'Y', 'N', '1', '2', '5', 'H', 'S', 'I', 'J', 'K', 'L', '\x08', '\x15', '\x07', 'x'])); st = s.wait(600)
        else:
            st = s.send(rng.choice(CORPUS), maxsecs=600)
    return anomalies, n

if __name__ == '__main__' and sys.argv[2:3] and sys.argv[2].startswith('monkey'):
    pass
