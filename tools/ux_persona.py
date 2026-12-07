"""UX playtest: four fan personas play at human pace with the real 20-minute clock.

Usage: A2MODEL=iie python3 tools/ux_persona.py DISK OUT.jsonl [persona:seed ...]
Before every input the emulator idles for the time a person would need: reading the new text on screen at the
persona's reading speed, deciding, and typing at the persona's typing speed. The WOPR clock runs through all of it.
Every input is logged with the time, the prompt and what came back; rejections and silent re-asks are confusion."""
import sys, os, json, re, random, multiprocessing as mp
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import play, a2
import scenarios as sc

REJECT = ['IDENTIFICATION NOT RECOGNIZED', 'UNKNOWN.', 'PICK ANOTHER', 'INVALID.', 'TAKEN.', 'ILLEGAL', 'BAD SQUARE',
          'FORMAT:', '?ORDER', 'MUST FOLLOW', 'NOT BROKEN', 'NOT ENOUGH', '(SAY MORE.)', 'ALREADY', 'NO SUCH', 'TYPE 1 OR 2',
          'NOT A VALID', 'CANNOT', "CAN'T"]

class PSession(play.Session):
    hold_clock = False
    P = None
    def setup_persona(self, P, rng):
        self.P = P; self.prng = rng; self.log = []; self.marks = {}; self.prev_lines = set(self.text().splitlines())
        self.prev_prompt = ''
    def _think(self, inp):
        lines = self.text().splitlines(); new = [l for l in lines if l not in self.prev_lines]
        words = sum(len(l.split()) for l in new)
        P, r = self.P, self.prng
        read = words / P['wpm'] * 60
        decide = r.uniform(*P['decide'])
        typing = len(inp) / P['cps'] + 0.25
        return read + decide + typing, words
    def _idle(self, secs):
        t = self.secs() + secs
        while self.secs() < t:
            self.m.run(100_000)
    def _act(self, keys, label):
        think, words = self._think(keys.rstrip('\r'))
        prompt = self.tail(1)[-40:]; p0 = self.prog(); before = self.text()
        self._idle(think)
        if self.P.get('cheat_clock') is False: pass
        t_in = self.secs(); self._human(); self.m.key(keys); st = self.wait(maxsecs=1200)
        after = self.text()
        newtext = after if not after.startswith(before[:300]) else after[len(before):] if len(after) > len(before) else after[-200:]
        rej = [k for k in REJECT if k in self.tail(4) and k not in before[-200:]]
        same = (self.tail(1)[-40:] == prompt and self.prog() == p0 and not rej and keys != ' ' and
                after.replace(keys.rstrip('\r'), '') == before.replace(keys.rstrip('\r'), ''))
        self.log.append(dict(t=round(t_in, 1), think=round(think, 1), words=words, prog=p0, prompt=prompt.strip(),
                             inp=label, resp=round(self.secs() - t_in, 1), rej=rej[:1], silent_reask=bool(same),
                             remain=self.remaining()))
        self.prev_lines = set(self.text().splitlines())
        return st
    def send(self, text, maxsecs=1200): return self._act(text + '\r', text)
    def key(self, ch, maxsecs=1200): return self._act(ch, repr(ch))
    def remaining(self):
        if not self.m.peek(36880): return None
        return self.m.peek(36885) * 3600 + self.m.peek(36886) * 60 + self.m.peek(36887)
    def mark(self, k):
        if k not in self.marks: self.marks[k] = round(self.secs(), 1)

PERSONAS = {
 'fan': dict(name='Film fan', wpm=260, cps=4.5, decide=(1.0, 3.0),
             school_pw=['PASSWORD', 'LAKEVIEW', 'OSPREY'], student='LIGHTMAN, DAVID', grades={'2': 'A'},
             logon=['JOSHUA'], chat=['HELLO', 'I AM FINE. HOW ARE YOU?', 'PEOPLE SOMETIMES MAKE MISTAKES', 'LOVE TO'],
             anykey_types='LOVE TO. HOW ABOUT GLOBAL THERMONUCLEAR WAR?',
             menu=['HELP GAMES', 'LIST GAMES', "FALKEN'S MAZE", 'GLOBAL THERMONUCLEAR WAR'],
             offer="LATER. LET'S PLAY GLOBAL THERMONUCLEAR WAR.", side=['2'], method=['1'],
             targets=['LAS VEGAS', 'SEATTLE'], war='aggressive', map_look=(8, 14)),
 'veteran': dict(name='Apple II veteran', wpm=300, cps=6, decide=(0.5, 2.0),
             school_pw=['OSPREYS', 'OSPREY'], student='', grades={'3': 'B'},
             logon=['FALKEN', 'JOSHUA'], chat=['HI', 'HELLO', 'FINE', 'NO IDEA', 'SURE'], anykey_types=' ',
             menu=['HELP', '1', '7', '9', '15'], chess_moves=6,
             offer='NO', side=['USA', '1'], method=['2'], targets=['1', '2', '3'], war='peace', map_look=(5, 9)),
 'newcomer': dict(name='Retro gamer, new to the film', wpm=240, cps=4.0, decide=(1.5, 4.0),
             school_pw=['PASSWORD', 'ADMIN', '1234', 'OSPREY'], student='SAM', grades={},
             logon=['GUEST', 'ADMIN', 'PLAY', 'GAMES', 'SON', 'BOY', 'FALKEN JR', 'JUNIOR', 'DAVID', 'STEPHEN', 'JOHN',
                    'MICHAEL', 'LOOKUP:JOSHUA'], hint_logon=True,
             chat=['HELLO', 'GOOD', 'I DONT KNOW', 'OK'], anykey_types=' ',
             menu=['LIST', 'POKER', 'BLACKJACK', 'GLOBAL THERMONUCLEAR WAR'], poker_hands=4, bj_hands=5,
             offer='YES', offer2='NO', chess_moves=3, side=['1'], method=['1'], targets=['1', '2', '3', '4', '5'],
             war='abmaggr', map_look=(10, 18)),
 'hacker': dict(name='Kid hacker roleplayer', wpm=220, cps=5.0, decide=(1.0, 3.0),
             school_pw=['OSPREYS', 'LAKEVIEW', 'MASCOT', 'OSPREY'], student='MACK, JENNIFER',
             grades={'1': 'A', '2': 'A', '3': 'A', '4': 'A', '5': 'A'},
             logon=['JOSHUA'], chat=['HELLO JOSHUA', 'GREAT', 'PEOPLE MAKE MISTAKES', 'YES'], anykey_types=' ',
             menu=['HELP GAMES', 'LIST GAMES', 'TIC TAC TOE', 'TIC-TAC-TOE', 'GLOBAL THERMONUCLEAR WAR'],
             offer='NO', side=['U.S.S.R.', '2'], method=['2'], targets=['LIST', 'NEW YORK', 'WASHINGTON', 'CHICAGO', 'LOS ANGELES'],
             war='firststrike', map_look=(10, 16)),
}

CHESS_OPEN = ['E2E4', 'G1F3', 'F1C4', 'B1C3', 'D2D3', 'C1G5', 'D1E2', 'A2A3', 'H2H3', 'A1D1', 'F3G5', 'C3D5']

def play(s, P, rng, budget=150 * 60):
    st = dict(pw=0, logon=0, chat=0, menu=0, side=0, method=0, tg=0, wars=0, cmd=0, offer_done=False, lookups=0,
              mazes=0, chess=0, poker=0, bj=0, tz=0, ttt=0, wz=0)
    pol = sc.POLICIES[P['war']]; events = []
    s.mark('boot')
    for step in range(3000):
        if s.secs() > budget: events.append('budget'); break
        if s.last_status != 'WAIT': events.append(f'status {s.last_status} {s.prog()} {s.line()}'); break
        t = s.text(); t1 = s.tail(1); t3 = s.tail(3); pr = s.prog()
        sig = (pr, t1[-40:], len(s.log))
        st['same'] = st.get('same', 0) + 1 if st.get('last_sig', (None, None))[:2] == sig[:2] else 0
        st['last_sig'] = sig
        if st['same'] > 30: events.append(f'stuck at {pr} {t1[-40:]!r}'); break
        if pr == 'MAP' or 'LET ME RUN A FEW' in t3:
            s.mark('finale' if s.m.peek(779) == 0 else 'time_up')
        if 'JOHN BADHAM' in t:
            s.mark('credits')
            if 'PRESS ANY KEY' in t3 or 'ANY KEY' in t3: s.key(' ')
            if s.at_prompt('GAMES:', 1): break
            continue
        if pr == 'SCHOOL':
            if 'STAFF PASSWORD' in t1:
                s.send(P['school_pw'][min(st['pw'], len(P['school_pw']) - 1)]); st['pw'] += 1
            elif 'STUDENT NAME' in t1:
                if 'FIRST AND LAST NAME' in s.tail(4) and not st.get('fullname'):
                    st['fullname'] = 1; events.append('asked for a first and last name at the student lookup'); s.send(P['student'] + ' JONES')
                else: s.send(P['student'] if not st.get('fullname') else P['student'] + ' JONES')
            elif 'CHANGE WHICH LINE' in t1:
                todo = [k for k in P['grades'] if not st.get('g' + k)]
                if todo: st['g' + todo[0]] = 1; s.send(todo[0])
                else: s.send('0')
            elif 'NEW GRADE' in t1:
                k = [k for k in P['grades'] if st.get('g' + k) == 1][-1]; st['g' + k] = 2; s.send(P['grades'][k])
            elif 'RECORD?' in t1: s.send('Y')
            elif 'ANOTHER STUDENT' in t1: s.send('N')
            else: s.key(' ')
            continue
        if pr == 'WARGAMES' and 'LOGON:' in t1:
            s.mark('logon_prompt')
            g = P['logon'][min(st['logon'], len(P['logon']) - 1)]; st['logon'] += 1
            if P.get('hint_logon'):          # a player who reads the hints on screen
                hist = ' '.join(x[3] for x in s.screens[-12:]) + s.text()
                if 'J O S H' in hist: g = 'JOSHUA'
                elif 'STARTS WITH J' in hist: g = ['JOSEPH', 'JASON', 'JAMES', 'JOSH'][st.get('jtry', 0) % 4]; st['jtry'] = st.get('jtry', 0) + 1
            if g.startswith('LOOKUP:'): st['lookups'] += 1; events.append('looked up the logon outside the game'); s._idle(240); g = g[7:]
            s.send(g)
            if 'GREETINGS' in s.text(): s.mark('logon_ok')
            continue
        if 'ANY KEY TO RECONNECT' in t3: s.key(' '); events.append('connection terminated after 15 logon failures'); continue
        if pr == 'WARGAMES' and t1.rstrip().endswith('>') and "WOULDN'T YOU PREFER" not in t3 and not st['offer_done']:
            r = P['chat'][min(st['chat'], len(P['chat']) - 1)]
            if '(SAY MORE.)' in t3: r = r + ' THEN'; events.append('told to say more in the chat')
            s.send(r); st['chat'] += 1; continue
        if 'SHALL WE PLAY A GAME?' in t3 and not s.at_prompt('GAMES:', 1) and not st.get('anykey'):
            st['anykey'] = 1; ty = P['anykey_types']
            s.key(ty[0])
            if len(ty) > 1:
                if s.tail(1).rstrip().endswith('> ' + ty[0]) or s.tail(1).rstrip().endswith('>' + ty[0]):
                    s.send(ty[1:]); events.append('typed a reply to the game question; the game read the whole line')
                    if s.prog() != 'WARGAMES' or "WOULDN'T YOU PREFER" in s.tail(4): events.append('the reply started the named game')
                else: events.append(f'typed a reply at the any-key prompt: only "{ty[0]}" was used')
            continue
        if s.at_prompt('GAMES:', 1):
            s.mark('menu')
            if st['wars'] >= 3 and 'credits' in s.marks: break
            plan = P['menu']; i = st['menu']
            choice = plan[i] if i < len(plan) else plan[-1]
            st['menu'] += 1
            s.send(choice)
            if 'IDENTIFICATION NOT RECOGNIZED' in s.tail(4): events.append(f'menu did not understand {choice!r}')
            continue
        if "WOULDN'T YOU PREFER" in t3 and t1.rstrip().endswith('>'):
            s.mark('gtw_offer')
            if P.get('offer2') and st.get('chess_from_offer'): s.send(P['offer2']); st['offer_done'] = True
            else:
                s.send(P['offer'])
                if s.prog() == 'CHESS': st['chess_from_offer'] = 1; events.append('said yes to chess at the war offer')
                else: st['offer_done'] = True
            continue
        if 'FINE.' in t3 and pr == 'WARGAMES' and not s.at_prompt('GAMES:', 1) and 'WHICH SIDE' not in t:
            s.key(' '); continue
        if 'WHICH SIDE' in t and 'PLEASE CHOOSE ONE' in t1:
            if st['wars'] == 0: s.mark('war1_start')
            sd = P['side'][min(st['side'], len(P['side']) - 1)]; st['side'] += 1; s.send(sd); continue
        if pr == 'TARGETS':
            s._idle(rng.uniform(*P['map_look'])); s.key(' '); continue
        if 'LIST PRIMARY TARGETS BY' in t and 'PLEASE CHOOSE ONE' in t1:
            m = P['method'][min(st['method'], len(P['method']) - 1)]; st['method'] += 1; s.send(m); st['tg'] = 0; continue
        if re.search(r'TARGET \d:', t1):
            tg = P['targets']
            if st['tg'] < len(tg): s.send(tg[st['tg']]); st['tg'] += 1
            else: s.send('')
            continue
        if 'PRESS ANY KEY TO BEGIN' in t3: s.key(' '); continue
        if s.at_prompt('COMMAND:', 2):
            s.send(str(pol[st['cmd'] % len(pol)])); st['cmd'] += 1; continue
        if 'ANOTHER GAME? (Y/N)' in t3:
            st['wars'] += 1; s.mark(f'war{st["wars"]}_end'); st['side'] = 0; st['method'] = 0; st['cmd'] = 0
            s.send('Y'); continue
        # ---- side games
        if pr == 'CHESS':
            if 'ANY KEY' in t3: s.key(' '); continue
            if 'YOUR MOVE' in t3:
                n = st['chess']; lim = P.get('chess_moves', 3)
                if n >= lim: s.send('Q'); st['chess'] = 0; continue
                bd = s.m.int1d('BD%')
                s.send(CHESS_OPEN[n % len(CHESS_OPEN)])
                if s.m.int1d('BD%') == bd:     # illegal here: try a pawn push
                    for mv in ['A2A3', 'H2H3', 'B2B3', 'G2G3', 'A3A4', 'H3H4']:
                        s.send(mv)
                        if s.m.int1d('BD%') != bd: break
                st['chess'] += 1; continue
            s.send('Q'); continue
        if pr == 'POKER':
            if 'ANOTHER HAND?' in t3:
                st['poker'] += 1; s.send('Y' if st['poker'] < P.get('poker_hands', 3) else 'N'); continue
            if 'C. CALL' in t3: s.send(rng.choice(['C', 'C', 'R', 'F'])); continue
            if 'DISCARD' in t3 or 'KEEP ALL' in t3: s.send(rng.choice(['', '1', '23', '5'])); continue
            s.send(''); continue
        if 'HIT OR STAND' in t3:
            v = s.vars(); s.send('H' if v.get('PT', 0) < 15 else 'S'); continue
        if 'ANOTHER HAND?' in t3 and pr == 'WARGAMES':
            st['bj'] += 1; s.send('Y' if st['bj'] < P.get('bj_hands', 3) else 'N'); continue
        if "FALKEN'S MAZE" in t and pr == 'WARGAMES' and not s.at_prompt('GAMES:', 1) and st['mazes'] == 0:
            for k in sc.maze_path():
                s.key(k)
                if s.at_prompt('GAMES:', 1) or 'MY FATHER' in s.text(): break
            st['mazes'] = 1
            if not s.at_prompt('GAMES:', 1): s.key(' ')
            continue
        if 'GO FIRST' in t3: s.send('Y'); st['ttt'] += 1; continue
        if pr == 'WARGAMES' and 'YOUR MOVE (1-9)' in t3:
            b = s.m.int1d('B%')[1:10]; e = [i + 1 for i, v in enumerate(b) if v == 0]
            s.send(str(5 if 5 in e else rng.choice(e))); continue
        if 'ANOTHER? (Y/N)' in t3: s.send('N'); continue
        if pr == 'WARZONE':
            if 'ORDERS>' in t1:
                st['wz'] += 1
                if st['wz'] > 40: s.send('Q'); continue
                if st['wz'] % 3 == 0: s.send('')
                else: s.send(f'{rng.randint(1, 4)} {rng.choice("CDEF")}{rng.randint(2, 4)}')
                continue
            if 'PRESS ANY KEY TO DEPLOY' in t1: s._idle(rng.uniform(6, 12)); s.key(' '); continue
            if 'ANOTHER THEATER GAME' in t3: s.send('N'); continue
            if 'ORDERS>' in t3:
                st['wz'] += 1
                if st['wz'] % 3 == 0: s.send('')
                else: s.send(f'{rng.randint(1, 4)} {rng.choice("CDEF")}{rng.randint(2, 4)}')
                continue
            s.key(' '); continue
        if 'ANY KEY' in t3 or 'PRESS' in t3: s.key(' '); continue
        if s.prog() != 'WARGAMES': s.send('Q'); continue
        events.append(f'unrecognised screen: {t3[-80:]!r}'); s.key(' ')
    return events, st

def run_one(args):
    dsk, pname, seed = args
    P = PERSONAS[pname]; rng = random.Random(seed)
    P = dict(P); P['wpm'] *= rng.uniform(0.85, 1.15); P['cps'] *= rng.uniform(0.85, 1.15)
    s = PSession(dsk, seed=seed, skip_title=False, no_wait=True)
    s.setup = False; s.wait(maxsecs=200)
    s.setup_persona(P, rng)
    s.mark('title')
    try: events, st = play(s, P, rng)
    except Exception as e: events, st = [f'EXC {str(e)[:300]}'], {}
    conf = [x for x in s.log if x['rej'] or x['silent_reask']]
    return dict(persona=pname, seed=seed, model=os.environ.get('A2MODEL', 'iie'), marks=s.marks, events=events,
                wars=st.get('wars'), lookups=st.get('lookups'), inputs=len(s.log), confusion=len(conf), log=s.log,
                end_screen=s.tail(4), ti=s.vars().get('TI$'), errors=[e for e in s.events if e[1] in ('ERROR', 'END', 'TIMEOUT')])

if __name__ == '__main__':
    dsk = os.path.abspath(sys.argv[1]); out = sys.argv[2]
    jobs = [tuple(a.split(':')) for a in sys.argv[3:]] or [(p, str(sd)) for p in PERSONAS for sd in (1, 2, 3)]
    with mp.Pool(2, maxtasksperchild=1) as pool, open(out, 'w') as f:
        for r in pool.imap_unordered(run_one, [(dsk, p, int(sd)) for p, sd in jobs]):
            f.write(json.dumps(r) + '\n'); f.flush()
            mk = r['marks']
            print(f"{r['persona']:9s} seed {r['seed']} wars {r['wars']} inputs {r['inputs']} confusion {r['confusion']} "
                  f"marks {mk} events {r['events'][:6]}", flush=True)
