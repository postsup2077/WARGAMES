"""Run the monkey on every program with several seeds, two at a time.  Usage: A2MODEL=iie python3 tools/sierra_monkey.py DISK OUT.json [steps] [seeds]"""
import sys, os, json, random, multiprocessing as mp
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
GAMES = ['1', 'BLACKJACK', 'GIN', 'HEARTS', 'BRIDGE', 'CHECKERS', 'CHESS', 'POKER', '9', '10', '11', '12', '13', '14', 'TTT', 'GTW', 'LIST', 'HELP']
def job(args):
    dsk, game, seed, steps = args
    import play, sierra
    s = play.Session(dsk, seed=seed); s.deadline = None
    try:
        an, n = sierra.monkey(s, game, steps, random.Random(seed))
    except Exception as e:
        an, n = [f'harness: {str(e)[:200]}'], -1
    return {'game': game, 'seed': seed, 'steps': n, 'anomalies': an, 'prog': s.prog(), 'tail': s.text()[-300:]}
if __name__ == '__main__':
    dsk, out = sys.argv[1], sys.argv[2]; steps = int(sys.argv[3]) if len(sys.argv) > 3 else 120; seeds = int(sys.argv[4]) if len(sys.argv) > 4 else 2
    jobs = [(os.path.abspath(dsk), g, 500 + k * 37 + i, steps) for k, g in enumerate(GAMES) for i in range(seeds)]
    res = []
    with mp.Pool(2, maxtasksperchild=1) as pool:
        for r in pool.imap_unordered(job, jobs):
            res.append(r); print(('BAD ' if r['anomalies'] else 'ok  ') + f"{r['game']:10s} seed {r['seed']} steps {r['steps']:4d} {r['anomalies'][:2]}", flush=True)
    json.dump(res, open(out, 'w'), indent=1)
    print(sum(1 for r in res if r['anomalies']), 'of', len(res), 'runs found anomalies')
