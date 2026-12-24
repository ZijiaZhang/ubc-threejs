"""Windows, doors, balconies, shop fronts, awnings, signs, rails, roofs and roof plant. All sizes in metres."""
import math
import numpy as np
from shapely.geometry import LineString, MultiPolygon, Polygon, box as sbox
from shapely.ops import unary_union
from kit import *

WHITE = Skin((243, 242, 237), 'plaster'); DARK = Skin((52, 52, 54), 'metal'); STEEL = Skin((150, 153, 154), 'metal')
BLACK = Skin((38, 38, 40), 'metal'); CONCRETE = Skin((168, 165, 157), 'plaster'); GALV = Skin((158, 162, 163), 'metal')
VOID = Skin((30, 30, 31), 'plaster', dirt=0)


def lamp(B, share_dusk=.20, share_night=.16, blinds=True):
    """Which light a window has: None dark, (False, room) from dusk on, (True, room) at night only."""
    v = B.rng.random(); room = int(B.rng.integers(0, 7)); room = room if blinds else (0, 2, 3, 5)[room % 4]
    return (False, room) if v < share_dusk else (True, room) if v < share_dusk + share_night else None


def glass(B):
    """Panes without a drawn frame are not all alike either."""
    v = B.rng.random()
    return (34, 40, 44) if v < .6 else (48, 54, 58)


def i_glass(k): return k is None or k.kind in (1, 2)


def paint_of(frame): m = float(frame.rgb.mean()); return 0 if m > 185 else 2 if m > 100 else 1


def dress(B, kind, wide=False, **k):
    """What hangs in a window. In one house most windows have the same sort. kind: home, office, shop."""
    names = (0, 1, 2, 3, 4, 5, 6); w = np.array((3.2, 1.2, .9, 1.7, .9, .5, 1.3) if kind != 'office' else (6., .8, 1.4, 0, 0, 0, 1.6)); w = w / w.sum(); rng = B.rng
    if not hasattr(B, 'habit'): B.habit = int(rng.choice(names, p=w)), int(rng.choice(4, p=(.56, .20, .17, .07)))
    h = B.habit[0] if rng.random() < .35 and kind != 'office' else int(rng.choice(names, p=w)); c = B.habit[1] if rng.random() < .8 else int(rng.integers(4))
    return Dress(h, c, wide=wide, **k)


def window(W, s0, s1, y0, y1, cols=2, rows=1, frame=WHITE, depth=.11, sill=None, trim=None, lit='home', fine=False, split=.3, bars=.075, reveal=None, blind=.16, tint=None, far=True, stain=None, flat=False, head=None, low=5.2):
    """A window in the wall. rows=2 puts a smaller light on top (split: its share). The page draws rim, bars and curtains on one pane;
    below `low` the frame is built before the glass as well, a hand wide, so that it throws a shadow and moves against the glass."""
    B = W.B; kind = lit if isinstance(lit, str) else 'home'
    la = lamp(B) if lit == 'home' else lamp(B, .4, .3, False) if lit == 'shop' else lamp(B, .10, .2) if lit == 'office' else lit
    share = [1] * cols if np.isscalar(cols) else list(cols); n = len(share); xs = s0 + (s1 - s0) * np.cumsum([0] + share) / sum(share); p = paint_of(frame)
    up = [y0, y1] if rows == 1 else [y0, y1 - (y1 - y0) * split, y1] if rows == 2 else list(np.linspace(y0, y1, rows + 1))
    lights, inner = (0, 0) if n == 1 else (1, 0) if n == 2 else (0, 6 if share[0] != share[1] else 7) if n == 3 else (0, 5)
    D = dress(B, kind, lights=lights, bars=inner, paint=p, lamp=la); T = Dress(D.hangs, D.cloth, 3 if n == 1 else lights, inner, p, False, la)
    if W.plain or flat:                                         # just before an uncut wall
        W.lay(s0, s1, y0, y1, Skin((44, 50, 54), 'glass'), T); ys = up if rows == 2 and n > 1 else [y0, y1]; D = T if len(ys) == 2 else D
        for u, v in zip(ys[:-1], ys[1:]): W.pane(s0, s1, u, v, .05, None, D)
        if flat: W.quad(s0 - .03, s1 + .03, y0 - .03, y1 + .03, .02, frame)
        if sill and flat: W.block(s0 - .06, s1 + .06, y0 - .09, y0, 0, .1, sill, 'ft' if y0 < 6 else 'f')
        return
    W.hole(s0, s1, y0, y1, far=Skin((44, 50, 54), 'glass') if far else 'hole', lamp=T)
    W.reveal(s0, s1, y0, y1, depth, reveal or trim or wall_at(W, (s0 + s1) / 2, y1 + .1) or frame, 'lrt' if sill else 'lrtb'); g = bars; built = y0 < low or rows > 2 or n > 3; e = -depth + .045
    if not built:
        ys = up if rows == 2 and n > 1 else [y0, y1]
        for u, v in zip(ys[:-1], ys[1:]): W.pane(s0, s1, u, v, -depth, None, T if len(ys) == 2 else D)
    else:
        D = Dress(D.hangs, D.cloth, 0, 0, p, False, la); W.pane(s0, s1, y0, y1, -depth, None, D); Q = lambda a, b, u, v: W.quad(a, b, u, v, e, frame)
        Q(s0, s0 + g, y0, y1); Q(s1 - g, s1, y0, y1); Q(s0 + g, s1 - g, y1 - g, y1); Q(s0 + g, s1 - g, y0, y0 + g * 1.15); h = g * .42
        for x in xs[1:-1]: W.block(x - h, x + h, y0 + g * 1.15, y1 - g, -depth, e + .004, frame, 'flr' if y0 < 3 and n < 4 else 'f')
        for y in up[1:-1]: Q(s0 + g, s1 - g, y - h * .9, y + h * .9)
    if sill: W.block(s0 - .06, s1 + .06, y0 - .08, y0 + .005, -depth, .06, sill, 'fblr' if y0 > 5.5 else 'ftblr')
    if head: W.block(s0 - .1, s1 + .1, y1, y1 + .2, 0, .025, head, 'fblr' if y0 < 6 else 'f')
    if trim:
        w = .1
        W.block(s0 - w, s1 + w, y1, y1 + w * 1.25, 0, .035, trim, 'ftb')
        W.quad(s0 - w, s0, y0, y1, .03, trim); W.quad(s1, s1 + w, y0, y1, .03, trim)
        if not sill: W.block(s0 - w, s1 + w, y0 - w, y0, 0, .05, trim, 'ft')
    if stain: runs(W, s0, s1, y0 - (.08 if sill else 0))


def wall_at(W, s, y):
    """The colour of the wall at a place, None for glass and holes."""
    k = next((i[4] for i in reversed(W.items) if i[0] <= s <= i[1] and i[2] <= y <= i[3]), None); return None if k is None or isinstance(k, str) or i_glass(k) else k


def runs(W, s0, s1, y, n=None):
    """Rain has run down from the ends of a sill: dark narrow streaks that fade out."""
    rng = W.B.rng
    for i in range(n or int(rng.integers(2, 4))):
        s = (s0 - .03 if i % 2 == 0 else s1 + .03) + (.02 if i < 2 else (s1 - s0) * .5) * (1 if i % 2 == 0 else -1) * rng.random(); w = .03 + .05 * rng.random(); l = .3 + .9 * rng.random() ** 1.5; k = wall_at(W, s, y - l * .5)
        if k is None or not 0 < s - w < s + w < W.L or wall_at(W, s, y - l) is not k: continue
        t = .74 + .10 * rng.random(); W.B.face([W.at(s - w * .2, y - l, .012), W.at(s + w * .25, y - l, .012), W.at(s + w / 2, y, .012), W.at(s - w / 2, y, .012)], k, n=(W.n[0], 0, W.n[1]), where='near', tone=[1., 1., t, t])


def row(L, n, w, m0=None, m1=None):
    """n openings of width w at even distance on a wall of length L (margins m0, m1 from the ends to the first centre)."""
    p = L / n; a = p / 2 if m0 is None else m0; b = p / 2 if m1 is None else m1
    c = [L / 2] if n == 1 else np.linspace(a, L - b, n)
    return [(q - w / 2, q + w / 2) for q in c]


# ------------------------------------------------------------ rails and balconies
def rail(B, pts, y, h=1.07, kind='picket', skin=BLACK, panel=None, gap=.145, posts=True, both=False):
    """Along local points (a, b), standing on height y. kind picket, glass, bars (level rails) or solid.
    Above 9 m nobody looks down on it: no upper sides, no second line."""
    high = y > 9.; ends = len(pts)
    for z, (p, q) in enumerate(zip(pts[:-1], pts[1:])):
        p, q = np.asarray(p, float), np.asarray(q, float); L = float(np.hypot(*(q - p))); t = (q - p) / L; n = np.array([-t[1], t[0]])
        if L < .12: continue
        P = lambda s, yy, d=0.: (p[0] + t[0] * s + n[0] * d, yy, p[1] + t[1] * s + n[1] * d)
        B.beam(P(0, y + h - .025), P(L, y + h - .025), .055, .05, skin, skip='e' if both else 'eblt' if high else 'ebl')
        if kind == 'clear':                                      # clear glass in a dark frame: only the frame is there to see
            B.face([P(0, y + .09, .01), P(L, y + .09, .01), P(L, y + .125, .01), P(0, y + .125, .01)], skin, where='near', plain=True); m = max(1, round(L / 1.6))
            for i in range(m + 1):
                if ends == 4 and high and (z == 0 and i == m or z == 2 and i == 0): continue                     # the post of the front stands at the corner
                s = min(max(L * i / m, .025), L - .025); B.face([P(s - .022, y, .015), P(s + .022, y, .015), P(s + .022, y + h - .04, .015), P(s - .022, y + h - .04, .015)], skin, where='near', plain=True)
            if not high: B.face([P(0, y + h - .19, .005), P(L, y + h - .19, .005), P(L, y + h - .165, .005), P(0, y + h - .165, .005)], skin, where='near', plain=True)
        elif kind == 'glass':
            m = max(1, round(L / 1.6)); panel = panel or Skin((132, 158, 160), 'metal', dirt=.3)
            B.face([P(0, y + .09), P(L, y + .09), P(L, y + h - .05), P(0, y + h - .05)], panel, where='near')
            for i in range(m + 1 if posts is True else 0 if L < 2 else m + 1):
                s = min(max(L * i / m, .02), L - .02); B.face([P(s - .02, y, .015), P(s + .02, y, .015), P(s + .02, y + h - .05, .015), P(s - .02, y + h - .05, .015)], skin, where='near')
        elif kind == 'solid':
            B.face([P(0, y), P(L, y), P(L, y + h - .05), P(0, y + h - .05)], skin, where='near')
        else:
            B.face([P(0, y + .09, .01), P(L, y + .09, .01), P(L, y + .13, .01), P(0, y + .13, .01)], skin, where='near')
            if kind == 'bars':
                for k in range(1, 5): yy = y + .13 + (h - .2) * k / 5; B.face([P(0, yy, .01), P(L, yy, .01), P(L, yy + .025, .01), P(0, yy + .025, .01)], skin, where='near')
                m = max(1, round(L / 1.6))
            else:
                m = max(2, round(L / gap));
                for i in range(1, m):
                    s = L * i / m; B.face([P(s - .009, y + .11), P(s + .009, y + .11), P(s + .009, y + h - .04), P(s - .009, y + h - .04)], skin, where='near', plain=True)
                m = max(1, round(L / 2.2))
            if posts:
                for i in range(m + 1):
                    s = min(max(L * i / m, .025), L - .025); B.face([P(s - .025, y, .02), P(s + .025, y, .02), P(s + .025, y + h - .03, .02), P(s - .025, y + h - .03, .02)], skin, where='near', plain=True)


def balcony(W, s0, s1, y, depth, slab=Skin((205, 203, 196)), thick=.2, kind='glass', skin=DARK, panel=None, inside=0., soffit=None, gap=.145, far=True, h=1.07, sides='lr', things=True):
    """A slab with a rail before the wall. inside: how far the slab reaches back into a recess."""
    B = W.B
    W.block(s0, s1, y - thick, y, -inside, depth, slab, 'f' + sides + 'tb')
    e = .07; r = lambda s, d: tuple((W.p0 + W.t * s + W.n * d))
    path = ([r(s0 + e, 0)] if 'l' in sides else []) + [r(s0 + (e if 'l' in sides else 0), depth - e), r(s1 - (e if 'r' in sides else 0), depth - e)] + ([r(s1 - e, 0)] if 'r' in sides else [])
    rail(B, path, y, h, kind, skin, panel, gap, posts='some')
    if far and W.isfar:
        # What one sees through a rail from far away: three parts of the shaded wall and its doors, one part rail. The slab stays pale.
        behind = np.asarray((wall_at(W, (s0 + s1) / 2, y + 1.) or W.items[0][4]).rgb, float) * .60; k = dict(solid=1., clear=.12, picket=.30, bars=.30).get(kind, .5)
        c = Skin(((panel or Skin((150, 164, 166))).rgb if kind == 'glass' else skin.rgb) * k + behind * (1 - k), 'plaster'); A = W.at; W.quad(s0, s1, y - thick, y + .02, depth, slab, None, 'far')
        for u, v, z in ((y + .02, y + 1., c),):
            W.quad(s0, s1, u, v, depth, z, None, 'far')
            if depth > 1. and 'l' in sides: B.face([A(s0, u - thick, 0), A(s0, u - thick, depth), A(s0, v, depth), A(s0, v, 0)], z, where='far')
            if depth > 1. and 'r' in sides: B.face([A(s1, u - thick, depth), A(s1, u - thick, 0), A(s1, v, 0), A(s1, v, depth)], z, where='far')
    if things: clutter(W, s0, s1, y, depth)


def clutter(W, s0, s1, y, depth):
    """What people keep on balconies: a chair, a table, a plant, a bicycle under a cover, a storage box."""
    B, rng = W.B, W.B.rng; v = rng.random()
    if s1 - s0 < 1.6 or v < .5: return
    s = s0 + .45 + (s1 - s0 - .9) * rng.random(); d = depth * .45
    if v < .62:
        c = Skin([(190, 188, 180), (70, 74, 78), (150, 60, 48), (62, 96, 78)][rng.integers(4)], 'plaster')
        W.block(s - .25, s + .25, y + .38, y + .43, d - .25, d + .25, c, 'fltrb'); W.block(s - .25, s + .25, y + .43, y + .85, d - .27, d - .22, c, 'fk')
    elif v < .8:
        W.block(s - .16, s + .16, y, y + .3, d - .16, d + .16, Skin((150, 92, 66), 'plaster'), 'fltr')
        for k in range(3):
            q = rng.random(3) * .16; W.block(s - .22 + q[0], s + .12 + q[1], y + .3 + .22 * k, y + .55 + .22 * k, d - .2 + q[2], d + .12 + q[1], Skin((62 + 20 * rng.random(), 88 + 22 * rng.random(), 48), 'leaf'), 'fltrb')
    else: W.block(s - .45, s + .45, y, y + .55, .08, .5, Skin([(112, 110, 104), (80, 88, 96), (168, 160, 140)][rng.integers(3)], 'plaster'), 'fltr')


def recess(W, s0, s1, y0, y1, depth, skin, back=None, ceiling=None, floor=None, door=True, frame=WHITE, lit='home', far=None):
    """A loggia: the wall goes back by depth, with a glazed door and a window in its back."""
    B = W.B; W.hole(s0, s1, y0, y1, far=far or Skin(np.asarray((back or skin).rgb) * .42, 'plaster'))
    A = W.at
    B.face([A(s0, y0, 0), A(s0, y0, -depth), A(s0, y1, -depth), A(s0, y1, 0)], skin, where='near', tone=.92)
    B.face([A(s1, y0, -depth), A(s1, y0, 0), A(s1, y1, 0), A(s1, y1, -depth)], skin, where='near', tone=.92)
    B.face([A(s0, y1, -depth), A(s1, y1, -depth), A(s1, y1, 0), A(s0, y1, 0)], ceiling or skin, where='near', tone=.9)
    B.face([A(s0, y0, 0), A(s1, y0, 0), A(s1, y0, -depth), A(s0, y0, -depth)], floor or CONCRETE, where='near', tone=.8)
    p, q = W.p0 + W.t * s0 - W.n * depth, W.p0 + W.t * s1 - W.n * depth
    V = Wall(B, p, q, y0, y1, back or skin, far=False)
    if door:
        L = V.L; w = min(L - .3, 2.9); m = (L - w) / 2 if L < 4 else .5
        window(V, m, m + w, y0 + .04, min(y1 - .25, y0 + 2.2), cols=[1, 1] if w < 2 else [1, 1, 1], frame=frame, depth=.07, lit=lit, blind=.1)
        if L - m - w > 1.6: window(V, m + w + .4, L - .4, y0 + .9, min(y1 - .25, y0 + 2.2), cols=1, frame=frame, depth=.07, lit=lit)
    V.done(); return V


# ------------------------------------------------------------ ground floor
def door(W, s0, s1, y0, y1, skin, frame=WHITE, light=True, depth=.14, far=None, lit=None, style=None):
    """A leaf behind its casing: panels, a handle with its plate, a lock, a threshold. style: panel (six small fields), half (a pane over
    two fields), slot (a flat leaf with a narrow pane), long (two tall fields), flat."""
    style = style or (('half', 'half', 'slot')[(W.B.seed + int(s0 * 3)) % 3] if light else 'long'); N = -depth; g = .07; F = lambda a, b, u, v, d, k, t=None: W.quad(a, b, u, v, d, k, t)
    W.hole(s0, s1, y0, y1, far=far or skin); W.reveal(s0, s1, y0, y1, depth, wall_at(W, (s0 + s1) / 2, y1 + .1) or frame, 'lrt')
    a, b, t = s0 + g, s1 - g, y1 - g; w = b - a; h = t - y0; F(a, b, y0, t, N, skin)
    F(s0, a, y0, y1, N + .05, frame); F(b, s1, y0, y1, N + .05, frame); F(a, b, t, y1, N + .05, frame); W.block(s0, s1, y0 - .04, y0 + .015, N, .03, STEEL.tone(.72), 'ft')
    dark, lite_ = skin.tone(.62), skin.tone(1.05)
    def field(u0, u1, v0, v1):
        u0, u1, v0, v1 = a + w * u0, a + w * u1, y0 + h * v0, y0 + h * v1; F(u0, u1, v0, v1, N + .010, dark, [.95, .95, 1.1, 1.1]); F(u0 + .022, u1 - .022, v0 + .018, v1 - .026, N + .020, lite_)
    def pane(u0, u1, v0, v1): F(a + w * u0 - .03, a + w * u1 + .03, y0 + h * v0 - .03, y0 + h * v1 + .03, N + .010, frame if style == 'half' else dark); W.pane(a + w * u0, a + w * u1, y0 + h * v0, y0 + h * v1, N + .020, (58, 64, 66), lit)
    if style == 'panel': [field(u, u + .33, *v) for u in (.13, .54) for v in ((.09, .40), (.46, .76), (.82, .94))]
    elif style == 'half': pane(.17, .83, .52, .92); field(.13, .46, .09, .43); field(.54, .87, .09, .43)
    elif style == 'slot': pane(.62, .78, .45, .92)
    elif style == 'long': field(.14, .46, .10, .92); field(.54, .86, .10, .92)
    q = a + w * (.91 if style != 'slot' or True else .1); F(q - .022, q + .022, y0 + .95, y0 + 1.17, N + .012, STEEL.tone(.55)); W.block(q - .11, q + .012, y0 + 1.02, y0 + 1.042, N + .03, N + .055, STEEL, 'ftb')
    if style == 'panel': F(a + w * .36, a + w * .64, y0 + .92, y0 + .97, N + .012, Skin((168, 146, 98), 'metal'))        # letter slot


def shop(W, s0, s1, y0, y1, panes=3, frame=BLACK, base=.35, transom=.7, depth=.22, door_at=None, lit='shop', base_skin=None, under=None, sells=None, room=None, bar=.055, sheets=True, grid=0, outside=0):
    """A glazed bay: a low base, big panes with bars before them, a strip of small ones on top; one of the fields can be a door.
    room: the Room behind it, shared by several bays; sells: what the room of its own is; grid: small panes in the top strip.
    outside: strength of a lamp over the pavement if the room is lit."""
    B = W.B; rng = B.rng
    if lit == 'shop' and room is None: room = Room(s0 - .25, s1 + .25, y0, sells if sells is not None else int(rng.integers(0, 6)), rng.random() < .72)
    if outside and isinstance(room, Room) and room.id & 8 and room.id % 8 < 7: B.lantern(W.at((s0 + s1) / 2, y0 + 2.65, 1.1), outside)
    la = room or (lamp(B, .12, .2) if lit == 'office' else lamp(B) if lit == 'home' else None if lit == 'shop' else lit)
    W.hole(s0, s1, y0, y1, far=Skin((46, 50, 52), 'glass'), lamp=la)
    W.reveal(s0, s1, y0, y1, depth, under or frame, 'lrtb'); xs = np.linspace(s0, s1, panes + 1); d = -depth; e = d + .06; h = bar / 2; top = y1 - transom if transom else y1
    door_at = [] if door_at is None else [door_at] if np.isscalar(door_at) else list(door_at)
    for i in range(panes):
        a, b = xs[i], xs[i + 1]; c = glass(B) if not isinstance(la, Room) else (50, 54, 56); leaf = i in door_at; lo = y0 + (0 if leaf else base)
        W.pane(a, b, lo, y1, d, c, la); l, r = a + (bar if i == 0 else h), b - (bar if i == panes - 1 else h)
        if base and not leaf: W.quad(a, b, y0, lo, d + .03, base_skin or frame); W.block(l, r, lo - .02, lo + bar, d, e + .02, frame, 'ft')
        if transom: W.block(l, r, top - h, top + h, d, e, frame, 'ftb')
        if grid and transom:
            for q in np.linspace(l, r, grid + 1)[1:-1]: W.quad(q - .012, q + .012, top, y1, d + .012, frame)
            m = (top + y1) / 2; W.quad(l, r, m - .012, m + .012, d + .012, frame)
        if leaf:                                                 # a glazed leaf: stiles, a rail to push, a long handle
            f = d + .035; k = .075
            for u, v in ((l, l + k), (r - k, r)): W.quad(u, v, y0, top - h, f, frame)
            W.quad(l + k, r - k, y0, y0 + .24, f, frame); W.quad(l + k, r - k, top - h - .09, top - h, f, frame); W.quad(l + k, r - k, y0 + .98, y0 + 1.03, f, STEEL)
            q = r - k / 2 if i % 2 == 0 else l + k / 2; W.block(q - .016, q + .016, y0 + .75, y0 + 1.35, f + .03, f + .06, STEEL, 'flr')
            if sheets: card(W, l + k + .06, y0 + 1.42, f + .012, .17, .24)
        elif sheets and isinstance(la, Room) and rng.random() < .34:
            w = .22 + .22 * rng.random(); x = l + .08 + (r - l - w - .16) * rng.random(); card(W, x, lo + .55 + .6 * rng.random(), d + .012, w, w * 1.38)
    for i, x in enumerate(xs):
        if i == 0: W.block(x, x + bar, y0, y1, d, e, frame, 'fr')
        elif i == panes: W.block(x - bar, x, y0, y1, d, e, frame, 'fl')
        else: W.block(x - h, x + h, y0, y1, d, e, frame, 'flr')
    W.block(s0 + bar, s1 - bar, y1 - bar, y1, d, e, frame, 'fb'); return room


def card(W, s, y, d, w, h):
    """A sheet stuck to the pane: a coloured head and grey lines, no words that one could read."""
    v = W.B.rng.integers(6); paper = Skin([(226, 224, 214), (232, 230, 224), (222, 206, 150), (214, 220, 224), (70, 84, 104), (150, 48, 42)][v], 'plaster', dirt=0); ink_ = Skin([(168, 48, 40), (44, 66, 104), (60, 58, 54), (52, 98, 74), (214, 210, 196), (230, 220, 196)][v], 'plaster', dirt=0)
    F = lambda a, b, u, z, k, q: W.B.face([W.at(a, u, q), W.at(b, u, q), W.at(b, z, q), W.at(a, z, q)], k, n=(W.n[0], 0, W.n[1]), where='near', plain=True)
    F(s, s + w, y, y + h, paper, d); F(s + w * .1, s + w * .9, y + h * .74, y + h * .92, ink_, d + .008)
    for i in range(2): F(s + w * .14, s + w * (.86 - .2 * i), y + h * (.52 - .24 * i), y + h * (.62 - .24 * i), Skin(paper.rgb * .55 + ink_.rgb * .2, 'plaster', dirt=0), d + .008)


def awning(W, s0, s1, y, drop=.75, out=1.1, skin=Skin((150, 34, 36), 'plaster'), valance=.24, stripes=None):
    """Cloth on a frame: sewn lengths that hang through a little, a valance with a pale hem, closed sides, light through the cloth below."""
    B, A = W.B, W.at; F = lambda p, k, t=1.: B.face(p, k, where='near', tone=t); HEM = Skin(skin.rgb * .35 + 150, 'plaster', dirt=.5)
    n = max(1, round((s1 - s0) / 1.2)) if not stripes else max(2, round((s1 - s0) / .5)); x = np.linspace(s0, s1, n + 1); mid = (y - drop * .5 - .035, (out + .02) / 2)
    for i in range(n):
        k = skin if not stripes or i % 2 == 0 else stripes; a, b = x[i], x[i + 1]; q = .96 + .08 * B.rng.random()
        F([A(a, y - drop, out), A(b, y - drop, out), A(b, *mid), A(a, *mid)], k, [.9 * q] * 2 + [.98 * q] * 2); F([A(a, *mid), A(b, *mid), A(b, y, .02), A(a, y, .02)], k, [.98 * q] * 2 + [1.05 * q] * 2)
        F([A(b, y - drop - .02, out - .02), A(a, y - drop - .02, out - .02), A(a, y - .05, .02), A(b, y - .05, .02)], k, [1.05, 1.05, .8, .8])
        F([A(a, y - drop - valance + .05, out), A(b, y - drop - valance + .05, out), A(b, y - drop, out), A(a, y - drop, out)], k, .9 * q); F([A(a, y - drop - valance, out), A(b, y - drop - valance, out), A(b, y - drop - valance + .05, out), A(a, y - drop - valance + .05, out)], HEM, .95)
        F([A(b, y - drop - valance, out - .015), A(a, y - drop - valance, out - .015), A(a, y - drop, out - .015), A(b, y - drop, out - .015)], k, .85)
        if i and not stripes: F([A(a - .014, y - drop, out + .006), A(a + .014, y - drop, out + .006), A(a + .014, mid[0] + .006, mid[1]), A(a - .014, mid[0] + .006, mid[1])], k, .72); F([A(a - .014, mid[0] + .006, mid[1]), A(a + .014, mid[0] + .006, mid[1]), A(a + .014, y + .006, .02), A(a - .014, y + .006, .02)], k, .78)
    for q in (s0, s1):
        p = [A(q, *mid), A(q, y - drop, out), A(q, y - drop - valance, out), A(q, y - drop - valance * .2, .02), A(q, y, .02)]
        F(p if q == s1 else p[:1] + p[:0:-1], skin, .86)
    if W.isfar: B.face([A(s0, y - drop - valance, out), A(s1, y - drop - valance, out), A(s1, y, .02), A(s0, y, .02)], skin, where='far')


def canopy(W, s0, s1, y, out=1.4, skin=BLACK, thick=.16, rods=True, under=None):
    """A flat steel canopy, hung from rods."""
    W.block(s0, s1, y, y + thick, 0, out, skin, 'flrt'); W.B.face([W.at(s0, y, 0), W.at(s1, y, 0), W.at(s1, y, out), W.at(s0, y, out)], under or skin, where='near', tone=.9)
    if rods:
        for s in np.linspace(s0 + .3, s1 - .3, max(2, round((s1 - s0) / 2.6))): W.B.beam(W.at(s, y + thick, out - .15), W.at(s, y + thick + 1.1, .02), .035, .035, skin, skip='e')
    if W.isfar: B.face([W.at(s0, y, out), W.at(s1, y, out), W.at(s1, y + .35, .0), W.at(s0, y + .35, .0)], skin, where='far') if False else W.lay(s0, s1, y, y + .35, skin, d=.3)


PORCH = Skin((214, 206, 188), 241, dirt=0)        # lamp glass that glows at dusk and at night (outer-skins.js)


def porch_glass(W, s, y0, y1, d, w=.09):
    """The glass of a small wall lamp; every third one is out."""
    W.quad(s - w / 2, s + w / 2, y0, y1, d, PORCH if (int(abs(s) * 97) + W.B.seed) % 3 else Skin((118, 120, 116), 1))


def sconce(W, s, y, skin=BLACK, power=.22):
    """A wall lamp: a plate, a glass body of 8 x 14 cm under a small cap."""
    W.B.lantern(W.at(s, y - .1, .4), power)
    W.quad(s - .05, s + .05, y - .1, y + .1, .012, skin); W.block(s - .012, s + .012, y + .08, y + .105, .012, .14, skin, 'lrb')
    W.block(s - .04, s + .04, y - .07, y + .07, .06, .14, PORCH if W.B.rng.random() < .8 else Skin((150, 152, 146), 1), 'flrb'); W.block(s - .052, s + .052, y + .07, y + .092, .048, .152, skin, 'flrb')


def uplight(W, s, y, skin):
    """A half-round lamp on a pier that lights the wall over it."""
    p = [(s - .15, .0), (s - .09, .12), (s + .09, .12), (s + .15, .0)]; W.B.lantern(W.at(s, y + .3, .3), .14)
    for (a, d0), (b, d1) in zip(p[:-1], p[1:]): W.B.face([W.at((a + s) / 2, y - .13, d0 * .5 + .01), W.at((b + s) / 2, y - .13, d1 * .5 + .01), W.at(b, y, d1 + .01), W.at(a, y, d0 + .01)], skin, where='near')
    W.B.face([W.at(a, y - .004, d + .01) for a, d in p], PORCH, n=UP, where='near', plain=True, tri=[(0, 1, 2), (0, 2, 3)])


def pipe(W, s, y0, y1, skin=STEEL, w=.09):
    """A downpipe with a head and two straps."""
    W.block(s - w / 2, s + w / 2, y0, y1, .02, .02 + w, skin, 'flr'); W.block(s - .1, s + .1, y1 - .22, y1, 0, .2, skin, 'fltrb')
    for y in (y0 + (y1 - y0) * .3, y0 + (y1 - y0) * .7): W.quad(s - .08, s + .08, y, y + .04, .025 + w, skin)


def duct(W, s, y0, y1, w=.46, skin=GALV):
    """An air duct from a kitchen up the wall, in sections with flanges, its mouth turned away from the wall."""
    W.block(s - w / 2, s + w / 2, y0, y1, .08, .08 + w * .8, skin, 'flrtb')
    for y in np.arange(y0 + .5, y1 - .2, 1.35): W.block(s - w / 2 - .025, s + w / 2 + .025, y, y + .05, .05, .105 + w * .8, skin.tone(.8), 'flrtb')
    W.block(s - w / 2 + .03, s + w / 2 - .03, y0 - .34, y0, 0, .06 + w * .6, skin.tone(.9), 'flrb'); W.quad(s - w / 2 + .05, s + w / 2 - .05, y1 - .42, y1 - .06, .085 + w * .8, skin.tone(.3))


def bins(W, s, n, y, solid=True):
    """Wheeled containers along the wall, each with a sloping lid."""
    B = W.B; w, d, h = 1.24, .92, 1.12; A = W.at
    for i in range(n):
        c = Skin([(48, 78, 62), (46, 66, 96), (70, 74, 76), (44, 70, 58)][int(B.rng.integers(4))], 'plaster', dirt=1.6); a = s + i * (w + .16) + .05 * B.rng.random(); b = a + w; o = .22 + .1 * B.rng.random(); z = y + .14
        W.block(a, b, z, z + h, o, o + d, c, 'flr'); W.block(a - .03, b + .03, z + h - .07, z + h, o - .02, o + d + .03, c.tone(.8), 'flr')
        t = [A(a - .04, z + h, o + d + .05), A(b + .04, z + h, o + d + .05), A(b + .04, z + h + .2, o - .02), A(a - .04, z + h + .2, o - .02)]; B.face(t, c.tone(.72), where='near')
        for q, k in ((a - .04, 1), (b + .04, -1)): B.face([A(q, z + h, o - .02), A(q, z + h, o + d + .05), A(q, z + h + .2, o - .02)][::k], c.tone(.72), where='near')
        for q in (a + .1, b - .22): W.block(q, q + .12, y, y + .15, o + d - .2, o + d - .05, Skin((40, 40, 42), 'plaster', dirt=0), 'flr')
    if solid: q = [W.p0 + W.t * x + W.n * v for x, v in ((s, .1), (s + n * (w + .16), .1), (s + n * (w + .16), 1.2), (s, 1.2))]; B.solid([tuple(map(float, k)) for k in q])


def shelter(W, a, b, y, out=1.7, skin=Skin((92, 98, 100), 'metal')):
    """A flat roof over a loading door, with a lamp under it and two yellow posts before it."""
    W.block(a, b, y, y + .22, 0, out, skin, 'flrtb'); W.block(a - .03, b + .03, y + .2, y + .27, 0, out + .03, skin.tone(.8), 'flrtb')
    for s in (a + .12, b - .12): W.B.beam(W.at(s, y + .25, out - .15), W.at(s, y + 1.35, .02), .04, .04, skin, skip='e')
    g = level_at(W, (a + b) / 2)
    for s in (a + .15, b - .15): W.B.post(*(W.p0 + W.t * s + W.n * .75), g - .1, g + 1.0, .15, Skin((206, 168, 52), 'plaster'), sides=6)
    W.quad((a + b) / 2 - .3, (a + b) / 2 + .3, y - .16, y - .02, .06, (226, 200, 150, 241)) if False else W.block((a + b) / 2 - .32, (a + b) / 2 + .32, y - .07, y - .005, .5, .66, Skin((226, 222, 210), 'plaster', dirt=0), 'flrb'); W.B.lantern(W.at((a + b) / 2, y - .2, .8), .35)


def level_at(W, s): q = W.p0 + W.t * s; return float(W.B.ground(np.array([q[0]]), np.array([q[1]]))[0])


def next_word(B, words_):
    """The words of a list one after the other, so that none comes twice within a row."""
    i = getattr(B, 'said', B.seed * 3); B.said = i + 1; return words_[i % len(words_)]


def louvre(W, s0, s1, y0, y1, skin=STEEL, n=5):
    W.quad(s0, s1, y0, y1, .02, skin.tone(.45))
    for i in range(n):
        a = y0 + (y1 - y0) * i / n; b = a + (y1 - y0) / n * .55; W.B.face([W.at(s0, a, .06), W.at(s1, a, .06), W.at(s1, b, .025), W.at(s0, b, .025)], skin, where='near')


# Sign letters: centre lines on a field 7 high; one or more lines per letter, then its width
def _arc(x, y, rx, ry, a, b, n): return [(x + rx * math.cos(math.radians(t)), y + ry * math.sin(math.radians(t))) for t in np.linspace(a, b, n + 1)]


_BOW = _arc(2, 4.98, 1.5, 1.5, 12, 180, 11) + _arc(2, 2.02, 1.5, 1.5, 180, 348, 11)
_PEE = [(.5, 3.2)] + _arc(1.95, 4.84, 1.5, 1.64, -90, 90, 9) + [(.5, 6.48)]; _RING = _arc(2, 4.98, 1.5, 1.5, 0, 180, 12) + _arc(2, 2.02, 1.5, 1.5, 180, 360, 12) + [(3.5, 4.98)]
GLYPH = dict(
    A=([[(-.3, -1), (1.95, 6.9), (4.2, -1)], [(.9, 2.1), (3., 2.1)]], 3.9), B=([[(.5, 0), (.5, 7)], [(.5, 6.48)] + _arc(1.9, 5.04, 1.35, 1.44, 90, -90, 7) + [(.5, 3.6)], [(1.9, 3.6)] + _arc(1.95, 2.06, 1.5, 1.54, 90, -90, 8) + [(.5, .52)]], 3.9),
    C=([_BOW], 4.), D=([[(.5, 0), (.5, 7)], [(.5, 6.48)] + _arc(1.3, 3.5, 2.2, 2.98, 90, -90, 11) + [(.5, .52)]], 4.), E=([[(.5, 0), (.5, 7)], [(.5, 6.48), (3.3, 6.48)], [(.5, 3.6), (2.9, 3.6)], [(.5, .52), (3.3, .52)]], 3.3),
    F=([[(.5, 0), (.5, 7)], [(.5, 6.48), (3.3, 6.48)], [(.5, 3.5), (2.9, 3.5)]], 3.3), G=([_BOW + [(3.5, 3.4)], [(3.95, 3.4), (2.2, 3.4)]], 4.), H=([[(.5, 0), (.5, 7)], [(3.5, 0), (3.5, 7)], [(.5, 3.6), (3.5, 3.6)]], 4.), I=([[(.5, 0), (.5, 7)]], 1.),
    J=([[(2.7, 7)] + _arc(1.45, 1.77, 1.25, 1.25, 0, -160, 7)], 3.2), K=([[(.5, 0), (.5, 7)], [(4., 7.6), (.9, 3.2)], [(1.6, 4.1), (4.1, -.7)]], 4.), L=([[(.5, 0), (.5, 7)], [(.5, .52), (3.2, .52)]], 3.2),
    M=([[(.5, 0), (.5, 7)], [(4.5, 0), (4.5, 7)], [(.5, 7.2), (2.5, 2.2), (4.5, 7.2)]], 5.), N=([[(.5, 0), (.5, 7)], [(3.6, 0), (3.6, 7)], [(.4, 7.2), (3.7, -.2)]], 4.1), O=([_RING], 4.),
    P=([[(.5, 0), (.5, 7)], _PEE], 3.9), Q=([_RING, [(2.3, 2.), (4., -.1)]], 4.), R=([[(.5, 0), (.5, 7)], _PEE, [(2., 3.2), (3.8, -.7)]], 3.9),
    S=([_arc(1.95, 5.05, 1.42, 1.43, 15, 200, 9) + [(1.0, 3.85), (2.9, 3.2)] + _arc(1.95, 1.99, 1.47, 1.47, 20, -165, 9)], 3.9), T=([[(0, 6.48), (3.7, 6.48)], [(1.85, 0), (1.85, 7)]], 3.7),
    U=([[(.5, 7)] + _arc(2, 2.02, 1.5, 1.5, 180, 360, 11) + [(3.5, 7)]], 4.), V=([[(-.2, 8), (1.95, .1), (4.1, 8)]], 3.9), W=([[(-.1, 8), (1.35, .1), (2.8, 6.6), (4.25, .1), (5.7, 8)]], 5.6), X=([[(-.1, 7.8), (3.9, -.8)], [(3.9, 7.8), (-.1, -.8)]], 3.8),
    Y=([[(-.2, 7.8), (1.95, 3.2), (4.1, 7.8)], [(1.95, 3.4), (1.95, 0)]], 3.9), Z=([[(.2, 6.48), (3.4, 6.48), (.4, .52), (3.6, .52)]], 3.7))
GLYPH[' '] = ([], 1.6); _LETTER = {}


def letter(c):
    """Corners, triangles and width of a letter with strokes of even width."""
    if c not in _LETTER:
        lines, w = GLYPH.get(c, GLYPH[' ']); P, T = [], []
        if lines:
            shape = unary_union([LineString(q).buffer(.5, cap_style=2, join_style=2, mitre_limit=2.2) for q in lines]).intersection(sbox(-.3, 0, w + .3, 7)).simplify(.02)
            for g in constrained_delaunay_triangles(shape).geoms:
                if g.area < .012: continue
                q = list(g.exterior.coords)[:3]; q = q if Polygon(q).exterior.is_ccw else q[::-1]; T.append((len(P), len(P) + 1, len(P) + 2)); P += q
        _LETTER[c] = (P, T, w)
    return _LETTER[c]


def glow(colour, lit=True):
    """The bytes of a face lit from inside: white, red, blue, green, yellow, orange or black."""
    return (8, 0, 7 + (8 if lit else 0) + 16 * (1 + ['white', 'red', 'blue', 'green', 'yellow', 'orange', 'black'].index(colour)), 242)


def sign(W, s, y, text, h=.32, kind='letters', colour='white', back='red', lit=True, width=None, wall=.0):
    """A shop sign. letters: each letter is a lit box on the wall. box: a lit box with letters on it. board: a painted board."""
    L = word_length(text, h); w = (width or L + .5) / 2; BACK = dict(white=(224, 220, 208), red=(158, 36, 32), blue=(38, 66, 112), green=(40, 92, 66), yellow=(214, 160, 48), orange=(200, 96, 36), black=(44, 44, 46))
    if kind == 'letters':
        words(W, s, y, text, h, glow(colour, lit), d=wall + .1); words(W, s + .012, y - .014, text, h, Skin((64, 62, 58), 'plaster', dirt=0), d=wall + .03)
    else:
        k = Skin(BACK[back], 'plaster', dirt=.4); W.block(s - w, s + w, y - .1, y + h + .1, wall, wall + (.16 if kind == 'box' else .05), k.tone(.8) if kind == 'box' else k, 'lrtb' if kind == 'box' else 'flrtb'); d = wall + (.16 if kind == 'box' else .05)
        if kind == 'box': W.B.coded([W.at(s - w, y - .1, d), W.at(s + w, y - .1, d), W.at(s + w, y + h + .1, d), W.at(s - w, y + h + .1, d)], (W.n[0], 0, W.n[1]), glow(back, lit))
        words(W, s, y, text, h, glow(colour, lit) if kind == 'box' else Skin(BACK[colour], 'plaster', dirt=0), d=d + .012)


def word_length(text, h): return (sum(letter(c)[2] for c in text) + 1.05 * (len(text) - 1)) * h / 7


def words(W, s, y, text, h, skin, d=.05, center=True, box=None):
    """A plain sign word. Only words for what is sold, never a name. skin may be the bytes of a lit sign, see glow()."""
    k = h / 7; L = word_length(text, h)
    if center: s -= L / 2
    if box: W.block(s - .25, s + L + .25, y - .14, y + h + .14, 0, d - .012 if d > .03 else d, box, 'fltrb')
    for c in text:
        P, T, w = letter(c)
        if isinstance(skin, tuple) and T: W.B.coded([W.at(s + u * k, y + v * k, d) for u, v in P], (W.n[0], 0, W.n[1]), skin, T); T = ()
        for a, b, e in T: W.B.face([W.at(s + P[i][0] * k, y + P[i][1] * k, d) for i in (a, b, e)], skin, n=(W.n[0], 0, W.n[1]), where='near', plain=True)
        s += (w + 1.05) * k


def steps(W, s0, s1, y0, y1, d0=0., tread=.29, skin=CONCRETE, landing=1.3, rails=True, rail_skin=BLACK, ramp=True):
    """Steps from the ground y0 up to y1 before the wall: a landing next to the wall, then down away from it."""
    n = max(1, round((y1 - y0) / .175)); h = (y1 - y0) / n
    W.block(s0, s1, y0 - .5, y1, d0, d0 + landing, skin, 'lrt' + ('f' if n == 1 else ''), where='both' if n > 3 else 'near')
    for i in range(1, n):
        d = d0 + landing + tread * (i - 1); y = y1 - h * i
        W.block(s0, s1, y0 - .5, y, d, d + tread, skin, 'lrt'); W.quad(s0, s1, y, y + h, d, skin)
    W.quad(s0, s1, y0 - .5, y0 + h, d0 + landing + tread * (n - 1), skin)
    end = d0 + landing + tread * (n - 1)
    if rails and n > 2:
        for s in (s0 + .05, s1 - .05):
            B = W.B; B.beam(W.at(s, y1 + .92, d0 + landing), W.at(s, y0 + h + .92, end), .05, .05, rail_skin, skip='e'); B.beam(W.at(s, y1 + .92, d0 + .1), W.at(s, y1 + .92, d0 + landing), .05, .05, rail_skin, skip='e')
            for d, y in ((d0 + .1, y1), (d0 + landing, y1), (end - .1, y0 + h)): W.block(s - .02, s + .02, y, y + .9, d - .02, d + .02, rail_skin, 'flrk')
    if ramp:
        m = (s0 + s1) / 2
        W.B.ramp(W.at(m, y1, d0 + .0), W.at(m, y1, d0 + landing), (s1 - s0) / 2 - .05)
        if n > 1: W.B.ramp(W.at(m, y1, d0 + landing - .05), W.at(m, y0 + .05, end + .1), (s1 - s0) / 2 - .05)
    return end


# ------------------------------------------------------------ roofs
def mended(B, area, y, skin):
    """Two or three squares of newer felt on a flat roof."""
    if area.area < 60: return
    a0, b0, a1, b1 = area.bounds; made = 0; held = Polygon()
    for _ in range(14):
        a, b = a0 + (a1 - a0) * B.rng.random(), b0 + (b1 - b0) * B.rng.random(); w, d = .6 + 1.4 * B.rng.random(), .6 + 1.2 * B.rng.random(); q = sbox(a - w, b - d, a + w, b + d)
        if area.buffer(-.4).contains(q) and not held.intersects(q): held = held.union(q); B.sheet(q, y + .02, skin.tone(.84 if made % 2 else 1.12), where='near'); made += 1
        if made == 3: break


def flat_roof(B, poly, y, skin=Skin((150, 147, 140), 'roof'), parapet=.45, thick=.25, cope=STEEL, inner=None, cell=7., mottle=.13, face=None):
    """Membrane or gravel with stains, a parapet around it (its outer face belongs to the walls below) and a metal cap."""
    p = Polygon(poly) if not hasattr(poly, 'exterior') else poly
    if parapet:
        i = p.buffer(-thick, join_style=2)
        B.sheet(i, y, skin, cell=cell, mottle=mottle, where='near'); mended(B, i, y, skin)
        for g in ([i] if i.geom_type == 'Polygon' else i.geoms):
            r = ring(g)
            for k in range(len(r)):
                a, b = r[(k + 1) % len(r)], r[k]; B.face([(a[0], y, a[1]), (b[0], y, b[1]), (b[0], y + parapet, b[1]), (a[0], y + parapet, a[1])], inner or skin.tone(.92), where='near', tone=[.75, .75, 1, 1])
        o = p.buffer(.05, join_style=2); w = o.difference(p.buffer(-thick - .03, join_style=2)); B.sheet(w, y + parapet + .06, cope, where='near')
        for a, b in edges(o): B.face([(a[0], y + parapet - .08, a[1]), (b[0], y + parapet - .08, b[1]), (b[0], y + parapet + .06, b[1]), (a[0], y + parapet + .06, a[1])], cope, where='near')
        B.sheet(p, y + parapet, skin, where='far')
    else:
        B.sheet(p, y, skin, cell=cell, mottle=mottle, where='near'); B.sheet(p, y, skin, where='far')


def eave(B, poly, y, out=1., thick=.3, skin=WHITE, soffit=None, top=None, far=True, cell=0, drop=0., mottle=.1):
    """A flat roof slab that reaches over the walls: fascia, underside, top. drop: the edge hangs lower than the wall line."""
    p = Polygon(poly) if not hasattr(poly, 'exterior') else poly
    o = p.buffer(out, join_style=2)
    B.sheet(o.difference(p.buffer(-.02, join_style=2)), y, soffit or skin, up=False, where='both' if far and out > .8 else 'near')
    for a, b in edges(o):
        B.face([(a[0], y, a[1]), (b[0], y, b[1]), (b[0], y + thick, b[1]), (a[0], y + thick, a[1])], skin, where='near')
        if far: B.face([(a[0], y, a[1]), (b[0], y, b[1]), (b[0], y + thick, b[1]), (a[0], y + thick, a[1])], skin, where='far')
    B.sheet(o, y + thick, top or skin, cell=cell, mottle=mottle if cell else 0, where='near'); (mended(B, o, y + thick, top) if top is not None else None)
    if far: B.sheet(o, y + thick, top or skin, where='far')
    return o


def slopes(rects, pitch, y):
    """Hipped roofs over overlapping rectangles (a0, b0, a1, b1[, ends]) -> pieces (polygon, plane) of their upper hull.
    ends: 'h' hip or 'g' gable per end of the long axis, 'hh' by default. plane = (nx, ny, c): height = y + nx a + ny b + c."""
    P = []
    for i, r in enumerate(rects):
        a0, b0, a1, b1 = r[:4]; ends = r[4] if len(r) > 4 else 'hh'; long_a = (a1 - a0) >= (b1 - b0); s = pitch if len(r) < 6 else r[5]; lift = r[6] if len(r) > 6 else 0.
        pl = [(s, 0, -s * a0 + lift), (-s, 0, s * a1 + lift), (0, s, -s * b0 + lift), (0, -s, s * b1 + lift)]
        k = [0, 1] if long_a else [2, 3]
        for q, e in zip(k, ends):
            if e == 'g': pl[q] = None
        P.append((sbox(a0, b0, a1, b1), pl))
    def below(p, q, region):      # part of region where plane p <= plane q
        a, b, c = q[0] - p[0], q[1] - p[1], q[2] - p[2]; L = math.hypot(a, b)
        if L < 1e-9: return region if c >= -1e-9 else Polygon()
        f = -c / L; n = np.array([a, b]) / L; t = np.array([-n[1], n[0]]); R = 400.
        h = Polygon([n * f - t * R, n * f + t * R, n * (f + R) + t * R, n * (f + R) - t * R]); return region.intersection(h)
    out = []
    for i, (area, pl) in enumerate(P):
        for k, p in enumerate(pl):
            if p is None: continue
            reg = area
            for m, q in enumerate(pl):
                if q is not None and m != k: reg = below(p, q, reg)
            for j, (area2, pl2) in enumerate(P):
                if j == i or reg.is_empty: continue
                over = reg.intersection(area2)                # where the other roof is higher (or equal and earlier in the list)
                for q in pl2:
                    if q is not None and not over.is_empty: over = below((p[0], p[1], p[2] + (1e-6 if j > i else -1e-6)), q, over)
                if not over.is_empty: reg = reg.difference(over.buffer(1e-7))
            for g in ([reg] if reg.geom_type == 'Polygon' else getattr(reg, 'geoms', [])):
                if g.geom_type == 'Polygon' and g.area > .02: out.append((g.simplify(1e-4), p))
    return out


def pitched(B, rects, pitch, y, skin, fascia=WHITE, soffit=None, walls=None, thick=.2, gutter=None, ridge=True, cell=0, old=.10, far=True, caps=None):
    """Roof over rectangles (eaves lines): slopes, fascia board, gutter, soffit to the walls and caps on ridges and hips."""
    pieces = slopes(rects, pitch, y); area = unary_union([sbox(*r[:4]) for r in rects])
    seen = {}
    for g, p in pieces:
        n = np.array([-p[0], 1, -p[1]]); n /= np.linalg.norm(n)
        f = lambda a, b, p=p: y + p[0] * a + p[1] * b + p[2]
        north = B.turn(np.array([n]))[0][2]                       # the north side stays damp
        base = skin.tone(1 - (.07 if north < -.15 else 0))
        for where in ('near', 'far') if far else ('near',):
            pts, tri = triangulate(g.segmentize(4.5) if where == 'near' and cell else g)
            a, b = pts[:, 0], pts[:, 1]; h = f(a, b)
            tone = 1 + old * noise(a, h, b, 4.7, B.seed + 3) + old * .8 * noise(a, h * 3, b, 1.9, B.seed + 4) + .05 * np.clip((h - y) / 3, 0, 1)
            B.face(np.stack([a, h, b], 1), base, n=n, tri=tri[:, ::-1], tone=tone, where=where, plain=True)
        steep = math.hypot(p[0], p[1])
        if skin.kind != 2 and (skin.kind, skin.look) != (14, 3) and g.area > 34 and steep > .05:        # where somebody has mended it
            up = np.array(p[:2]) / steep; al = np.array([-up[1], up[0]]); a0, b0, a1, b1 = g.bounds; made = 0; want = 1 + (g.area > 120); held = Polygon()
            for _ in range(9):
                q = np.array([a0 + (a1 - a0) * B.rng.random(), b0 + (b1 - b0) * B.rng.random()]); w, h = .7 + 1.1 * B.rng.random(), .45 + .7 * B.rng.random()
                R = [q + al * w * i + up * h * j for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
                if not g.buffer(-.3).contains(Polygon(R)) or held.intersects(Polygon(R)): continue
                held = held.union(Polygon(R).buffer(.2))
                F = [(v[0], f(*v) + .02, v[1]) for v in R]; F = F if np.cross(np.subtract(F[1], F[0]), np.subtract(F[2], F[0]))[1] > 0 else F[::-1]; B.face(F, base.tone(.84 if B.rng.random() < .6 else 1.14), where='near', plain=True); made += 1
                if made == want: break
        c = list(g.exterior.coords)
        for u, v in zip(c[:-1], c[1:]):
            key = tuple(sorted([(round(u[0], 2), round(u[1], 2)), (round(v[0], 2), round(v[1], 2))])); seen.setdefault(key, []).append((u, v, p, f))
    if ridge:
        cap = caps or skin.tone(.88)
        for key, q in seen.items():
            if len(q) != 2 or math.dist(*key) < .4: continue
            (u, v, p, f), (_, _, p2, _) = q
            mid = (np.array(u) + v) / 2; d = np.array([p[0] - p2[0], p[1] - p2[1]]); L = np.hypot(*d)
            if L < 1e-6: continue
            t = d / L * .3; inside = min(p[0] * (mid + t)[0] + p[1] * (mid + t)[1] + p[2], p2[0] * (mid + t)[0] + p2[1] * (mid + t)[1] + p2[2])
            lo = min(p[0] * (mid - t)[0] + p[1] * (mid - t)[1] + p[2], p2[0] * (mid - t)[0] + p2[1] * (mid - t)[1] + p2[2]); top = p[0] * mid[0] + p[1] * mid[1] + p[2]
            if inside > top + 1e-4 and lo > top + 1e-4:                                       # a valley: leaves and damp keep it dark
                e = np.array(v) - np.array(u); e = e / np.hypot(*e); m = np.array([-e[1], e[0]]) * .2; hi = lambda w: y + max(p[0] * w[0] + p[1] * w[1] + p[2], p2[0] * w[0] + p2[1] * w[1] + p2[2])
                for s in (1, -1):
                    U, V = np.array(u) + m * s, np.array(v) + m * s; k = [(u[0], f(*u) + .02, u[1]), (v[0], f(*v) + .02, v[1]), (V[0], hi(V) + .02, V[1]), (U[0], hi(U) + .02, U[1])]; k = k if np.cross(np.subtract(k[1], k[0]), np.subtract(k[2], k[0]))[1] > 0 else k[::-1]; B.face(k, skin.tone(.66), where='near', plain=True)
                continue
            if not (inside < top - 1e-4 and lo < top - 1e-4): continue                        # a seam
            e = np.array(v) - np.array(u); e = e / np.hypot(*e); m = np.array([-e[1], e[0]]) * .14
            for s in (1, -1):
                U, V = np.array(u) + m * s, np.array(v) + m * s; h = lambda w: y + min(p[0] * w[0] + p[1] * w[1] + p[2], p2[0] * w[0] + p2[1] * w[1] + p2[2])
                a, b, c, d2 = (u[0], f(*u) + .045, u[1]), (v[0], f(*v) + .045, v[1]), (V[0], h(V) + .02, V[1]), (U[0], h(U) + .02, U[1])
                quad = [a, b, c, d2]; nn = np.cross(np.subtract(b, a), np.subtract(c, a)); B.face(quad if nn[1] > 0 else quad[::-1], cap, where='near', plain=True)
    gables = [r for r in rects if len(r) > 4 and 'g' in r[4]]
    for g in ([area] if area.geom_type == 'Polygon' else area.geoms):
        for a, b in edges(g):
            mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2); gab = False
            for r in gables:
                a0, b0, a1, b1 = r[:4]; la = (a1 - a0) >= (b1 - b0)
                if la and ((abs(mid[0] - a0) < .02 and r[4][0] == 'g') or (abs(mid[0] - a1) < .02 and r[4][1] == 'g')) and b0 < mid[1] < b1: gab = True
                if not la and ((abs(mid[1] - b0) < .02 and r[4][0] == 'g') or (abs(mid[1] - b1) < .02 and r[4][1] == 'g')) and a0 < mid[0] < a1: gab = True
            if gab: continue
            F = [(a[0], y - thick, a[1]), (b[0], y - thick, b[1]), (b[0], y, b[1]), (a[0], y, a[1])]
            B.face(F, fascia, where='both' if far else 'near')
            if gutter:
                d = np.subtract(b, a) / math.dist(a, b); m = np.array([-d[1], d[0]]) * .11; A, C = np.array(a) + m, np.array(b) + m
                B.face([(A[0], y - .13, A[1]), (C[0], y - .13, C[1]), (C[0], y + .01, C[1]), (A[0], y + .01, A[1])], gutter, where='near'); B.face([(a[0], y - .13, a[1]), (b[0], y - .13, b[1]), (C[0], y - .13, C[1]), (A[0], y - .13, A[1])], gutter, where='near')
        if walls is not None:
            w = walls if hasattr(walls, 'exterior') else Polygon(walls); B.sheet(g.difference(w.buffer(-.03, join_style=2)), y - thick, soffit or fascia, up=False, where='near')
    return pieces


def gable_ends(B, rects, pitch, y, skin, fascia=WHITE, inset=.45, thick=.2, side=None):
    """The wall triangles of gabled wings, set back from the edge of the roof, and the bargeboards."""
    for r in rects:
        if len(r) < 5 or 'g' not in r[4]: continue
        a0, b0, a1, b1 = r[:4]; la = (a1 - a0) >= (b1 - b0); s = r[5] if len(r) > 5 else pitch; lift = r[6] if len(r) > 6 else 0.
        w = (b1 - b0 if la else a1 - a0) / 2; h = w * s; Y = y + lift; i = inset
        for e, g in enumerate(r[4]):
            if g != 'g': continue
            if la: x = (a0 if e == 0 else a1); q = x + (i if e == 0 else -i); m = (b0 + b1) / 2; P = lambda v, yy, q: (q, yy, m + v); sg = 1 if e == 0 else -1
            else: x = (b0 if e == 0 else b1); q = x + (i if e == 0 else -i); m = (a0 + a1) / 2; P = lambda v, yy, q: (m + v, yy, q); sg = -1 if e == 0 else 1
            j = inset if side is None else side; v = w - j; hh = v * s; base = Y + j * s
            tri = [P(-sg * v, base - thick, q), P(sg * v, base - thick, q), P(sg * v, base, q), P(0, base + hh, q), P(-sg * v, base, q)]
            tri = tri if _out(tri, x - q, la) else tri[::-1]; B.face(tri, skin)
            for k in (1, -1):
                f = [P(k * w, Y - thick, x), P(0, Y + h - thick * .4, x), P(0, Y + h + .02, x), P(k * w, Y + .02, x)]; f = f if _out(f, x - q, la) else f[::-1]; B.face(f, fascia, where='near')
                u = [P(k * w, Y - .03, x), P(0, Y + h - .03, x), P(0, Y + h - .03, q), P(k * w, Y - .03, q)]
                nn = np.cross(np.subtract(u[1], u[0]), np.subtract(u[2], u[0])); B.face(u if nn[1] < 0 else u[::-1], fascia, where='near')


def _out(p, d, la):
    p = np.asarray(p, float); n = np.cross(p[1] - p[0], p[2] - p[0]); return (n[0] if la else n[2]) * d > 0


def plant(B, a0, a1, b0, b1, y, h, skin=Skin((176, 176, 172), 'metal'), louvres=True, cap=None, far=True):
    """A plant room or a big unit: walls with a louvred field, a cap that sticks out a little."""
    B.box(a0, a1, y, y + h, b0, b1, skin, skip='bt', where='both' if far else 'near')
    k = cap or skin.tone(.9); e = .08
    B.box(a0 - e, a1 + e, y + h, y + h + .1, b0 - e, b1 + e, k, skip='', where='near')
    if far: B.sheet(sbox(a0, b0, a1, b1), y + h, k, where='far')
    if louvres:
        for p, q in (((a0, b1), (a1, b1)), ((a1, b0), (a0, b0))):
            W = Wall(B, p, q, y, y + h, skin, far=False, near=False); L = W.L
            louvre(W, L * .15, L * .55, y + h * .35, y + h * .85, skin.tone(.8), n=max(3, int(h * 2)))
        W = Wall(B, (a1, b1), (a1, b0), y, y + h, skin, far=False, near=False)
        if W.L > 2 and h > 2.1: W.block(W.L / 2 - .45, W.L / 2 + .45, y + .1, y + 2.1, 0, .04, skin.tone(.6), 'flrt')


def unit(B, a, b, y, size=(1.6, .9, 1.1), skin=GALV):
    """A rooftop air unit on feet with a round fan on top."""
    w, d, h = size; B.box(a - w / 2, a + w / 2, y + .15, y + .15 + h, b - d / 2, b + d / 2, skin, where='near'); B.box(a - w / 2 + .1, a + w / 2 - .1, y, y + .15, b - d / 2 + .1, b + d / 2 - .1, skin.tone(.5), skip='tb', where='near')
    r = min(w, d) * .36; t = np.arange(8) * math.pi / 4; B.face([(a + r * math.cos(q), y + .17 + h, b - r * math.sin(q)) for q in t], BLACK, n=UP, where='near')


def vents(B, spots, y, skin=GALV):
    """Small things on a roof: goosenecks, soil pipes, a hatch."""
    for i, (a, b) in enumerate(spots):
        v = (i * 7 + B.seed) % 5
        if v < 2: B.post(a, b, y, y + .55, .13, skin, sides=6)
        elif v < 4: B.box(a - .22, a + .22, y, y + .4, b - .22, b + .22, skin, skip='b', where='near'); B.box(a - .3, a + .3, y + .46, y + .52, b - .3, b + .3, skin, where='near')
        else: B.box(a - .5, a + .5, y, y + .35, b - .45, b + .45, skin.tone(.85), skip='b', where='near')


def spread(B, poly, n, margin=1.5):
    """n places on a roof, away from its edge."""
    p = (Polygon(poly) if not hasattr(poly, 'exterior') else poly).buffer(-margin); out = []
    if p.is_empty: return out
    x0, z0, x1, z1 = p.bounds
    from shapely.geometry import Point as Pt
    for _ in range(n * 30):
        q = (x0 + (x1 - x0) * B.rng.random(), z0 + (z1 - z0) * B.rng.random())
        if p.contains(Pt(q)) and all(math.dist(q, k) > 1.6 for k in out): out.append(q)
        if len(out) == n: break
    return out
