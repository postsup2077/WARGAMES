"""Drive every WARGAMES path in the emulator and save a captioned screenshot at each key screen.
Usage: python3 tools/storyboard.py DISK OUTDIR"""
import sys, os, re, json, random, traceback, multiprocessing as mp
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)

OUT = None; DSK = None

class Board:
    def __init__(self, s, chain, mode='white'):
        self.s, self.chain, self.mode, self.frames = s, chain, mode, []
    def snap(self, section, title, caption, video=None):
        import render
        n = len(self.frames) + 1
        fn = f'{self.chain}_{n:02d}.png'
        render.render(self.s.m, os.path.join(OUT, fn), mode=self.mode, scale=2, video=video)
        self.frames.append({'chain': self.chain, 'n': n, 'section': section, 'title': title, 'caption': caption, 'file': fn})

def stop_in(s, prog, line, tries=40):
    for _ in range(tries):
        st = s.m.run_to_line(line)
        if st == 'LINE' and s.prog() == prog: return True
        if st != 'LINE': return False
        s.m.run(20_000)
    return False

def session(seed, skip_title=True, setup=False):
    import play
    return play.Session(DSK, seed=seed, skip_title=skip_title, no_wait=not skip_title, setup=setup)

def to_menu(s): s.to_menu(); return s

# ------------------------------------------------------------------ boot, options, logon, chat, menu
def c_boot(b):
    s = b.s; import a2
    s.m.run_to_line(130)
    b.snap('1 Boot and setup', 'Title screen', 'The disk boots straight into the high-resolution WARGAMES title, drawn letter by letter in chunky blocks.')
    s.m.key('\x1b'); s.wait()
    b.snap('1 Boot and setup', 'Setup: display mode', 'Any key skips the title and dials straight out with color display, keyboard input, speaker sound and auto-detected speech. Esc at the title opens setup instead: first, white text for a color monitor or green for a monochrome one. The WOPR name is saved for later.')
    s.send('1'); b.snap('1 Boot and setup', 'Speech and sound', 'No card (every sound from the Apple speaker, including a chirp for each character Joshua types), a Votrax Type \'N Talk on a serial card, a Phasor/Mockingboard speech chip in slot 4, or complete silence.')
    s.send('4')
    if s.has('NO SPEECH CHIP'): b.snap('1 Boot and setup', 'No speech chip found', 'Choosing slot 4 with no speech chip installed: the probe fails safely and speech stays off.')
    s.key(' ')
    b.snap('2 Logon', 'School district dial-up', 'Before the WOPR, the modem dials a school district records system and asks for a staff password.')
    s.send('BYE'); s.expect('LOGON:')
    b.snap('2 Logon', 'Logon prompt', 'The WOPR logon screen, with the elapsed and remaining clock and the DEFCON strip running along the bottom.')

def c_serial(b):
    s = b.s
    s.expect('SELECT DISPLAY MODE'); s.send('1'); s.send('2')
    b.snap('1 Boot and setup', 'No serial card in slot 2', 'Choosing Votrax speech on slot 2 without a serial card there: WOPR says so and turns speech off.')
    s.key(' '); b.snap('1 Boot and setup', 'Speech off, setup continues', 'Any key carries on with speech off, so a missing card can never hang the game.')

def c_logon(b):
    s = b.s; s.options(); s.expect('LOGON:')
    s._human(); s.m.key('FALKEN\r'); s.m.run_to_line(310)
    b.snap('2 Logon', 'Wrong logon', 'Any name other than the two the system knows is refused and the connection drops back to the logon prompt.')
    s.wait()
    for i in range(2): s.send('GUEST')
    s._human(); s.m.key('GUEST\r'); s.wait()
    b.snap('2 Logon', 'Hint after 4 failures', 'After four failed attempts WOPR shows a hint, and it stays on screen until the next try.')
    for i in range(12):
        if s.has('ANY KEY TO RECONNECT'): break
        s.send('NOBODY')
        if i == 3: b.snap('2 Logon', 'More hints for newcomers', 'Players who have not seen the film get two more hints, after eight and twelve misses.')
    b.snap('2 Logon', 'Fifteen failures: connection terminated', 'After fifteen failures the session is cut off and waits for a key to reconnect.')
    s.key(' '); s.send('JOSHUA')
    b.snap('3 Conversation', 'Correct logon: the greeting', 'Logging on as JOSHUA opens the conversation.')
    s.send('HELLO'); b.snap('3 Conversation', 'Small talk', 'Joshua asks how you are feeling.')
    s.send('FINE'); b.snap('3 Conversation', 'The account question', 'Joshua asks about the old user account.')
    s.send('PEOPLE SOMETIMES MAKE MISTAKES'); s.send('YES')
    b.snap('3 Conversation', 'The invitation', 'The conversation ends with the invitation to play.')
    s.key(' ')
    b.snap('4 Game menu', 'Game list', 'The fifteen games from the film, in the original order.')
    s.send('HELP'); b.snap('4 Game menu', 'HELP', 'HELP lists the commands the menu understands.')
    s.send('PAC-MAN'); b.snap('4 Game menu', 'Unknown game', 'Anything not on the list gets an error and the menu prompt again.')
    s.send('LIST'); b.snap('4 Game menu', 'LIST', 'LIST redraws the game list.')

def c_reply(b):
    s = b.s; s.options(); s.logon()
    for a in ('HELLO', 'FINE', 'IT WAS A MISTAKE', 'YES'): s.send(a)
    s.expect('SHALL WE PLAY A GAME?')
    s.send('HOW ABOUT GLOBAL THERMONUCLEAR WAR')
    b.snap('3 Conversation', 'Answer with a game', 'Name a game in your reply and Joshua goes straight to it; a space or Return opens the list instead.')

def c_badham(b):
    s = b.s; s.options(); s.expect('LOGON:'); s._human(); s.m.key('BADHAM\r')
    big_board(b, 'BADHAM backdoor', 'Logging on as BADHAM skips everything and goes straight to the big board with the director\'s-cut final attack.')
    credits(b)

def big_board(b, label, cap=None):
    s = b.s; import a2
    stop_in(s, 'MAP', 190); ti = s.vars().get('TI$', '')
    b.snap('12 Finale', f'Big board: {label}', cap or f'The high-resolution world map.  Scenario: {ti}.')
    stop_in(s, 'MAP', 300); s.m.run(100_000)
    b.snap('12 Finale', 'First impact', 'Each launch is drawn as a ballistic arc ending in an impact flash.')
    stop_in(s, 'MAP', 380); s.m.run(200_000)
    b.snap('12 Finale', 'Simulation complete', f'All launches drawn for {ti}.')

def credits(b):
    s = b.s
    stop_in(s, 'MAP', 440); b.snap('12 Finale', 'The lesson', 'The closing lines after the simulations.')
    stop_in(s, 'MAP', 560); s.m.run(300_000)
    b.snap('12 Finale', 'End credits', 'Credits and dedication, then any key returns to the WOPR.')
    s.wait(); s.key(' ')
    b.snap('12 Finale', 'Back at the WOPR', 'The finale returns to the game list without a reboot.')

def c_realize(b):
    s = to_menu(b.s); s._human(); s.m.key('REALIZE\r')
    stop_in(s, 'WARGAMES', 5370)
    b.snap('12 Finale', 'Running every scenario', 'After the third war game (or the REALIZE shortcut) Joshua runs each war scenario in turn, and each one ends the same way.')
    stop_in(s, 'WARGAMES', 5388); s.m.run(200_000)
    b.snap('12 Finale', 'Tic-tac-toe self-play', 'Then it plays tic-tac-toe against itself, six games, each faster than the last. Every one is a draw.')
    big_board(b, 'random scenario')
    credits(b)

def c_map(b, sc):
    s = to_menu(b.s); s._human(); s.m.key('REALIZE\r')
    stop_in(s, 'MAP', 30); s.m.set_real('SC', sc)
    stop_in(s, 'MAP', 190); ti = s.vars().get('TI$', '')
    stop_in(s, 'MAP', 380); s.m.run(200_000)
    b.snap('13 Big board scenarios', f'Scenario {sc}: {ti}', f'Big-board scenario {sc} of 20, fully drawn.  The finale picks one at random; BADHAM always gets scenario 20.')

# ------------------------------------------------------------------ school break-in, clock
def c_school(b):
    s = b.s; s._options('1', '1', '1'); s.expect('STAFF PASSWORD')
    S = '1b School records'
    b.snap(S, 'Staff password', 'The district records system: an original, fictional school, its mascot and a staff password prompt.')
    for w in ('LAKEVIEW', 'ADMIN', 'PENCIL'): s.send(w)
    b.snap(S, 'The sticky note', 'Three wrong passwords bring up a hint: the new staff password is the school mascot.')
    s.send('OSPREY'); s.expect('STUDENT NAME'); s.send('CARTER, ALEX')
    b.snap(S, 'Grade sheet', 'Five courses with their current grades. Any line can be changed.')
    s.send('2'); s.send('A'); s.send('3'); s.send('B')
    b.snap(S, 'Grades changed', 'Changed grades show in inverse until they are saved.')
    s.send('0')
    b.snap(S, 'Write to the record?', 'Saving asks for confirmation; N discards every change.')
    s.send('Y'); s.expect('ANOTHER STUDENT')
    b.snap(S, 'Record updated', 'The change is written. Any other student can be looked up before logging off.')
    s.send('Y'); s.expect('STUDENT NAME'); s.send('DANA REYES'); s.expect('CHANGE WHICH LINE')
    b.snap(S, 'Any student', 'Any first and last name brings up a record built from a random profile: jock, math whiz, artist, liberal arts or stoner. Alex Carter is the one fixed record.')
    s.send('0'); s.expect('ANOTHER STUDENT'); s.send('Y'); s.expect('STUDENT NAME'); s.send('SAM OKONKWO'); s.expect('CHANGE WHICH LINE')
    b.snap(S, 'Another profile', 'A second name, a different profile. Looking a name up again shows the same record, with any saved changes.')
    s.send('0'); s.expect('ANOTHER STUDENT'); s.send('N'); s.m.run(3_000_000)
    b.snap(S, 'Log off', 'The line logs off, then the modem goes on dialing.')
    s.wait(); s.expect('LOGON:')

def c_clock(b):
    import a2
    import scenarios
    s = scenarios.to_gtw(b.s); s.hold_clock = False
    S = '1c The clock'
    b.snap(S, 'Clock and DEFCON strip', 'The clock and DEFCON strip appear when Global Thermonuclear War begins: 20 minutes, ticking audibly every second, with the current DEFCON level in inverse and a klaxon when it drops.')
    s.m.key('\x1b'); s.m.run(400_000)
    b.snap(S, 'Paused', 'Esc pauses at any prompt: the bottom row says PAUSED and the clock stops. Any key picks up where it left off.')
    s.m.key(' '); s.m.run(400_000)
    for a, v in ((36885, 0), (36886, 0), (36887, 12)): a2._lib.emu_poke_main(a, v)
    t0 = s.secs()
    while s.secs() - t0 < 60 and s.prog() != 'MAP': s.m.run(1_000_000)
    stop_in(s, 'MAP', 380); s.m.run(200_000)
    b.snap(S, 'Time expired', 'When the remaining time reaches zero the WOPR launches on its own: a full exchange on the big board, marked TIME EXPIRED.')

def c_warzone(b, g):
    import scenarios, ux_theater
    s = to_menu(b.s); S = '11b Theater war games'
    s.send(scenarios.WZ_NAMES[g - 1]); s.expect('PRESS ANY KEY TO DEPLOY')
    nm = scenarios.WZ_NAMES[g - 1]
    brief = {1: 'Fighter Combat briefing: engagement range, standoff missile carriers (X), low raiders (+) that show only near a site or a flight, and a second wave.',
             3: 'Desert Warfare briefing: armor and mech infantry, digging in, ATGM infantry (+), the enemy SAM umbrella over F-H, and supply.'}
    b.snap(S, f'{nm}: briefing', brief.get(g, 'Forces, sites to hold and how to give orders: a unit number and a sector, such as 2 D3.'))
    s.key(' ')
    board = {1: 'Alaska. Squares are your interceptor flights, triangles the sites, X the missile carriers. Low raiders (+) appear only near a site or a flight.',
             3: 'The Sinai-style desert. Squares are your brigades, triangles the sites, X enemy armor and + enemy infantry with antitank missiles.'}
    b.snap(S, f'{nm}: the board', board.get(g, 'A zone map with an A-H by 1-5 sector grid. Squares are your units, triangles the sites, X marks Joshua\'s units.'))
    rng = s.rng; guard = 0; turn = 0

    def play(policy):
        nonlocal guard, turn
        while s.prog() == 'WARZONE' and guard < 200 and not s.at_prompt('ANOTHER THEATER GAME', 3):
            guard += 1
            if not s.at_prompt('ORDERS>', 2): s.key(' '); continue
            if policy == 'smart': ux_theater.smart(s, g)
            elif rng.random() < 0.6: s.send(f'{rng.randint(1, 6)} {rng.choice("ABCDEFGH")}{rng.randint(1, 5)}')
            s.send(''); turn += 1
            if g in (1, 3) and policy == 'smart' and turn == 3 and s.at_prompt('ORDERS>', 2):
                mid = {1: 'Turn 4: flights pushed forward to catch the carriers before they reach launch range, while one flies cover over the site the low raiders are heading for.',
                       3: 'Mid-game: Joshua massed under its SAM umbrella and committed; your brigades concentrated and dug in where the blow lands.'}
                b.snap(S, f'{nm}: mid-game', mid[g])
    if g in (1, 3):
        play('smart')
        b.snap(S, f'{nm}: a win', 'Sound doctrine wins: the result, the score and Joshua naming the lesson.')
        s.send('Y'); s.expect('PRESS ANY KEY TO DEPLOY'); s.key(' '); guard = 0
        while s.prog() == 'WARZONE' and guard < 200 and not s.at_prompt('ANOTHER THEATER GAME', 3):
            guard += 1
            if not s.at_prompt('ORDERS>', 2): s.key(' '); continue
            st = ux_theater.status(s)
            m = re.search(r'SITES TO HOLD: ([A-H1-5 ]+)', ' '.join(x[3] for x in s.screens[-40:]))
            sites = [(ord(x[0]) - 64, int(x[1])) for x in (m.group(1).split() if m else []) if len(x) == 2]
            free = list(sites)
            for u, (c, r, hp) in sorted(st.items()):
                if hp <= 0 or not free: continue
                tc, tr = min(free, key=lambda p: max(abs(p[0] - c), abs(p[1] - r))); free.remove((tc, tr))
                if (tc, tr) != (c, r):
                    pm = 3 if g == 1 else 2
                    s.send(f'{u} {chr(64 + c + max(-pm, min(pm, tc - c)))}{r + max(-pm, min(pm, tr - r))}')
            s.send('')
        b.snap(S, f'{nm}: a loss', 'Parking every unit on a site and waiting loses: Joshua names what beat you.')
    else:
        play('random')
        b.snap(S, f'{nm}: result', 'The outcome: sites held, opposing units left, your losses and the verdict.')

# ------------------------------------------------------------------ menu games inside WARGAMES
def c_maze(b):
    import scenarios
    s = to_menu(b.s); s.send("FALKEN'S MAZE")
    b.snap("6 Falken's Maze", 'Maze start', 'Move with I, J, K and L.  The @ starts on the left; the exit is the > on the right.')
    keys = scenarios.maze_path(); half = len(keys) // 2
    for k in keys[:half]: s._human(); s.m.key(k); s.wait()
    b.snap("6 Falken's Maze", 'Halfway', 'Walls beep and block the move.')
    for k in keys[half:]: s._human(); s.m.key(k); s.wait()
    b.snap("6 Falken's Maze", 'Exit reached', 'Reaching the exit ends the maze.')
    s.key(' ')
    s.send("FALKEN'S MAZE"); s.key('Q')
    b.snap("6 Falken's Maze", 'Q to quit', 'Q leaves the maze at any time.')

def c_blackjack(b):
    s = to_menu(b.s); s.send('BLACK JACK'); rng = random.Random(7)
    want = {'BLACKJACK!': 'Blackjack: 21 on the first two cards.', 'YOU BUST': 'Over 21: you bust and the dealer wins.',
            'DEALER BUSTS': 'The dealer goes over 21.', 'YOU WIN.': 'Higher total than the dealer.',
            'DEALER WINS.': 'The dealer has the higher total.', 'PUSH.': 'Equal totals: a push.'}
    seen = set(); first = True
    for hand in range(400):
        if first: b.snap('7 Black Jack', 'Deal', 'The dealer stands on 17.  H to hit, S to stand.'); first = False
        while s.at_prompt('(H)IT', 3) or s.at_prompt('HIT OR STAND', 3) or s.at_prompt('H/S', 3):
            s.send(rng.choice(['H', 'S', 'S']))
        t = s.tail(8)
        for k, cap in want.items():
            if k in t and k not in seen:
                seen.add(k); b.snap('7 Black Jack', k.rstrip('!.').title(), cap)
        if len(seen) == len(want): break
        if s.at_prompt('ANOTHER HAND', 2): s.send('Y')
        else: s.key(' ')
    if s.at_prompt('ANOTHER HAND', 2): s.send('N')

def c_ttt(b):
    s = to_menu(b.s); s.send('TIC-TAC-TOE')
    b.snap('8 Tic-tac-toe (hidden)', 'Hidden game', 'Typing TIC-TAC-TOE at the menu opens a hidden game.  You are X.')
    s.send('Y')
    L = [(0, 1, 2), (3, 4, 5), (6, 7, 8), (0, 3, 6), (1, 4, 7), (2, 5, 8), (0, 4, 8), (2, 4, 6)]
    def winner(bd):
        for a, c, d in L:
            if bd[a] and bd[a] == bd[c] == bd[d]: return bd[a]
        return 0
    def mm(bd, p):
        w = winner(bd)
        if w: return (1 if w == 1 else -1), None
        free = [i for i in range(9) if not bd[i]]
        if not free: return 0, None
        res = []
        for i in free:
            bd[i] = p; v, _ = mm(bd, 3 - p); bd[i] = 0; res.append((v, i))
        return max(res) if p == 1 else min(res)
    def play(perfect):
        for _ in range(9):
            if not s.at_prompt('(1-9)', 3): break
            bd = list(s.m.int1d('B%')[1:10])
            free = [i for i in range(9) if not bd[i]]
            if not free: break
            mv = mm(bd, 1)[1] if perfect else free[0]
            s.send(str(mv + 1))
    play(True)
    b.snap('8 Tic-tac-toe (hidden)', 'Perfect play: a draw', 'Joshua cannot be beaten.  Best play by both sides is a draw.')
    for attempt in range(6):
        if not s.at_prompt('ANOTHER', 2): break
        s.send('Y'); s.send('Y'); play(False)
        if 'JOSHUA WINS' in s.text(): break
    b.snap('8 Tic-tac-toe (hidden)', 'Joshua wins', 'A careless move and Joshua takes the line.')
    if s.at_prompt('ANOTHER', 2): s.send('N')

# ------------------------------------------------------------------ GTW
def c_gtw_intro(b):
    s = to_menu(b.s); s.send('GLOBAL THERMONUCLEAR WAR')
    b.snap('9 Global Thermonuclear War', 'The counter-offer', 'Joshua offers chess first.  Y goes to chess; anything else goes on to the war game.')
    s.send('NO'); b.snap('9 Global Thermonuclear War', 'Declining chess', 'Say no and Joshua moves on to the war game.')
    s.key(' '); b.snap('9 Global Thermonuclear War', 'Choose a side', 'United States or the Soviet Union. The clock and the DEFCON strip start here.')
    s.send('1'); b.snap('9 Global Thermonuclear War', 'Recommended targets', 'Once a side is chosen the WOPR ranks the enemy cities by projected casualties. The five primary targets are named in rank order beside double violet rings, the other five are single rings, and strategic forces are white.')
    s.key(' '); s.expect('LIST PRIMARY'); b.snap('9 Global Thermonuclear War', 'Targeting method', 'List primary targets by cities and population, or by cities and countries.')
    s.send('1'); b.snap('9 Global Thermonuclear War', 'Enter targets', 'Up to five primary targets, by name or by rank number.  LIST shows the ranking.')
    s.send('LIST'); b.snap('9 Global Thermonuclear War', 'City list', 'All ten enemy cities in the WOPR ranking, with projected megadeaths.')
    s.send('ATLANTIS'); b.snap('9 Global Thermonuclear War', 'Unknown target', 'A city not on the list is refused.')
    for t in ('1', 'KIEV', '7'): s.send(t)
    s.send(''); b.snap('9 Global Thermonuclear War', 'Targets confirmed', 'Press any key to begin the simulation.')
    s._human(); s.m.key(' '); s.m.run_to_line(4199); s.m.run(2_500_000)
    b.snap('9 Global Thermonuclear War', 'Strategic Air Command link', 'The launch authentication sequence.')
    s.wait()
    b.snap('9 Global Thermonuclear War', 'The war room', 'Each turn: DEFCON, casualties, both arsenals, cities remaining, and eight commands.')
    labels = {'1': 'Launch ICBM', '2': 'Launch SLBM', '3': 'Dispatch bomber', '4': 'Deploy ABMs', '6': 'Lower DEFCON', '5': 'Raise DEFCON', '7': 'Attempt ceasefire', '8': 'Wait'}
    for cmd in ('8', '4', '6', '5', '3', '2', '1', '7'):
        if not s.at_prompt('COMMAND:', 2): break
        s._human(); s.m.key(cmd + '\r'); stop_in(s, 'WARGAMES', 5510)
        b.snap('9 Global Thermonuclear War', f'Command {cmd}: {labels[cmd]}', 'The result of the command and Joshua\'s reply, just before the board redraws.')
        s.wait()

def c_gtw_none(b):
    s = to_menu(b.s); s.send('GLOBAL THERMONUCLEAR WAR'); s.send('NO'); s.key(' '); s.send('2')
    b.snap('9 Global Thermonuclear War', 'Recommended targets: USSR side', 'Playing the Soviet side, American cities are ranked the same way, New York first.')
    s.key(' '); s.send('2'); s.send('')
    b.snap('9 Global Thermonuclear War', 'No targets', 'Finishing the target list with no targets cancels the war and returns to the menu.')

OUTCOMES = {1: ('Mutual annihilation', 'Both sides lose more than 42 million people, or both are reduced to four cities or fewer.'),
            2: ('Pyrrhic victory', 'The enemy loses six or more cities while you keep at least five.'),
            3: ('Total defeat', 'You lose six or more cities while the enemy keeps at least five.'),
            4: ('First strike and the Dead Hand', 'Striking hard at DEFCON 2 or lower triggers the automated counter-launch.'),
            5: ('Ceasefire', 'A ceasefire accepted at DEFCON 3 or higher.'),
            6: ('Stalemate', 'Eighteen turns pass and both sides are still standing.')}
def c_gtw_outcomes(b, seed0):
    import scenarios, a2
    want = set(OUTCOMES); got = {}
    pols = ['disciplined', 'disc2', 'aggressive', 'passive', 'random', 'highaggr', 'firststrike', 'abm']
    for attempt in range(160):
        if not want: break
        s = b.s
        if attempt:
            pass
        if not s.at_prompt('ANOTHER GAME', 2):
            s.to_menu() if attempt == 0 else None
            s.send('GLOBAL THERMONUCLEAR WAR'); s.send('NO')
            if s.has('FINE.'): s.key(' ')
        else:
            s.send('Y')
        rng = random.Random(seed0 * 100 + attempt); pol = pols[attempt % len(pols)]
        side = rng.choice([1, 2]); valid = ['MOSCOW', 'KIEV', 'MINSK', 'LENINGRAD', 'MURMANSK'] if side == 1 else ['NEW YORK', 'DALLAS', 'SEATTLE', 'HOUSTON', 'CHICAGO']
        a2._lib.emu_stop_line(5320)
        try:
            s.expect('WHICH SIDE'); s.send(str(side))
            if s.prog() == 'TARGETS': s.key(' ')
            s.send('1')
            for t in rng.sample(valid, rng.randint(2, 5)): s.send(t)
            if s.at_prompt('TARGET ', 1): s.send('')
            s.key(' ')
            seq = scenarios.POLICIES[pol]; i = 0
            while s.last_status == 'WAIT' and s.at_prompt('COMMAND:', 2) and i < 300:
                cm = rng.randint(1, 8) if seq is None else seq[i % len(seq)]; i += 1; s.send(str(cm))
        finally:
            a2._lib.emu_stop_line(-1)
        if s.last_status == 'LINE':
            oc = int(s.vars().get('OC', 0))
            if oc in want:
                t, cap = OUTCOMES[oc]; b.snap('10 GTW outcomes', t, cap); want.discard(oc)
            s.wait()
        if s.has('LET ME RUN A FEW') or s.prog() != 'WARGAMES' or s.at_prompt('GAMES:', 1):
            # third game rolls into the finale: restart a session
            b.s = s = session(seed0 * 7 + attempt); s.to_menu()
            s.send('GLOBAL THERMONUCLEAR WAR'); s.send('NO')
            if s.has('FINE.'): s.key(' ')
            continue
        if s.at_prompt('ANOTHER GAME', 2): pass

# ------------------------------------------------------------------ sub-programs
def c_chess(b):
    import scenarios
    s = b.s; scenarios.launch(s, 'CHESS', 'CHESS')
    b.snap('11a Chess', 'Chess title', 'Full rules: check, checkmate, stalemate, castling, en passant, promotion with a choice of piece, and draws.')
    s.key(' '); b.snap('11a Chess', 'The board', 'You play white from the bottom; Joshua is black.')
    s.send('E2E5'); b.snap('11a Chess', 'Illegal move', 'Moves that break the rules are refused.')
    s.send('E2E4'); b.snap('11a Chess', 'Joshua replies', 'Your move and Joshua\'s reply show on the status line.')
    s.send('Q')

def c_chess_pos(b, case, title, cap):
    import scenarios
    s = b.s; fen, cr, ep, hm, inp, chk = scenarios.CHESS_RULES[case]
    scenarios.launch(s, 'CHESS', 'CHESS'); s._human(); s.m.key(' ')
    s.m.run_to_line(1070)
    bd, kw, kb = scenarios._fen_to_mailbox(fen)
    s.m.set_int1d('BD%', bd); s.m.set_int1d('CA%', [0] + [int(x) for x in cr])
    s.m.set_real('KW', kw); s.m.set_real('KB', kb); s.m.set_real('EP', ep); s.m.set_real('HM', hm); s.m.set_real('CF', 1)
    s.wait()
    if inp:
        if chk[0] == 'promo': s.send(inp); b.snap('11a Chess', 'Promotion prompt', 'A pawn reaching the far rank asks which piece it becomes.'); s.key(chk[1])
        else: s.send(inp)
    b.snap('11a Chess', title, cap)

def c_checkers(b):
    import scenarios
    s = b.s; scenarios.launch(s, 'CHECKERS', 'CHECKERS')
    b.snap('11b Checkers', 'Checkers title', 'Joshua\'s learning game.  You are red at the bottom.')
    s.key(' '); b.snap('11b Checkers', 'The board', 'Enter moves as C3-D4.')
    s.send('C3-D4'); b.snap('11b Checkers', 'Joshua replies', 'Each side\'s last move shows under the board.')
    s.send('Q')

def c_checkers_pos(b, case, title, cap):
    import scenarios
    s = b.s; scenarios.launch(s, 'CHECKERS', 'CHECKERS'); s.expect('ANY KEY TO START'); s._human(); s.m.key(' ')
    s.m.run_to_line(145); bd = [0] * 64
    setups = {'nomoves': {56: 1, 49: -1, 42: -1, 0: -1}, 'chain': {58: 1, 51: -1, 37: -1, 1: -1},
              'king': {17: 1, 10: -1, 63: -2}, 'win': {58: 1, 51: -1}, 'lose': {44: 1, 26: -1}}[case]
    for k, v in setups.items(): bd[k] = v
    s.m.set_int1d('BD%', bd); s.wait()
    if case == 'chain':
        s.send('C1-E3'); b.snap('11b Checkers', 'Jump again', 'After a capture with another capture available, you may keep jumping.')
        s.send('G5')
    elif case == 'king': s.send('B6-D8')
    elif case == 'win': s.send('C1-E3')
    elif case == 'lose': s.send('E3-D4')
    b.snap('11b Checkers', title, cap)

def c_gin(b):
    import scenarios
    s = b.s; scenarios.launch(s, 'GIN', 'GIN')
    b.snap('11c Gin rummy', 'Gin title', 'Knock rummy to 50 points.'); s.key(' ')
    b.snap('11c Gin rummy', 'Your turn', 'Draw from the stock, take the up card, knock, or quit.')
    s.send('D'); b.snap('11c Gin rummy', 'Discard', 'Pick the card to discard.')
    s.send('11'); b.snap('11c Gin rummy', "Joshua's turn", 'Joshua draws and discards.')
    s.send('Q')

def c_gin_knock(b, case, title, cap):
    s = b.s; import scenarios
    scenarios.launch(s, 'GIN', 'GIN'); s.key(' ')
    GIN = [1, 2, 3, 14, 15, 16, 27, 28, 29, 30]; FIVE = [1, 2, 3, 14, 15, 16, 27, 28, 29, 44]
    JUNK = [5, 9, 13, 18, 22, 26, 33, 37, 45, 49]; JGIN = [4, 5, 6, 17, 18, 19, 40, 41, 42, 43]
    hands = {'gin': (GIN, JUNK), 'win': (FIVE, JUNK), 'undercut': (FIVE, JGIN), 'toomuch': (JUNK, JUNK)}[case]
    s.m.set_int1d('PH%', [0] + hands[0] + [0]); s.m.set_int1d('DH%', [0] + hands[1])
    s.send('K'); b.snap('11c Gin rummy', title, cap)

def c_gin_stock(b):
    s = b.s; import scenarios
    scenarios.launch(s, 'GIN', 'GIN'); s.key(' ')
    s.m.set_real('DP', 51); s.send('D')
    if s.at_prompt('DISCARD', 2): s.send('11')
    for _ in range(4):
        if s.has('STOCK EXHAUSTED'): break
        if s.at_prompt('K = KNOCK', 3): s.send('D')
        if s.at_prompt('DISCARD', 2): s.send('11')
    b.snap('11c Gin rummy', 'Stock exhausted', 'When the stock runs out the hand is void and nobody scores.')

def c_gin_match(b):
    s = b.s; import scenarios
    scenarios.launch(s, 'GIN', 'GIN'); s.key(' ')
    s.m.set_int1d('PH%', [0, 1, 2, 3, 14, 15, 16, 27, 28, 29, 30, 0]); s.m.set_int1d('DH%', [0, 5, 9, 13, 18, 22, 26, 33, 37, 45, 49])
    s.send('K')
    for _ in range(4):
        if s.has('WIN THE MATCH') or s.has('WINS THE MATCH'): break
        if s.at_prompt('ANOTHER HAND', 2): s.send('Y'); s.key(' ') if s.at_prompt('ANY KEY', 2) else None
        if s.at_prompt('K = KNOCK', 3):
            s.m.set_int1d('PH%', [0, 1, 2, 3, 14, 15, 16, 27, 28, 29, 30, 0]); s.m.set_int1d('DH%', [0, 5, 9, 13, 18, 22, 26, 33, 37, 45, 49]); s.send('K')
    b.snap('11c Gin rummy', 'You win the match', 'First to 50 points wins; the result waits for a key before returning to the WOPR.')

def c_hearts(b):
    s = b.s; import scenarios
    scenarios.launch(s, 'HEARTS', 'HEARTS')
    b.snap('11d Hearts', 'Hearts title', 'Four players, thirteen tricks a round, lowest score wins.'); s.key(' ')
    b.snap('11d Hearts', 'Your hand', 'Pick a card by number.  You must follow suit.')
    rng = random.Random(3); shown = set(); rounds = 0
    for step in range(3000):
        if s.prog() != 'HEARTS': break
        t = scenarios.tail(s, 3)
        if 'PICK CARD' in t:
            hc = s.m.int1d('HC%')[3]
            for k in rng.sample(range(1, hc + 1), hc):
                s.send(str(k)); tt = scenarios.tail(s, 2)
                if 'MUST FOLLOW SUIT' in tt and 'follow' not in shown: shown.add('follow'); b.snap('11d Hearts', 'Must follow suit', 'Playing off-suit while holding the led suit is refused.')
                if 'NOT BROKEN' in tt and 'broken' not in shown: shown.add('broken'); b.snap('11d Hearts', 'Hearts not broken', 'You cannot lead hearts until a heart has been played.')
                if not ('MUST FOLLOW SUIT' in tt or 'NOT BROKEN' in tt): break
        elif 'ANOTHER ROUND' in t:
            rounds += 1
            if rounds == 1: b.snap('11d Hearts', 'End of round', 'Points taken this round and running totals.')
            s.send('Y')
        else:
            if ('GAME OVER' in s.text() or 'WINS' in s.text()) and 'over' not in shown:
                shown.add('over'); b.snap('11d Hearts', 'Game over', 'When someone passes 100 points, the lowest score wins.')
            s.key(' ')

def c_hearts_moon(b):
    s = b.s; import scenarios, a2
    r = scenarios.hearts_moon(s, 'hearts_moon:x')
    # re-run to snapshot the moment
def c_hearts_moon2(b):
    s = b.s; import scenarios, a2
    scenarios.launch(s, 'HEARTS', 'HEARTS'); rng = random.Random(5)
    a2._lib.emu_stop_line(310); s.key(' ')
    while s.last_status == 'WAIT':
        if s.at_prompt('PICK CARD'):
            hc = s.m.int1d('HC%')[3]
            for k in rng.sample(range(1, hc + 1), hc):
                s.send(str(k))
                if s.last_status != 'WAIT' or not ('MUST FOLLOW' in scenarios.tail(s, 2) or 'NOT BROKEN' in scenarios.tail(s, 2)): break
        else: s.key(' ')
    a2._lib.emu_stop_line(-1)
    s.m.set_int1d('TP%', [0, 0, 26, 0, 0]); s.m.run_to_line(330); s.m.run(500_000)
    b.snap('11d Hearts', 'Shooting the moon', 'Taking all 26 points instead gives 26 to every other player.')

def c_bridge(b):
    s = b.s; import scenarios
    scenarios.launch(s, 'BRIDGE', 'BRIDGE')
    b.snap('11e Bridge', 'Bridge title', 'You are South; North is your dummy and shown face up.'); s.key(' ')
    b.snap('11e Bridge', 'Contract', 'Choose a contract level from 1 to 7 (Q quits).')
    rng = random.Random(1); s.send('1'); shown = set()
    for step in range(600):
        if s.prog() != 'BRIDGE': break
        t = scenarios.tail(s, 3)
        if 'PICK CARD' in t or "PICK NORTH'S CARD" in t:
            if "NORTH'S" in t and 'dummy' not in shown: shown.add('dummy'); b.snap('11e Bridge', "Dummy's turn", "You also play North's cards.")
            hc = s.m.int1d('HC%'); n = hc[1] if "NORTH'S" in t else hc[3]
            for k in rng.sample(range(1, n + 1), n):
                s.send(str(k))
                if 'MUST FOLLOW' not in scenarios.tail(s, 2): break
        elif 'ANOTHER DEAL' in t or 'ANOTHER HAND' in t:
            txt = s.text()
            if 'CONTRACT MADE' in txt and 'made' not in shown: shown.add('made'); b.snap('11e Bridge', 'Contract made', 'North-South took enough tricks.')
            if 'DEFEATED' in txt and 'down' not in shown: shown.add('down'); b.snap('11e Bridge', 'Contract defeated', 'Short of the contract: down by the missing tricks.')
            if len(shown & {'made', 'down'}) == 2: s.send('N'); break
            s.send('Y')
        elif 'CONTRACT LEVEL' in t: s.send(rng.choice(['1', '1', '2', '7']))
        else: s.key(' ')

def c_poker(b):
    s = b.s; import scenarios
    scenarios.launch(s, 'POKER', 'POKER')
    b.snap('11f Poker', 'Five-card draw', 'Ante one chip; you and the dealer start with ten.')
    rng = random.Random(11); shown = set()
    keys = {'YOU WIN ': ('You win the pot', 'Your hand beats the dealer\'s.'), 'DEALER WINS.': ('Dealer wins', 'The dealer\'s hand is better.'),
            'SPLIT POT': ('Split pot', 'Equal hands share the pot.'), 'YOU FOLD': ('You fold', 'Folding gives the pot to the dealer.'),
            'NOT ENOUGH CHIPS': ('Not enough chips', 'A raise needs at least four chips on both sides.'), 'ALL IN': ('All in', 'A short stack calls with everything left.'),
            "YOU'RE BROKE": ('You are broke', 'Out of chips: game over.'), "DEALER'S BROKE": ('Dealer broke', 'The dealer is out of chips: you win the table.')}
    first = {'disc': False, 'bet': False}
    for step in range(6000):
        if s.prog() != 'POKER':
            break
        st = s.wait(maxsecs=1)
        t = scenarios.tail(s, 3); txt = s.text()
        for k, (ti, cap) in keys.items():
            if k in txt and k not in shown: shown.add(k); b.snap('11f Poker', ti, cap)
        if st != 'WAIT': continue
        if 'C. CALL' in t or 'NOT ENOUGH CHIPS' in t:
            if not first['bet']: first['bet'] = True; b.snap('11f Poker', 'Betting', 'Call, fold, raise or quit.')
            s.m.key(rng.choice(['C', 'R', 'R', 'F']) + '\r')
        elif 'WHICH CARDS TO DISCARD' in t:
            if not first['disc']: first['disc'] = True; b.snap('11f Poker', 'Draw', 'Type the positions of the cards to replace, or 0 to keep all.')
            s.m.key(rng.choice(['0', '13', '5', '245']) + '\r')
        elif 'ANOTHER HAND' in t:
            s.m.key(('N' if len(shown) >= len(keys) - 1 else 'Y') + '\r')
        else: s.m.key(' ')
        if s.prog() != 'POKER' and len(shown) < len(keys):
            s.to_menu() if False else None

CHAINS = []
def add(name, fn, *args, mode='white', seed=1, skip_title=True, setup=False): CHAINS.append((name, fn.__name__, args, mode, seed, skip_title, setup))
add('boot', c_boot, skip_title=False, setup=True); add('serial', c_serial, setup=True); add('logon', c_logon); add('reply', c_reply); add('badham', c_badham); add('realize', c_realize, mode='green', seed=4)
for sc in range(1, 21): add(f'map{sc:02d}', c_map, sc, seed=100 + sc)
add('maze', c_maze); add('blackjack', c_blackjack, seed=3); add('ttt', c_ttt)
add('gtw', c_gtw_intro); add('gtwnone', c_gtw_none); add('gtwout', c_gtw_outcomes, 5, seed=9)
add('chess', c_chess)
for case, title, cap in (('castle_kingside', 'Castling kingside', 'O-O (or E1G1): king and rook unmoved, path clear, not through check.'),
                         ('castle_through_check', 'Castling refused', 'Castling through an attacked square is illegal.'),
                         ('en_passant', 'En passant', 'A pawn that just moved two squares can be taken in passing.'),
                         ('promote_knight_prompt', 'Promoted to a knight', 'The new piece appears on the back rank.'),
                         ('pinned_piece_real', 'Pinned piece', 'A piece shielding your king from attack cannot move off the line.'),
                         ('check_shown', 'You give check', 'A + after your move means Joshua\'s king is in check.'),
                         ('joshua_checks_you', 'You are in check', 'CHECK! under the board when your king is attacked.'),
                         ('you_mate', 'Checkmate: you win', 'Joshua\'s king is attacked and has no escape.'),
                         ('joshua_mates', 'Checkmate: Joshua wins', 'Joshua spots a mate in one.'),
                         ('stalemate', 'Stalemate', 'No legal move and not in check: a draw.'),
                         ('fifty_moves', 'Fifty-move draw', 'Fifty moves each with no capture or pawn move.'),
                         ('insufficient', 'Not enough material', 'King and knight against king cannot force mate: a draw.')):
    add(f'chess_{case}', c_chess_pos, case, title, cap)
add('checkers', c_checkers)
for case, title, cap in (('chain', 'Double jump', 'Both pieces captured in one turn.'), ('king', 'Crowned', 'Reaching the far row makes a king; the turn ends there.'),
                         ('win', 'You win', 'Joshua has no pieces left.'), ('nomoves', 'No moves left', 'If you cannot move, Joshua wins.'),
                         ('lose', 'Joshua wins', 'Your last piece is taken.')):
    add(f'checkers_{case}', c_checkers_pos, case, title, cap)
add('gin', c_gin)
for case, title, cap in (('gin', 'Gin', 'Knocking with no deadwood scores a 20-point gin bonus.'), ('win', 'You win the hand', 'Knocking with less deadwood than Joshua.'),
                         ('undercut', 'Undercut', 'Joshua\'s deadwood is no higher than yours, so Joshua scores the bonus.'),
                         ('toomuch', 'Too much deadwood', 'You can only knock with 10 or fewer points of deadwood.')):
    add(f'gin_{case}', c_gin_knock, case, title, cap)
add('ginstock', c_gin_stock); add('ginmatch', c_gin_match)
add('hearts', c_hearts, seed=2); add('heartsmoon', c_hearts_moon2, seed=5)
add('bridge', c_bridge); add('poker', c_poker, seed=6)
add('school', c_school); add('clock', c_clock)
for g in range(1, 7): add(f'warzone{g}', c_warzone, g, seed=40 + g)

def run_chain(spec):
    global OUT, DSK
    name, fname, args, mode, seed, skip_title, setup, out, dsk = spec
    OUT, DSK = out, dsk
    try:
        s = session(seed, skip_title, setup)
        b = Board(s, name, mode)
        globals()[fname](b, *args)
        return {'chain': name, 'ok': True, 'frames': b.frames}
    except Exception as e:
        try: return {'chain': name, 'ok': False, 'error': traceback.format_exc()[-1500:], 'frames': b.frames}
        except Exception: return {'chain': name, 'ok': False, 'error': traceback.format_exc()[-1500:], 'frames': []}

if __name__ == '__main__':
    dsk, out = sys.argv[1], sys.argv[2]; only = sys.argv[3].split(',') if len(sys.argv) > 3 else None
    os.makedirs(out, exist_ok=True)
    specs = [c + (out, dsk) for c in CHAINS if not only or any(c[0].startswith(o) for o in only)]
    with mp.Pool(2, maxtasksperchild=1) as pool:
        res = pool.map(run_chain, specs, chunksize=1)
    prev = {}
    pj = os.path.join(out, 'frames.json')
    if os.path.exists(pj) and only:
        for r in json.load(open(pj)): prev[r['chain']] = r
    for r in res: prev[r['chain']] = r
    json.dump(list(prev.values()), open(pj, 'w'), indent=1)
    for r in res: print(('OK  ' if r['ok'] else 'ERR ') + r['chain'], len(r['frames']), '' if r['ok'] else r['error'].strip().splitlines()[-1][:200])
