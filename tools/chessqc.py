"""Play CHESS against python-chess as referee. Every Joshua move must be legal and the
emulator board must match the reference board after every ply; end-of-game claims must match."""
import sys, os, random, json, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import chess, play, scenarios

PCS = {1: 'p', 2: 'n', 3: 'b', 4: 'r', 5: 'q', 6: 'k'}
def emu_board(s):
    bd = s.m.int1d('BD%'); out = {}
    for r in range(8):
        for c in range(8):
            v = bd[21 + r * 10 + c]
            if v: out[chess.square(c, 7 - r)] = (PCS[abs(v)].upper() if v > 0 else PCS[abs(v)])
    return out
def ref_map(b): return {sq: p.symbol() for sq, p in b.piece_map().items()}
def sq_name(sq): return chess.square_name(sq).upper()

def game(s, rng, log, maxply=160, illegal_rate=0.25):
    b = chess.Board(); think = []; result = None; notes = []
    while True:
        if not s.at_prompt('YOUR MOVE', 3):
            t = s.text()
            for key, val in (('CHECKMATE.  JOSHUA WINS', 'mate_black'), ('CHECKMATE.  YOU WIN', 'mate_white'), ('STALEMATE', 'stalemate'),
                             ('50 MOVES, NO CAPTURE', 'fifty'), ('NOT ENOUGH MATERIAL', 'material')):
                if key in t: result = val
            break
        if emu_board(s) != ref_map(b): return {'fail': 'board mismatch before white move', 'fen': b.fen()}
        if b.is_game_over(claim_draw=False) and not b.is_repetition(5):
            return {'fail': f'program asks for a move but game is over: {b.result()} {b.fen()}'}
        if len(b.move_stack) >= maxply: s.send('Q'); result = 'quit'; break
        legal = list(b.legal_moves)
        if rng.random() < illegal_rate:
            for _ in range(40):
                f, t2 = rng.randrange(64), rng.randrange(64)
                mv = chess.Move(f, t2)
                if f != t2 and mv not in legal and chess.Move(f, t2, promotion=chess.QUEEN) not in legal:
                    s.send(sq_name(f) + sq_name(t2))
                    tl = scenarios.tail(s, 3)
                    if not any(k in tl for k in ('ILLEGAL', 'EMPTY SQUARE', 'NOT YOUR PIECE')):
                        return {'fail': f'illegal move {sq_name(f)}{sq_name(t2)} accepted? tail={tl!r}', 'fen': b.fen()}
                    if emu_board(s) != ref_map(b): return {'fail': 'board changed after illegal move', 'fen': b.fen()}
                    break
        mv = rng.choice(legal)
        if b.is_castling(mv) and rng.random() < 0.5: txt = 'O-O' if chess.square_file(mv.to_square) == 6 else 'O-O-O'
        else: txt = sq_name(mv.from_square) + sq_name(mv.to_square)
        ask = False
        if mv.promotion:
            if rng.random() < 0.5: txt += chess.piece_symbol(mv.promotion).upper()
            else: ask = True
        t0 = s.secs(); s.send(txt)
        if ask:
            if not s.has('PROMOTE TO'): return {'fail': 'no promotion prompt', 'fen': b.fen()}
            s.key(chess.piece_symbol(mv.promotion).upper())
        b.push(mv); notes.append(txt)
        if s.at_prompt('YOUR MOVE', 3) or s.at_prompt('ANOTHER GAME', 2):
            pass
        cur = emu_board(s)
        if cur == ref_map(b):   # Joshua has not moved: game must be over
            if not b.is_game_over(claim_draw=True) and b.halfmove_clock < 100 and not s.at_prompt('ANOTHER GAME', 2):
                return {'fail': 'Joshua did not move but game not over', 'fen': b.fen()}
            continue
        found = None
        for jm in b.legal_moves:
            b.push(jm)
            if ref_map(b) == cur: found = jm
            b.pop()
            if found: break
        if not found: return {'fail': 'Joshua made an illegal move or board corrupted', 'fen': b.fen(), 'emu': {chess.square_name(k): v for k, v in cur.items()}}
        b.push(found); notes.append(found.uci())
        if s.at_prompt('YOUR MOVE', 3): think.append(round(s.secs() - t0, 1))
    # verify end claim
    exp = None
    if b.is_checkmate(): exp = 'mate_black' if b.turn == chess.WHITE else 'mate_white'
    elif b.is_stalemate(): exp = 'stalemate'
    elif b.halfmove_clock >= 100: exp = 'fifty'
    elif b.is_insufficient_material(): exp = 'material'
    ok = (result == exp) or (result == 'quit' and exp is None) or (result == 'material' and exp is None and False)
    if result == 'material' and exp != 'material':
        # program uses K vs K / K+minor vs K: python-chess agrees on those
        ok = False
    if not ok: return {'fail': f'end claim {result} but reference says {exp}', 'fen': b.fen()}
    return {'ok': True, 'result': result, 'plies': len(b.move_stack), 'think': think, 'moves': ' '.join(notes)}

def run(dsk, seed, games=3):
    rng = random.Random(seed)
    s = play.Session(dsk, seed=seed)
    scenarios.launch(s, 'CHESS', 'CHESS'); s.expect('ANY KEY TO START'); s.key(' ')
    out = []
    for g in range(games):
        r = game(s, rng, None); out.append(r)
        if 'fail' in r: break
        if s.at_prompt('ANOTHER GAME', 2): s.send('Y' if g < games - 1 else 'N')
        else: break
    return out

if __name__ == '__main__':
    print(json.dumps(run(sys.argv[1], int(sys.argv[2]), int(sys.argv[3]) if len(sys.argv) > 3 else 2)))
