"""Theater-game difficulty: play each of the six games many times with a natural 'hold the sites' plan, with
random orders and (fighter combat, desert warfare) with the doctrine-minded 'smart' player from tools/wzsim.py,
reading the board from the emulator's integer arrays.  Count the results.
Usage: A2MODEL=iie python3 tools/ux_theater.py DISK OUT.json [runs] [games e.g. 1,3] [policies e.g. hold,smart]"""
import sys, os, re, json, random, multiprocessing as mp
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import play
import scenarios as sc
import wzsim

def status(s):
    rows = [l for l in s.text().split('\n') if re.match(r'^T\d+/\d+', l)]
    if not rows: return {}
    return {int(m.group(1)): (ord(m.group(2)) - 64, int(m.group(3)), int(m.group(4) or 3))
            for m in re.finditer(r'(\d)([A-H])(\d)(?::(\d+))?', rows[-1])}

class Board:
    """The theater state read from the emulator, shaped like wzsim.G so its policies can drive the real game."""
    held = wzsim.G.held; f_target = wzsim.G.f_target
    def __init__(self, s, g):
        a = s.m.arrays(); v = s.m.vars() if hasattr(s.m, 'vars') else {}
        def arr(n, k): return list(a[n][1][1:k + 1])
        ne = int(v.get('NE', 10 if g == 1 else 7)); np_ = int(v.get('NP', 4 if g == 1 else 5)); ns = int(v.get('NS', 3))
        self.s, self.mo, self.t = s, g, int(v.get('T', 1)); self.pm = 3 if g == 1 else 2
        self.pc, self.pr, self.ps, self.mv = arr('PC%', np_), arr('PR%', np_), arr('PS%', np_), [0] * np_
        self.ec, self.er, self.es, self.eh = arr('EC%', ne), arr('ER%', ne), arr('ES%', ne), arr('EH%', ne)
        self.sc, self.sr, self.sv = arr('SC%', ns), arr('SR%', ns), arr('SV%', ns)
    def order(self, u, c, r):
        if self.ps[u] <= 0 or self.mv[u] or not (1 <= c <= 8 and 1 <= r <= 5): return False
        if abs(c - self.pc[u]) > self.pm or abs(r - self.pr[u]) > self.pm: return False
        self.s.send(f'{u + 1} {chr(64 + c)}{r}'); self.pc[u], self.pr[u], self.mv[u] = c, r, 1; return True

def smart(s, g):
    b = Board(s, g)
    if g == 1: wzsim.smart_f(b)
    elif g == 3: wzsim.smart_d(b)

def one(args):
    dsk, g, policy, seed = args
    rng = random.Random(seed)
    s = play.Session(dsk, seed=seed); s.to_menu(); s.send(sc.WZ_NAMES[g - 1])
    brief = s.text()
    m = re.search(r'SITES TO HOLD: ([A-H1-5 ]+)', brief)
    sites = [(ord(x[0]) - 64, int(x[1])) for x in (m.group(1).split() if m else []) if len(x) == 2]
    s.key(' ')
    pm = 1
    for turn in range(40):
        if s.at_prompt('ANOTHER THEATER GAME', 3) or s.prog() != 'WARZONE': break
        if not s.at_prompt('ORDERS>', 2): s.key(' '); continue
        st = status(s)
        if policy == 'hold':
            free = list(sites)
            for u, (c, r, hp) in sorted(st.items()):
                if hp <= 0 or not free: continue
                tc, tr = min(free, key=lambda p: max(abs(p[0] - c), abs(p[1] - r)))
                free.remove((tc, tr))
                if (tc, tr) == (c, r): continue
                for step in (3, 2, 1):
                    nc = c + max(-step, min(step, tc - c)); nr = r + max(-step, min(step, tr - r))
                    s.send(f'{u} {chr(64 + nc)}{nr}')
                    if 'TOO FAR' not in s.text()[-200:]: break
        elif policy == 'smart':
            smart(s, g)
        else:
            for u in st:
                if rng.random() < 0.6: s.send(f'{u} {rng.choice("ABCDEFGH")}{rng.randint(1, 5)}')
        s.send('')
    t = s.text(); res = re.search(r'RESULT: ([A-Z :.]+)', t)
    out = res.group(1).strip() if res else 'NO RESULT'
    if s.at_prompt('ANOTHER THEATER GAME', 3): s.send('N')
    return {'game': g, 'policy': policy, 'seed': seed, 'result': out, 'turns': turn}

if __name__ == '__main__':
    dsk = os.path.abspath(sys.argv[1]); out = sys.argv[2]; n = int(sys.argv[3]) if len(sys.argv) > 3 else 6
    games = [int(x) for x in sys.argv[4].split(',')] if len(sys.argv) > 4 else list(range(1, 7))
    pols = sys.argv[5].split(',') if len(sys.argv) > 5 else ['hold', 'random', 'smart']
    off = {'hold': 0, 'random': 50, 'smart': 25}
    jobs = [(dsk, g, p, 100 * g + k + off[p]) for g in games for p in pols if p != 'smart' or g in (1, 3) for k in range(n)]
    res = []
    with mp.Pool(2, maxtasksperchild=1) as pool:
        for r in pool.imap_unordered(one, jobs):
            res.append(r); print(r, flush=True)
    json.dump(res, open(out, 'w'))
