# assets-src/village/lumber_camp_build.py — the woodcutters' camp (lumber outpost, three stages) and two carried bundles
# (a tied log bundle and a wheat sheaf), built from the parts of house_build.py and village_extra_build.py: log_x, cyl,
# beams, a turf roof_plane, rope tubes and straw blades. exec() it into `hb` after village_extra_build.py:
#   exec(open(root + '/lumber_camp_build.py').read(), hb)
#   hb['make'](out_dir, at, atlas_png, kinds=('lumber_camp',))                         # every stage and LOD
#   hb['make_pieces'](out_dir, at, atlas_png, kinds=('log_bundle', 'wheat_sheaf'))     # single LOD
# Same conventions: metres, Blender +Z up, the open front faces -Y (glTF +Z), origin at the footprint centre; the bundles'
# origin is the centre of their underside (they are carried at real size).
import math

LC_HX, LC_HY = 2.5, 3.0  # footprint 5 x 6 m, like the workshop
LC_YF, LC_YB = 0.55, 2.75  # front and back post lines of the log store (the s1 lean-to frame)
LC_EF, LC_EB = 2.4, 1.65  # tops of the front and back posts: the roof falls to the back
LC_BAYS = (-1.1, 1.1)  # centres of the two bays between the posts
LC_BLOCK = (-1.3, -1.7)  # chopping block
LC_HORSE = (1.1, -1.3)  # saw-horse (the log on it runs along x)
LC_R = 0.135  # log radius in the store


def lc_sides():
    return 8 if DETAIL == 0 else 6 if DETAIL == 1 else 5


def log_rows(b, cx, cy, length, r, counts, z0=0.0, drop=0.0):
    """Logs along x stacked in rows on z0, each row centred on cy and nested in the one under it (counts per row, bottom
    first); `drop` = chance that a log of the top row is missing."""
    for row, count in enumerate(counts):
        z = z0 + r + row * r * math.sqrt(3)
        for k in range(count):
            if row == len(counts) - 1 and row and b.rng.random() < drop:
                continue
            y = cy + (k - (count - 1) / 2) * 2 * r
            j = (b.rng.random() - 0.5) * 0.14
            log_x(b, cx - length / 2 + j, cx + length / 2 + j * 0.6 + (b.rng.random() - 0.5) * 0.08, y, z,
                  r * (1 + (b.rng.random() - 0.5) * 0.12), n=lc_sides())


def store_stack(b, cx, counts, drop=0.0):
    """One bay of the log store on its sleepers; the far LOD keeps only the stack's block."""
    z0 = 0.12
    if DETAIL == 2:
        h = 2 * LC_R + (len(counts) - 1) * LC_R * math.sqrt(3)
        b.box(cx, (LC_YF + LC_YB) / 2, z0, 1.9, 2 * LC_R * max(counts), h, 'plank')
        return
    log_rows(b, cx, (LC_YF + LC_YB) / 2, 1.9, LC_R, counts, z0, drop)


def store_frame(b):
    """Lean-to frame: three tall front posts, three short back posts, top plates, five rafters, knee braces, end rails and
    the sleepers the logs lie on. Returns the height of the rafter tops over the front plate and the roof's fall per metre."""
    for x in (-2.2, 0.0, 2.2):
        b.beam((x, LC_YF, 0.0), (x, LC_YF, LC_EF), 0.2, 0.2, 'beam')
        b.beam((x, LC_YB, 0.0), (x, LC_YB, LC_EB), 0.2, 0.2, 'beam')
    for y, z in ((LC_YF, LC_EF), (LC_YB, LC_EB)):
        b.beam((-2.45, y, z + 0.09), (2.45, y, z + 0.09), 0.2, 0.18, 'beam')
    fall = (LC_EF - LC_EB) / (LC_YB - LC_YF)
    zr = LC_EF + 0.18 + 0.07  # rafter centre over the front plate
    for x in (-2.35, -1.15, 0.0, 1.15, 2.35):
        b.beam((x, LC_YF - 0.4, zr + 0.4 * fall), (x, LC_YB + 0.4, zr - (LC_YB - LC_YF + 0.4) * fall), 0.12, 0.14, 'beam')
    for cx in LC_BAYS:
        for dx in (-0.55, 0.55):
            b.beam((cx + dx, LC_YF + 0.05, 0.06), (cx + dx, LC_YB - 0.05, 0.06), 0.14, 0.12, 'beam', bow=0.0)  # flat on the ground
    if DETAIL < 2:
        for x, sx in ((-2.2, 1), (0.0, -1), (0.0, 1), (2.2, -1)):
            b.beam((x, LC_YF, LC_EF - 0.75), (x + sx * 0.6, LC_YF, LC_EF - 0.02), 0.12, 0.12, 'beam')
        for x in (-2.2, 2.2):
            b.beam((x, LC_YF, 0.85), (x, LC_YB, 0.85), 0.1, 0.12, 'beam')
    return zr + 0.07, fall


def chopping_block(b, stage):
    """A stump to split on; the axe stands bitten into it once the camp is finished, rounds and split pieces lie about."""
    x, y = LC_BLOCK
    cyl(b, x, y, 0.0, 0.3, 0.55, 8 if DETAIL < 2 else 6, 'plank', top='trim')
    if DETAIL == 2:
        return
    if stage == 2:
        b.box(x + 0.04, y + 0.03, 0.47, 0.05, 0.08, 0.17, 'dark')  # head, its edge in the wood
        b.beam((x + 0.04, y - 0.01, 0.6), (x + 0.12, y - 0.66, 0.84), 0.045, 0.04, 'trim')  # haft leaning out to the front
    if stage > 0:
        cyl(b, x + 0.62, y - 0.3, 0.0, 0.17, 0.34, 7, 'plank', top='trim')  # a round waiting to be split
    if stage == 2 and DETAIL == 0:
        for dx, dy, a in ((0.35, 0.5, 0.3), (0.6, 0.42, 1.2), (-0.5, 0.35, 2.0), (-0.3, -0.5, 2.6)):
            c, s = 0.18 * math.cos(a), 0.18 * math.sin(a)
            b.beam((x + dx - c, y + dy - s, 0.04), (x + dx + c, y + dy + s, 0.04), 0.09, 0.08, 'plank')


def saw_horse(b, with_log):
    """Two crossed leg pairs and a stretcher; the log being sawn rests in the crossings."""
    cx, cy = LC_HORSE
    for dx in (-0.42, 0.42):
        for s in (-1, 1):
            b.beam((cx + dx, cy - s * 0.3, 0.03), (cx + dx, cy + s * 0.13, 0.88), 0.08, 0.07, 'beam')
    b.beam((cx - 0.5, cy, 0.62), (cx + 0.5, cy, 0.62), 0.07, 0.07, 'beam')
    if with_log:
        log_x(b, cx - 0.95, cx + 0.85, cy, 0.9, 0.13, n=lc_sides())


def build_lumber_camp(detail=0, stage=2):
    global DETAIL
    DETAIL = detail
    b, g = HB(91), HB(5)
    chopping_block(b, stage)
    if stage == 0:  # crew camp: corner stakes, a first small pile, the block
        for sx in (-1, 1):
            for sy in (-1, 1):
                b.beam((sx * (LC_HX - 0.1), sy * (LC_HY - 0.1), 0.0), (sx * (LC_HX - 0.1), sy * (LC_HY - 0.1), 0.6), 0.07, 0.07, 'beam')
        log_rows(b, 0.4, 1.4, 1.6, 0.13, (3, 2, 1), 0.02)
        return b, g, 0.8
    top, fall = store_frame(b)
    saw_horse(b, with_log=stage == 2)
    if stage == 1:  # lean-to frame, the stack growing
        store_stack(b, LC_BAYS[0], (7, 6))
        store_stack(b, LC_BAYS[1], (7,))
        return b, g, top
    for cx in LC_BAYS:
        store_stack(b, cx, (7, 6, 7, 6, 7), drop=0.3)
    y0, y1 = LC_YF - 0.55, LC_YB + 0.45  # turf roof over the store, top of the blanket 0.28 over the rafters

    def z(y):
        return top + ROOFS['turf']['thick'] - (y - LC_YF) * fall

    corners = [(-2.65, y0, z(y0)), (2.65, y0, z(y0)), (2.65, y1, z(y1)), (-2.65, y1, z(y1))]
    if b.organic:  # sag and lumps like the house roofs, but no dents: the rafters lie close under this short blanket
        cfg = ROOFS['turf']
        slope = math.hypot(y1 - y0, z(y0) - z(y1))
        roof_plane(b, *corners, 'turf', tb['roof_shape'](b.rng, slope, 5.3, 0.0, cfg['lump'], 0, cfg['dent'], cfg['wave']))
    else:
        roof_plane(b, *corners, 'turf')
    return b, g, z(y0)


def build_log_bundle(detail=0, stage=2):
    """Four short logs (0.8 m) tied with two ropes, as a woodcutter carries them."""
    global DETAIL
    DETAIL = detail
    b, g = HB(95), HB(5)
    r, half, rope = 0.065, 0.4, 0.013
    base = 2 * rope  # the ropes pass under the bottom logs
    for y, zc in ((-r, r), (r, r), (-r, 3 * r), (r, 3 * r)):
        j = (b.rng.random() - 0.5) * 0.06
        log_x(b, -half + j, half + j + (b.rng.random() - 0.5) * 0.04, y, base + zc, r * (1 + (b.rng.random() - 0.5) * 0.1), n=7)
    for x in (-0.24, 0.24):
        ring = []
        for cy, zc, a0 in ((r, r, -90), (r, 3 * r, 0), (-r, 3 * r, 90), (-r, r, 180)):  # round the four corner logs
            for k in range(3):
                a = math.radians(a0 + 45 * k)
                ring.append((x, cy + (r + rope) * math.cos(a), base + zc + (r + rope) * math.sin(a)))
        tube(b, ring + ring[:1], [rope] * (len(ring) + 1), 'rope', sides=4)
    return b, g, base + 4 * r


def build_wheat_sheaf(detail=0, stage=2):
    """A tied sheaf (about 0.9 m): stalks narrowing to the band, ears bulging above it, straw ends sticking out."""
    global DETAIL
    DETAIL = detail
    b, g = HB(97), HB(5)
    n, tie = 10, 0.39
    prof = [(0.0, 0.12), (0.05, 0.115), (0.2, 0.09), (0.36, 0.068), (0.42, 0.068), (0.52, 0.1), (0.63, 0.14), (0.72, 0.15),
            (0.78, 0.12), (0.81, 0.06)]
    rings = []
    for zz, r in prof:
        ring = []
        for i in range(n):
            rr = r * b.jitter(0.08)
            ring.append((rr * math.cos(math.tau * i / n), rr * math.sin(math.tau * i / n), zz))
        rings.append(ring)
    width = 4 * math.tau * 0.1 / n  # metres of strip per face: the straw grain finer than on a roof

    def v(zz, upper):  # stalks and ears each span the straw strip once (without its shadowed top and foot)
        lo, hi = (tie, prof[-1][0]) if upper else (0.0, tie)
        return 0.12 + 0.76 * (zz - lo) / (hi - lo)

    for k in range(len(rings) - 1):
        upper = (prof[k][0] + prof[k + 1][0]) / 2 > tie
        for i in range(n):
            j = (i + 1) % n
            b.face_uv([rings[k][i], rings[k][j], rings[k + 1][j], rings[k + 1][i]], 'thatch',
                      [(i * width, v(prof[k][0], upper)), ((i + 1) * width, v(prof[k][0], upper)),
                       ((i + 1) * width, v(prof[k + 1][0], upper)), (i * width, v(prof[k + 1][0], upper))])
    for ring, tone in ((list(reversed(rings[0])), 0.8), (rings[-1], None)):  # cut stalk ends and the top, mid-strip straw
        b.face_uv(ring, 'thatch', [(4 * p[0], 0.5 + p[1]) for p in ring], tone)
    band = [(0.082 * math.cos(math.tau * i / n), 0.082 * math.sin(math.tau * i / n), tie) for i in range(n)]
    tube(b, band + band[:1], [0.014] * (n + 1), 'rope', sides=5)
    if DETAIL == 0:  # ears sticking out of the head: open three-sided spikes (like house_build.blade) with mid-strip straw
        for k in range(24):
            a = math.tau * (k + b.rng.random() * 0.5) / 12
            top = k % 2  # every second ear grows from the crown, the others from the rim
            zz = 0.76 + b.rng.random() * 0.04 if top else 0.62 + b.rng.random() * 0.1
            rr = 0.07 if top else 0.13
            c = Vector((rr * math.cos(a), rr * math.sin(a), zz))
            spread = 0.35 if top else 0.8
            d = Vector((spread * math.cos(a), spread * math.sin(a), 1.0)).normalized()
            side = d.cross(UP).normalized()
            up = side.cross(d)
            base = [c + (side * math.cos(math.tau * m / 3) + up * math.sin(math.tau * m / 3)) * 0.025 for m in range(3)]
            tip = c + d * (0.08 + b.rng.random() * 0.06)
            for m in range(3):
                f = b.face_uv([base[m], base[(m + 1) % 3], tip], 'thatch', [(0.0, 0.3), (0.2, 0.3), (0.1, 0.7)], b.jitter(0.12))
                f[b.fixed] = 1
                f.normal_update()
                if (f.calc_center_median() - c).dot(f.normal) < 0:  # wind it outward
                    f.normal_flip()
    return b, g, 0.9


BUILDERS.update({'lumber_camp': build_lumber_camp, 'log_bundle': build_log_bundle, 'wheat_sheaf': build_wheat_sheaf})
KIND_META.update({
    'lumber_camp': lambda: {'footprint': [2 * LC_HX, 2 * LC_HY], 'door': [0.0, LC_HY],
                            'workSlots': [[-1.4, LC_HY + 0.9], [1.4, LC_HY + 0.9], [-LC_HX - 1.1, 0.0], [LC_HX + 1.1, 0.0]]},
    'log_bundle': lambda: {},
    'wheat_sheaf': lambda: {},
})
