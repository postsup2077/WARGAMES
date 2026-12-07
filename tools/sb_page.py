"""Build storyboard page data (const D) from storyboard.py's frames.json, in chain order."""
import json, sys, os, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import storyboard
out = sys.argv[1]
fr = {r['chain']: r for r in json.load(open(os.path.join(out, 'frames.json')))}
KEY = {'11b Theater war games': 'W'}
NAMES = {'1': 'Boot and setup', '1b': 'School records', '1c': 'The clock', '2': 'Logon', '3': 'Conversation', '4': 'Game menu',
         '6': "Falken's Maze", '7': 'Black Jack', '8': 'Tic-tac-toe', '9': 'Global Thermonuclear War', '10': 'War outcomes',
         'W': 'Theater war games', '11a': 'Chess', '11b': 'Checkers', '11c': 'Gin rummy', '11d': 'Hearts', '11e': 'Bridge',
         '11f': 'Poker', '12': 'Finale', '13': 'Big board scenarios'}
ORDER = ['1', '1b', '1c', '2', '3', '4', '6', '7', '8', '9', '10', 'W', '11a', '11b', '11c', '11d', '11e', '11f', '12', '13']
FIX = {'Logon prompt': 'The WOPR logon screen, as in the film. Four wrong names bring up a hint.',
       'Record updated': 'The change is written. Y looks up another student; N logs off.'}
bysec = {k: [] for k in ORDER}
for c in storyboard.CHAINS:
    r = fr.get(c[0])
    if not r: continue
    for f in r['frames']:
        sec = f['section']; k = KEY.get(sec, sec.split()[0])
        if k == '5': continue
        bysec[k].append({'s': k, 't': f['title'], 'c': FIX.get(f['title'], f['caption']), 'f': 'frames/' + f['file']})
D = {'names': NAMES, 'order': [k for k in ORDER if bysec[k]], 'frames': [x for k in ORDER for x in bysec[k]]}
json.dump(D, open(os.path.join(out, 'data.json'), 'w'))
print(len(D['frames']), 'frames', {k: len(bysec[k]) for k in ORDER})
