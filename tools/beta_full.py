"""Top-to-bottom beta: one continuous session played like a first-time player, with a frame and
the emulated time at every step.  Usage: A2MODEL=iie python3 tools/beta_full.py DISK OUTDIR [seed]"""
import sys, os, json, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import play, scenarios, render

dsk, out = sys.argv[1], sys.argv[2]; seed = int(sys.argv[3]) if len(sys.argv) > 3 else 1
os.makedirs(out, exist_ok=True)
log = []; n = [0]
s = play.Session(dsk, seed=seed, skip_title=False, no_wait=True)
s.hold_clock = False            # the real clock, as a player has it
rng = random.Random(seed)

def shot(step, note=''):
    n[0] += 1; fn = f'{n[0]:02d}.png'
    render.render(s.m, os.path.join(out, fn), scale=1)
    e = s.m.peek(36882) * 3600 + s.m.peek(36883) * 60 + s.m.peek(36884)
    r = s.m.peek(36885) * 3600 + s.m.peek(36886) * 60 + s.m.peek(36887)
    log.append({'n': n[0], 'step': step, 'note': note, 't': round(s.secs(), 1), 'prog': s.prog(),
                'clock_on': s.m.peek(36880), 'elapsed': e, 'remaining': r, 'err': str(s.m.err() or '')})
    print(f'{n[0]:02d} {s.secs():7.1f}s {s.prog():9s} clock={s.m.peek(36880)} rem={r:5d}  {step} {note}', flush=True)

try:
    s.m.run_to_line(130); shot('title')
    s.m.key(' '); s.wait(); s.expect('STAFF PASSWORD'); shot('school dial-in')
    for g in ('PASSWORD', 'ADMIN', 'LAKEVIEW'): s.send(g)
    shot('school hint', 'mascot hint shown' if s.has('MASCOT') else 'NO HINT')
    s.send('OSPREY'); s.expect('STUDENT NAME'); s.send('LIGHTMAN, DAVID')
    s.expect('CHANGE WHICH LINE'); g2 = scenarios.other_grade(s, 2); g1 = scenarios.other_grade(s, 1, 'B')
    s.send('2'); s.send(g2); s.send('1'); s.send(g1); shot('grades changed')
    s.send('0'); s.send('Y'); shot('record updated'); s.expect('ANOTHER STUDENT'); s.send('N')
    s.expect('LOGON:'); shot('wopr logon', 'clock visible' if 'DEFCON' in scenarios._row23(s) else 'no clock (correct)')
    for g in ('GAMES', 'FALKEN', 'PROTOVISION', 'HELP'): s.send(g)
    shot('logon hint', 'hint' if s.has('HINT:') else 'NO HINT')
    s.send('JOSHUA'); shot('greeting')
    s.chat(); s.expect('GAMES:'); shot('game list')
    s.send('HELP'); shot('help')
    s.send('1'); s.expect("FALKEN'S MAZE")
    for k in scenarios.maze_path(): s.key(k)
    shot('maze solved'); s.key(' ')
    s.send('BLACK JACK')
    for _ in range(30):
        t = s.text()[-240:]
        if s.at_prompt('GAMES:', 1): break
        if '(H/S)' in t or 'HIT' in t: s.send(rng.choice('HS'))
        elif 'ANOTHER' in t or 'AGAIN' in t:
            shot('blackjack hand'); s.send('N')
        else: s.key(' ')
    s.send('TIC-TAC-TOE'); s.send('5'); s.send('1'); s.send('9'); s.send('3'); s.send('7'); shot('tic-tac-toe')
    for _ in range(6):
        if s.at_prompt('GAMES:', 1): break
        s.key(' ')
    s.send('9'); s.expect('PRESS ANY KEY TO DEPLOY'); shot('fighter briefing'); s.key(' ')
    for t in range(1, 9):
        if not s.at_prompt('ORDERS>', 3): break
        for u in (1, 2, 3, 4): s.send(f'{u} {rng.choice("BCDEFG")}{rng.randint(1, 5)}')
        if t == 2: shot('fighter board')
        s.send('')
    shot('fighter result'); s.send('N'); s.expect('GAMES:')
    s.send('CHESS')
    for _ in range(6):
        if s.has('YOUR MOVE'): break
        s.key(' ')
    s.expect('YOUR MOVE'); s.send('E2E4'); s.expect('YOUR MOVE', 'joshua reply'); shot('chess'); s.send('Q')
    for _ in range(4):
        if s.at_prompt('GAMES:', 2): break
        s.key(' ')
    shot('back at the list', 'clock visible' if 'DEFCON' in scenarios._row23(s) else 'no clock (correct)')
    # three wars, then the realization
    for war in range(3):
        if war == 0:
            s.send('GLOBAL THERMONUCLEAR WAR')
        if war == 0:
            s.expect("WOULDN'T YOU PREFER"); s.send('NO'); s.expect('FINE.'); s.key(' ')
        s.expect('WHICH SIDE'); shot(f'war {war + 1}: side', 'clock visible' if 'DEFCON' in scenarios._row23(s) else 'NO CLOCK')
        side = [1, 2, 1][war]; s.send(str(side))
        if s.prog() == 'TARGETS': shot(f'war {war + 1}: recommended targets'); s.key(' ')
        s.expect('LIST PRIMARY'); s.send(str(rng.choice([1, 2])))
        for c in (['MOSCOW', 'KIEV', 'MINSK'] if side == 1 else ['NEW YORK', 'CHICAGO', 'SEATTLE']): s.send(c)
        s.send(''); s.key(' ')
        turns = 0; paused = False
        while turns < 60:
            st = s.wait(maxsecs=2)
            if s.has('LET ME RUN') or s.prog() != 'WARGAMES': break
            if st != 'WAIT': continue
            if s.at_prompt('COMMAND:', 1):
                if war == 0 and turns == 1 and not paused:
                    paused = True; shot('war room'); s.m.key('\x1b'); s.m.run(2_000_000); shot('paused'); s.m.key(' '); s.m.run(300_000)
                    continue
                cmd = [[6, 8, 4, 8, 1, 8, 8, 2], [5, 4, 8, 7, 8, 7, 8, 8], [6, 6, 1, 2, 1, 3, 1, 1]][war][turns % 8]
                s.m.key(f'{cmd}\r'); turns += 1
                if turns == 3: s.wait(maxsecs=30); shot(f'war {war + 1}: turn 3')
            elif s.has('ANOTHER GAME'): break
            else: s.m.key('\r')
        shot(f'war {war + 1}: result', ', '.join(k for k in scenarios.OUTCOME_KEYS if k in s.text()))
        if war < 2:
            if s.at_prompt('(Y/N)', 2) or s.has('ANOTHER GAME'): s.send('Y')
    beats = [('LET ME RUN', 'finale: let me run'), ('ANNIHILATED', 'finale: scenario montage'),
             ('GAME 1 OF 6', 'finale: self-play 1'), ('GAME 6 OF 6', 'finale: self-play 6'),
             ('LAUNCH', 'finale: big board'), ('SIMULATION COMPLETE', 'finale: simulation complete'),
             ('NICE GAME OF CHESS', 'finale: a strange game'), ('JOHN BADHAM', 'credits')]
    t0 = s.secs(); bi = 0
    while bi < len(beats) and s.secs() - t0 < 900:
        s.m.run(100_000)
        if beats[bi][0] in s.text():
            s.m.run(1_500_000 if bi in (1, 4) else 300_000); shot(beats[bi][1]); bi += 1
    s.wait(maxsecs=120); s.key(' '); s.wait()
    shot('end: back at the WOPR', 'clock visible' if 'DEFCON' in scenarios._row23(s) else 'no clock (correct)')
except Exception as ex:
    shot('STOPPED', str(ex)[:300])
json.dump(log, open(os.path.join(out, 'log.json'), 'w'), indent=1)
