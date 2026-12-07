"""Map art for the WARGAMES zone pictures: an original stroke font, map symbols and site data.

The look follows the film's display style (thin stroked capitals, small symbols, dotted region
lines) but every glyph, symbol and boundary here is drawn fresh.  Sites are real, public
locations: Minuteman and Titan II missile fields, SAC bomber bases, BMEWS and other radars,
and cities.  Coordinates are (lat, lon), rounded."""

# ---------------------------------------------------------------- stroke font (4 wide, 6 tall)
_G = {
 'A': '0,6 0,2 1,0 3,0 4,2 4,6|0,3 4,3', 'B': '0,6 0,0 3,0 4,1 4,2 3,3 0,3|3,3 4,4 4,5 3,6 0,6',
 'C': '4,1 3,0 1,0 0,1 0,5 1,6 3,6 4,5', 'D': '0,0 0,6 3,6 4,5 4,1 3,0 0,0',
 'E': '4,0 0,0 0,6 4,6|0,3 3,3', 'F': '4,0 0,0 0,6|0,3 3,3',
 'G': '4,1 3,0 1,0 0,1 0,5 1,6 3,6 4,5 4,3 2,3', 'H': '0,0 0,6|4,0 4,6|0,3 4,3',
 'I': '1,0 3,0|2,0 2,6|1,6 3,6', 'J': '4,0 4,5 3,6 1,6 0,5', 'K': '0,0 0,6|4,0 0,4|1,3 4,6',
 'L': '0,0 0,6 4,6', 'M': '0,6 0,0 2,3 4,0 4,6', 'N': '0,6 0,0 4,6 4,0',
 'O': '1,0 3,0 4,1 4,5 3,6 1,6 0,5 0,1 1,0', 'P': '0,6 0,0 3,0 4,1 4,2 3,3 0,3',
 'Q': '1,0 3,0 4,1 4,5 3,6 1,6 0,5 0,1 1,0|2,4 4,6', 'R': '0,6 0,0 3,0 4,1 4,2 3,3 0,3|2,3 4,6',
 'S': '4,1 3,0 1,0 0,1 0,2 1,3 3,3 4,4 4,5 3,6 1,6 0,5', 'T': '0,0 4,0|2,0 2,6',
 'U': '0,0 0,5 1,6 3,6 4,5 4,0', 'V': '0,0 2,6 4,0', 'W': '0,0 1,6 2,3 3,6 4,0',
 'X': '0,0 4,6|4,0 0,6', 'Y': '0,0 2,3 4,0|2,3 2,6', 'Z': '0,0 4,0 0,6 4,6',
 '0': '1,0 3,0 4,1 4,5 3,6 1,6 0,5 0,1 1,0', '1': '1,1 2,0 2,6|1,6 3,6',
 '2': '0,1 1,0 3,0 4,1 4,2 0,6 4,6', '3': '0,1 1,0 3,0 4,1 4,2 3,3 4,4 4,5 3,6 1,6 0,5|1,3 3,3',
 '4': '3,6 3,0 0,4 4,4', '5': '4,0 0,0 0,3 3,3 4,4 4,5 3,6 0,6',
 '6': '4,1 3,0 1,0 0,1 0,5 1,6 3,6 4,5 4,4 3,3 0,3', '7': '0,0 4,0 1,6',
 '8': '1,0 3,0 4,1 4,2 3,3 1,3 0,2 0,1 1,0|1,3 0,4 0,5 1,6 3,6 4,5 4,4 3,3',
 '9': '4,3 1,3 0,2 0,1 1,0 3,0 4,1 4,5 3,6 1,6', '-': '1,3 3,3', '.': '2,6 2,5', '/': '0,6 4,0',
}
FONT = {k: [[tuple(map(float, p.split(','))) for p in s.split()] for s in v.split('|')] for k, v in _G.items()}

def text(cv, x, y, s, col, sx=2.0, sy=1.5, gap=3):
    """Draw s with its top-left at (x, y); returns the width in pixels."""
    cx = x
    for ch in s.upper():
        for stroke in FONT.get(ch, []):
            cv.poly([(cx + px * sx, y + py * sy) for px, py in stroke], col, thick=2)
        cx += 4 * sx + gap
    return cx - x - gap

def text_width(s, sx=2.0, gap=3): return len(s) * (4 * sx + gap) - gap

# ---------------------------------------------------------------- symbols (centred on x, y)
WHITE_ = 3

def sym(cv, kind, x, y, col):
    if kind == 'tri':      # bomber base
        cv.poly([(x - 3, y + 2), (x, y - 3), (x + 3, y + 2), (x - 3, y + 2)], col)
    elif kind == 'itri':   # interceptor base
        cv.poly([(x - 3, y - 2), (x, y + 3), (x + 3, y - 2), (x - 3, y - 2)], col)
    elif kind == 'silo':   # missile field: three tall pills
        for dx in (-4, 0, 4):
            cv.line((x + dx, y - 3), (x + dx, y + 3), col)
    elif kind == 'dia':    # radar
        cv.poly([(x, y - 3), (x + 3, y), (x, y + 3), (x - 3, y), (x, y - 3)], col)
    elif kind == 'sq':     # command post
        cv.poly([(x - 3, y - 2), (x + 3, y - 2), (x + 3, y + 2), (x - 3, y + 2), (x - 3, y - 2)], col)
    elif kind == 'star':   # NORAD
        import math
        pts = []
        for i in range(11):
            r = 5 if i % 2 == 0 else 2
            a = math.radians(-90 + i * 36)
            pts.append((x + r * math.cos(a) * 1.2, y + r * math.sin(a)))
        cv.poly(pts, col)
    elif kind == 'dot':    # city
        cv.line((x, y), (x + 1, y), col)
    elif kind in ('ring', 'sring'):   # recommended target; 'sring' is the small legend ring
        import math
        rx, ry = (5.5, 4.5) if kind == 'ring' else (3.0, 2.5)
        cv.poly([(x + rx * math.cos(math.radians(a)), y + ry * math.sin(math.radians(a))) for a in range(0, 361, 30)],
                col, thick=2 if col == WHITE_ else 1)

# ---------------------------------------------------------------- site data (lat, lon)
ICBM_US = {  # Minuteman wings and Titan II wings, early 1980s
 'MALMSTROM': (47.5, -111.2), 'MINOT': (48.4, -101.3), 'GRAND FORKS': (47.95, -97.4),
 'ELLSWORTH': (44.15, -103.1), 'F.E. WARREN': (41.15, -104.9), 'WHITEMAN': (38.7, -93.55),
 'DAVIS-MONTHAN': (32.2, -110.9), 'MCCONNELL': (37.6, -97.3), 'LITTLE ROCK': (34.9, -92.1)}
BOMBER_US = {
 'FAIRCHILD': (47.6, -117.65), 'BEALE': (39.1, -121.4), 'CASTLE': (37.4, -120.6), 'MARCH': (33.9, -117.3),
 'DYESS': (32.4, -99.85), 'CARSWELL': (32.8, -97.4), 'BARKSDALE': (32.5, -93.7), 'BLYTHEVILLE': (35.95, -89.9),
 'WURTSMITH': (44.45, -83.4), 'K.I. SAWYER': (46.35, -87.4), 'GRIFFISS': (43.2, -75.4),
 'PLATTSBURGH': (44.65, -73.5), 'PEASE': (43.1, -70.8), 'LORING': (46.95, -67.9),
 'SEYMOUR JOHNSON': (35.3, -77.95), 'MINOT B': (48.4, -101.3), 'GRAND FORKS B': (47.95, -97.4)}
INTERCEPT_US = {'MCCHORD': (47.1, -122.5), 'TYNDALL': (30.1, -85.6), 'OTIS': (41.65, -70.5),
 'KINGSLEY': (42.15, -121.7), 'ATLANTIC CITY': (39.45, -74.6), 'HOMESTEAD': (25.5, -80.4)}
COMMAND_US = {'OFFUTT': (41.1, -95.9), 'ANDREWS': (38.8, -76.9)}
NORAD = (38.74, -104.85)
CITIES_US = {'SEATTLE': (47.6, -122.3), 'SAN FRANCISCO': (37.8, -122.4), 'LOS ANGELES': (34.05, -118.25),
 'LAS VEGAS': (36.2, -115.15), 'PHOENIX': (33.45, -112.1), 'DENVER': (39.75, -105.0), 'DALLAS': (32.8, -96.8),
 'HOUSTON': (29.75, -95.35), 'CHICAGO': (41.9, -87.65), 'DETROIT': (42.35, -83.05), 'ST LOUIS': (38.6, -90.2),
 'ATLANTA': (33.75, -84.4), 'MIAMI': (25.8, -80.2), 'WASHINGTON DC': (38.9, -77.0), 'NEW YORK': (40.7, -74.0),
 'BOSTON': (42.35, -71.05), 'PITTSBURGH': (40.45, -80.0), 'MINNEAPOLIS': (44.95, -93.25)}
# NORAD regions, drawn as groups of states (an approximation of the 1983 layout)
REGIONS_US = {
 25: ['Washington', 'Oregon', 'Idaho'],
 26: ['California', 'Nevada', 'Arizona', 'Utah', 'New Mexico'],
 24: ['Montana', 'Wyoming', 'North Dakota', 'South Dakota', 'Nebraska', 'Colorado'],
 23: ['Minnesota', 'Wisconsin', 'Michigan', 'Iowa', 'Illinois', 'Indiana', 'Ohio'],
 21: ['New York', 'Pennsylvania', 'New Jersey', 'Connecticut', 'Rhode Island', 'Massachusetts', 'Vermont',
      'New Hampshire', 'Maine', 'Maryland', 'Delaware', 'West Virginia', 'District of Columbia'],
 20: ['Texas', 'Oklahoma', 'Kansas', 'Missouri', 'Arkansas', 'Louisiana', 'Mississippi', 'Alabama', 'Georgia',
      'Florida', 'South Carolina', 'North Carolina', 'Tennessee', 'Kentucky', 'Virginia'],
}

ALASKA_SITES = {  # kind, (lat, lon)
 'ELMENDORF AFB': ('tri', (61.25, -149.8)), 'GALENA': ('itri', (64.74, -156.94)),
 'KING SALMON': ('itri', (58.68, -156.65)), 'EIELSON': ('tri', (64.67, -147.1)),
 'CLEAR': ('dia', (64.3, -149.2)), 'ANCHORAGE': ('dot', (61.2, -149.9)), 'FAIRBANKS': ('dot', (64.84, -147.7)),
 'NOME': ('dot', (64.5, -165.4)), 'SHEMYA': ('dia', (52.72, 174.1)), 'ADAK': ('sq', (51.88, -176.65))}

RADAR_N = {'THULE': (76.53, -68.7), 'CLEAR': (64.3, -149.2), 'FYLINGDALES': (54.36, -0.67), 'SHEMYA': (52.72, 174.1)}

# Soviet target sites: ICBM fields, SSBN and bomber bases (public open-source locations, rounded)
ICBM_SU = {'KOZELSK': (54.0, 35.8), 'TATISHCHEVO': (51.7, 45.6), 'DOMBAROVSKY': (50.8, 59.5), 'KARTALY': (53.05, 60.6),
 'UZHUR': (55.3, 89.8), 'ALEYSK': (52.5, 82.8), 'ZHANGIZ-TOBE': (49.2, 81.2), 'IMENI GASTELLO': (48.0, 77.7),
 'PERVOMAYSK': (48.05, 30.85), 'KHMELNYTSKYI': (49.4, 27.0), 'TEYKOVO': (56.85, 40.5), 'YOSHKAR-OLA': (56.6, 47.9),
 'KOSTROMA': (57.8, 41.0), 'NOVOSIBIRSK F': (55.3, 83.0), 'KANSK': (56.2, 95.7), 'IRKUTSK F': (52.5, 104.3),
 'DROVYANAYA': (51.6, 113.0), 'SVOBODNY': (51.4, 128.1), 'YASNAYA': (50.9, 116.8), 'GLADKAYA': (58.2, 92.9),
 'YURYA': (59.0, 49.3), 'BERSHET': (57.7, 56.4), 'DERAZHNYA': (49.25, 27.45), 'NIZHNY TAGIL': (58.0, 60.0)}
NAVAL_SU = {'SEVEROMORSK': (69.07, 33.4), 'PETROPAVLOVSK': (53.02, 158.65), 'VLADIVOSTOK': (43.12, 131.9),
 'SEVASTOPOL': (44.6, 33.5), 'POLYARNY': (69.2, 33.45)}
BOMBER_SU = {'ENGELS': (51.48, 46.2), 'UKRAINKA': (51.17, 128.4), 'MOZDOK': (43.75, 44.65), 'PRILUKI': (50.6, 32.4),
 'BELAYA': (52.9, 103.6), 'SEMIPALATINSK': (50.4, 80.25), 'OLENYA': (68.15, 33.46)}
CITIES_SU = {'MOSCOW': (55.75, 37.6), 'LENINGRAD': (59.95, 30.3), 'KIEV': (50.45, 30.5), 'MINSK': (53.9, 27.55),
 'MURMANSK': (68.97, 33.08), 'VOLGOGRAD': (48.7, 44.5), 'ROSTOV': (47.23, 39.7), 'SEVASTOPOL': (44.6, 33.5),
 'NOVOSIBIRSK': (55.03, 82.9), 'VLADIVOSTOK': (43.12, 131.9)}
# Soviet military districts in the early 1980s, numbered by their headquarters
DISTRICTS_SU = [(59.9, 30.3), (56.9, 24.1), (53.9, 27.6), (55.75, 37.6), (49.8, 24.0), (50.45, 30.5), (46.5, 30.7),
 (47.2, 39.7), (41.7, 44.8), (53.2, 50.1), (56.8, 60.6), (41.3, 69.2), (43.25, 76.9), (55.0, 82.9), (52.0, 113.5),
 (48.5, 135.1)]
