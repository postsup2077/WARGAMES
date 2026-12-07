"""Python model of the redesigned WARZONE rules for FIGHTER COMBAT (MO=1) and DESERT WARFARE (MO=3).
Mirrors src14/WARZONE.BAS (lines 2050-2097, 2500-2597, 2700-2785, 2800-2896) so the balance can be tuned over
thousands of games; tools/ux_theater.py replays the same policies in the emulator.  Usage: python3 wzsim.py [N]"""
import random, sys, collections

def cheb(a, b, c, d): return max(abs(a - c), abs(b - d))
def sgn(x): return (x > 0) - (x < 0)

P = dict(  # tunables
    F_FUEL=0, F_PK_HIGH=0.55, F_PK_LOW=0.45, F_SHOTS=2, F_LAUNCH=0.65, F_RANGE=2, F_WAVE2=3, F_MISSILE=2, F_BOMB=3,
    F_SPEED_HIGH=1, F_SPEED_LOW=2,
    D_AIR=2, D_STRIKE=0.5, D_SUPPLY=3, D_K=0.25, D_SWITCH=1.5, D_GO=2, D_SITE_DMG=2, D_EM=2,
)

FIGHTER = dict(units=[(6, 5), (7, 4), (5, 3), (7, 2)], sites=[(6, 4), (7, 5), (8, 3)],
               enemies=[(1, 1, 1), (1, 2, 1), (2, 3, 2), (1, 4, 1), (2, 2, 1), (1, 5, 2),
                        (1, 1, 1), (1, 3, 2), (1, 2, 1), (2, 4, 2)], pm=3, tt=8)
DESERT = dict(units=[(2, 2), (2, 3), (2, 4), (3, 3), (1, 3)], sites=[(1, 2), (2, 4), (3, 3)],
              enemies=[(8, 1, 3), (8, 2, 3), (8, 3, 3), (7, 4, 3), (8, 4, 2), (7, 2, 2), (6, 1, 2)], pm=2, tt=12)

class G:
    def __init__(s, mo, rng):
        d = FIGHTER if mo == 1 else DESERT
        s.mo, s.rng, s.pm, s.tt = mo, rng, d['pm'], d['tt']
        s.pc = [u[0] for u in d['units']]; s.pr = [u[1] for u in d['units']]
        s.ps = [P['F_FUEL'] or 3 if mo == 1 else 3] * len(s.pc)
        s.sc = [x[0] for x in d['sites']]; s.sr = [x[1] for x in d['sites']]; s.sv = [3] * len(s.sc)
        s.ec = [e[0] for e in d['enemies']]; s.er = [e[1] for e in d['enemies']]; s.es = [e[2] for e in d['enemies']]
        s.eh = [0] * len(s.ec)
        if mo == 3: s.es0 = list(s.es)
        s.t = 1; s.ls = 0; s.kd = 0; s.mv = [0] * len(s.pc); s.log = []
        if mo == 1: s.detect()
    # ---------------------------------------------------------------- shared
    def held(s): return [j for j in range(len(s.sc)) if s.sv[j] > 0]
    def order(s, u, c, r):
        if s.ps[u] <= 0 or s.mv[u] or not (1 <= c <= 8 and 1 <= r <= 5): return False
        if abs(c - s.pc[u]) > s.pm or abs(r - s.pr[u]) > s.pm: return False
        s.pc[u], s.pr[u], s.mv[u] = c, r, 1; return True
    def end_turn(s):
        if s.mo == 1: s.f_move(); s.f_resolve()
        else: s.d_move(); s.d_resolve()
        s.t += 1; s.mv = [0] * len(s.pc)
    def over(s):
        al = sum(1 for x in s.es if x > 0); sl = len(s.held())
        return al == 0 or sl == 0 or s.t > s.tt or all(p <= 0 for p in s.ps)
    def result(s):
        ns, ne = len(s.sc), len(s.ec); sl = len(s.held()); al = sum(1 for x in s.es if x > 0)
        sa = sl / ns
        ea = s.kd / ne
        if sl == 0: return 'DEFEAT'
        if all(p <= 0 for p in s.ps): return 'DEFEAT'
        if ea >= 0.7 and sa >= 0.67: return 'DECISIVE'
        if sa >= 0.67 and ea >= 0.5: return 'ADV_YOU'
        if sa < 0.34: return 'ADV_OPP'
        return 'STALEMATE'
    # ---------------------------------------------------------------- fighter
    def f_target(s, i):
        h = s.held()
        if not h: return None
        tj = i % len(s.sc)                     # BASIC: 1 + (I MOD NS) with 1-based I -> same spread
        if s.sv[tj] > 0: return tj
        return min(h, key=lambda j: cheb(s.sc[j], s.sr[j], s.ec[i], s.er[i]))
    def f_move(s):
        for i in range(len(s.ec)):
            if s.es[i] <= 0: continue
            if i >= 6 and s.t < P['F_WAVE2']: continue
            tj = s.f_target(i)
            if tj is None: continue
            if s.es[i] == 1:
                if cheb(s.sc[tj], s.sr[tj], s.ec[i], s.er[i]) <= P['F_RANGE']:
                    s.eh[i] = 2 if s.eh[i] in (2, 3) else 3      # 3: arrived this turn, 2: ready to launch
                    continue
                for _ in range(P['F_SPEED_HIGH']):
                    if cheb(s.sc[tj], s.sr[tj], s.ec[i], s.er[i]) <= P['F_RANGE']: break
                    s.ec[i] += sgn(s.sc[tj] - s.ec[i]); s.er[i] += sgn(s.sr[tj] - s.er[i])
                if cheb(s.sc[tj], s.sr[tj], s.ec[i], s.er[i]) <= P['F_RANGE']: s.eh[i] = 3
            else:
                for _ in range(P['F_SPEED_LOW']):
                    s.ec[i] += sgn(s.sc[tj] - s.ec[i]); s.er[i] += sgn(s.sr[tj] - s.er[i])
        s.detect()
    def detect(s):
        for i in range(len(s.ec)):
            if s.es[i] != 2: continue
            s.eh[i] = 1
            for j in s.held():
                if cheb(s.sc[j], s.sr[j], s.ec[i], s.er[i]) <= 1: s.eh[i] = 0
            for j in range(len(s.pc)):
                if s.ps[j] > 0 and cheb(s.pc[j], s.pr[j], s.ec[i], s.er[i]) <= 1: s.eh[i] = 0
    def f_resolve(s):
        rng = s.rng
        eng = [0] * len(s.pc)
        for j in range(len(s.pc)):
            if s.ps[j] <= 0: continue
            sh = P['F_SHOTS']
            for i in range(len(s.ec)):
                if sh == 0: break
                if s.es[i] <= 0 or s.eh[i] == 1 or cheb(s.pc[j], s.pr[j], s.ec[i], s.er[i]) > 1: continue
                sh -= 1; eng[j] = 1
                if rng.random() < (P['F_PK_HIGH'] if s.es[i] == 1 else P['F_PK_LOW']):
                    s.es[i] = 0; s.kd += 1
        for i in range(len(s.ec)):
            if s.es[i] <= 0: continue
            tj = s.f_target(i)
            if tj is None: continue
            if s.es[i] == 1 and s.eh[i] == 2:
                if rng.random() < P['F_LAUNCH']:
                    s.sv[tj] -= P['F_MISSILE']; s.es[i] = 0
            elif s.es[i] == 2 and s.ec[i] == s.sc[tj] and s.er[i] == s.sr[tj]:
                s.sv[tj] -= P['F_BOMB']; s.es[i] = 0
        for j in range(len(s.pc)):
            if s.ps[j] <= 0 or not P['F_FUEL']: continue     # F_FUEL 0: no fuel (the shipped rule)
            if any(s.sv[k] > 0 and s.sc[k] == s.pc[j] and s.sr[k] == s.pr[j] for k in range(len(s.sc))):
                s.ps[j] = P['F_FUEL']
            else:
                s.ps[j] -= 1 + eng[j]
                if s.ps[j] <= 0: s.ps[j] = 0; s.ls += 1
        s.detect()
    # ---------------------------------------------------------------- desert
    def d_target(s):
        h = s.held()
        if not h: return None
        def guard(j): return sum(s.ps[k] for k in range(len(s.pc)) if s.ps[k] > 0 and cheb(s.pc[k], s.pr[k], s.sc[j], s.sr[j]) <= 1)
        return min(h, key=lambda j: (guard(j), j))
    def d_move(s):
        # Joshua: rally under the SAM umbrella (column F) opposite the weakest site, then commit everything to it
        if getattr(s, 'tgt', None) is None or s.sv[s.tgt] <= 0:
            s.tgt = s.d_target() if s.t >= P['D_GO'] or getattr(s, 'tgt', None) is not None else None
        elif P['D_SWITCH']:
            g = sum(s.ps[k] * 2 for k in range(len(s.pc)) if s.ps[k] > 0 and cheb(s.pc[k], s.pr[k], s.sc[s.tgt], s.sr[s.tgt]) <= 1)
            if g > P['D_SWITCH'] * sum(x for x in s.es if x > 0) and not getattr(s, 'switched', 0): s.tgt = s.d_target(); s.switched = 1
        tj = s.tgt if s.tgt is not None else s.d_target()
        if tj is None: return
        if s.tgt is None: gc, gr = 6, s.sr[tj]
        else: gc, gr = s.sc[tj], s.sr[tj]
        for i in range(len(s.ec)):
            if s.es[i] <= 0: continue
            if any(s.ps[k] > 0 and s.pc[k] == s.ec[i] and s.pr[k] == s.er[i] for k in range(len(s.pc))): s.eh[i] = 0; continue
            if (s.ec[i], s.er[i]) == (gc, gr): s.eh[i] = 1; continue
            for _ in range(P['D_EM']):
                if (s.ec[i], s.er[i]) == (gc, gr) or any(s.ps[k] > 0 and s.pc[k] == s.ec[i] and s.pr[k] == s.er[i] for k in range(len(s.pc))): break
                s.ec[i] += sgn(gc - s.ec[i]); s.er[i] += sgn(gr - s.er[i])
            s.eh[i] = 0
    def d_resolve(s):
        rng = s.rng
        done = set()
        for i in range(len(s.ec)):
            if s.es[i] <= 0 or i in done: continue
            stack = [m for m in range(len(s.ec)) if s.es[m] > 0 and s.ec[m] == s.ec[i] and s.er[m] == s.er[i]]
            done.update(stack)
            here = [k for k in range(len(s.pc)) if s.ps[k] > 0 and s.pc[k] == s.ec[i] and s.pr[k] == s.er[i]]
            if not here:
                for j in range(len(s.sc)):
                    if s.sv[j] > 0 and s.sc[j] == s.ec[i] and s.sr[j] == s.er[i]: s.sv[j] -= P['D_SITE_DMG']
                continue
            hi = any(k >= 3 for k in here); hid = any(k >= 3 and s.mv[k] == 0 for k in here)
            ei = any(m >= 4 for m in stack)
            p = sum(s.ps[k] * (2 if s.mv[k] == 0 else 1) for k in here)
            if ei and not hi: p *= 0.5
            if s.ec[i] <= 5: p += P['D_AIR']
            e = sum(s.es[m] * (2 if s.eh[m] == 1 else 1) for m in stack)
            if hid and not ei: e *= 0.5
            he = int(p * P['D_K'] + rng.random()); hp = int(e * P['D_K'] + rng.random())
            for _ in range(he):
                st = [m for m in stack if s.es[m] > 0]
                if not st: break
                m = max(st, key=lambda m: s.es[m]); s.es[m] -= 1
                if s.es[m] <= 0: s.kd += 1
            for _ in range(hp):
                hr = [k for k in here if s.ps[k] > 0]
                if not hr: break
                k = max(hr, key=lambda k: s.ps[k]); s.ps[k] -= 1
                if s.ps[k] <= 0: s.ls += 1
        # air interdiction: one enemy in the open, outside the SAM umbrella
        for i in range(len(s.ec)):
            if s.es[i] > 0 and s.ec[i] <= 5 and s.eh[i] == 0 and not any(s.ps[k] > 0 and s.pc[k] == s.ec[i] and s.pr[k] == s.er[i] for k in range(len(s.pc))):
                if rng.random() < P['D_STRIKE']:
                    s.es[i] -= 1
                    if s.es[i] <= 0: s.kd += 1
                break
        h = s.held()
        for k in range(len(s.pc)):
            if s.ps[k] > 0 and h and min(cheb(s.pc[k], s.pr[k], s.sc[j], s.sr[j]) for j in h) > P['D_SUPPLY']:
                s.ps[k] -= 1
                if s.ps[k] <= 0: s.ls += 1

# -------------------------------------------------------------------- policies
def step_to(g, u, tc, tr):
    c, r = g.pc[u], g.pr[u]
    nc = c + max(-g.pm, min(g.pm, tc - c)); nr = r + max(-g.pm, min(g.pm, tr - r))
    g.order(u, nc, nr)

def hold(g):
    free = list(zip(g.sc, g.sr))
    for u in range(len(g.pc)):
        if g.ps[u] <= 0 or not free: continue
        tc, tr = min(free, key=lambda p: max(abs(p[0] - g.pc[u]), abs(p[1] - g.pr[u])))
        free.remove((tc, tr))
        if (tc, tr) != (g.pc[u], g.pr[u]): step_to(g, u, tc, tr)

def rand(g):
    for u in range(len(g.pc)):
        if g.rng.random() < 0.6: g.order(u, g.rng.randint(1, 8), g.rng.randint(1, 5))

def smart_f(g):
    """Fighter doctrine with no fuel: one flight flies CAP over the site the low raiders are heading for
    (from turn 3, or as soon as a raider shows); the rest hunt the missile carriers, aiming one sector
    along each carrier's line to its site so it flies into their engagement radius."""
    h = g.held()
    vis = [i for i in range(len(g.ec)) if g.es[i] > 0 and g.eh[i] != 1]
    carriers = [i for i in vis if g.es[i] == 1]; raiders = [i for i in vis if g.es[i] == 2]
    alive = [u for u in range(len(g.pc)) if g.ps[u] > 0]
    cap = None
    if h and alive and (raiders or g.t >= 3):
        def threat(j): return sum(1 for i in range(len(g.ec)) if g.es[i] == 2 and g.f_target(i) == j) + 0.1 * sum(1 for i in range(len(g.ec)) if g.es[i] > 0 and g.f_target(i) == j)
        jc = max(h, key=threat)
        cap = min(alive, key=lambda u: cheb(g.pc[u], g.pr[u], g.sc[jc], g.sr[jc]))
        step_to(g, cap, g.sc[jc], g.sr[jc])
    claimed = set()
    for u in alive:
        if u == cap: continue
        c, r = g.pc[u], g.pr[u]
        tg = [i for i in carriers + raiders if i not in claimed]
        if not tg:
            if h:
                j = min(h, key=lambda j: cheb(g.sc[j], g.sr[j], c, r)); step_to(g, u, g.sc[j], g.sr[j])
            continue
        i = min(tg, key=lambda i: (g.es[i] != 1, -(g.eh[i] in (2, 3)), cheb(g.ec[i], g.er[i], c, r)))
        claimed.add(i)
        tj = g.f_target(i); tc, tr = g.ec[i], g.er[i]
        if tj is not None and g.es[i] == 1 and g.eh[i] not in (2, 3):
            tc += sgn(g.sc[tj] - tc); tr += sgn(g.sr[tj] - tr)
        step_to(g, u, tc, tr)

def smart_d(g):
    h = g.held()
    if not h: return
    alive = [i for i in range(len(g.ec)) if g.es[i] > 0]
    if not alive: return
    sect = {}
    for i in alive: sect.setdefault((g.ec[i], g.er[i]), []).append(i)
    main = max(sect, key=lambda k: sum(g.es[i] for i in sect[k]))
    tj = min(h, key=lambda j: cheb(g.sc[j], g.sr[j], *main))
    for u in (3, 4):
        if g.ps[u] > 0 and (g.pc[u], g.pr[u]) != (g.sc[tj], g.sr[tj]): step_to(g, u, g.sc[tj], g.sr[tj])
    arm = [u for u in (0, 1, 2) if g.ps[u] > 0]
    best = None
    for (c, r), st in sect.items():
        if c > 5 or any(g.eh[i] == 1 for i in st): continue
        if not all(cheb(c, r, g.pc[u], g.pr[u]) <= g.pm for u in arm): continue
        inf = any(i >= 4 for i in st); our = sum(g.ps[u] for u in arm) * (0.5 if inf else 1) + 2
        if our >= sum(g.es[i] for i in st) and (best is None or sum(g.es[i] for i in st) > best[1]): best = ((c, r), sum(g.es[i] for i in st))
    for u in arm:
        if best: g.order(u, *best[0])
        elif (g.pc[u], g.pr[u]) != (g.sc[tj], g.sr[tj]): step_to(g, u, g.sc[tj], g.sr[tj])

def play(mo, policy, seed):
    g = G(mo, random.Random(seed)); prng = random.Random(seed * 7 + 1); g.rng2 = prng
    pol = {'hold': hold, 'random': rand, 'smart': smart_f if mo == 1 else smart_d}[policy]
    while not g.over():
        if policy == 'random':
            save = g.rng; g.rng = prng; pol(g); g.rng = save
        else: pol(g)
        g.end_turn()
    return g.result(), g

if __name__ == '__main__':
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 400
    for mo in (1, 3):
        for pol in ('hold', 'random', 'smart'):
            c = collections.Counter(play(mo, pol, k)[0] for k in range(n))
            print(mo, pol.ljust(6), ' '.join(f'{k}:{c[k] * 100 // n}%' for k in ('DECISIVE', 'ADV_YOU', 'STALEMATE', 'ADV_OPP', 'DEFEAT')))
