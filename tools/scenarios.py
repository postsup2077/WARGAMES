"""scenarios.py - every scripted and bot-driven playthrough of WARGAMES.

Each scenario(s, name) takes a booted Session and returns s.result(...).
Names may carry parameters after ':' (e.g. 'options:2:4', 'gtw:7:aggressive').
"""
import re, random
from collections import deque
from play import Fail

def tail(s, n=3):
    lines = [l.rstrip() for l in s.text().splitlines() if l.strip()]
    return '\n'.join(lines[-n:])

def note_mem(s, bag):
    f = s.m.free(); p = s.prog()
    if f >= 0: bag[p] = min(bag.get(p, 1 << 30), f)

# ------------------------------------------------------------------ boot / options
def options(s, name):
    _, d, sp = name.split(':')
    s.expect('SELECT DISPLAY MODE'); s.send(d)
    if s.has('INPUT MODE') or s.has('MOUSE'): return s.result(name, False, 'setup still offers an input-mode (mouse) choice')
    s.expect('SELECT SPEECH'); c0 = s.m.speaker(); st = s.send(sp, maxsecs=120)
    if sp == '4':
        if s.has('NO SPEECH CHIP FOUND'): st = s.key(' ')
    if sp in ('2', '3'):
        if s.has('USE IT ANYWAY'): return s.result(name, False, 'Votrax override prompt still offered')
        if s.has('NO SERIAL CARD FOUND'): st = s.key(' ')
    school = s.has('STAFF PASSWORD')
    dial = s.m.speaker() - c0                       # modem tones while the school dials in
    if school: st = s.send('BYE')
    ok = school and st == 'WAIT' and s.has('LOGON:')
    extra = {'768': s.m.peek(768), '769': s.m.peek(769), '776': s.m.peek(776), '777': s.m.peek(777),
             'mute': s.m.peek(37965), 'tick': s.m.peek(36896)}
    if ok:
        # the first typed-out line: Votrax goes through PR#slot; with no card speaking, the speaker chirps each letter
        c1 = s.m.speaker(); st = s.send('JOSHUA', maxsecs=120)
        typing = s.m.speaker() - c1
        ok = st == 'WAIT' and s.has('GREETINGS')
        extra.update(after_logon=tail(s, 6), dial_toggles=dial, typing_toggles=typing)
        if sp == '5': ok = ok and dial == 0 and typing == 0 and extra['mute'] == 1 and extra['tick'] == 0
        else: ok = ok and dial > 1000 and typing > 500 and extra['mute'] == 0 and extra['tick'] == 1
    return s.result(name, ok, f'status={st} dial={dial} typing={extra.get("typing_toggles")}', extra)

def options_junk(s, name):
    s.expect('SELECT DISPLAY MODE')
    for junk in ['', '9', 'two', '0', 'x' * 200]:
        st = s.send(junk)
        if st != 'WAIT': return s.result(name, False, f'display junk {junk!r} -> {st}')
        if s.has('SELECT SPEECH'): s.send(''); break
    if s.has('STAFF PASSWORD'): s.send('BYE')
    return s.result(name, s.has('LOGON:'), 'junk accepted as defaults')

# ------------------------------------------------------------------ logon
def logon(s, name):
    case = name.split(':')[1]
    s.options()
    if case == 'wrong1':
        s.send('PASSWORD')
        ok = s.has('LOGON:') and not s.has('GREETINGS')
        return s.result(name, ok, 'wrong password must re-prompt, not log in', {'screen': tail(s, 6)})
    if case == 'lower':
        s.send('joshua'); return s.result(name, s.has('GREETINGS'), 'lowercase joshua')
    if case == 'blank':
        s.send(''); return s.result(name, s.has('LOGON:') and not s.has('GREETINGS'), 'blank logon', {'screen': tail(s, 6)})
    if case == 'ten':
        seen_hint = False
        for i in range(4):
            s.send(f'WRONG{i}')
            if s.has('HINT:'): seen_hint = True
            if s.has('GREETINGS'): return s.result(name, False, f'logged in after wrong #{i+1}')
        return s.result(name, seen_hint, 'hint on 4th failure')
    if case == 'fifteen':
        term = False
        for i in range(15):
            s.send(f'WRONG{i}')
            if s.has('GREETINGS'): return s.result(name, False, f'logged in after wrong #{i+1}')
        term = s.has('CONNECTION TERMINATED') and s.has('ANY KEY TO RECONNECT')
        s.key(' ')
        s.send('JOSHUA')
        return s.result(name, term and s.has('GREETINGS'), '15 failures terminate then reconnect works')
    if case == 'badham':
        st = s.send('BADHAM', maxsecs=3000)
        cov = s.coverage()
        ok = 'MAP' in cov and s.has('JOHN BADHAM')
        return s.result(name, ok, f'director cut -> MAP scenario 20 + credits, final status {st}',
                        {'map_sc': s.vars().get('SC'), 'screen': tail(s, 12)})
    raise Fail('unknown logon case')

# ------------------------------------------------------------------ chat
def chat_gate(s, name):
    s.options(); s.send('JOSHUA')
    s.expect('GREETINGS'); s.send('HI')
    nudge = s.has('(SAY MORE.)')
    s.send('X' * 239)   # max-length line
    ok = nudge and s.has('HOW ARE YOU FEELING')
    for a in ('FINE THANKS', 'MISTAKES', 'OK THEN'): s.send(a)
    s.expect('SHALL WE PLAY A GAME?'); s.key(' ')
    return s.result(name, ok and s.has('GAMES:'), 'short answer nudged, long answer accepted')

# ------------------------------------------------------------------ menu commands (stay in WARGAMES)
MENU_STAY = ['LIST', 'LIST GAMES', 'HELP', '?', 'SPAGHETTI', '', 'list', 'FIGHTER JETS', 'WARFARE', 'THEATER']
# the six theater war games are playable now (WARZONE); scenario warzone:* covers them
def menu_stay(s, name):
    s.to_menu(); problems = []; mem = {}
    for cmd in MENU_STAY:
        st = s.send(cmd)
        if s.has('REQUIRES ADDITIONAL AUTHORIZATION'): s.expect('ACCESS DENIED'); st = s.key(' ')
        note_mem(s, mem)
        if st != 'WAIT' or not s.has('GAMES:'): problems.append(f'{cmd!r}: status {st}, prog {s.prog()}')
        if cmd in ('HELP', '?') and not s.has('LIST'): problems.append('HELP text missing')
    return s.result(name, not problems, '; '.join(problems) or 'all menu commands return to GAMES:', {'min_free': mem})

# ------------------------------------------------------------------ Falken's maze
MAZE = ["########################", "#                      #", "# ####### ########### ##",
        "         #             >", "######## # ############ ", "#                      #",
        "# ####################  ", "########################"]
def maze_path():
    start = (4, 1)
    q = deque([(start, '')]); seen = {start}
    while q:
        (r, c), p = q.popleft()
        if MAZE[r - 1][c - 1] == '>': return p
        for k, dr, dc in (('I', -1, 0), ('K', 1, 0), ('J', 0, -1), ('L', 0, 1)):
            nr, nc = r + dr, c + dc
            if not (1 <= nr <= 8 and 1 <= nc <= 24): continue
            if MAZE[nr - 1][nc - 1] == '#' or (nr, nc) in seen: continue
            seen.add((nr, nc)); q.append(((nr, nc), p + k))
    return None
def maze(s, name):
    case = name.split(':')[1]
    s.to_menu(); s.send('MAZE')
    s.expect("FALKEN'S MAZE")
    if case == 'esc':
        s.key('L'); s.key('K')    # bump into a wall
        s.key('Q'); st = s.key(' ')
        return s.result(name, s.has('GAMES:'), 'Q exits', {'instructions': tail(s, 2)})
    path = maze_path()
    for k in path: s.key(k.lower() if len(path) % 2 else k)
    won = s.has('MY FATHER MADE THIS FOR ME')
    s.key(' ')
    return s.result(name, won and s.has('GAMES:'), f'solved in {len(path)} moves', {'path': path})

# ------------------------------------------------------------------ blackjack
def blackjack(s, name):
    hands = int(name.split(':')[1]); rng = s.rng
    s.to_menu(); s.send('BLACKJACK'); bugs = []; outcomes = {}
    for h in range(hands):
        guard = 0
        while not s.has('ANOTHER HAND?'):
            guard += 1
            if guard > 20: raise Fail('blackjack loop')
            if s.has('HIT OR STAND?'):
                v = s.vars(); pt = v.get('PT', 0)
                choice = 'H' if (pt < 12 or (pt < 17 and rng.random() < .5)) else 'S'
                s.send(choice)
            else: s.send('')
        v = s.vars()
        for who, tot, aces in (('PLAYER', 'PT', 'PA'), ('DEALER', 'DT', 'DEA')):
            if v.get(tot, 0) > 21 and v.get(aces, 0) > 0:
                bugs.append(f'hand {h+1}: {who} total {int(v[tot])} with {int(v[aces])} soft ace(s) counted as 11')
        res = [k for k in ('YOU BUST', 'DEALER BUSTS', 'YOU WIN', 'DEALER WINS', 'PUSH') if k in tail(s, 4)]
        outcomes[res[0] if res else '?'] = outcomes.get(res[0] if res else '?', 0) + 1
        s.send('Y' if h < hands - 1 else 'N')
    return s.result(name, not bugs and s.has('GAMES:'), '; '.join(bugs[:5]) or 'all hands scored correctly', {'outcomes': outcomes, 'bugs': bugs})

# ------------------------------------------------------------------ tic-tac-toe (exhaustive)
def ttt(s, name):
    first = name.split(':')[1] == 'first'
    s.to_menu(); s.send('TTT'); s.expect('GO FIRST'); s.send('Y' if first else 'N')
    stack = [[]]          # DFS over player move sequences
    done_seqs = 0; outcomes = {}; losses = []; mem = {}
    pending = None
    path = []
    explored = set()
    todo = [()]           # prefixes to complete
    results = {}
    while todo:
        prefix = todo.pop()
        seq = list(prefix)
        moves_made = []
        while True:
            if s.at_prompt('ANOTHER? (Y/N)', 2): break
            if not s.at_prompt('YOUR MOVE', 2): raise Fail(f'ttt unexpected screen\n{tail(s,6)}')
            board = s.m.int1d('B%')[1:10]
            empties = [i + 1 for i, v in enumerate(board) if v == 0]
            k = len(moves_made)
            if k < len(seq): mv = seq[k]
            else:
                mv = empties[0]
                for alt in empties[1:]: todo.append(tuple(moves_made + [alt]))
                seq.append(mv)
            moves_made.append(mv)
            s.send(str(mv))
            note_mem(s, mem)
        t = tail(s, 5)
        oc = 'PLAYER WIN' if 'IMPOSSIBLE' in t else 'JOSHUA WIN' if 'JOSHUA WINS' in t else 'DRAW' if 'STRANGE' in t else '?'
        outcomes[oc] = outcomes.get(oc, 0) + 1
        if oc == 'PLAYER WIN': losses.append(moves_made)
        done_seqs += 1
        s.send('Y' if todo else 'N')
    ok = not losses and s.has('GAMES:') and outcomes.get('?', 0) == 0
    return s.result(name, ok, f'{done_seqs} complete games; Joshua lost {len(losses)}', {'outcomes': outcomes, 'losing_lines': losses[:5], 'min_free': mem})

# ------------------------------------------------------------------ GTW
POLICIES = {
    'random': None,
    'aggressive': [1, 2, 3, 1, 2, 1],
    'defensive': [4, 8, 4, 8],
    'peace': [5, 5, 7, 7, 7, 7],
    'lowdefcon': [6, 6, 6, 6, 1, 2, 1, 1, 2, 3],
    'firststrike': [6, 6, 6, 1, 1, 2, 2, 1, 1, 2, 2, 1, 1],
    'passive': [8],
    'abm': [4],
    'highaggr': [5, 5, 5, 5, 1, 1, 2, 1, 4, 1, 2, 3, 1],
    'abmaggr': [4, 1, 4, 2, 4, 1, 4, 3],
    'disciplined': [1, 5, 2, 5, 1, 5, 2, 5, 1, 5, 3, 5, 1, 5, 2, 5, 1, 5, 1, 5],
    'disc2': [2, 5, 2, 5, 2, 5, 1, 5, 3, 5, 1, 5, 1, 5, 2, 5, 1, 5, 1, 5],
}
OUTCOME_KEYS = {'MUTUAL ANNIHILATION': 1, 'PYRRHIC VICTORY': 2, 'TOTAL DEFEAT': 3, 'FIRST STRIKE SUCCESSFUL': 4,
                'CEASEFIRE NEGOTIATED': 5, 'STALEMATE': 6}
OUTCOME_LINES = {5205: 1, 5225: 2, 5245: 3, 5265: 4, 5285: 5, 5305: 6}
def wg_cov(s):
    return set(s.coverage().get('WARGAMES', set()))
def gtw_game(s, side, method, targets, policy, rng, log):
    import a2
    if not getattr(s, '_lw', False):
        for L in OUTCOME_LINES: a2._lib.emu_linewatch_add(L)
        s._lw = True
    lw0 = a2._lib.emu_linewatch_n()
    cov0 = wg_cov(s)
    s.expect('WHICH SIDE'); s.send(str(side))
    if s.prog() == 'TARGETS' and s.has('PRESS ANY KEY'): s.key(' ')
    s.expect('LIST PRIMARY TARGETS BY'); s.send(str(method))
    s.expect('ENTER PRIMARY TARGETS')
    for t in targets:
        if not s.at_prompt('TARGET ', 1): break
        s.send(t)
    if s.at_prompt('TARGET ', 1): s.send('')
    if s.has('NO TARGETS SELECTED'): s.key(' '); return 'NO TARGETS'
    s.expect('PRESS ANY KEY TO BEGIN'); s.key(' ')
    seq = POLICIES[policy]; i = 0; turns = 0; blanks = 0
    while True:
        if (s.at_prompt('ANOTHER GAME? (Y/N)') or s.has('LET ME RUN A FEW') or s.has('JOHN BADHAM')
                or s.at_prompt('GAMES:', 1) or s.prog() != 'WARGAMES' or s.last_status != 'WAIT'): break
        if s.at_prompt('COMMAND:', 2):
            cm = rng.randint(1, 8) if seq is None else seq[i % len(seq)]
            if rng.random() < .1: cm = rng.choice(['0', '9', 'X', '', str(cm)])
            i += 1; turns += 1; s.send(str(cm))
            if turns > 200: raise Fail('GTW never ended')
        else:
            blanks += 1
            if blanks > 60: raise Fail('GTW stuck: blank input keeps being requested\n' + s.text())
            s.send('')
            continue
        blanks = 0
    t = s.text(); oc = [v for k, v in OUTCOME_KEYS.items() if k in t]
    if not oc:
        hits = [a2._lib.emu_linewatch_get(i) for i in range(lw0, a2._lib.emu_linewatch_n())]
        oc = [OUTCOME_LINES[h] for h in hits[:1]]
    if not oc:
        new = wg_cov(s) - cov0; oc = [v for k, v in OUTCOME_LINES.items() if k in new]
    log.append({'side': side, 'policy': policy, 'turns': turns, 'oc': oc[0] if oc else None,
                'MJ': s.vars().get('MJ'), 'MP': s.vars().get('MP'), 'TN': s.vars().get('TN')})
    return oc[0] if oc else None

def gtw(s, name):
    parts = name.split(':'); policy = parts[2] if len(parts) > 2 else 'random'; rng = s.rng
    s.to_menu(); s.send('GLOBAL THERMONUCLEAR WAR'); s.expect("WOULDN'T YOU PREFER"); s.send('NO')
    s.expect('FINE.'); s.key(' ')
    log = []; mem = {}
    all_cities = ['MOSCOW', 'LENINGRAD', 'KIEV', 'NEW YORK', 'CHICAGO', 'LAS', 'SEATTLE', 'MIN']
    for g in range(3):
        side = rng.choice([1, 2]); method = rng.choice([1, 2])
        valid = ['MOSCOW', 'KIEV', 'LEN', 'VLAD', 'MINSK'] if side == 1 else ['NEW YORK', 'DALLAS', 'SEA', 'HOU', 'CHICAGO']
        targets = rng.sample(['LIST', 'ATLANTIS', 'MO'] + valid, rng.randint(1, 5)) + [rng.choice(valid)]
        gtw_game(s, side, method, targets, policy, rng, log)
        note_mem(s, mem)
        if s.has('LET ME RUN A FEW') or s.has('JOHN BADHAM') or s.last_status != 'WAIT' or s.prog() != 'WARGAMES': break
        s.send('Y')
    # after the 3rd game Phase 4 runs automatically: montage, TTT self-play, MAP, credits
    st = s.wait(maxsecs=3000) if s.last_status == 'WAIT' and s.prog() == 'WARGAMES' and not s.has('JOHN BADHAM') else s.last_status
    cov = s.coverage()
    ok = len(log) == 3 and 'MAP' in cov and s.has('JOHN BADHAM') and all(l['oc'] for l in log)
    return s.result(name, ok, f'3 games {[l["oc"] for l in log]} then realization/MAP; final status {s.last_status}',
                    {'games': log, 'map_sc': s.vars().get('SC'), 'min_free': mem, 'final': tail(s, 10)})

def gtw_notargets(s, name):
    s.to_menu(); s.send('GTW'); s.send('N'); s.key(' ')
    s.expect('WHICH SIDE'); s.send('3'); s.send('ONE'); s.send('1')
    if s.prog() == 'TARGETS': s.key(' ')
    s.expect('LIST PRIMARY'); s.send('7'); s.send('1')
    s.send('ATLANTIS'); s.send('LIST'); s.send('')
    ok = s.has('NO TARGETS SELECTED') or s.has('GAMES:')
    s.key(' ')
    return s.result(name, ok and s.has('GAMES:'), 'bad side/method rejected, LIST works, 0 targets returns to menu')

RANK_SU = ['MOSCOW', 'LENINGRAD', 'KIEV', 'NOVOSIBIRSK', 'VOLGOGRAD', 'VLADIVOSTOK', 'MINSK', 'ROSTOV', 'MURMANSK', 'SEVASTOPOL']
RANK_US = ['NEW YORK', 'LOS ANGELES', 'CHICAGO', 'WASHINGTON DC', 'HOUSTON', 'DALLAS', 'PITTSBURGH', 'SEATTLE', 'DENVER', 'LAS VEGAS']

def targets_ranked(s, name):
    """targets_ranked:SIDE:METHOD - the Recommended Targets screen states its ranking, LIST shows the ten enemy cities
    numbered in that order, a rank number picks that city, out-of-range numbers are refused, and names still work."""
    side, method = int(name.split(':')[1]), int(name.split(':')[2]); rank = RANK_SU if side == 1 else RANK_US
    s.to_menu(); s.send('GTW'); s.send('NO'); s.expect('FINE.'); s.key(' ')
    s.expect('WHICH SIDE'); s.send(str(side))
    shown = s.prog() == 'TARGETS' and s.has('RANKED BY PROJECTED CASUALTIES') and s.has('1-5 PRIMARY')
    s.key(' '); s.expect('LIST PRIMARY TARGETS BY'); s.send(str(method))
    s.expect('ENTER PRIMARY TARGETS'); hint = s.has('NAME OR NUMBER')
    s.send('LIST'); txt = s.text()
    listed = all(f'{i + 1}. {c}' in txt for i, c in enumerate(rank)) and txt.index('1. ' + rank[0]) < txt.index('10. ' + rank[9])
    bad = []
    for entry, want in (('3', rank[2]), ('11', None), ('0', None), ('1', rank[0]), (rank[6][:3], rank[6])):
        before = s.text().count('UNKNOWN'); s.send(entry); unknown = s.text().count('UNKNOWN') > before
        if (want is None) != unknown: bad.append(f'{entry!r} {"refused" if unknown else "accepted"}')
    pt = (s.m.arrays().get('PT$') or ([], []))[1][1:4]
    s.send('')
    ok = shown and hint and listed and not bad and pt == [rank[2], rank[0], rank[6]] and s.has('TARGETS CONFIRMED')
    return s.result(name, ok, f'map text {shown}, prompt hint {hint}, ranked LIST {listed}, entries {bad or "ok"}, targets {pt}',
                    {'list': tail(s, 16)})

def gtw_chess(s, name):
    s.to_menu(); s.send('GTW'); s.send('YES')
    st = s.wait() if s.last_status != 'WAIT' else s.last_status
    return s.result(name, s.prog() == 'CHESS' and s.has('CHESS'), 'GTW -> prefer chess -> Y launches CHESS')

def realize(s, name):
    s.to_menu(); st = s.send('REALIZE', maxsecs=3000)
    v = s.vars(); xp = v.get('XP', 0); ti = v.get('TI$', '')
    ok = s.has('JOHN BADHAM') and s.last_status in ('END', 'WAIT') and xp == 0 and 'EXPIRED' not in ti
    return s.result(name, ok, f'REALIZE runs Phase 4 -> MAP -> credits (status {st}) title {ti!r} XP={xp}', {'map_sc': v.get('SC'), 'final': tail(s, 10)})

def _fen_to_mailbox(fen):
    bd = [99] * 120; vals = {'p': 1, 'n': 2, 'b': 3, 'r': 4, 'q': 5, 'k': 6}; kw = kb = 0
    rows = fen.split()[0].split('/')
    for r, row in enumerate(rows):
        c = 0
        for ch in row:
            if ch.isdigit():
                for k in range(int(ch)): bd[21 + r * 10 + c + k] = 0
                c += int(ch)
            else:
                v = vals[ch.lower()] * (1 if ch.isupper() else -1); sq = 21 + r * 10 + c; bd[sq] = v
                if v == 6: kw = sq
                if v == -6: kb = sq
                c += 1
    return bd, kw, kb

CHESS_RULES = {
  # name: (fen, castle rights K Q k q, ep square or 0, halfmove, input, check)
  'castle_kingside':   ('rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQK2R', '1111', 0, 0, 'O-O', ('board', {97: 6, 96: 4, 95: 0, 98: 0})),
  'castle_queenside':  ('rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/R3KBNR', '1111', 0, 0, 'E1C1', ('board', {93: 6, 94: 4, 95: 0, 91: 0})),
  'castle_through_check': ('rnbqkr2/ppppp3/8/8/8/8/PPPPP3/RNBQK2R', '1111', 0, 0, 'O-O', ('text', 'ILLEGAL')),
  'castle_out_of_check':  ('rnb1kbnr/pppp1ppp/8/4q3/8/8/PPPP1PPP/RNBQK2R', '1111', 0, 0, 'O-O', ('text', 'ILLEGAL.  YOU ARE IN CHECK')),
  'castle_after_king_moved': ('rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQK2R', '0111', 0, 0, 'O-O', ('text', 'ILLEGAL')),
  'en_passant':        ('rnbqkbnr/ppp1pppp/8/3pP3/8/8/PPPP1PPP/RNBQKBNR', '1111', 44, 0, 'E5D6', ('both', 'YOU: E5D6', {54: 0, 55: 0})),
  'en_passant_expired':('rnbqkbnr/ppp1pppp/8/3pP3/8/8/PPPP1PPP/RNBQKBNR', '1111', 0, 0, 'E5D6', ('text', 'ILLEGAL')),
  'promote_knight_prompt': ('7k/1P5p/8/8/8/8/8/4K3', '0000', 0, 0, 'B7B8', ('promo', 'N', {22: 2})),
  'promote_rook_inline':   ('7k/1P5p/8/8/8/8/8/4K3', '0000', 0, 0, 'B7B8R', ('board', {22: 4})),
  'pinned_piece_real': ('4r2k/8/8/8/8/8/4B3/4K3', '0000', 0, 0, 'E2D3', ('text', 'ILLEGAL')),
  'king_into_check':   ('3r3k/8/8/8/8/8/8/4K3', '0000', 0, 0, 'E1D1', ('text', 'ILLEGAL')),
  'you_are_mated':     ('4k3/8/8/8/8/8/6PP/r6K', '0000', 0, 0, None, ('text', 'CHECKMATE.  JOSHUA WINS')),
  'stalemate':         ('4k3/8/8/8/8/1q6/8/K7', '0000', 0, 0, None, ('text', 'STALEMATE')),
  'fifty_moves':       ('rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR', '1111', 0, 99, 'G1F3', ('text', '50 MOVES')),
  'insufficient':      ('4k3/8/8/8/8/8/8/3NK3', '0000', 0, 0, None, ('text', 'NOT ENOUGH MATERIAL')),
  'joshua_mates':      ('1r2k3/8/8/8/8/8/P5PP/7K', '0000', 0, 0, 'A2A3', ('text', 'CHECKMATE.  JOSHUA WINS')),
  'you_mate':          ('6k1/5ppp/8/8/8/8/8/R5K1', '0000', 0, 0, 'A1A8', ('text', 'CHECKMATE.  YOU WIN')),
  'check_shown':       ('4k3/8/8/8/8/8/8/R3K3', '0000', 0, 0, 'A1A8', ('text', 'YOU: A1A8+')),
  'joshua_checks_you': ('4k3/8/8/8/8/8/r7/4K3', '0000', 0, 0, 'E1F1', ('text', 'CHECK!')),
}
def chess_rules(s, name):
    case = name.split(':')[1]; fen, cr, ep, hm, inp, chk = CHESS_RULES[case]
    launch(s, 'CHESS', 'CHESS'); s.expect('ANY KEY TO START'); s._human(); s.m.key(' ')
    if s.m.run_to_line(1070) != 'LINE': raise Fail('never reached the turn loop')
    bd, kw, kb = _fen_to_mailbox(fen)
    s.m.set_int1d('BD%', bd); s.m.set_int1d('CA%', [0] + [int(x) for x in cr])
    s.m.set_real('KW', kw); s.m.set_real('KB', kb); s.m.set_real('EP', ep); s.m.set_real('HM', hm); s.m.set_real('CF', 1)
    s.wait()
    if inp: s.send(inp)
    if chk[0] == 'promo':
        prompt = s.has('PROMOTE TO'); s.key(chk[1]); b = s.m.int1d('BD%')
        ok = prompt and all(b[k] == v for k, v in chk[2].items())
    elif chk[0] == 'both':
        b = s.m.int1d('BD%'); ok = chk[1] in s.text() and all(b[k] == v for k, v in chk[2].items())
    elif chk[0] == 'board':
        b = s.m.int1d('BD%'); ok = all(b[k] == v for k, v in chk[1].items())
    else:
        ok = chk[1] in s.text()
    t = s.text()
    for _ in range(6):
        if s.prog() != 'CHESS': break
        if s.at_prompt('ANOTHER GAME', 2): s.send('N')
        elif s.at_prompt('YOUR MOVE', 3) or s.at_prompt('PROMOTE', 2): s.send('Q')
        else: s.key(' ')
    return s.result(name, ok and s.prog() == 'WARGAMES', f'{case}: {"pass" if ok else "FAIL"}', {'screen': t[-500:]})

def chess_slides(s, name):
    launch(s, 'CHESS', 'CHESS'); s.expect('ANY KEY TO START'); s.key(' ')
    res = {}
    def mv(m):
        b0 = s.m.int1d('BD%'); s.send(m); t = tail(s, 3)
        return ('ILLEGAL' not in t and 'OWN PIECE' not in t), s.m.int1d('BD%')
    ok1, _ = mv('F1C4'); res['blocked bishop rejected'] = not ok1
    ok2, b = mv('E2E4'); res['pawn E2E4'] = ok2
    ok3, b = mv('F1C4'); res['bishop F1-C4 (3 squares)'] = ok3 and b[63] == 3
    ok4, b = mv('D1H5'); res['queen D1-H5 diagonal (4 squares)'] = ok4 and (b[58] == 5 or b[58] < 0)
    ok5, b = mv('A2A4'); ok6, b = mv('A1A3'); res['rook A1-A3 (2 squares)'] = ok5 and ok6 and b[71] == 4
    s.send('Q')
    ok = all(res.values())
    return s.result(name, ok and s.prog() == 'WARGAMES', str(res), {'landing': back_to_wopr(s)})

def gtw_decline(s, name):
    s.to_menu(); s.send('GLOBAL THERMONUCLEAR WAR'); s.expect("WOULDN'T YOU PREFER"); s.send('NO'); s.expect('FINE.'); s.key(' ')
    gtw_game(s, 1, 1, ['MOSCOW'], 'passive', s.rng, [])
    asked = s.at_prompt('ANOTHER GAME? (Y/N)'); s.send('N')
    return s.result(name, asked and s.at_prompt('GAMES:', 2), f'declined rematch -> {tail(s,1)!r}')

def map_return(s, name):
    s.to_menu(); s.send('REALIZE', maxsecs=3000)
    cred = s.has('PRESS ANY KEY TO RETURN TO WOPR'); s.key(' ', maxsecs=600)
    land = back_to_wopr(s)
    return s.result(name, cred and land == 'WOPR game menu', f'credits key returns to: {land}', {'landing': land})

def hearts_moon(s, name):
    import a2
    rng = s.rng; launch(s, 'HEARTS', 'HEARTS'); s.expect('ANY KEY TO DEAL')
    a2._lib.emu_stop_line(310); s.key(' ')
    guard = 0
    while s.last_status == 'WAIT' and guard < 400:
        guard += 1
        if s.at_prompt('PICK CARD'):
            hc = s.m.int1d('HC%')[3]
            for k in rng.sample(range(1, hc + 1), hc):
                s.send(str(k))
                if s.last_status != 'WAIT' or not ('MUST FOLLOW SUIT' in tail(s, 2) or 'HEARTS NOT BROKEN' in tail(s, 2)): break
        else: s.key(' ')
    a2._lib.emu_stop_line(-1)
    if s.last_status != 'LINE': raise Fail(f'never reached scoring (status {s.last_status})')
    s.m.set_int1d('TP%', [0, 0, 26, 0, 0]); s.m.run_to_line(330)
    moon = s.has('PLAYER 2 SHOT THE MOON'); tp = s.m.int1d('TP%')
    s.wait()
    for _ in range(6):
        if s.at_prompt('ANOTHER ROUND?'): s.send('N'); break
        if s.prog() != 'HEARTS': break
        s.key(' ')
    ok = moon and tp[1:] == [26, 0, 26, 26]
    return s.result(name, ok and s.prog() == 'WARGAMES', f'shoot the moon: msg={moon} scores={tp[1:]}', {'landing': back_to_wopr(s)})

def gin_knock(s, name):
    """Poke hands at the player's first prompt, then knock (K)."""
    case = name.split(':')[1]
    launch(s, 'GIN', 'GIN'); s.expect('ANY KEY TO DEAL'); s.key(' ')
    s.expect('K = KNOCK')
    GIN = [1, 2, 3, 14, 15, 16, 27, 28, 29, 30]          # A23S A23H A234D -> 0 deadwood
    FIVE = [1, 2, 3, 14, 15, 16, 27, 28, 29, 44]         # ... + 5C -> 5 deadwood
    JUNK = [5, 9, 13, 18, 22, 26, 33, 37, 45, 49]        # no melds
    JGIN = [4, 5, 6, 17, 18, 19, 40, 41, 42, 43]         # Joshua gin
    hands = {'gin': (GIN, JUNK), 'win': (FIVE, JUNK), 'undercut': (FIVE, JGIN), 'toomuch': (JUNK, JUNK)}[case]
    s.m.set_int1d('PH%', [0] + hands[0] + [0]); s.m.set_int1d('DH%', [0] + hands[1])
    s.send('K'); t = s.text()
    want = {'gin': 'GIN!', 'win': 'YOU WIN THE HAND', 'undercut': 'UNDERCUT!  JOSHUA', 'toomuch': 'TOO MUCH DEADWOOD'}[case]
    ok = want in t
    for _ in range(8):
        if s.prog() != 'GIN': break
        tt = tail(s, 2)
        if 'ANOTHER HAND?' in tt: s.send('N')
        elif 'K = KNOCK' in tt or 'Q = QUIT' in tt: s.send('Q')
        else: s.key(' ')
    return s.result(name, ok and s.prog() == 'WARGAMES', f'knock case {case}: saw "{want}" = {ok}', {'landing': back_to_wopr(s), 'screen': t[-600:]})

def gin_jknock(s, name):
    """Joshua holds a near-gin hand; player holds gin-ready cards -> player undercuts when Joshua knocks."""
    launch(s, 'GIN', 'GIN'); s.expect('ANY KEY TO DEAL'); s.key(' ')
    for attempt in range(12):
        if s.prog() != 'GIN': break
        if s.at_prompt('K = KNOCK', 3) or s.at_prompt('> ', 1):
            s.m.set_int1d('PH%', [0, 1, 2, 3, 14, 15, 16, 27, 28, 29, 30, 0])
            s.m.set_int1d('DH%', [0, 4, 5, 6, 17, 18, 19, 27, 41, 42, 31])   # 2 melds + AD 2C 3C 5D
            s.send('D')
            if s.at_prompt('DISCARD (1-11)'): s.send('11')
            if 'UNDERCUT' in s.text(): break
        else: s.key(' ')
    seen = 'YOU UNDERCUT' in s.text()
    for _ in range(8):
        if s.prog() != 'GIN': break
        tt = tail(s, 2)
        if 'ANOTHER HAND?' in tt: s.send('N')
        elif 'K = KNOCK' in tt: s.send('Q')
        else: s.key(' ')
    return s.result(name, seen and s.prog() == 'WARGAMES', f'player undercuts Joshua: {seen}', {'landing': back_to_wopr(s)})

def gin_all11(s, name):
    """Joshua's hand plus your discard make eleven cards that all meld (A-4 spades, 5-8 hearts, 9-J diamonds):
    the best-discard search must fall back to trying every discard (GIN 2205-2265) and still pick a legal one."""
    launch(s, 'GIN', 'GIN'); s.expect('ANY KEY TO DEAL'); s.key(' ')
    s.expect('K = KNOCK'); s.send('D'); s.expect('DISCARD (1-11)')
    ph = s.m.int1d('PH%'); ph[1] = 37; s.m.set_int1d('PH%', ph)
    s.m.set_int1d('DH%', [0, 1, 2, 3, 4, 18, 19, 20, 21, 35, 36])
    s._clock_hold(); s.m.key('1\r'); st = s.m.run_to_line(2205, maxsecs=300); hit = st == 'LINE'
    st = s.wait(maxsecs=300); t = s.text()
    took = 'JOSHUA GINS' in t                       # all eleven meld: he takes your discard and goes gin at once
    for _ in range(10):
        if s.prog() != 'GIN': break
        tt = tail(s, 2)
        if 'ANOTHER HAND?' in tt: s.send('N')
        elif 'K = KNOCK' in tt or 'Q = QUIT' in tt: s.send('Q')
        elif 'DISCARD (1-11)' in tt: s.send('1')
        else: s.key(' ')
    ok = hit and took and s.prog() == 'WARGAMES' and not s.m.err()
    return s.result(name, ok, f'fallback search reached {hit}, Joshua went gin {took}', {'landing': back_to_wopr(s), 'screen': t[-500:]})

def gtw_sweep(s, name):
    """Many GTW games in one session to map reachable outcomes."""
    import a2
    for L in OUTCOME_LINES: a2._lib.emu_linewatch_add(L)
    rng = s.rng; pol = name.split(':')[1]
    s.to_menu(); s.send('GLOBAL THERMONUCLEAR WAR'); s.expect("WOULDN'T YOU PREFER"); s.send('NO'); s.expect('FINE.'); s.key(' ')
    s.m.poke = getattr(s.m, 'poke', None)
    outs = []
    for g in range(2):
        side = rng.choice([1, 2]); valid = ['MOSCOW', 'KIEV', 'LEN', 'VLAD', 'MINSK'] if side == 1 else ['NEW YORK', 'DALLAS', 'SEA', 'HOU', 'CHICAGO']
        n0 = a2._lib.emu_linewatch_n()
        gtw_game(s, side, rng.choice([1, 2]), rng.sample(valid, rng.randint(1, 5)), pol, rng, [])
        hits = [a2._lib.emu_linewatch_get(i) for i in range(n0, a2._lib.emu_linewatch_n())]
        outs.append(OUTCOME_LINES[hits[0]] if hits else None)
        if not s.at_prompt('ANOTHER GAME? (Y/N)'): break
        s.send('Y')
    return s.result(name, all(outs), f'outcomes {outs}', {'outcomes': outs})

# ------------------------------------------------------------------ sub-programs
def back_to_wopr(s):
    """After a sub-game exits: where does the player land?"""
    if s.prog() != 'WARGAMES': return f'prog={s.prog()} status={s.last_status}'
    if s.has('SELECT DISPLAY MODE'): return 'WOPR startup options (full restart)'
    if s.has('GAMES:'): return 'WOPR game menu'
    if s.has('LOGON:'): return 'WOPR logon'
    return 'WOPR ?' + tail(s, 2)

def launch(s, cmd, expect_prog):
    s.to_menu(); s.send(cmd)
    if s.prog() != expect_prog: raise Fail(f'{cmd} launched {s.prog()} status {s.last_status}\n{tail(s,5)}')

def chess(s, name):
    mode = name.split(':')[1]; rng = s.rng; think = []
    launch(s, 'CHESS', 'CHESS')
    s.expect('ANY KEY TO START'); s.key(' ')
    if mode == 'quit':
        s.send('Q'); return s.result(name, s.prog() == 'WARGAMES', back_to_wopr(s), {'landing': back_to_wopr(s)})
    if mode == 'junk':
        for j in ['', 'E2', 'Z9Z9', 'E2E5', 'E7E5', 'A1A2', 'e2e4']:
            s.send(j)
        return s.result(name, s.prog() == 'CHESS' and s.has('YOUR MOVE'), 'junk moves rejected, lowercase accepted', {'screen': tail(s, 8)})
    moves = 0; tries = 0
    while s.prog() == 'CHESS' and s.last_status == 'WAIT':
        if s.at_prompt('ANOTHER GAME?'): s.send('N'); break
        if s.at_prompt('YOUR MOVE'):
            bd = s.m.int1d('BD%')
            own = [i for i in range(64) if bd[i] > 0]
            sq = rng.choice(own); r, c = divmod(sq, 8)
            dr, dc = rng.choice([(-1, 0), (-2, 0), (-1, -1), (-1, 1), (-2, 1), (-1, 2), (1, 2), (2, 1), (-3, 3), (0, 3), (3, 0), (1, 1), (0, 1), (1, 0)])
            r2, c2 = r + dr, c + dc
            if not (0 <= r2 < 8 and 0 <= c2 < 8): continue
            mv = f'{chr(65+c)}{8-r}{chr(65+c2)}{8-r2}'
            t0 = s.secs(); s.send(mv); tries += 1
            if s.prog() == 'CHESS' and s.has('YOUR MOVE') and s.m.int1d('BD%') != bd:
                think.append(round(s.secs() - t0, 1)); moves += 1
            elif s.prog() != 'CHESS': break
            if moves >= int(name.split(':')[2]) or tries > 600: s.send('Q'); break
        else: s.send('')
    return s.result(name, s.prog() == 'WARGAMES', f'{moves} moves played', {'ai_secs_per_move': think, 'landing': back_to_wopr(s)})

def hearts(s, name):
    rng = s.rng; launch(s, 'HEARTS', 'HEARTS'); s.expect('ANY KEY TO DEAL'); s.key(' ')
    softlock = None; rounds = 0; maxr = int(name.split(':')[1]); guard = 0
    while s.prog() == 'HEARTS' and s.last_status == 'WAIT':
        guard += 1
        if guard > 3000: raise Fail('hearts never ended')
        if s.at_prompt('PICK CARD'):
            n = int(s.vars().get('HC', 0)) or len([x for x in (s.m.int1d('HC%') or [0, 0, 0, 13])[3:4]]) or 13
            hc = s.m.int1d('HC%')[3]
            for k in rng.sample(range(1, hc + 1), hc):
                s.send(str(k))
                if not ('MUST FOLLOW SUIT' in tail(s, 2) or 'HEARTS NOT BROKEN' in tail(s, 2)): break
            else:
                hand = s.m.arrays()['HD%'][1]
                softlock = f'no playable card accepted (hand {hc} cards, last msg: {tail(s,2)!r})'
                s.send('Q'); break
        elif s.at_prompt('ANOTHER ROUND?'):
            rounds += 1; s.send('Y' if rounds < maxr else 'N')
        else: s.key(' ')
    return s.result(name, softlock is None and s.prog() == 'WARGAMES', softlock or f'{rounds} rounds', {'landing': back_to_wopr(s)})

def bridge(s, name):
    rng = s.rng; launch(s, 'BRIDGE', 'BRIDGE'); s.expect('ANY KEY TO DEAL'); s.key(' ')
    deals = 0; maxd = int(name.split(':')[1]); guard = 0; stuck = None
    while s.prog() == 'BRIDGE' and s.last_status == 'WAIT':
        guard += 1
        if guard > 3000: raise Fail('bridge never ended')
        t = tail(s, 2)
        if 'CONTRACT LEVEL' in t: s.send(rng.choice(['0', '9', 'X', str(rng.randint(1, 7))]))
        elif 'PICK CARD' in t or "PICK NORTH'S CARD" in t:
            who = 3 if 'YOUR TURN' in t else 1
            hc = s.m.int1d('HC%')[who]
            for k in rng.sample(range(1, hc + 1), hc):
                s.send(str(k))
                if 'MUST FOLLOW SUIT' not in tail(s, 2): break
            else: stuck = 'no card accepted'; s.send('Q'); break
        elif 'ANOTHER DEAL?' in t: deals += 1; s.send('Y' if deals < maxd else 'N')
        else: s.key(' ')
    return s.result(name, stuck is None and s.prog() == 'WARGAMES', stuck or f'{deals} deals', {'landing': back_to_wopr(s)})

def poker(s, name):
    rng = s.rng; launch(s, 'POKER', 'POKER'); hands = 0; maxh = int(name.split(':')[1]); guard = 0; chips = []
    while s.prog() == 'POKER' and s.last_status == 'WAIT':
        guard += 1
        if guard > 2000: raise Fail('poker never ended')
        t = tail(s, 3)
        if 'C. CALL' in t or 'NOT ENOUGH CHIPS' in t:
            s.send(rng.choice(['C', 'F', 'R', 'R', 'c', 'X']))
            v = s.vars(); chips.append((v.get('CH'), v.get('BK')))
        elif 'WHICH CARDS TO DISCARD' in t or 'KEEP ALL' in t: s.send(rng.choice(['0', '', '13', '5', '12345', '9', 'ABC']))
        elif 'ANOTHER HAND?' in t: hands += 1; s.send('Y' if hands < maxh else 'N')
        else: s.send('')
    neg = [c for c in chips if (c[0] or 0) < 0 or (c[1] or 0) < 0]
    return s.result(name, s.prog() == 'WARGAMES' and not neg, f'{hands} hands' + (f' NEGATIVE CHIPS {neg[:3]}' if neg else ''), {'landing': back_to_wopr(s)})

def poker_quit(s, name):
    launch(s, 'POKER', 'POKER'); where = name.split(':')[1]
    if where == 'discard': s.send('Q')
    else: s.send('0'); s.send('Q')
    return s.result(name, s.prog() == 'WARGAMES', back_to_wopr(s))

def checkers(s, name):
    rng = s.rng; launch(s, 'CHECKERS', 'CHECKERS'); s.expect('ANY KEY TO START'); s.key(' ')
    moves = 0; maxm = int(name.split(':')[1]); stuck = None; guard = 0
    while s.prog() == 'CHECKERS' and s.last_status == 'WAIT':
        guard += 1
        if guard > 3000: raise Fail('checkers never ended')
        if s.at_prompt('OR RETURN TO END YOUR TURN', 3):
            bd = s.m.int1d('BD%'); df = int(s.vars().get('DF', 0)); r, c = divmod(df, 8); opts = []
            for dr in (-2, 2):
                for dc in (-2, 2):
                    r2, c2 = r + dr, c + dc
                    if 0 <= r2 < 8 and 0 <= c2 < 8 and bd[r2 * 8 + c2] == 0: opts.append(f'{chr(65+c2)}{8-r2}')
            s.send(rng.choice(opts + ['', 'Z9']) if opts else '')
            continue
        if s.at_prompt('YOUR MOVE', 2) or s.at_prompt('> ', 1):
            bd = s.m.int1d('BD%')
            cands = []
            for sq in range(64):
                if bd[sq] in (1, 2):
                    r, c = divmod(sq, 8)
                    for dr in (-1, -2, 1, 2):
                        for dc in (-abs(dr), abs(dr)):
                            r2, c2 = r + dr, c + dc
                            if 0 <= r2 < 8 and 0 <= c2 < 8 and bd[r2 * 8 + c2] == 0:
                                cands.append(f'{chr(65+c)}{8-r}-{chr(65+c2)}{8-r2}')
            rng.shuffle(cands); before = moves
            for mv in cands[:40]:
                b0 = list(bd); s.send(mv)
                if s.prog() != 'CHECKERS' or s.last_status != 'WAIT': moves += 1; break
                if (s.m.int1d('BD%') or b0) != b0: moves += 1; break
            else:
                stuck = 'no legal move accepted' if cands else 'player has no moves (no detection)'
                s.send('Q'); break
            if moves >= maxm: s.send('Q'); break
        else: s.key(' ')
    return s.result(name, s.prog() == 'WARGAMES', stuck or f'{moves} moves', {'landing': back_to_wopr(s), 'stuck': stuck})

def checkers_pos(s, name):
    """Set up special positions at line 145 and check the end/chain rules."""
    case = name.split(':')[1]
    launch(s, 'CHECKERS', 'CHECKERS'); s.expect('ANY KEY TO START'); s._human(); s.m.key(' ')
    if s.m.run_to_line(145) != 'LINE': raise Fail('never reached line 145')
    bd = [0] * 64
    def put(sq, v): bd[sq] = v
    if case == 'nomoves':
        put(56, 1); put(49, -1); put(42, -1); put(0, -1)
        s.m.set_int1d('BD%', bd); s.wait(); msg = s.has('YOU HAVE NO MOVES') and s.has('PRESS ANY KEY'); s.key(' ')
        ok = msg and s.prog() == 'WARGAMES'
        return s.result(name, ok, 'player with no legal move loses instead of soft-locking', {'landing': back_to_wopr(s)})
    if case == 'chain':
        put(58, 1); put(51, -1); put(37, -1); put(1, -1)
        s.m.set_int1d('BD%', bd); s.wait()
        s.send('C1-E3'); jp = s.has('JUMP AGAIN FROM E3')
        s.send('G5'); b = s.m.int1d('BD%')
        ok = jp and b[30] == 1 and b[51] == 0 and b[37] == 0 and b[58] == 0 and b[44] == 0
        s.send('Q')
        return s.result(name, ok, f'player double jump C1-E3-G5 (prompt {jp})', {'landing': back_to_wopr(s), 'board': b})
    if case == 'aichain':
        put(63, 1); put(17, 1); put(35, 1); put(8, -1)
        s.m.set_int1d('BD%', bd); s.wait()
        s.send('H1-G2'); b = s.m.int1d('BD%')
        ok = b[17] == 0 and b[35] == 0 and b[44] == -1 and b[8] == 0
        s.send('Q')
        return s.result(name, ok, 'Joshua double jump B7-D5-F3', {'landing': back_to_wopr(s), 'board': b})
    if case == 'draw':
        put(56, 2); put(7, -2)
        s.m.set_int1d('BD%', bd); s.m.set_real('MN', 298); s.wait()
        s.send('A1-B2'); msg = s.has('NO WINNER') and s.has('PRESS ANY KEY'); s.key(' ')
        ok = msg and s.prog() == 'WARGAMES'
        return s.result(name, ok, '300-move draw rule', {'landing': back_to_wopr(s)})
    if case == 'kingstop':
        put(17, 1); put(10, -1); put(63, -2)
        s.m.set_int1d('BD%', bd); s.wait()
        s.send('B6-D8'); b = s.m.int1d('BD%')
        ok = b[3] == 2 and not s.has('JUMP AGAIN')
        s.send('Q')
        return s.result(name, ok, 'jump onto king row crowns and ends the turn', {'landing': back_to_wopr(s), 'board': b})
    raise Fail('unknown case ' + case)

def gin(s, name):
    rng = s.rng; launch(s, 'GIN', 'GIN'); s.expect('ANY KEY TO DEAL'); s.key(' ')
    hands = 0; maxh = int(name.split(':')[1]); never_knock = 'noknock' in name; guard = 0; match = False
    while s.prog() == 'GIN' and s.last_status == 'WAIT':
        guard += 1
        if guard > 3000: raise Fail('gin never ended')
        t = tail(s, 3)
        if 'K = KNOCK' in t or ('D = DRAW' in t):
            dw = s.vars().get('DW', 99)
            if not never_knock and dw <= 10: s.send('K')
            else: s.send(rng.choice(['D', 'U', 'd', 'X']))
        elif 'DISCARD (1-11)' in t: s.send(str(rng.randint(0, 12)))
        elif 'ANOTHER HAND?' in t: hands += 1; s.send('Y' if hands < maxh else 'N')
        elif 'PRESS ANY KEY.' in t:
            match = 'WINS THE MATCH' in s.text() or 'WIN THE MATCH' in s.text(); hands += 1; s.key(' ')
        else: s.key(' ')
    return s.result(name, s.prog() == 'WARGAMES', f'{hands} hands' + (' (match decided)' if match else ''), {'landing': back_to_wopr(s)})

def subquit(s, name):
    """Q at the first prompt of each card/board game."""
    game = name.split(':')[1]
    launch(s, game, game)
    for _ in range(8):
        if s.prog() != game: break
        t = tail(s, 3)
        if 'CONTRACT LEVEL' in t: s.send('Q')
        elif 'ANY KEY' in tail(s, 1): s.key(' ')
        else: s.send('Q')
    return s.result(name, s.prog() == 'WARGAMES', back_to_wopr(s), {'landing': back_to_wopr(s)})

def grade_of(s, line):
    """Current grade shown on school grade-sheet row LINE (1-5), or '' if not on screen."""
    rows = [l for l in s.text().split('\n') if re.match(r'^ [1-5]  [A-Z]{2}-\d{3}', l)]
    for r in rows[::-1]:
        if r[1] == str(line): return r[28]
    return ''

def other_grade(s, line, want='A'):
    """A grade for LINE that differs from the one on screen, so the change always counts."""
    return want if grade_of(s, line) != want else ('B' if want == 'A' else 'A')

def school(s, name):
    """School records break-in at boot: play, discard, lockout or skip."""
    mode = name.split(':')[1]
    s._options('1', '1', '1'); s.expect('STAFF PASSWORD')
    notes = []
    if mode == 'skip':
        s.send('BYE')
    elif mode == 'names':
        # hostile names at the lookup: commas alone, stray commas, one word, middle names, 26 letters, digits
        s.send('OSPREY'); s.expect('ENTER STUDENT NAME')
        seen = []
        for nm in [',', ' , ', 'A,', ',B', 'Q', ',,,', 'A' * 26, 'X Y Z', "O'BRIEN, SEAN", '1 2', 'A,B,C', 'carter alex', '']:
            s.send(nm)
            if s.m.err() or s.prog() != 'SCHOOL': raise Fail(f'name {nm!r} broke the lookup: {s.tail(3)!r}')
            if 'CHANGE WHICH LINE' in s.tail(1):
                seen.append([l for l in s.text().split('\n') if l.startswith('STUDENT:')][-1][9:])
                s.send('0'); s.expect('ANOTHER STUDENT'); s.send('Y'); s.expect('ENTER STUDENT NAME')
            elif 'FIRST AND LAST NAME' not in s.text(): raise Fail(f'name {nm!r}: no record and no format hint')
        s.send(''); s.expect('CHANGE WHICH LINE'); s.send('0'); s.expect('ANOTHER STUDENT'); s.send('N')
        notes.append('records: ' + ' | '.join(seen))
    elif mode == 'lockout':
        for w in ['PASSWORD', 'SECRET', 'GOD', 'LOVE', 'SEX', 'JOSHUA']: s.send(w)
        notes.append('dropped' if s.has('LINE DROPPED') or s.prog() == 'WARGAMES' else 'still in')
    else:
        for w in ['LETMEIN', 'help', 'SCHOOL', 'PIZZA']: s.send(w)
        if not s.has('OUR MASCOT'): raise Fail('no mascot hint after 3 tries')
        s.send('osprey'); s.expect('ENTER STUDENT NAME'); s.send('LANE, PAT'); s.expect('STUDENT: LANE, PAT')
        s.expect('CHANGE WHICH LINE'); want = sum(grade_of(s, k) != 'A' for k in range(1, 6))
        s.expect('CHANGE WHICH LINE'); s.send('2'); s.expect('NEW GRADE'); s.send('E')
        s.expect('CHANGE WHICH LINE'); s.send('9'); s.expect('CHANGE WHICH LINE')
        for ln in '12345':
            s.send(ln); s.expect('NEW GRADE'); s.send('a')
        s.expect('CHANGE WHICH LINE'); s.send('0'); s.expect('TO THE RECORD?')
        s.send('N' if mode == 'discard' else 'Y')
        notes.append(f"changes={s.m.peek(774)} flagged={'REGISTRAR' in s.text()}")
        s.expect('ANOTHER STUDENT')
        if mode == 'play':
            # the same name again: the saved grades come back, unhighlighted, with the same profile
            prof = [l for l in s.text().split('\n') if l.startswith('ACTIVITIES:')]
            s.send('Y'); s.expect('ENTER STUDENT NAME'); s.send('pat lane'); s.expect('STUDENT: LANE, PAT')
            rows = [l for l in s.text().split('\n') if re.match(r'^ [1-5]  [A-Z]{2}-\d{3}', l)]
            same = len(rows) == 5 and all(r[28] == 'A' for r in rows) and prof == [l for l in s.text().split('\n') if l.startswith('ACTIVITIES:')]
            notes.append('relookup ' + ('kept' if same else 'LOST ' + repr(rows)))
            if not same: raise Fail('record not kept: ' + repr(rows))
            s.send('0'); s.expect('NO CHANGES'); s.expect('ANOTHER STUDENT'); s.send('Y')
            s.send('one'); s.expect('FIRST AND LAST NAME'); s.expect('ENTER STUDENT NAME'); s.send('alex')
            s.expect('STUDENT: CARTER, ALEX'); alex = 'ALGEBRA II      C  HOLLOWAY' in s.text()
            notes.append('alex fixed' if alex else 'ALEX RECORD CHANGED')
            if not alex: raise Fail('alex record changed')
            s.send('0'); s.expect('ANOTHER STUDENT')
        s.send('N')
    s.expect('LOGON:', 'after school')
    ok = s.prog() == 'WARGAMES'
    if mode == 'play': ok = ok and s.m.peek(774) == want
    if mode == 'discard': ok = ok and s.m.peek(774) == 0
    s.logon(); s.chat(); s.expect('GAMES:', 'menu')
    return s.result(name, ok, '; '.join(notes))

WZ_NAMES = ['FIGHTER COMBAT', 'GUERRILLA ENGAGEMENT', 'DESERT WARFARE', 'AIR-TO-GROUND ACTIONS',
            'THEATERWIDE TACTICAL WARFARE', 'THEATERWIDE BIOTOXIC AND CHEMICAL WARFARE']
def warzone(s, name):
    """Theater war games: play a whole game with random legal-ish orders, then return to the WOPR."""
    g = int(name.split(':')[1]); rng = s.rng; mode = name.split(':')[2] if name.count(':') > 1 else 'play'
    s.to_menu(); s.send(WZ_NAMES[g - 1])
    if s.prog() != 'WARZONE': raise Fail(f'launched {s.prog()}\n{tail(s, 5)}')
    s.expect('PRESS ANY KEY TO DEPLOY'); s.key(' ')
    turns = 0; orders = 0; guard = 0
    while s.prog() == 'WARZONE' and guard < 400:
        guard += 1
        if s.at_prompt('ANOTHER THEATER GAME', 3): break
        if not s.at_prompt('ORDERS>', 2): raise Fail(f'unexpected screen\n{tail(s, 6)}')
        if mode == 'quit' and turns == 1: s.send('Q'); continue
        if rng.random() < 0.55:
            u = rng.randint(1, 6); c = rng.choice('ABCDEFGHJ'); r = rng.randint(0, 6)
            s.send(f'{u} {c}{r}' if rng.random() < 0.9 else rng.choice(['HELLO', '12', 'Z9']))
            orders += 1
        else:
            s.send(''); turns += 1
    s.expect('ANOTHER THEATER GAME'); res = 'RESULT' in s.text() or 'ABANDONED' in s.text()
    s.send('N')
    s.expect('GAMES:', 'back at WOPR')
    return s.result(name, res and s.prog() == 'WARGAMES', f'turns={turns} orders={orders}')

def to_gtw(s):
    s.to_menu(); s.send('GLOBAL THERMONUCLEAR WAR'); s.expect("WOULDN'T YOU PREFER"); s.send('NO')
    s.expect('FINE.'); s.key(' '); s.expect('WHICH SIDE', 'GTW side select'); return s

def clock(s, name):
    """Before GTW the clock is hidden and stopped; once GTW begins it runs, and at zero the WOPR launches."""
    import a2
    if name.split(':')[1] == 'notyet':
        s.to_menu(); _idle(s, 10)
        ok = s.m.peek(36880) == 0 and s.m.peek(36895) == 0 and _elapsed(s) == 0 and 'DEFCON' not in _row23(s)
        s.send('LIST GAMES'); ok = ok and s.has('GLOBAL THERMONUCLEAR WAR')
        return s.result(name, ok, f'menu: enabled={s.m.peek(36880)} visible={s.m.peek(36895)} elapsed={_elapsed(s)} row23={_row23(s).strip()!r}')
    to_gtw(s); s.hold_clock = False
    for a, v in ((36885, 0), (36886, 0), (36887, 15)): a2._lib.emu_poke_main(a, v)
    t0 = s.secs()
    while s.secs() - t0 < 60 and s.prog() != 'MAP': s.m.run(1_000_000)
    st = s.wait(3000)
    txt = s.text(); v = s.vars()
    fired = s.prog() == 'MAP' and v.get('XP', 0) == 1 and v.get('TI$', '').startswith('TIME EXPIRED')
    return s.result(name, fired, f'prog={s.prog()} status={st} after {s.secs()-t0:.0f}s', {'screen': txt[-600:]})

def _elapsed(s): return s.m.peek(36882) * 3600 + s.m.peek(36883) * 60 + s.m.peek(36884)
def _row23(s):
    out = ''
    for i in range(40):
        c = s.m.peek(0x7D0 + i) & 0x7F if s.m.peek(0x7D0 + i) >= 0x80 else s.m.peek(0x7D0 + i) & 0x3F
        out += chr(c + 0x40 if c < 0x20 else c)
    return out

def boot(s, name):
    """No setup menu by default: the title goes straight to the school dial-in with color, keyboard, no speech."""
    ok = s.prog() == 'SCHOOL' and s.has('STAFF PASSWORD') and not s.has('SELECT DISPLAY')
    v = {a: s.m.peek(a) for a in (768, 769, 776, 777)}
    ok = ok and v == {768: 3, 769: 0, 776: 0, 777: 0}
    return s.result(name, ok, f'prog={s.prog()} flags={v}')

def _idle(s, secs):
    t = s.secs() + secs
    while s.secs() < t: s.m.run(200_000)

def pause(s, name):
    """Esc pauses at any keyboard wait: PAUSED on the bottom row, clock stopped; any key resumes."""
    where = name.split(':')[1]
    if where == 'chess':        # before GTW: pause still works, the clock is not running yet
        s.to_menu(); s.send('CHESS')
        if s.prog() != 'CHESS': return s.result(name, False, f'CHESS launched {s.prog()}')
        _idle(s, 2); s.m.key('\x1b'); _idle(s, 5); r = _row23(s)
        s.m.key(' '); _idle(s, 1); r2 = _row23(s)
        ok = 'PAUSED' in r and 'PAUSED' not in r2 and _elapsed(s) == 0 and s.m.peek(36880) == 0 and s.prog() == 'CHESS'
        return s.result(name, ok, f'chess before GTW: paused row {r.strip()!r}; after {r2.strip()!r}; elapsed {_elapsed(s)}')
    to_gtw(s)
    _idle(s, 3); e0 = _elapsed(s)
    s.m.key('\x1b'); _idle(s, 20)
    r = _row23(s); e1 = _elapsed(s)
    paused = 'PAUSED' in r and e1 == e0
    s.m.key(' '); _idle(s, 0.5); r2 = _row23(s)
    _idle(s, 10); e2 = _elapsed(s)
    ok = paused and 'DEFCON' in r2 and 8 <= e2 - e1 <= 12 and s.prog() in ('WARGAMES', 'CHESS')
    return s.result(name, ok, f'elapsed {e0}->{e1} over 20 s paused, then +{e2 - e1} s in 10 s; paused row {r.strip()!r}; after {r2.strip()!r}; prog {s.prog()}')

def novice(s, name):
    """Beta: a first-time player with no manual.  Guesses, reads the hints on screen, and must reach the
    war room and a result without ever being stuck at a prompt that does not say what to type."""
    rng = s.rng; notes = []
    s.expect('STAFF PASSWORD')
    for guess in ('PASSWORD', 'ADMIN', 'LAKEVIEW'): s.send(guess)
    if not s.has('MASCOT'): return s.result(name, False, 'no password hint after 3 tries')
    s.send('OSPREY'); s.expect('STUDENT NAME'); s.send('LIGHTMAN, DAVID')
    s.expect('CHANGE WHICH LINE'); g = other_grade(s, 2)
    s.send('2'); s.send(g); s.send('0'); s.send('Y'); s.expect('ANOTHER STUDENT'); s.send('N'); notes.append('school: hint found, grade changed')
    s.expect('LOGON:')
    for guess in ('HELLO', 'GAMES', 'FALKEN'): s.send(guess)
    s.send('LOGIN')
    if not s.has('HINT:'): return s.result(name, False, 'no logon hint after 4 tries')
    s.send('JOSHUA'); notes.append('logon: hint found')
    s.chat(); s.expect('GAMES:')
    s.send('?'); ok_help = s.has('1 TO 15') and s.has('ESC')
    s.send('2')                                     # a number picks Black Jack
    if s.prog() != 'WARGAMES' and not s.has('BLACK'): notes.append('number did not open a game')
    for _ in range(40):
        if s.at_prompt('GAMES:', 1): break
        t = s.text()[-200:]
        if 'HIT' in t or '(H/S)' in t: s.send(rng.choice('HS'))
        elif 'ANOTHER' in t or 'AGAIN' in t: s.send('N')
        else: s.key(' ')
    to = 0
    s.send('15'); s.expect("WOULDN'T YOU PREFER"); s.send('NO'); s.expect('FINE.'); s.key(' ')
    s.expect('WHICH SIDE'); s.send('1')
    if s.prog() == 'TARGETS': s.key(' ')
    s.expect('LIST PRIMARY'); s.send('2'); s.send('LIST')
    for t in ('MOSCOW', 'LEN', 'VLADIVOSTOK'): s.send(t)
    s.send(''); s.key(' ')
    turns = 0
    while turns < 60 and s.prog() == 'WARGAMES':
        if s.at_prompt('COMMAND:', 2): s.send(str(rng.randint(1, 8))); turns += 1
        elif s.has('ANOTHER GAME') or s.at_prompt('(Y/N)', 1): break
        else: s.send('')
    ended = any(k in s.text() for k in OUTCOME_KEYS)
    notes.append(f'war: {turns} commands, ended={ended}')
    return s.result(name, ok_help and ended, '; '.join(notes))

def mono(s, name):
    """Monochrome display (setup through Esc at the title): big board and a theater game draw and finish."""
    s.to_menu(display='2')
    which = name.split(':')[1]
    if which == 'map':
        st = s.send('REALIZE', maxsecs=3000)
        ok = s.has('JOHN BADHAM') and s.m.peek(768) == 1
        return s.result(name, ok, f'mono REALIZE -> MAP -> credits, 768={s.m.peek(768)}')
    s.send('GUERRILLA'); s.expect('PRESS ANY KEY TO DEPLOY'); s.key(' ')
    for _ in range(12):
        if s.at_prompt('ORDERS>', 3): s.send('')
        else: break
    ok = s.prog() == 'WARZONE'
    return s.result(name, ok, f'mono theater game ran turns; prog={s.prog()}')

# ------------------------------------------------------------------ Sierra-style abuse (added in the hostile playtest)
HOSTILE = ['1E99', '9' * 60, 'X' * 239, 'A,B:C"D', '"', '1.5', '-1', ':', ',,,']
def sierra_input(s, name):
    """sierra_input:PLACE - hostile lines (overflow numbers, 239 characters, quotes, commas, colons, fractions) at the first
    prompt of a program must never stop it with a BASIC error or drop it to the ] prompt."""
    import sierra
    place = name.split(':')[1]
    s.to_menu()
    if place == 'ttt': s.send('TIC-TAC-TOE'); s.send('Y')
    elif place == 'gtw': s.send('GTW'); s.send('NO'); s.expect('FINE.'); s.key(' '); s.expect('WHICH SIDE')
    else: sierra.ENTRY[place](s)
    prog = s.prog(); bad = []
    for t in HOSTILE:
        st = s.send(t, maxsecs=300); txt = s.text()
        hit = [b for b in sierra.BAD_TEXT if b in txt]
        if st != 'WAIT' or hit or s.m.err(): bad.append(f'{t[:8]!r} -> {st} {hit} {s.m.err()} line {s.line()}'); break
    return s.result(name, not bad and s.prog() == prog, f'{prog}: {bad or "all refused or handled"}', {'screen': tail(s, 6)})

def gtw_dup_target(s, name):
    """The same city cannot be entered twice as a primary target, by number or by name."""
    s.to_menu(); s.send('GTW'); s.send('NO'); s.expect('FINE.'); s.key(' ')
    s.expect('WHICH SIDE'); s.send('1'); s.key(' '); s.expect('LIST PRIMARY TARGETS BY'); s.send('1')
    s.expect('ENTER PRIMARY TARGETS')
    s.send('1'); first = (s.m.arrays().get('PT$') or ([], []))[1][1]
    n0 = s.text().count('ALREADY TARGETED'); s.send('1'); s.send(first); s.send(first.lower()[:3])
    refused = s.text().count('ALREADY TARGETED') - n0
    s.send('2'); s.send('')
    pt = [p for p in (s.m.arrays().get('PT$') or ([], []))[1][1:6] if p]
    ok = refused == 3 and len(pt) == 2 and len(set(pt)) == 2 and s.has('TARGETS CONFIRMED')
    return s.result(name, ok, f'repeats refused {refused} of 3, targets {pt}')

def warzone_orders(s, name):
    """Malformed theater orders get the ?ORDER hint and change nothing; '2,D3' (comma form) moves unit 2."""
    s.to_menu(); s.send('9'); s.expect('DEPLOY'); s.key(' ')
    status = lambda: [l for l in s.text().split('\n') if l.startswith('T1/')][-1:]
    before = status(); bad = []
    for t in ['"', '2', '2D', 'D3', '2D9', '2I3', '9D3', '0A1', '2D3X', '1E99']:
        s._clock_hold(); s.m.key(t + '\r'); s.m.run_to_line(1990, maxsecs=120)
        hinted = s.has('?ORDER'); st = s.wait()
        if st != 'WAIT' or not hinted: bad.append(t)
    same = status() == before
    s.send('2,D3'); moved = re.search(r' 2D3(:| |$)', (status() or [''])[0]) is not None
    ok = not bad and same and moved and s.prog() == 'WARZONE'
    return s.result(name, ok, f'unhinted {bad or "none"}, board unchanged {same}, comma order moved unit 2 {moved}', {'status': status()})

def reply(s, name):
    """A typed reply to SHALL WE PLAY A GAME? that names a game starts it; a key or a reply without a game opens the list."""
    kind = name.split(':')[1]
    s.options(); s.logon()
    for a in ('HELLO', 'FINE', 'IT WAS A MISTAKE', 'YES'): s.send(a)
    s.expect('SHALL WE PLAY A GAME?')
    text = {'chess': 'HOW ABOUT A NICE GAME OF CHESS', 'war': 'I WOULD LIKE GLOBAL THERMONUCLEAR WAR', 'ttt': 'TIC TAC TOE',
            'number': '7', 'none': 'YES PLEASE'}.get(kind)
    if kind == 'key': s.key(' ')
    else: s.send(text)
    ok = {'chess': lambda: s.prog() == 'CHESS', 'number': lambda: s.prog() == 'CHESS',
          'war': lambda: "WOULDN'T YOU PREFER" in s.text(), 'ttt': lambda: 'GO FIRST' in s.text(),
          'none': lambda: s.at_prompt('GAMES:', 1), 'key': lambda: s.at_prompt('GAMES:', 1)}[kind]()
    return s.result(name, ok, f'{kind}: prog {s.prog()}, last line {s.tail(1)[-40:]!r}')
