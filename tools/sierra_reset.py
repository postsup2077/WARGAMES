"""Press Ctrl-Reset in every place and check the machine comes back to a usable state.
Usage: A2MODEL=iie python3 tools/sierra_reset.py DISK"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import play, sierra, a2
def after_reset(s, label):
    v = [s.m.peek(0x3F2 + i) for i in range(3)]    # a real Ctrl-Reset keeps RAM: put back the power-up byte the core clears
    for a in range(0x400, 0x800): a2._lib.emu_poke_main(a, 0xA0)   # blank the text page so only freshly drawn text counts
    a2._lib.emu_reset(); a2._lib.emu_poke_main(0x3F4, v[2]); s.m.clear_err()
    print(f'   vector {v[1]:02x}{v[0]:02x} power-up byte {v[2]:02x} (valid would be {v[1] ^ 0xA5:02x})', end='')
    idle = 0
    for i in range(1000):           # up to ~200 emulated seconds
        s.m.run(200_000); t = s.m.screen()
        if 'SELECT DISPLAY MODE' in t: return 'reboots to setup'
        if 'STAFF PASSWORD' in t: return 'reboots to the school logon'
        idle = idle + 1 if (s.m.direct_mode() and t.rstrip().endswith(']')) else 0
        if idle > 60: return 'DROPPED TO ] PROMPT'   # sat at ] for 12 seconds (DOS shows ] for a moment while booting)
    return 'NO RECOVERY: ' + repr(s.m.screen()[-160:])
def main():
    dsk = sys.argv[1]; fails = 0
    places = [('title', None), ('menu', 'menu'), ('warzone', 'warzone'), ('chess', 'chess'), ('gin', 'gin'), ('maze', 'maze'), ('blackjack', 'blackjack')]
    for label, entry in places:
        s = play.Session(dsk, seed=5, setup=entry is None); s.deadline = None
        if entry is None: s.expect('SELECT DISPLAY MODE')
        else: s.to_menu(); sierra.ENTRY[entry](s)
        r = after_reset(s, label); bad = not r.startswith('reboots')
        fails += bad; print(('FAIL' if bad else 'ok  '), f'{label:10s}', r, flush=True)
    # GTW: reset during the countdown, inside TARGETS, and on the war map
    for label, upto in [('gtw-side', 'side'), ('targets', 'targets'), ('gtw-turn', 'turn')]:
        s = play.Session(dsk, seed=5); s.deadline = None; s.to_menu(); s.send('GLOBAL THERMONUCLEAR WAR'); s.send('N')
        if upto != 'side':
            s.send('1')
            if upto == 'turn': s.key(' '); s.send('1'); s.send('1'); s.send(''); s.key(' ')
        r = after_reset(s, label); bad = not r.startswith('reboots')
        fails += bad; print(('FAIL' if bad else 'ok  '), f'{label:10s}', s.prog(), r, flush=True)
    print('reset:', fails, 'failures')
main()
