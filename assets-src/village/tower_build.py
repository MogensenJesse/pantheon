# assets-src/village/tower_build.py — the wizards' tower (three stages): a round stone tower on a stepped plinth, with an
# arched door, slit windows, a timber balcony ring with a railing, a carved band under a tall flared shingle spire crowned by
# a pale crystal, and a banner hanging from the balcony. Built from the kit's parts (cyl, log_rows, the Builder's blocks).
# exec() it into `hb` after barracks_build.py:
#   exec(open(root + '/tower_build.py').read(), hb)
#   hb['make'](out_dir, at, atlas_png, kinds=('wizard_tower',))                        # every stage and LOD
# Same conventions: metres, Blender +Z up, the door faces -Y (glTF +Z), origin at the footprint centre.
import math

WT_R0, WT_R1 = 2.55, 2.3  # stone body radius at the plinth and at the top (it narrows a little as it rises)
WT_FOOT = 0.45  # top of the plinth: the body stands here
WT_TOP = 10.2  # top of the stone body
WT_PLINTH = 3.15  # plinth radius
WT_COURSE = 0.46  # stone course height (full detail)
WT_WALL = 0.42  # wall thickness: the blocks' depth, the dark core behind the openings
WT_BALCONY, WT_BALCONY_R = 7.6, 3.2  # balcony floor height and its outer radius
WT_EAVE_Z, WT_EAVE_R, WT_APEX = 10.05, 3.3, 16.0  # the spire: eave ring, apex
WT_FLARE = 1.6  # the spire's flare: radius ∝ (1 − t)^FLARE
FRONT = -math.pi / 2  # the door's bearing (-Y)
WT_DOOR_HALF, WT_DOOR_TOP = 0.62, 2.75
# Openings (bearing, half width in metres, bottom, top): the door, slit windows up the stair, the balcony door and the
# top room's windows. Left open in the stone courses (the dark core shows through), drawn as dark panes on the far LODs.
WT_OPENINGS = (
    (FRONT, WT_DOOR_HALF, WT_FOOT, WT_DOOR_TOP),
    (FRONT + 1.3, 0.16, 2.75, 3.65), (FRONT - 1.9, 0.16, 3.65, 4.55), (FRONT + math.pi - 0.4, 0.16, 4.55, 5.5),
    (FRONT + 2.5, 0.16, 5.5, 6.4),
    (FRONT, 0.45, WT_BALCONY, 9.4),
    (FRONT + math.pi / 2, 0.34, 8.3, 9.4), (FRONT + math.pi, 0.34, 8.3, 9.4), (FRONT - math.pi / 2, 0.34, 8.3, 9.4),
)
WT_BANNER = FRONT + 0.62  # bearing of the banner hanging from the balcony rail
WT_STAGE1_TOP = 4.6  # stage 1: the body this high, in scaffolding


def wt_r(z):
    """Outer radius of the stone body at height z."""
    return WT_R0 + (WT_R1 - WT_R0) * min(1.0, max(0.0, (z - WT_FOOT) / (WT_TOP - WT_FOOT)))


def wt_at(r, a, z):
    return (r * math.cos(a), r * math.sin(a), z)


def wt_gap(a, bearing, half_angle):
    d = (a - bearing + math.pi) % math.tau - math.pi
    return abs(d) < half_angle


def wt_open(a, z0, z1, r):
    """Whether the block between z0 and z1 at bearing a falls in an opening."""
    return any(wt_gap(a, bearing, half / r + 0.04) and z0 < top - 0.05 and z1 > bot + 0.05 for bearing, half, bot, top in WT_OPENINGS)


def wt_plinth(b):
    """A low stepped stone drum the tower stands on, two steps up to the door."""
    n = (24, 16, 10)[DETAIL]
    ring = [(WT_PLINTH * math.cos(math.tau * i / n), WT_PLINTH * math.sin(math.tau * i / n)) for i in range(n)]
    if DETAIL == 0:
        b.block_ring(ring, 0.0, WT_FOOT, 0.55, 'stone', 0.8, 1.3)
        b.face([(x * 0.84, y * 0.84, WT_FOOT) for x, y in ring], 'stone_fit')
    else:
        b.prism(ring, 0.0, WT_FOOT, 'stone', top='stone_fit')
    for k, (w, z) in enumerate(((1.7, 0.15), (1.45, 0.3))):
        b.box(0.0, -WT_PLINTH - 0.32 + k * 0.28, 0.0, w, 0.5, z, 'stone')


def wt_courses(b, z0, z1, openings=True):
    """The body as separate stone blocks course by course (full detail), each course's joints between the last's; blocks in
    an opening are left out. A dark core behind the wall shows through the openings."""
    n_c = max(1, round((z1 - z0) / WT_COURSE))
    hc = (z1 - z0) / n_c
    for c in range(n_c):
        za, zb = z0 + c * hc, z0 + (c + 1) * hc
        r = wt_r(za)
        n = max(10, round(math.tau * r / 0.95))
        off = (c % 2) * 0.5
        for i in range(n):
            a0, a1 = (i + off) * math.tau / n + 0.01, (i + 1 + off) * math.tau / n - 0.01
            if openings and wt_open((a0 + a1) / 2, za, zb, r):
                continue
            ro = r + (b.rng.random() - 0.5) * 0.05
            ri = r - WT_WALL
            bot = [wt_at(ro, a0, za), wt_at(ro, a1, za), wt_at(ri, a1, za), wt_at(ri, a0, za)]
            corners = bot + [(x, y, zb - 0.012) for x, y, _ in bot]
            b.hexa([b.rough(q, 0.014) for q in corners] if b.organic else corners, 'stone', tone=b.jitter(0.12))
    core = [(math.cos(-math.tau * i / 16) * (WT_R1 - WT_WALL + 0.02), math.sin(-math.tau * i / 16) * (WT_R1 - WT_WALL + 0.02)) for i in range(16)]
    b.prism(core, z0, z1, 'dark')


def wt_shell(b, z0, z1):
    """The body as a tapered drum in bands one stone strip high (mid and far detail), the openings as dark panes on it."""
    n = 20 if DETAIL == 1 else 10
    band = 0.5 if DETAIL == 1 else (z1 - z0)
    region = 'stone' if DETAIL == 1 else 'stone_fit'
    k = max(1, round((z1 - z0) / band))
    for j in range(k):
        za, zb = z0 + (z1 - z0) * j / k, z0 + (z1 - z0) * (j + 1) / k
        ra, rb = wt_r(za), wt_r(zb)
        for i in range(n):
            a0, a1 = math.tau * i / n, math.tau * (i + 1) / n
            b.face([wt_at(ra, a0, za), wt_at(ra, a1, za), wt_at(rb, a1, zb), wt_at(rb, a0, zb)], region)
    b.face([wt_at(wt_r(z1), -math.tau * i / n, z1) for i in range(n)], 'stone_fit')
    for bearing, half, bot, top in WT_OPENINGS:
        if bot >= z1 or (DETAIL == 2 and half < 0.3):
            continue
        top = min(top, z1)
        r = wt_r(bot) + 0.03
        da = half / r
        region = 'plank' if bot <= WT_FOOT + 0.01 else 'dark'
        b.quad([wt_at(r, bearing - da, bot), wt_at(r, bearing + da, bot), wt_at(r, bearing + da, top), wt_at(r, bearing - da, top)],
               region, (math.cos(bearing), math.sin(bearing), 0))


def wt_door(b, g):
    """Plank door set back in the doorway under a curved lintel stone; a warm light in the gap above it at night."""
    r = wt_r(WT_FOOT)
    da = (WT_DOOR_HALF + 0.08) / r
    lo, hi = r - WT_WALL - 0.02, r + 0.06
    corners = [wt_at(hi, FRONT - da, WT_DOOR_TOP), wt_at(hi, FRONT + da, WT_DOOR_TOP), wt_at(lo, FRONT + da, WT_DOOR_TOP),
               wt_at(lo, FRONT - da, WT_DOOR_TOP)]
    b.hexa(corners + [(x, y, WT_DOOR_TOP + 0.38) for x, y, _ in corners], 'stone', tone=1.08)
    if DETAIL > 0:  # the far LODs draw the door as a plank pane on the wall (wt_shell)
        return
    y = -(r - WT_WALL * 0.6)
    boards = 4
    for k in range(boards):
        x0 = -WT_DOOR_HALF + 0.04 + (2 * WT_DOOR_HALF - 0.08) * k / boards
        x1 = -WT_DOOR_HALF + 0.04 + (2 * WT_DOOR_HALF - 0.08) * (k + 1) / boards
        b.box((x0 + x1) / 2, y, WT_FOOT, x1 - x0 - 0.01, 0.07, WT_DOOR_TOP - WT_FOOT - 0.05, 'plank')
    for z in (WT_FOOT + 0.45, WT_DOOR_TOP - 0.55):
        b.box(0.0, y - 0.045, z, 2 * WT_DOOR_HALF - 0.1, 0.03, 0.07, 'dark')
    b.box(0.32, y - 0.06, WT_FOOT + 1.05, 0.08, 0.04, 0.08, 'dark')  # ring handle


def wt_glow(g):
    """Warm light in the slit windows and the top room's windows (drawn additively at night)."""
    for bearing, half, bot, top in WT_OPENINGS[1:]:
        r = wt_r(bot) - WT_WALL + 0.06
        da = half * 0.8 / r
        g.quad([wt_at(r, bearing - da, bot + 0.05), wt_at(r, bearing + da, bot + 0.05), wt_at(r, bearing + da, top - 0.05),
                wt_at(r, bearing - da, top - 0.05)], 'trim', (math.cos(bearing), math.sin(bearing), 0), WARM + 0.9)


def wt_balcony(b):
    """A timber walk round the tower on braces, with posts and two rails; a gap for the balcony door."""
    z = WT_BALCONY
    n = (18, 12, 8)[DETAIL]
    ri = wt_r(z) - 0.05
    for i in range(n):
        a0, a1 = math.tau * i / n, math.tau * (i + 1) / n
        corners = [wt_at(ri, a0, z - 0.14), wt_at(WT_BALCONY_R, a0, z - 0.14), wt_at(WT_BALCONY_R, a1, z - 0.14), wt_at(ri, a1, z - 0.14)]
        b.hexa(corners + [(x, y, z) for x, y, _ in corners], 'plank', tone=b.jitter(0.08))
    if DETAIL == 2:
        return
    posts = 16 if DETAIL == 0 else 10
    rp = WT_BALCONY_R - 0.1
    for i in range(posts):
        a = math.tau * (i + 0.5) / posts
        b.beam(wt_at(rp, a, z), wt_at(rp, a, z + 1.05), 0.1, 0.1, 'beam')
        b.beam(wt_at(ri + 0.05, a, z - 1.25), wt_at(rp - 0.1, a, z - 0.16), 0.1, 0.1, 'beam')  # brace from the wall
        a1 = math.tau * (i + 1.5) / posts
        for h in ((1.0, 0.5) if DETAIL == 0 else (1.0,)):
            b.beam(wt_at(rp, a, z + h), wt_at(rp, a1, z + h), 0.08, 0.08, 'trim')


def wt_banner(b):
    """A long carved-cloth banner hanging from the rail on a cross pole, a fringe of cords below (full detail)."""
    a, r = WT_BANNER, WT_BALCONY_R + 0.06
    c = Vector(wt_at(r, a, 0.0))
    side = Vector((-math.sin(a), math.cos(a), 0.0))
    top, bot, w = WT_BALCONY + 0.95, WT_BALCONY - 2.4, 0.42
    b.beam(c - side * (w + 0.08) + UP * top, c + side * (w + 0.08) + UP * top, 0.06, 0.06, 'beam')
    out = Vector((math.cos(a), math.sin(a), 0.0))
    pts = [c - side * w + UP * top, c + side * w + UP * top, c + side * w * 0.95 + UP * (bot + 0.25), c + UP * bot,
           c - side * w * 0.95 + UP * (bot + 0.25)]
    b.extrude_profile([((p - c).dot(side), p.z) for p in pts], c + out * 0.02, side, out, 0.025, 'carve')


def wt_spire(b):
    """The flared spire in shingle courses one strip high, each course's foot standing a little proud; plank soffit under
    the eave, a carved band round the top of the wall, and a pale crystal on a short post at the apex."""
    seg = (24, 14, 8)[DETAIL]
    length = math.hypot(WT_APEX - WT_EAVE_Z, WT_EAVE_R)
    bands = max(2, round(length / 0.4)) if DETAIL < 2 else 2
    region = 'shingle_far' if DETAIL == 2 else 'shingle'

    def rim(t):
        return WT_EAVE_R * (1 - t) ** WT_FLARE, WT_EAVE_Z + (WT_APEX - WT_EAVE_Z) * t

    for k in range(bands):
        t0, t1 = k / bands, (k + 1) / bands
        (r0, z0), (r1, z1) = rim(t0), rim(t1)
        lip = 0.06 if DETAIL == 0 and k else 0.0
        shift = b.rng.random()
        for i in range(seg):
            a0, a1 = math.tau * i / seg, math.tau * (i + 1) / seg
            pts = [wt_at(r0 + lip, a0, z0 - lip * 0.4), wt_at(r0 + lip, a1, z0 - lip * 0.4), wt_at(r1, a1, z1), wt_at(r1, a0, z1)]
            if r1 < 1e-3:
                pts = pts[:3]
            f = b.face(pts, region)
            f[b.uoff] = shift
    rt = wt_r(WT_TOP)
    b.face([wt_at(WT_EAVE_R, -math.tau * i / seg, WT_EAVE_Z) for i in range(seg)], 'plank')  # soffit
    band = (24, 14, 8)[DETAIL]
    for i in range(band):
        a0, a1 = math.tau * i / band, math.tau * (i + 1) / band
        b.face([wt_at(rt + 0.06, a0, WT_TOP - 0.5), wt_at(rt + 0.06, a1, WT_TOP - 0.5), wt_at(rt + 0.06, a1, WT_EAVE_Z),
                wt_at(rt + 0.06, a0, WT_EAVE_Z)], 'carve')
    if DETAIL == 2:
        return
    cyl(b, 0.0, 0.0, WT_APEX - 0.15, 0.09, 0.55, 6, 'beam')
    c, h, w = WT_APEX + 1.05, 0.7, 0.32  # an octahedral crystal, its long axis upright
    ring = [(w * math.cos(math.tau * i / 4 + 0.4), w * math.sin(math.tau * i / 4 + 0.4), c) for i in range(4)]
    for i in range(4):
        j = (i + 1) % 4
        b.face([ring[i], ring[j], (0.0, 0.0, c + h)], 'horn', 1.1)
        b.face([ring[j], ring[i], (0.0, 0.0, c - h * 0.8)], 'horn', 1.0)


def wt_scaffold(b, top):
    """Poles round the rising tower, ledgers and planks at two lifts."""
    n = 8 if DETAIL == 0 else 6
    rp = WT_PLINTH - 0.22
    for i in range(n):
        a = math.tau * (i + 0.5) / n
        b.beam(wt_at(rp, a, WT_FOOT), wt_at(rp, a, top + 1.0), 0.11, 0.11, 'beam', bow=0.0)
        if DETAIL == 2:
            continue
        a1 = math.tau * (i + 1.5) / n
        for z in (WT_FOOT + 1.8, top - 0.3):
            b.beam(wt_at(rp, a, z), wt_at(rp, a1, z), 0.08, 0.08, 'beam', bow=0.0)
            mid = (a + a1) / 2
            b.beam(wt_at(rp - 0.42, mid - 0.18, z + 0.06), wt_at(rp - 0.42, mid + 0.18, z + 0.06), 0.5, 0.05, 'plank', bow=0.0)


def build_wizard_tower(detail=0, stage=2):
    global DETAIL
    DETAIL = detail
    b, g = HB(83), HB(5)
    wt_plinth(b)
    if stage == 0:  # the plinth and the first course, blocks waiting on it
        if DETAIL == 0:
            wt_courses(b, WT_FOOT, WT_FOOT + WT_COURSE, openings=True)
        else:
            wt_shell(b, WT_FOOT, WT_FOOT + WT_COURSE)
        if DETAIL < 2:  # blocks waiting on the floor inside the first course
            for k, (x, y) in enumerate(((-0.9, 0.6), (0.8, 0.9), (0.3, -0.7))):
                b.box(x, y, WT_FOOT, 0.7, 0.5, 0.32 if k else 0.4, 'stone')
        return b, g, WT_FOOT + WT_COURSE
    top = WT_STAGE1_TOP if stage == 1 else WT_TOP
    if DETAIL == 0:
        wt_courses(b, WT_FOOT, top)
    else:
        wt_shell(b, WT_FOOT, top)
    wt_door(b, g)
    if stage == 1:
        wt_scaffold(b, top)
        return b, g, top
    wt_balcony(b)
    wt_spire(b)
    if DETAIL < 2:
        wt_banner(b)
    if DETAIL == 0:
        wt_glow(g)
    return b, g, WT_APEX + 1.5


def _wizard_tower_meta():
    return {'footprint': [2 * WT_PLINTH, 2 * WT_PLINTH], 'door': [0.0, WT_PLINTH], 'crownY': WT_APEX + 1.6,
            'workSlots': [[-1.6, WT_PLINTH + 0.9], [1.6, WT_PLINTH + 0.9], [-WT_PLINTH - 0.9, 0.0], [WT_PLINTH + 0.9, 0.0]]}


BUILDERS.update({'wizard_tower': build_wizard_tower})
KIND_META.update({'wizard_tower': _wizard_tower_meta})
