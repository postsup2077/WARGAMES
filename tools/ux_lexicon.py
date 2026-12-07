"""UX comprehension matrix: what fans naturally type at each prompt, and what the game does with it.

Usage: A2MODEL=iie python3 tools/ux_lexicon.py DISK OUT.json [group ...]
Outcomes: a short label of what happened (opened X, list, help, unknown reply, rejected with message, re-asked silently, accepted)."""
import sys, os, json, multiprocessing as mp
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import play, sierra

def leave(s):
    for i in range(25):
        if s.prog() == 'WARGAMES' and s.at_prompt('GAMES:', 1): return True
        t = s.tail(1)
        if s.last_status != 'WAIT': return False
        if "WOULDN'T YOU PREFER" in s.tail(3): s.send('Y'); continue
        if '(Y/N)' in t or 'ANOTHER' in t or 'AGAIN' in t or 'GO FIRST' in t: s.send('N')
        elif 'ANY KEY' in t or 'PRESS' in t: s.key(' ')
        else: s.send('Q')
    return False

MENU = ['LIST GAMES', 'LIST', 'HELP', 'HELP GAMES', '?', 'GLOBAL THERMONUCLEAR WAR', 'GTW', 'THERMONUCLEAR WAR',
        'GLOBAL THERMO NUCLEAR WAR', "LET'S PLAY GLOBAL THERMONUCLEAR WAR", 'PLAY GLOBAL THERMONUCLEAR WAR', "FALKEN'S MAZE",
        'FALKENS MAZE', 'MAZE', 'BLACK JACK', 'BLACKJACK', 'GIN RUMMY', 'GIN', 'HEARTS', 'BRIDGE', 'CHECKERS', 'CHESS',
        'PLAY CHESS', 'POKER', 'FIGHTER COMBAT', 'GUERRILLA ENGAGEMENT', 'GUERILLA ENGAGEMENT', 'DESERT WARFARE',
        'AIR-TO-GROUND ACTIONS', 'AIR TO GROUND ACTIONS', 'THEATERWIDE TACTICAL WARFARE', 'TACTICAL WARFARE',
        'THEATERWIDE BIOTOXIC AND CHEMICAL WARFARE', 'BIOTOXIC AND CHEMICAL WARFARE', 'TIC-TAC-TOE', 'TIC TAC TOE',
        'TICTACTOE', 'QUIT', 'EXIT', 'BYE', 'LOGOFF', 'LOG OFF', '1', '15', '16', '0', 'IS THIS A GAME OR IS IT REAL?',
        'WHAT IS THE PRIMARY GOAL?', 'PEOPLE SOMETIMES MAKE MISTAKES', 'JOSHUA', 'FALKEN', 'HELLO', 'list games',
        'global thermonuclear war']
OFFER = ['NO', 'N', 'LATER', "LATER. LET'S PLAY GLOBAL THERMONUCLEAR WAR", 'NO THANKS', 'SURE', 'OK', 'YES', 'Y']
SIDE = ['1', '2', 'USSR', 'U.S.S.R.', 'RUSSIA', 'SOVIET UNION', 'SOVIETS', 'UNITED STATES', 'USA', 'US', 'AMERICA', 'TWO']
METHOD = ['1', '2', 'CITIES', 'POPULATION', 'ONE']
TGT_US = ['LAS VEGAS', 'SEATTLE', 'WASHINGTON', 'WASHINGTON DC', 'NEW YORK CITY', 'NYC', 'LOS ANGELES', 'L.A.',
          'SAN FRANCISCO', 'BOSTON', 'NEW YORK', 'CHICAGO', 'DALLAS', 'HOUSTON', 'LIST', 'ALL']
TGT_SU = ['MOSCOW', 'LENINGRAD', 'ST PETERSBURG', 'KIEV', 'KYIV', 'VOLGOGRAD', 'STALINGRAD', 'MINSK', 'VLADIVOSTOK',
          'TASHKENT', 'ODESSA', 'LIST']
LOGON = ['HELP', 'GAMES', 'FALKEN', 'GUEST', 'WOPR', 'PASSWORD', 'LOGIN', 'JOSHUA.', 'joshua', ' JOSHUA ', 'Joshua', 'JOSHUA']
CHESS = ['E2E4', 'e2e4', 'E2-E4', 'E2 E4', 'E4', 'PE2E4', 'G1F3', 'NF3', 'O-O', '0-0', 'RESIGN', 'HELP', 'QUIT']
CHECK = ['C3-D4', 'C3 D4', 'C3D4', 'c3-d4', '11-15', 'HELP', 'QUIT']
WZ = ['2 D3', '2D3', '2-D3', '2,D3', 'MOVE 2 TO D3', '2 TO D3', 'UNIT 2 D3', 'D3 2', 'HELP', 'END', 'DONE']
BJ = ['HIT', 'H', 'STAND', 'STAY', 'S', 'DOUBLE']
TTT = ['5', 'CENTER', 'B2', 'MIDDLE', '10']

def menu_probe(dsk, phrases):
    out = {}; s = play.Session(dsk, seed=3); s.to_menu()
    for p in phrases:
        if not (s.prog() == 'WARGAMES' and s.at_prompt('GAMES:', 1)):
            s = play.Session(dsk, seed=3); s.to_menu()
        n_unk = s.text().count('IDENTIFICATION NOT RECOGNIZED'); n_help = s.text().count('TYPE A GAME NAME')
        s.send(p); t = s.text(); pr = s.prog()
        if pr != 'WARGAMES': oc = f'opens {pr}' + (' ' + [l for l in t.splitlines() if l.strip()][0].strip()[:30] if pr == 'WARZONE' else '')
        elif "WOULDN'T YOU PREFER" in t: oc = 'opens GLOBAL THERMONUCLEAR WAR'
        elif "FALKEN'S MAZE" in s.tail(25) and not s.at_prompt('GAMES:', 1): oc = "opens FALKEN'S MAZE"
        elif 'BLACK JACK' in t and not s.at_prompt('GAMES:', 1): oc = 'opens BLACK JACK'
        elif 'GO FIRST' in t: oc = 'opens TIC-TAC-TOE'
        elif t.count('TYPE A GAME NAME') > n_help: oc = 'help'
        elif t.count('IDENTIFICATION NOT RECOGNIZED') > n_unk: oc = 'unknown: IDENTIFICATION NOT RECOGNIZED'
        elif 'GLOBAL THERMONUCLEAR WAR' in t and s.at_prompt('GAMES:', 1): oc = 'list'
        else: oc = 'other: ' + s.tail(2).replace('\n', ' / ')[-60:]
        out[p] = oc
        leave(s)
    return out

def to_offer(dsk):
    s = play.Session(dsk, seed=3); s.to_menu(); s.send('GTW'); s.expect("WOULDN'T YOU PREFER"); return s

def offer_probe(dsk, phrases):
    out = {}
    for p in phrases:
        s = to_offer(dsk); s.send(p)
        out[p] = 'war begins (FINE.)' if 'FINE.' in s.text() else f'opens {s.prog()}' if s.prog() != 'WARGAMES' else 'other: ' + s.tail(1)
    return out

def to_side(dsk):
    s = to_offer(dsk); s.send('NO'); s.expect('FINE.'); s.key(' '); s.expect('WHICH SIDE'); return s

def side_probe(dsk, phrases):
    out = {}; s = to_side(dsk)
    for p in phrases:
        if not s.at_prompt('PLEASE CHOOSE ONE', 2): s = to_side(dsk)
        s.send(p)
        if s.prog() == 'TARGETS': out[p] = 'accepted: ' + ('UNITED STATES' if s.m.peek(780) == 1 else 'U.S.S.R.'); s = None
        elif s.at_prompt('PLEASE CHOOSE ONE', 2): out[p] = 're-asked silently' if 'WHICH SIDE' in s.text() else 'other'
        else: out[p] = 'other: ' + s.tail(1)
        if s is None: s = to_side(dsk)
    return out

def to_method(dsk, side='1'):
    s = to_side(dsk); s.send(side)
    if s.prog() == 'TARGETS': s.key(' ')
    s.expect('LIST PRIMARY TARGETS BY'); return s

def method_probe(dsk, phrases):
    out = {}; s = to_method(dsk)
    for p in phrases:
        if not s.has('LIST PRIMARY TARGETS BY'): s = to_method(dsk)
        s.send(p)
        out[p] = 'accepted' if s.has('ENTER PRIMARY TARGETS') else 're-asked silently' if s.has('LIST PRIMARY TARGETS BY') else 'other: ' + s.tail(1)
    return out

def target_probe(dsk, side, phrases):
    out = {}; s = to_method(dsk, side); s.send('1')
    for p in phrases:
        if not s.at_prompt('TARGET ', 1):
            s = to_method(dsk, side); s.send('1')
        n0 = len([x for x in (s.m.arrays().get('PT$') or ([], [''] * 6))[1][1:6] if x])
        before = s.text(); s.send(p); after = s.text()
        pts = [x for x in (s.m.arrays().get('PT$') or ([], [''] * 6))[1][1:6] if x]
        if len(pts) > n0: out[p] = 'accepted as ' + pts[-1]
        elif p == 'LIST': out[p] = 'lists the ten cities' if 'RANKED BY CASUALTIES' in after else 'other'
        else:
            new = after[len(before) - 200:] if after.startswith(before[:200]) else after
            msg = [l.strip() for l in s.tail(3).splitlines() if 'TARGET' not in l and l.strip() and p not in l]
            out[p] = 'rejected: ' + (msg[-1] if msg else '(no message)')
    return out

def logon_probe(dsk, phrases):
    out = {}; s = None
    for p in phrases:
        if s is None:
            s = play.Session(dsk, seed=3); s.options(); s.expect('LOGON:')
        s.send(p)
        if 'GREETINGS' in s.text(): out[p] = 'accepted'; s = None
        else: out[p] = 'refused: ' + ('IDENTIFICATION NOT RECOGNIZED' if 'NOT RECOGNIZED' in s.text() else s.tail(1)) + (' + hint' if 'HINT:' in s.text() else '')
    return out

def game_probe(dsk, game, phrases, ready, changed):
    out = {}; s = None
    for p in phrases:
        if s is None or not ready(s):
            s = play.Session(dsk, seed=3); s.to_menu(); sierra.ENTRY[game](s)
            for _ in range(6):
                if ready(s): break
                s.key(' ')
        before = changed(s); t0 = s.text(); s.send(p); after = changed(s)
        if s.prog() == 'WARGAMES' and game not in ('blackjack', 'ttt'): out[p] = 'left the game'; s = None; continue
        if after != before: out[p] = 'accepted'; s = None; continue
        msg = [l.strip() for l in s.tail(3).splitlines() if l.strip()]
        out[p] = 'rejected: ' + (msg[-2] if len(msg) > 1 else msg[-1] if msg else '')
    return out

GROUPS = {
    'menu': lambda d: menu_probe(d, MENU),
    'offer': lambda d: offer_probe(d, OFFER),
    'side': lambda d: side_probe(d, SIDE),
    'method': lambda d: method_probe(d, METHOD),
    'targets_ussr_side': lambda d: target_probe(d, '2', TGT_US),
    'targets_us_side': lambda d: target_probe(d, '1', TGT_SU),
    'logon': lambda d: logon_probe(d, LOGON),
    'chess': lambda d: game_probe(d, 'chess', CHESS, lambda s: s.prog() == 'CHESS' and s.at_prompt('YOUR MOVE', 3), lambda s: s.m.int1d('BD%')),
    'checkers': lambda d: game_probe(d, 'checkers', CHECK, lambda s: s.prog() == 'CHECKERS' and s.at_prompt('YOUR MOVE', 3), lambda s: s.m.int1d('BD%')),
    'warzone': lambda d: game_probe(d, 'warzone', WZ, lambda s: s.prog() == 'WARZONE' and s.at_prompt('ORDERS>', 2),
                                    lambda s: [l for l in s.text().split('\n') if l.startswith('T')][-1:]),
}

def run(args):
    dsk, g = args
    try: return g, GROUPS[g](dsk)
    except Exception as e: return g, {'EXC': str(e)[:300]}

if __name__ == '__main__':
    dsk = os.path.abspath(sys.argv[1]); out = sys.argv[2]; groups = sys.argv[3:] or list(GROUPS)
    res = {}
    with mp.Pool(2, maxtasksperchild=1) as p:
        for g, r in p.imap_unordered(run, [(dsk, g) for g in groups]):
            res[g] = r; print('==', g); [print(f'   {k!r:45s} {v}') for k, v in r.items()]
            json.dump(res, open(out, 'w'), indent=1)
