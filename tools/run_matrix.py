"""Run scenario matrix in parallel; write JSON + print summary."""
import sys, os, json, time, multiprocessing as mp
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from play import run_scenario
import signal

def guarded(job):
    def _alarm(sig, frm): raise TimeoutError('scenario exceeded real-time limit')
    signal.signal(signal.SIGALRM, _alarm); signal.alarm(job[3] if len(job) > 3 else 420)
    try:
        return run_scenario(job)
    except TimeoutError as e:
        return {'name': job[1], 'ok': False, 'notes': f'HARNESS TIMEOUT {e}', 'events': [], 'coverage': {}, 'last_screen': '', 'secs': 0}
    finally:
        signal.alarm(0)


def matrix(seedbase=1):
    m = []
    for d in '12':
        for sp in '12345': m.append(f'options:{d}:{sp}')
    m += ['options_junk', 'chat_gate', 'menu_stay']
    m += [f'targets_ranked:{sd}:{mt}' for sd in (1, 2) for mt in (1, 2)]
    m += [f'sierra_input:{p}' for p in ('menu', 'ttt', 'gtw', 'warzone', 'chess', 'checkers', 'gin', 'hearts', 'bridge', 'poker', 'blackjack')]
    m += ['gtw_dup_target', 'warzone_orders']
    m += [f'reply:{k}' for k in ('chess', 'war', 'ttt', 'number', 'none', 'key')]
    m += [f'logon:{c}' for c in ('wrong1', 'lower', 'blank', 'ten', 'fifteen', 'badham')]
    m += ['maze:solve', 'maze:esc', 'blackjack:500', 'blackjack:500', 'blackjack:500']
    m += ['ttt:first', 'ttt:second']
    m += [f'gtw:{i}:{p}' for i, p in enumerate(['random', 'aggressive', 'defensive', 'peace', 'lowdefcon', 'firststrike', 'random', 'random'])]
    m += ['gtw_notargets', 'gtw_chess', 'realize', 'map_return', 'hearts_moon', 'chess_slides', 'gtw_decline']
    import scenarios as _sc
    m += [f'chess_rules:{k}' for k in _sc.CHESS_RULES]
    m += [f'gin_knock:{c}' for c in ('gin', 'win', 'undercut', 'toomuch')] + ['gin_jknock', 'gin_all11']
    m += [f'gtw_sweep:{p}' for p in ('passive', 'abm', 'highaggr', 'abmaggr', 'random', 'aggressive', 'disciplined', 'disc2') for _ in range(6)]
    m += ['chess:quit', 'chess:junk', 'chess:play:6', 'chess:play:25']
    m += ['hearts:1', 'hearts:3', 'hearts:5', 'bridge:1', 'bridge:2', 'bridge:4', 'poker:1', 'poker:6', 'poker:40', 'poker:40', 'poker_quit:discard', 'poker_quit:bet']
    m += ['checkers:60', 'checkers:60', 'checkers:400', 'gin:2', 'gin:1:noknock', 'gin:5']
    m += [f'checkers_pos:{c}' for c in ('nomoves', 'chain', 'aichain', 'draw', 'kingstop')]
    m += [f'subquit:{g}' for g in ('CHESS', 'HEARTS', 'BRIDGE', 'POKER', 'CHECKERS', 'GIN')]
    m += [f'school:{k}' for k in ('play', 'discard', 'lockout', 'skip', 'names')]
    m += [f'warzone:{g}:{k}' for g in range(1, 7) for k in ('play', 'quit')]
    m += ['clock:expire', 'clock:notyet', 'boot:default', 'pause:gtw', 'pause:chess', 'novice:1', 'novice:2', 'novice:3', 'mono:map', 'mono:warzone']
    return m

if __name__ == '__main__':
    dsk = sys.argv[1]; out = sys.argv[2]
    only = sys.argv[3].split(',') if len(sys.argv) > 3 else None
    names = matrix()
    if only: names = [n for n in names if any(n.startswith(o) for o in only)]
    jobs = [(os.path.abspath(dsk), n, 1000 + i, 1500 if n.startswith('ttt') else 420) for i, n in enumerate(names)]
    t = time.time(); res = []
    with mp.Pool(2, maxtasksperchild=1) as pool:
        jl = open(out + 'l', 'w')
        for r in pool.imap_unordered(guarded, jobs):
            res.append(r); jl.write(json.dumps(r, default=list) + '\n'); jl.flush()
            errs = [e for e in r.get('events', []) if e[1] in ('ERROR', 'TIMEOUT', 'END')]
            print(f"{'PASS' if r['ok'] else 'FAIL'} {r['name']:28s} {r.get('secs',0):8.1f}s emu  {r['notes'][:110]}" + (f"  | {errs[:2]}" if errs else ''), flush=True)
    json.dump(res, open(out, 'w'), default=list)
    print(f'{sum(r["ok"] for r in res)}/{len(res)} passed in {time.time()-t:.0f}s real')
