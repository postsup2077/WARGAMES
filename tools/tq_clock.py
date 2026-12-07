"""Clock accuracy: WOPR clock seconds against emulated real seconds through different kinds of work.
Usage: A2MODEL=iie python3 tools/tq_clock.py DISK"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import play, a2
import scenarios as sc

def el(s): return s.m.peek(36882) * 3600 + s.m.peek(36883) * 60 + s.m.peek(36884)
def idle(s, secs):
    t = s.secs() + secs
    while s.secs() < t: s.m.run(100_000)

def main():
    dsk = sys.argv[1]; out = []
    s = play.Session(dsk, seed=4); s.hold_clock = False; s.to_menu()
    s.send('GTW'); s.send('NO'); s.expect('FINE.'); s.key(' '); s.expect('WHICH SIDE')
    def seg(name, fn):
        e0, t0 = el(s), s.secs(); fn(); e1, t1 = el(s), s.secs()
        out.append((name, round(t1 - t0, 1), e1 - e0, round((e1 - e0) / (t1 - t0), 3) if t1 > t0 else None))
    seg('idle at a prompt, 5 minutes', lambda: idle(s, 300))
    def pause():
        s.m.key('\x1b'); idle(s, 60); s.m.key(' '); idle(s, 0.2)
    seg('Esc pause, 60 seconds (should add 0)', pause)
    seg('side choice: load and draw Recommended Targets', lambda: (s.send('1'), s.key(' ')))
    seg('targets entry and war room draw', lambda: (s.send('1'), s.send('MOSCOW'), s.send('KIEV'), s.send(''), s.key(' ')))
    def war():
        n = 0
        while s.at_prompt('COMMAND:', 2) and n < 12: s.send(['1', '4', '2', '8', '5', '3'][n % 6]); n += 1
    seg('12 war turns (strikes, map, Joshua)', war)
    def to_chess():
        for _ in range(30):
            if s.at_prompt('GAMES:', 1): break
            if s.at_prompt('COMMAND:', 2): s.send('1')
            elif 'ANOTHER GAME? (Y/N)' in s.tail(3): s.send('N')
            else: s.key(' ')
    seg('finish the war, back to the game list', to_chess)
    def chess():
        s.send('CHESS'); s.key(' ')
        for mv in ['E2E4', 'G1F3', 'F1C4', 'B1C3', 'D2D3']: s.send(mv)
        s.send('Q')
    seg('chess with Joshua thinking, 5 moves, and back', chess)
    def theater():
        s.send('9'); s.key(' ')
        for i in range(6): s.send('' if i % 2 else '2 D3')
        s.send('Q'); s.send('N')
    seg('theater game (WARZONE) and back', theater)
    tot_e = sum(x[2] for x in out if 'pause' not in x[0]); tot_t = sum(x[1] for x in out if 'pause' not in x[0])
    res = {'model': os.environ.get('A2MODEL', 'iie'), 'segments': out, 'overall_ratio': round(tot_e / tot_t, 4),
           'drift_per_20min_s': round((tot_e / tot_t - 1) * 1200, 1), 'remaining_at_end': s.m.peek(36885) * 3600 + s.m.peek(36886) * 60 + s.m.peek(36887)}
    print(json.dumps(res))

main()
