"""Build the big-board and war-game zone pictures for WARGAMES.

All geography is Natural Earth (public domain).  Layouts, grids, region marks and labels
are original to this project.  Output per view: <NAME>.PIC, an HGR page packed with a
zero-run code (0x00 n = n zero bytes) that CLOCK.BIN's UNPACK expands to $2000, plus a
JSON of screen boxes used for launch sites and war-game units.

Usage: python3 tools/mkzones.py NE_DIR OUTDIR [previewdir]"""
import json, math, os, sys

W, H = 280, 192
BLACK, GREEN, VIOLET, WHITE, ORANGE, BLUE = 0, 1, 2, 3, 5, 6
USSR = {'RUS', 'UKR', 'BLR', 'KAZ', 'UZB', 'TKM', 'KGZ', 'TJK', 'GEO', 'ARM', 'AZE', 'MDA', 'LTU', 'LVA', 'EST'}
PACT = USSR | {'POL', 'CZE', 'SVK', 'HUN', 'ROU', 'BGR'}

class Canvas:
    def __init__(self):
        self.c = [[BLACK] * W for _ in range(H)]
    def dot(self, x, y, col, snap=False):
        x, y = int(round(x)), int(round(y))
        if snap:   # a one-dot colored line: put the dot on the column where that color shows
            if col in (GREEN, ORANGE) and x % 2 == 0: x += 1
            elif col in (VIOLET, BLUE) and x % 2 == 1: x -= 1
        if 0 <= x < W and 0 <= y < 160:
            if snap:   # a different color in the next column would show as a white pair: clear it
                for nx in (x - 1, x + 1):
                    if 0 <= nx < W and self.c[y][nx] not in (BLACK, col, WHITE): self.c[y][nx] = BLACK
            self.c[y][x] = col
    def line(self, a, b, col, thick=2, dash=0):
        (x0, y0), (x1, y1) = a, b
        n = int(max(abs(x1 - x0), abs(y1 - y0))) + 1
        for i in range(n + 1):
            if dash and (i // dash) % 2: continue
            t = i / max(n, 1); x = x0 + (x1 - x0) * t; y = y0 + (y1 - y0) * t
            if thick == 2: self.dot(x, y, col); self.dot(x + 1, y, col)
            else: self.dot(x, y, col, snap=col != WHITE)
    def poly(self, pts, col, thick=2, dash=0):
        for a, b in zip(pts, pts[1:]): self.line(a, b, col, thick, dash)
    def hgr(self):
        mem = bytearray(0x2000)
        for y in range(H):
            base = (y & 7) * 0x400 + ((y >> 3) & 7) * 0x80 + (y >> 6) * 0x28
            for bx in range(40):
                cols = self.c[y][bx * 7:bx * 7 + 7]
                hi = 1 if any(c in (ORANGE, BLUE) for c in cols) else 0
                v = 0
                for i, c in enumerate(cols):
                    x = bx * 7 + i
                    if c == WHITE: on = True
                    elif c in (GREEN, ORANGE): on = x % 2 == 1
                    elif c in (VIOLET, BLUE): on = x % 2 == 0
                    else: on = False
                    if on: v |= 1 << i
                mem[base + bx] = (v | (hi << 7)) if v else 0
        return bytes(mem[:0x1FF8])

def pack(mem):
    out = bytearray(); i = 0
    while i < len(mem):
        if mem[i] == 0:
            n = 1
            while i + n < len(mem) and mem[i + n] == 0 and n < 255: n += 1
            out += bytes([0, n]); i += n
        else:
            out.append(mem[i]); i += 1
    return bytes(out)

def unpack(data, mono=False):
    mem = bytearray(); i = 0
    while i < len(data) and len(mem) < 0x1FF8:
        if data[i] == 0: mem += bytes(data[i + 1]); i += 2
        else: mem.append(data[i]); i += 1
    return bytes(mem)

def preview(mem, path, mono=False):
    from PIL import Image
    img = Image.new('RGB', (W * 2, H * 2))
    px = img.load()
    for y in range(H):
        base = (y & 7) * 0x400 + ((y >> 3) & 7) * 0x80 + (y >> 6) * 0x28
        bits = []
        for bx in range(40):
            v = mem[base + bx] if base + bx < len(mem) else 0
            bits += [((v >> i) & 1, v >> 7) for i in range(7)]
        for x in range(W):
            on, hi = bits[x]
            if not on: col = (0, 0, 0)
            elif mono: col = (90, 255, 110)
            else:
                nb = (x > 0 and bits[x - 1][0]) or (x < W - 1 and bits[x + 1][0])
                if nb: col = (255, 255, 255)
                elif hi: col = (255, 120, 20) if x % 2 else (40, 140, 255)
                else: col = (40, 220, 40) if x % 2 else (200, 60, 255)
            span = (0, 1) if (not on or mono or col == (255, 255, 255)) else (0, 1, 2, 3)
            for dy in (0, 1):
                for dx in span:
                    if x * 2 + dx < W * 2 and (on or px[x * 2 + dx, y * 2 + dy] == (0, 0, 0)): px[x * 2 + dx, y * 2 + dy] = col
    img.save(path)

def rings(feat):
    g = feat['geometry']
    polys = [g['coordinates']] if g['type'] == 'Polygon' else g['coordinates']
    for p in polys:
        for r in p: yield r

def dp(pts, tol):
    if len(pts) < 3: return pts
    if len(pts) > 3 and math.hypot(pts[0][0] - pts[-1][0], pts[0][1] - pts[-1][1]) < 1e-6:
        h = len(pts) // 2                     # closed ring: simplify the two halves separately
        return dp(pts[:h + 1], tol)[:-1] + dp(pts[h:], tol)
    (ax, ay), (bx, by) = pts[0], pts[-1]
    dx, dy = bx - ax, by - ay; L = math.hypot(dx, dy) or 1e-9
    best, idx = -1, 0
    for i in range(1, len(pts) - 1):
        px, py = pts[i]
        d = abs(dy * px - dx * py + bx * ay - by * ax) / L
        if d > best: best, idx = d, i
    if best <= tol: return [pts[0], pts[-1]]
    return dp(pts[:idx + 1], tol)[:-1] + dp(pts[idx:], tol)

def clip_split(pts):
    """split a projected ring where it leaves the map area or jumps (antimeridian/pole)"""
    segs, cur = [], []
    for p in pts:
        if p is None or not (-20 < p[0] < W + 20 and -20 < p[1] < 180):
            if len(cur) > 1: segs.append(cur)
            cur = []; continue
        if cur and math.hypot(p[0] - cur[-1][0], p[1] - cur[-1][1]) > 60:
            if len(cur) > 1: segs.append(cur)
            cur = []
        cur.append(p)
    if len(cur) > 1: segs.append(cur)
    return segs

def draw_countries(cv, feats, proj, colour_of, tol=0.6, minpx=1.5):
    for f in feats:
        code = f['properties']['ADM0_A3']
        col = colour_of(code)
        if col is None: continue
        for r in rings(f):
            pts = [proj(lon, lat) for lon, lat in r]
            for seg in clip_split(pts):
                xs = [p[0] for p in seg]; ys = [p[1] for p in seg]
                if max(xs) - min(xs) < minpx and max(ys) - min(ys) < minpx: continue
                cv.poly(dp(seg, tol), col, thick=1)

# ---------------------------------------------------------------- projections
def miller_world():
    LT, LB = 83.7, -56.5
    m = lambda lat: 1.25 * math.log(math.tan(math.pi / 4 + 0.4 * math.radians(lat)))
    Y0, Y1 = m(LT), m(LB)
    def p(lon, lat):
        if lat < LB - 1: return None
        lat = max(min(lat, LT), LB)
        return (12 + (lon + 180) / 360 * 255, 6 + (Y0 - m(lat)) / (Y0 - Y1) * 137)
    return p

def polar(r_edge=35.0):
    cx, cy, R = 140, 80, 100
    def p(lon, lat):
        if lat < r_edge - 8: return None
        r = (90 - lat) / (90 - r_edge) * R
        a = math.radians(lon + 100)          # rotate so North America sits lower-left, USSR upper-right
        return (cx + r * math.cos(a) * 1.18, cy + r * math.sin(a))
    return p

def box(lon0, lon1, lat0, lat1, x0=8, x1=272, y0=4, y1=156):
    k = math.cos(math.radians((lat0 + lat1) / 2))
    sx = (x1 - x0) / ((lon1 - lon0) * k); sy = (y1 - y0) / (lat1 - lat0)
    s = min(sx, sy)
    w = (lon1 - lon0) * k * s; h = (lat1 - lat0) * s
    ox = x0 + ((x1 - x0) - w) / 2; oy = y0 + ((y1 - y0) - h) / 2
    def p(lon, lat):
        if lon > 180 - 1e-9 and lon0 < 0: lon -= 360
        return (ox + (lon - lon0) * k * s, oy + (lat1 - lat) * s)
    return p

# ---------------------------------------------------------------- views
import mapart as A
from shapely.geometry import shape
from shapely.ops import unary_union

# ---------------------------------------------------------------- 1983 political map
MERGE_1983 = {**{c: 'SUN' for c in USSR}, 'CZE': 'CSK', 'SVK': 'CSK', 'SVN': 'YUG', 'HRV': 'YUG', 'BIH': 'YUG',
              'SRB': 'YUG', 'MNE': 'YUG', 'MKD': 'YUG', 'KOS': 'YUG', 'ERI': 'ETH', 'SDS': 'SDN', 'SOL': 'SOM', 'CYN': 'CYP'}
# inner-German border and the North/South Yemen border, approximate (lat, lon), closed eastward / southward
GDR_CUT = [(53.96, 10.89), (53.6, 10.95), (53.37, 10.6), (53.04, 11.57), (52.85, 10.75), (52.4, 10.95), (52.0, 10.6),
           (51.65, 10.65), (51.35, 10.15), (50.95, 9.95), (50.6, 10.1), (50.35, 10.6), (50.32, 11.25), (50.4, 11.9),
           (50.32, 12.1), (49.0, 16.0), (56.0, 16.0), (56.0, 10.89)]
YMD_CUT = [(12.6, 43.9), (13.4, 44.9), (14.3, 45.5), (15.0, 45.9), (15.8, 46.5), (17.0, 47.5), (19.0, 52.0), (19.0, 56.0),
           (11.0, 56.0), (11.0, 43.9)]
PACT_1983 = {'SUN', 'POL', 'CSK', 'HUN', 'ROU', 'BGR', 'DDR'}

def era_1983(feats):
    """[(code, geometry)] with the borders of 1983."""
    from shapely.geometry import Polygon
    groups = {}
    for f in feats:
        c = f['properties']['ADM0_A3']
        groups.setdefault(MERGE_1983.get(c, c), []).append(shape(f['geometry']).buffer(0))
    out = {k: unary_union(v) for k, v in groups.items()}
    for code, east, cut in (('DEU', 'DDR', GDR_CUT), ('YEM', 'YMD', YMD_CUT)):
        if code in out:
            poly = Polygon([(lon, lat) for lat, lon in cut])
            out[east] = out[code].intersection(poly); out[code] = out[code].difference(poly)
    return list(out.items())

def draw_1983(cv, feats, pj, colour, tol=0.8, minpx=3):
    items = [(colour(code), g) for code, g in era_1983(feats)]
    for col, g in sorted([t for t in items if t[0] is not None], key=lambda t: t[0] != GREEN):   # green first, bloc on top
        if not g.is_empty: draw_geom(cv, g, pj, col, tol, minpx)

def geom_of(feats, pred):
    return unary_union([shape(f['geometry']).buffer(0) for f in feats if pred(f['properties'].get('ADM0_A3'))])

def georings(g):
    polys = [g] if g.geom_type == 'Polygon' else list(getattr(g, 'geoms', []))
    for pg in polys:
        if pg.geom_type != 'Polygon': continue
        yield list(pg.exterior.coords)
        for r in pg.interiors: yield list(r.coords)

def draw_geom(cv, g, proj, col, tol=0.8, minpx=3, wrap=False, dash=0):
    for r in georings(g):
        pts = []
        for lon, lat in r:
            if wrap and lon > 0: lon -= 360
            pts.append(proj(lon, lat))
        for seg in clip_split(pts):
            xs = [q[0] for q in seg]; ys = [q[1] for q in seg]
            if max(xs) - min(xs) < minpx and max(ys) - min(ys) < minpx: continue
            cv.poly(dp(seg, tol), col, thick=1, dash=dash)

def draw_lines(cv, g, proj, col, tol=0.6, dash=2):
    parts = [g] if g.geom_type == 'LineString' else list(getattr(g, 'geoms', []))
    for ln in parts:
        if ln.geom_type != 'LineString' or ln.length < 0.5: continue
        pts = [proj(lon, lat) for lon, lat in ln.coords]
        if None in pts: continue
        cv.poly(dp(pts, tol), col, thick=1, dash=dash)

def P(pj, ll):
    lat, lon = ll; return pj(lon, lat)

def label(cv, pj, ll, s, col, dx=5, dy=-4, sx=1.5, sy=1.2, gap=2, kind=None, kcol=None):
    x, y = P(pj, ll)
    if dx < 0: dx = dx - A.text_width(s, sx, gap)
    blank(cv, x + dx, y + dy, A.text_width(s, sx, gap), 6 * sy)
    if kind: A.sym(cv, kind, x, y, kcol or col)
    A.text(cv, x + dx, y + dy, s, col, sx=sx, sy=sy, gap=gap)

def blank(cv, x, y, w, h, pad=2):
    for yy in range(int(y) - pad, int(y + h) + pad + 1):
        for xx in range(int(x) - pad, int(x + w) + pad + 2):
            if 0 <= xx < W and 0 <= yy < 160: cv.c[yy][xx] = BLACK

def land_world(land, feats, pj, tol=1.0, minpx=3):
    cv = Canvas()
    ussr = geom_of(feats, lambda c: c in USSR); usa = geom_of(feats, lambda c: c == 'USA')
    green = unary_union([shape(f['geometry']).buffer(0) for f in land]).difference(ussr.buffer(0.3)).difference(usa.buffer(0.3))
    draw_geom(cv, green, pj, GREEN, tol, minpx)
    draw_geom(cv, ussr, pj, ORANGE, tol, minpx); draw_geom(cv, usa, pj, BLUE, tol, minpx)
    return cv

WORLD_DOTS = ['MOSCOW', 'LENINGRAD', 'KIEV', 'NOVOSIBIRSK', 'VLADIVOSTOK']
def view_world(feats, land):
    pj = miller_world(); cv = land_world([f for f in land if not f['properties'].get('featurecla', '').startswith('Antarctic')], feats, pj)
    for n, ll in list(A.CITIES_US.items())[::2] + [(k, A.CITIES_SU[k]) for k in WORLD_DOTS]:
        A.sym(cv, 'dot', *P(pj, ll), VIOLET)
    for ll in ((51.5, -0.1), (48.85, 2.35), (52.5, 13.4), (35.7, 139.7), (39.9, 116.4), (28.6, 77.2), (30.05, 31.25),
               (-23.5, -46.6), (19.4, -99.1), (-33.9, 151.2), (6.5, 3.4), (-26.2, 28.0), (31.2, 121.5), (41.0, 29.0)):
        A.sym(cv, 'dot', *P(pj, ll), VIOLET)
    return cv, pj

def view_polar(feats, land):
    pj = polar(); cv = Canvas()
    for lat in (45, 60, 75):
        cv.poly([pj(l, lat) for l in range(-180, 181, 4)], BLUE, thick=2, dash=3)
    for lon in range(-180, 180, 30):
        cv.poly([pj(lon, 36), pj(lon, 88)], BLUE, thick=2, dash=3)
    lc = land_world(land, feats, pj, tol=0.9, minpx=3)
    for y in range(160):
        for x in range(W):
            if lc.c[y][x]: cv.c[y][x] = lc.c[y][x]
    label(cv, pj, A.RADAR_N['THULE'], 'THULE', WHITE, kind='dia', kcol=WHITE)
    label(cv, pj, A.RADAR_N['CLEAR'], 'CLEAR', WHITE, kind='dia', kcol=WHITE, dx=-5)
    label(cv, pj, A.RADAR_N['FYLINGDALES'], 'FYLINGDALES', WHITE, kind='dia', kcol=WHITE, dx=-5, dy=2)
    label(cv, pj, A.RADAR_N['SHEMYA'], 'COBRA DANE', WHITE, kind='dia', kcol=WHITE, dy=2)
    return cv, pj

def conus_base(feats, states, pj, cv=None, regions=True, tol=0.7):
    cv = cv or Canvas()
    usa = geom_of(feats, lambda c: c == 'USA')
    draw_geom(cv, geom_of(feats, lambda c: c in ('CAN', 'MEX', 'CUB', 'BHS')), pj, GREEN, tol=tol + 0.2, minpx=5)
    draw_geom(cv, usa, pj, BLUE, tol=tol, minpx=5)
    if regions:
        st = {f['properties'].get('name'): shape(f['geometry']).buffer(0) for f in states if f['properties'].get('adm0_a3') == 'USA'}
        coast = usa.boundary.buffer(0.35)
        done = None
        for num, names in A.REGIONS_US.items():
            g = unary_union([st[n] for n in names if n in st])
            inner = g.boundary.difference(coast)
            if done is not None: inner = inner.difference(done.buffer(0.2))
            draw_lines(cv, inner, pj, BLUE, dash=2)
            done = inner if done is None else done.union(inner)
            c = g.representative_point(); x, y = pj(c.x, c.y)
            A.text(cv, x - 6, y - 4, str(num), BLUE, sx=1.5, sy=1.3, gap=2)
        A.text(cv, *pj(-72.5, 48.8), '22', BLUE, sx=1.5, sy=1.3, gap=2)   # NORAD region 22 lies in Canada
    for ll in A.ICBM_US.values(): A.sym(cv, 'silo', *P(pj, ll), BLUE)
    for k, ll in A.BOMBER_US.items():
        if not k.endswith(' B'): A.sym(cv, 'tri', *P(pj, ll), BLUE)
    for ll in A.INTERCEPT_US.values(): A.sym(cv, 'itri', *P(pj, ll), BLUE)
    for ll in A.COMMAND_US.values(): A.sym(cv, 'sq', *P(pj, ll), BLUE)
    for ll in A.CITIES_US.values(): A.sym(cv, 'dot', *P(pj, ll), ORANGE)
    return cv

def view_conus(feats, states):
    pj = box(-126, -66, 23.5, 50.5); cv = conus_base(feats, states, pj)
    label(cv, pj, A.CITIES_US['SEATTLE'], 'SEATTLE', WHITE, dx=6, dy=-6, sx=2, sy=1.6, gap=3)
    label(cv, pj, A.CITIES_US['LAS VEGAS'], 'LAS VEGAS', WHITE, dx=4, dy=4, sx=2, sy=1.6, gap=3)
    label(cv, pj, A.NORAD, 'NORAD', WHITE, kind='star', dx=-7, dy=-3, sx=1.3, sy=1.1, gap=2)
    return cv, pj

def view_alaska(feats, states):
    pj = box(-178, -128, 51, 72); cv = Canvas()
    for pred, col in ((lambda c: c == 'CAN', GREEN), (lambda c: c in USSR, ORANGE), (lambda c: c == 'USA', BLUE)):
        draw_geom(cv, geom_of(feats, pred), pj, col, tol=0.7, minpx=3, wrap=True)
    S = A.ALASKA_SITES
    label(cv, pj, S['ELMENDORF AFB'][1], 'ELMENDORF AFB', WHITE, kind='tri', kcol=BLUE, dx=6, dy=-12, sx=1.6, sy=1.3)
    label(cv, pj, S['ANCHORAGE'][1], 'ANCHORAGE', WHITE, kind='dot', kcol=ORANGE, dx=6, dy=3, sx=1.3, sy=1.1)
    label(cv, pj, S['GALENA'][1], 'GALENA', WHITE, kind='itri', kcol=BLUE, dx=-5, dy=-10, sx=1.3, sy=1.1)
    label(cv, pj, S['EIELSON'][1], 'EIELSON', WHITE, kind='tri', kcol=BLUE, dx=5, dy=-10, sx=1.3, sy=1.1)
    label(cv, pj, S['CLEAR'][1], 'CLEAR', WHITE, kind='dia', kcol=BLUE, dx=-5, dy=3, sx=1.3, sy=1.1)
    label(cv, pj, S['KING SALMON'][1], 'KING SALMON', WHITE, kind='itri', kcol=BLUE, dx=-5, dy=2, sx=1.3, sy=1.1)
    label(cv, pj, S['NOME'][1], 'NOME', WHITE, kind='dot', kcol=ORANGE, dx=-5, dy=2, sx=1.3, sy=1.1)
    label(cv, pj, S['ADAK'][1], 'ADAK', WHITE, kind='sq', kcol=BLUE, dx=5, dy=-8, sx=1.3, sy=1.1)
    return cv, pj

def view_region(feats, lon0, lon1, lat0, lat1, colour, labels=()):
    pj = box(lon0, lon1, lat0, lat1); cv = Canvas()
    draw_1983(cv, feats, pj, colour, tol=0.8, minpx=3)
    for name, ll, dx, dy in labels: label(cv, pj, ll, name, WHITE, kind='dot', kcol=ORANGE, dx=dx, dy=dy, sx=1.3, sy=1.1)
    return cv, pj

def title(cv, s, y=3, col=WHITE, sx=2.4, sy=2.2):
    blank(cv, (W - A.text_width(s, sx, 3)) / 2, y, A.text_width(s, sx, 3), 6 * sy)
    A.text(cv, (W - A.text_width(s, sx, 3)) / 2, y, s, col, sx=sx, sy=sy, gap=3)

# ---- recommended targets: the ten enemy cities ranked by projected destruction (the megadeaths the war scores),
# ties to the capital or command centre, then population.  WARGAMES.BAS keeps its city DATA in this same order.
RANK_SU = ['MOSCOW', 'LENINGRAD', 'KIEV', 'NOVOSIBIRSK', 'VOLGOGRAD', 'VLADIVOSTOK', 'MINSK', 'ROSTOV', 'MURMANSK', 'SEVASTOPOL']
RANK_US = ['NEW YORK', 'LOS ANGELES', 'CHICAGO', 'WASHINGTON DC', 'HOUSTON', 'DALLAS', 'PITTSBURGH', 'SEATTLE', 'DENVER', 'LAS VEGAS']

def check_rank(bas):
    """Stop the build if WARGAMES.BAS lists its cities in a different order from RANK_SU / RANK_US."""
    import re
    names = re.findall(r'"([A-Z .]+)",\d,\d', ' '.join(l for l in open(bas) if re.match(r'^74[0-5]\d DATA', l)))
    if names != RANK_SU + RANK_US: raise SystemExit(f'city order in {bas} does not match the target ranking: {names}')

# Hand-placed labels for the five primary targets on each map: (x, y) of the label's top-left, and an optional
# leader line (Kiev sits in the crowded western cluster, so its name goes out to the Black Sea on an elbow).
# check_labels() fails the build if a label overlaps a ring, another label or the legend, or sits nearer another ring.
LABELS = {'MOSCOW': (45, 92.5, None), 'LENINGRAD': (33, 79.3, None), 'NOVOSIBIRSK': (118, 84, None),
          'KIEV': (1, 141, [(19.7, 112.7), (11, 112.7), (11, 141)]), 'VOLGOGRAD': (55, 124.5, None),
          'NEW YORK': (207, 52, None), 'LOS ANGELES': (2, 106.5, None), 'CHICAGO': (103, 49, None),
          'WASHINGTON DC': (165, 84, None), 'HOUSTON': (115, 126, None)}
LSX, LSY = 1.3, 1.2

def check_labels(boxes, rings, keepout):
    """boxes: [(name, x, y, w, h, own_ring, leader)]; rings: every ring centre on the map."""
    def gap(bx, px, py): return math.hypot(max(bx[0] - px, 0, px - bx[0] - bx[2]), max(bx[1] - py, 0, py - bx[1] - bx[3]))
    for i, (s, x, y, w, h, own, lead) in enumerate(boxes):
        bx = (x, y, w, h)
        assert 1 <= x and x + w <= W - 2 and 19 <= y and y + h <= 158, f'{s}: off the map'
        for (rx, ry) in rings:
            assert not (x - 6 < rx < x + w + 6 and y - 5 < ry < y + h + 5), f'{s}: over a ring at {rx:.0f},{ry:.0f}'
        for (kx, ky, kw, kh) in keepout:
            assert not (x < kx + kw and kx < x + w and y < ky + kh and ky < y + h), f'{s}: over the legend'
        for (s2, x2, y2, w2, h2, _, _) in boxes[i + 1:]:
            assert not (x < x2 + w2 + 3 and x2 < x + w + 3 and y < y2 + h2 + 2 and y2 < y + h + 2), f'{s} overlaps {s2}'
        if not lead:
            near = min(rings, key=lambda r: gap(bx, *r))
            assert near == own, f'{s}: nearer the ring at {near[0]:.0f},{near[1]:.0f} than its own'

def target_layer(cv, pj, cities, rank, forces):
    """Ranked city rings (1-5 primary: double ring, rank and name; 6-10 secondary: plain ring), force rings, legend."""
    pts = [tuple(P(pj, cities[k])) for k in rank]; fpts = [tuple(P(pj, ll)) for ll in forces]
    lx = 200; keep = [(lx - 4, 112, W - lx + 4, 42)]
    boxes = []
    for i, k in enumerate(rank[:5]):
        x, y, lead = LABELS[k]; s = f'{i + 1} {k}'
        boxes.append((s, x, y, A.text_width(s, LSX, 2), 6 * LSY, pts[i], lead))
    try: check_labels(boxes, pts + fpts, keep)
    except AssertionError as e: raise SystemExit(f'recommended targets: {e}')
    for (s, x, y, w, h, own, lead) in boxes: blank(cv, x, y, w, h, pad=1)
    blank(cv, lx - 4, 112, W - lx + 2, 42, pad=0)
    for (s, x, y, w, h, own, lead) in boxes:
        if lead:
            for a_, b_ in zip(lead, lead[1:]): cv.line(a_, b_, WHITE)
        A.text(cv, x, y, s, WHITE, sx=LSX, sy=LSY, gap=2)
    def outer(cx, cy):
        cv.poly([(cx + 7.5 * math.cos(math.radians(a)), cy + 6.2 * math.sin(math.radians(a))) for a in range(0, 361, 30)], VIOLET, thick=1)
    for i, (cx, cy) in enumerate(pts):
        A.sym(cv, 'ring', cx, cy, VIOLET)
        if i < 5: outer(cx, cy)
    for (fx, fy) in fpts: A.sym(cv, 'ring', fx, fy, WHITE)
    A.sym(cv, 'ring', lx + 8, 118, VIOLET); outer(lx + 8, 118); A.text(cv, lx + 19, 115, 'PRIMARY', WHITE, sx=1.2, sy=1.2, gap=2)
    A.sym(cv, 'ring', lx + 8, 131, VIOLET); A.text(cv, lx + 19, 128, 'SECONDARY', WHITE, sx=1.2, sy=1.2, gap=2)
    A.sym(cv, 'ring', lx + 8, 144, WHITE); A.text(cv, lx + 19, 141, 'FORCES', WHITE, sx=1.2, sy=1.2, gap=2)

def view_tgt_su(feats):
    pj = box(20, 178, 36, 80, y0=20, y1=158); cv = Canvas()
    draw_1983(cv, feats, pj, lambda c: None if c in ('SUN', 'ATA') else GREEN, tol=1.4, minpx=6)
    ussr = geom_of(feats, lambda c: c in USSR)
    inner = unary_union([shape(f['geometry']).buffer(0).boundary for f in feats if f['properties']['ADM0_A3'] in USSR])
    draw_lines(cv, inner.difference(ussr.boundary.buffer(0.4)), pj, ORANGE, tol=1.2, dash=2)   # republics: dotted
    draw_geom(cv, ussr, pj, ORANGE, tol=1.3, minpx=5)
    for ll in list(A.ICBM_SU.values()) + list(A.BOMBER_SU.values()) + list(A.NAVAL_SU.values()):
        A.sym(cv, 'dot', *P(pj, ll), WHITE)
    title(cv, 'RECOMMENDED TARGETS')
    target_layer(cv, pj, A.CITIES_SU, RANK_SU,
                 [A.NAVAL_SU['PETROPAVLOVSK']] + [A.ICBM_SU[k] for k in ('DOMBAROVSKY', 'IRKUTSK F', 'DROVYANAYA', 'SVOBODNY')])
    return cv, pj

def view_tgt_us(feats, states):
    pj = box(-126, -66, 23.5, 50.5, y0=22, y1=150); cv = conus_base(feats, states, pj, regions=False, tol=1.3)
    title(cv, 'RECOMMENDED TARGETS')
    A.sym(cv, 'star', *P(pj, A.NORAD), WHITE)
    target_layer(cv, pj, A.CITIES_US, RANK_US, [A.ICBM_US[k] for k in ('MALMSTROM', 'MINOT', 'F.E. WARREN', 'WHITEMAN')] + [A.NORAD])
    return cv, pj

if __name__ == '__main__':
    ne, out = sys.argv[1], sys.argv[2]; prev = sys.argv[3] if len(sys.argv) > 3 else None
    c110 = json.load(open(os.path.join(ne, 'countries110.geojson')))['features']
    c50 = json.load(open(os.path.join(ne, 'countries50.geojson')))['features']
    st = json.load(open(os.path.join(ne, 'states50.geojson')))['features']
    land = json.load(open(os.path.join(ne, 'ne_110m_land.geojson')))['features']
    pact = lambda c: ORANGE if c in PACT_1983 else GREEN
    views = {
        'WORLD': view_world(c110, land),
        'POLAR': view_polar(c110, land),
        'CONUS': view_conus(c50, st),
        'ALASKA': view_alaska(c50, st),
        'EUROPE': view_region(c50, -11, 42, 36, 62, pact, (('LONDON', (51.5, -0.12), 4, -9), ('BERLIN', (52.52, 13.4), 4, -9),
                              ('MOSCOW', (55.75, 37.6), -4, 3), ('WARSAW', (52.23, 21.0), 4, 2))),
        'MIDEAST': view_region(c50, 24, 62, 12, 40, lambda c: ORANGE if c == 'SUN' else GREEN,
                               (('CAIRO', (30.05, 31.25), 4, 2), ('BAGHDAD', (33.3, 44.4), 4, -9), ('TEHRAN', (35.7, 51.4), 4, -9),
                                ('RIYADH', (24.7, 46.7), 4, 2))),
        'CENTAM': view_region(c50, -94, -76, 6, 21, lambda c: GREEN,
                              (('MANAGUA', (12.13, -86.25), 4, -9), ('SAN SALVADOR', (13.7, -89.2), -4, 3), ('PANAMA', (8.98, -79.52), -4, -9))),
    }
    check_rank(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src14', 'WARGAMES.BAS'))
    extra = {'TGTSU': view_tgt_su(c110), 'TGTUS': view_tgt_us(c110, st)}
    # launch / target boxes per view: (x, y, w, h) in HGR pixels; regions are lon/lat boxes,
    # or screen edges when the region is off this view (tracks arrive from beyond the frame)
    REG = {'US': (-122, -76, 33, 46), 'USSR': (32, 128, 48, 64), 'OCEAN': (-48, -22, 30, 50),
           'EUROPE': (-4, 30, 42, 56), 'ASIA': (102, 140, 24, 42)}
    EDGE = {'top': (40, 0, 200, 4), 'left': (0, 20, 4, 110), 'right': (270, 20, 4, 110), 'bottom': (40, 150, 200, 4)}
    OFF = {'CONUS': {'USSR': 'top', 'EUROPE': 'right', 'ASIA': 'left', 'OCEAN': (230, 60, 30, 60)},
           'ALASKA': {'US': (210, 100, 40, 40), 'USSR': (8, 12, 50, 45), 'EUROPE': 'right', 'ASIA': 'left', 'OCEAN': (40, 120, 60, 25)},
           'EUROPE': {'US': 'left', 'ASIA': 'right', 'OCEAN': (8, 40, 30, 60)},
           'MIDEAST': {'US': 'left', 'ASIA': 'right', 'OCEAN': (8, 30, 40, 30), 'EUROPE': (8, 4, 60, 20)}}
    def boxes(name, pj):
        out = []
        for r in ('US', 'USSR', 'OCEAN', 'EUROPE', 'ASIA'):
            o = OFF.get(name, {}).get(r)
            if o is not None:
                out.append(EDGE[o] if isinstance(o, str) else o); continue
            lon0, lon1, lat0, lat1 = REG[r]
            pts = [pj(lon, lat) for lon in (lon0, (lon0 + lon1) / 2, lon1) for lat in (lat0, (lat0 + lat1) / 2, lat1)]
            pts = [p for p in pts if p is not None]
            xs = [min(max(p[0], 2), 268) for p in pts]; ys = [min(max(p[1], 2), 150) for p in pts]
            x0, y0 = int(min(xs)), int(min(ys)); w, h = max(4, int(max(xs) - x0)), max(4, int(max(ys) - y0))
            if name == 'POLAR':   # shrink polar boxes to their core so tracks land on land
                x0 += w // 4; y0 += h // 4; w //= 2; h //= 2
            out.append((x0, y0, w, h))
        return out
    total = 0; meta = {}
    for name, (cv, pj) in views.items():
        meta[name] = boxes(name, pj)
        mem = cv.hgr(); pk = pack(mem); assert unpack(pk) == mem
        open(os.path.join(out, name + '.PIC'), 'wb').write(pk)
        total += len(pk)
        print(f'{name:8s} packed {len(pk):5d} bytes ({(len(pk) + 255) // 256 + 1} sectors)')
        if prev: preview(mem, os.path.join(prev, name.lower() + '.png'))
    for name, (cv, pj) in extra.items():
        mem = cv.hgr(); pk = pack(mem); assert unpack(pk) == mem
        open(os.path.join(out, name + '.PIC'), 'wb').write(pk); total += len(pk)
        print(f'{name:8s} packed {len(pk):5d} bytes ({(len(pk) + 255) // 256 + 1} sectors)')
        if prev: preview(mem, os.path.join(prev, name.lower() + '.png'))
    print('total', total)
    json.dump(meta, open(os.path.join(out, 'boxes.json'), 'w'), indent=1)
    for k, v in meta.items(): print(k, v)
