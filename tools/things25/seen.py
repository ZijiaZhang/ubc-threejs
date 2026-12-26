"""What a closer look told about single things of list.json. make_list.py applies it last.

Places, plan sizes, directions, and heights where the note says so, come from the Metro Vancouver ortho photo of
2025 (heights from the length of the shadow, error 0.3 m on lamps, 0.1 m on posts) and from the height survey of
2025. How a thing looks from the ground (kind, material, colour, what hangs on it) was judged by eye from street views; such
words and numbers are marked "estimated by eye" in the note of the row. No place comes from there, no picture was kept.

look: a shape of kinds.py (SHAPES) with its numbers in metres; facing: exact direction, degrees counter-clockwise
from east (a lamp: where the arm points; everything else: the long side, the front looks to facing - 90)."""
import math

EYE = 'estimated by eye'
SHADOW = 'height, reach and direction by the shadow on the 2025 photo'
FOOT = 'foot as on the 2025 photo'


def ids(s):
    """A364-A369 A798 -> the single numbers"""
    out = []
    for q in s.split():
        a, _, b = q.partition('-')
        out += [f'{a[0]}{n:03d}' for n in range(int(a[1:]), int(b[1:] or a[1:])+1)] if b else [a]
    return out


def road(high, reach, rise, tone='grey', **k):
    return dict(shape='road lamp', high=high, reach=reach, rise=rise, tone=tone, **k)


def post(thick, high, **k):
    return dict(shape='post', thick=thick, high=high, **k)


SQUARE = dict(shape='square lamp', high=11.2, spots=10., dome=6.9, reach=1.4, banner=[4.3, 5.4])
SQUARE_NOTE = f'{SHADOW}; spots, banner and single head also seen, colours {EYE}'
STEEL = post(.15, .85, bands=[.77])
RINGED = post(.2, .95, tone='light', rings=[.19, .38, .57, .76], pale=True)
PADS = dict(shape='padded wall', high=.45)

# middle lines of the three seat steps, read on the photo once more: the first ones were up to 0.5 m beside the seats
SEATS = dict(
    A076=[[360.15, 787.1], [360.54, 786.64], [361.17, 785.79], [361.69, 785.26], [362.6, 784.48], [364.03, 783.37], [365.68, 782.23], [366.88, 781.49], [368.12, 780.84],
          [369.76, 780.11], [371.26, 779.53], [372.97, 778.99], [374.72, 778.54], [376.09, 778.26], [377.48, 778.09], [379.08, 778.0], [380.28, 778.03], [381.28, 778.15],
          [382.06, 778.32], [383.01, 778.62], [384.13, 779.07], [385.4, 779.69], [386.3, 780.21], [386.97, 780.69], [387.73, 781.37], [388.7, 782.41], [389.52, 783.59],
          [390.75, 785.69], [393.03, 790.1]],
    A077=[[361.11, 788.9], [363.51, 786.56], [365.06, 785.31], [367.89, 783.44], [368.95, 782.87], [370.41, 782.21], [371.91, 781.63], [373.44, 781.12], [374.8, 780.75],
          [376.19, 780.47], [377.61, 780.29], [379.02, 780.21], [380.25, 780.24], [381.27, 780.38], [382.86, 780.87], [384.56, 781.65], [385.09, 781.98], [385.74, 782.5],
          [386.73, 783.54], [387.57, 784.7], [388.43, 786.07], [393.56, 795.51]],
    A078=[[362.84, 790.23], [365.12, 788.04], [366.21, 787.15], [367.19, 786.44], [368.39, 785.68], [369.8, 784.9], [371.26, 784.2], [372.56, 783.66], [373.7, 783.25],
          [374.88, 782.94], [378.3, 782.35], [379.35, 782.31], [380.18, 782.36], [381.22, 782.54], [382.03, 782.79], [383.22, 783.33], [384.12, 783.95], [384.9, 784.7],
          [385.79, 785.87], [387.21, 788.34], [393.37, 799.74], [394.62, 801.77]],
)

# numbers -> (fields for all of them, direction or fields of single ones)
CHANGE = [
    # ---- road lamps: one arm in a curve, flat head
    ('A364-A369 A798', dict(kind='road lamp, curved arm, light grey', look=road(9.4, 3.2, 2.4), note=f'{SHADOW}; colour {EYE}'),
     dict(A364=23, A365=325, A366=dict(facing=213, look=road(9.4, 3.2, 2.4, box=4.6)), A367=65, A368=242, A369=152, A798=120)),
    ('A364 A367 A368', dict(look=road(9.4, 3.2, 2.4, rod=1.)), {}),
    ('A369', dict(look=road(9.4, 3.2, 2.4, rod=1., foot=True)), {}),
    ('A263-A266', dict(kind='road lamp, curved arm, brown-grey', look=road(9.5, 3.6, 2.7, 'brown'), note=f'{SHADOW}; colour {EYE}'), dict(A263=30, A264=35, A265=30, A266=36)),
    ('A267-A275', dict(kind='road lamp, curved arm, brown-grey', look=road(10.5, 3.6, 2.7, 'brown'), note=f'{SHADOW} (A268, A270 as the row); colour {EYE}'),
     dict(A267=30, A268=30, A269=29, A270=210, A271=30, A272=32, A273=205, A274=31, A275=208)),
    ('A269', dict(kind='road lamp, curved arm, brown-grey, two name blades and a small board on the post', look=road(10.5, 3.6, 2.7, 'brown', blades=True),
                  note=f'{SHADOW}; the photo shows no signal heads; blades, board and colour {EYE}'), {}),
    ('A276-A280 A779-A790 A793-A797 A800', dict(kind='road lamp, curved arm, light grey', look=road(11.7, 3.2, 2.4), note=f'{SHADOW}; colour {EYE}'),
     dict(A276=29, A277=201, A278=9, A279=206, A280=236, A779=325, A780=dict(facing=105, x=887.3, z=1444.1), A781=dict(facing=28, look=road(11.7, 3.2, 2.4, rod=1.1)), A782=207, A783=272,
          A784=148, A785=125, A786=300, A787=120, A788=297, A789=298, A790=117, A793=297, A794=123, A795=295, A796=295, A797=298, A800=dict(facing=112, look=road(11.7, 3.6, 2.4)))),
    ('A791', dict(kind='road lamp and traffic signals on one mast', facing=295, look=road(11.7, 3.2, 2.4, arms=[dict(turn=0, long=7.7, high=7., heads=[7.7])], low=[[3.4, 90], [2.8, 0]]),
                  note=f'{SHADOW}, arms by photo and shadow; form and number of the signal heads {EYE}'), {}),
    ('A792', dict(kind='road lamp and traffic signals on one mast', facing=120, look=road(11.7, 3.2, 2.4, arms=[dict(turn=-2, long=7.7, high=7., heads=[7.7])], low=[[3.4, 90], [2.8, 0]]),
                  note=f'{SHADOW}, arms by photo and shadow; form and number of the signal heads {EYE}'), {}),
    ('A799', dict(kind='road lamp and traffic signals on one mast', facing=111, x=1600.6, z=1074., look=road(11.7, 3.2, 2.4, arms=[dict(turn=2, long=9.5, high=6., heads=[9.5, 4.8])], low=[[3.4, 90]], box=1.3),
                  note=f'{SHADOW} (uncertain by 1 m), arms by photo and shadow; form of the signal heads {EYE}'), {}),
    ('A758 A759 A761 A764 A766 A769 A772-A774', dict(kind='road lamp, curved arm, light grey', look=road(11.3, 4., 2.5), note=f'{SHADOW} (A759, A761, A764, A774: height as the row); colour {EYE}'),
     dict(A758=237, A759=212, A761=217, A764=dict(facing=217, look=road(11.3, 4., 2.5, board=[2.4, .45, .6])), A766=214, A769=219, A772=222, A773=313, A774=301)),
    ('A765', dict(kind='road lamp, curved arm, with a second arm for a traffic sign', facing=218, look=road(11.3, 4., 2.5, arms=[dict(turn=0, long=7.4, high=8., sign=[.9, .6])]),
                  note=f'{SHADOW}, height as the row; look of the sign {EYE}'), {}),
    ('A363', dict(kind='road lamp, curved arm', facing=204, look=road(9.5, 3.5, 2.6), note=f'{SHADOW}; colour {EYE}'), {}),
    # ---- other lamps
    ('A189-A193', dict(kind='square lamp: four spots high on a mast, one domed head on an arm, banner', look=SQUARE, note=SQUARE_NOTE), dict(A189=118, A190=298, A191=118, A192=298, A193=298)),
    ('A775', dict(kind='tall mast with four flat heads in a cross', x=605.2, z=675.6, look=dict(shape='mast', high=14.5, reach=.9), note=f'{SHADOW}; colour {EYE}'), {}),
    ('A776 A777', dict(kind='car-park lamp with a flat disc head and a second small light, yellow foot', facing=90, note=f'height, disc and foot by photo, shadow and survey; height of the foot and side of the second light {EYE}'),
     dict(A776=dict(look=dict(shape='disc lamp', high=9., disc=.7, foot='yellow', second=True)), A777=dict(look=dict(shape='disc lamp', high=8.7, disc=.7, foot='yellow', second=True)))),
    ('A778', dict(kind='car-park lamp with a flat disc head', x=657.1, z=233.4, look=dict(shape='disc lamp', high=5.3, disc=.7), note=f'height and disc by the shadow on the 2025 photo; under side of the head {EYE}'), {}),
    ('A262 A097 A331 A762 A763 A767 A768 A770 A771', dict(kind='post lamp with a flat round disc head', note=f'height and disc by the shadow on the 2025 photo (A767 as its row); under side of the head {EYE}'),
     {k: dict(look=dict(shape='disc lamp', high=h, disc=.7)) for k, h in dict(A262=5.4, A097=5., A331=4., A762=3.8, A763=3.8, A767=3.8, A768=3.8, A770=3.9, A771=3.9).items()}),
    ('A760', dict(kind='post lamp with a flat disc cap', x=210.3, z=-339.1, look=dict(shape='disc lamp', high=4.5, disc=.53), note=f'height and disc by the shadow on the 2025 photo; under side of the head {EYE}'), {}),
    ('A349', dict(kind='globe lamp, 5.2 m high', note='height by the shadow on the 2025 photo, error 0.4 m'), {}),
    # ---- phones, boards, letter box, hydrants
    ('A312 A751 A259', dict(kind='emergency phone, slim column with a small lamp on a thin rod', note=f'heights by the shadow on the 2025 photo; look {EYE}'),
     {k: dict(look=dict(shape='phone', high=h, column=c)) for k, h, c in (('A312', 4.2, 3.2), ('A751', 4.5, 3.5), ('A259', 4.6, 3.7))}),
    ('A260', dict(cls='guide post or board', kind='information pylon, upright slab with a slanted top', x=597.95, z=755.05, angle=113., facing=113, length=.95, width=.22, look=dict(shape='pylon', high=2.5),
                  note=f'place, size and height by photo and shadow; colour, faces and which end is higher {EYE}'), {}),
    ('A099', dict(kind='information pylon, one dark blue slab on a pale foot', x=336.1, z=689.6, angle=23., facing=23, length=.75, width=.2, look=dict(shape='pylon', high=3.1, foot='pale'),
                  note=f'place, size and height by photo and shadow; colour {EYE}'), {}),
    ('A315', dict(cls='guide post or board', kind='information board with a plan below a flat glass roof, open to the front', x=-347.9, z=-146.7, angle=118.5, facing=118.5, length=4.2, width=1.4,
                  look=dict(shape='info board', high=2.9, panel=[3.2, .7, 2.]), note=f'roof by the 2025 photo, its height by the 2025 survey; panel, posts and colours {EYE}, the plan is a free drawing'), {}),
    ('A370', dict(kind='red letter box, flat sloping top, pattern of small letters', length=.55, width=.55, look=dict(shape='letter box', high=1.25), note=f'plan by the photo, height by the shadow (1.2 to 1.4 m); form and pattern {EYE}'), {}),
    ('A087-A089 A258', dict(kind='hydrant', note=f'red with a yellow cap {EYE} on the hydrants nearby; from above all look the same'), {}),
    # ---- posts
    ('A023-A040', dict(kind='round steel post with a pale band', look=STEEL, note=f'height and thickness by the shadows of the row; band {EYE}'), {}),
    ('A041-A046', dict(kind='round post without band, a chain to the next one', look=post(.12, .95, tone='blue'), note=f'height and thickness by the shadows of the row; chain and colour {EYE}'), {}),
    ('A137-A146', dict(kind='round steel post with pale bands', look=post(.16, .85, bands=[.77, .09]), note=f'height, thickness and bands {EYE}'), {}),
    ('A154 A155', dict(kind='square steel post with a pale strip and a lock ring', facing=118.5, look=post(.15, 1., square=True, strip=True, lock=True), note=f'height and thickness by the shadow; square, strip and ring {EYE} on one post of this row'), {}),
    ('A156-A161 A165', dict(kind='slim post, a white sleeve with a walking person at the head', facing=118, look=post(.1, 1.05, sleeve=.2), note=f'height and thickness by the shadows of the row; sleeve {EYE} at two crossings'), {}),
    ('A237-A247', dict(kind='square black-brown post, flat top, no band', facing=119, look=post(.13, .95, square=True, tone='brown'), note=f'height and thickness by the shadows of the row; section and colour {EYE}'), {}),
    ('A336 A337', dict(kind='round steel post with a pale band', look=post(.16, .95, bands=[.87]), note=f'height, thickness and band {EYE}'), {}),
    ('A338-A340', dict(kind='round steel post with a pale band', look=post(.16, 1., bands=[.92]), note=f'height and thickness by the shadow; band {EYE}'), {}),
    ('A392-A395 A398-A400', dict(kind='round light grey post with fine rings and a pale top', look=RINGED, note=f'height and thickness by the shadows of the row; rings {EYE}'), {}),
    # ---- seats
    ('A329 A330', dict(kind='low concrete seat wall with a pad of dark slats', width=.5, look=PADS, note=f'plan by the photo; height, pad and colours {EYE}'), {}),
    ('A333', dict(kind='low concrete seat wall with pads of dark slats, bare at the south-east end', length=5.7, width=.5, facing=118, look=dict(PADS, pads=[[-1.15, .82], [.88, 2.8]]), note=f'plan by the photo; height, pads and colours {EYE}'), {}),
    ('A075', dict(kind='seat wall with a slat top in sections between steel strips, concrete ends', facing=49, look=dict(shape='slatted wall', high=.45), note=f'plan by the photo; height, slats and strips {EYE}'), {}),
    ('A344-A346', dict(kind='concrete bench on a base that stands back, steel loops on the edges', look=dict(shape='loop bench', high=.46), note=f'plan by the photo; height, base and loops {EYE}'), {}),
    ('A051 A052', dict(look=dict(shape='grey double bench'), note=f'A051 grey on the 2025 photo; frame and A052 {EYE}'), {}),
    ('A076-A078', dict(look=dict(shape='seat step', high=.25), note=f'middle line by the 2025 photo, even along it by the 2025 survey (5 cm); faces of 0.35 to 0.45 m to the inner lawn {EYE}. The ground of the model has no terraces: the outer edge, level with the lawn in reality, still stands out of it'),
     {k: dict(path=v, length=round(sum(map(math.dist, v, v[1:])), 1)) for k, v in SEATS.items()}),
    ('A421-A426', dict(look=dict(shape='metal cafe'), note=f'light grey on the 2025 photo; form {EYE}'), {}),
]

# lamps of the model that stand 0.8 to 3.6 m beside the measured foot: row in finishes/street-lamps.json, foot, direction, and
# how far the street names that the model has on three of them go up (the shadow shows them at 3.3 m on two)
LAMPS = [(226, 141., 177.35, 298, 0), (231, 153.55, 200.35, 118, 0), (255, 193.55, 179.2, 118, 0), (248, 181.2, 156.2, 298, 0),
         (269, 220.85, 135.1, 298, .28), (273, 233., 158.2, 118, 0), (206, 97.6, 230.2, 118, .6), (180, 46.6, 227.6, 302, 0)]
# line of low blocks at the inner edge of the lawn before the seat steps, read on the photo
RING = [[375.44, 824.21], [363.37, 801.18], [362.16, 798.99], [361.54, 796.3], [361.7, 795.04], [361.96, 793.84], [362.62, 792.52], [363.69, 790.9], [365.47, 789.17], [366.42, 788.36], [367.63, 787.47],
        [369.94, 786.01], [372.92, 784.72], [375.05, 783.99], [377.01, 783.54], [379.01, 783.37], [381.25, 783.54], [382.62, 784.14], [384., 785.21], [385.15, 786.53], [387.71, 791.12], [394.55, 804.45], [398.39, 811.76]]
# new things. moved: the row of `move` in whose place it comes; lamp: the same for a lamp of the model
NEW = [
    *[dict(cls='street lamp', kind='square lamp: four spots high on a mast, one domed head on an arm, banner', x=x, z=z, facing=a, lamp=(n, up), look=SQUARE,
           note=f'{FOOT}; {SQUARE_NOTE}') for n, x, z, a, up in LAMPS],
    dict(cls='emergency phone', kind='emergency phone, slim column with a small lamp on a thin rod', moved='M082', look=dict(shape='phone', high=4.1, column=3.2), note=f'heights by the shadow on the 2025 photo; look {EYE}'),
    *[dict(cls='bollards', kind='square black-brown post, flat top, no band', moved=m, facing=119, look=post(.13, .95, square=True, tone='brown'), note=f'height and thickness by the shadows of the row; section and colour {EYE}') for m in ('M054', 'M055')],
    dict(cls='bollards', kind='square steel post with a pale strip and a lock ring', moved='M059', facing=118.5, look=post(.15, 1., square=True, strip=True, lock=True), note=f'square, strip, ring and sizes {EYE}, the neighbours measured by their shadow'),
    dict(cls='bollards', kind='round steel post with a pale band', x=676.27, z=523.96, angle=25., look=post(.16, 1., bands=[.92]), note=f'{FOOT}; height and thickness by the shadow, band {EYE}',
         instead=dict(x=676.67, z=523.48, corners={'props/0_7_5.bin': [0, 80], 'props/1_14_10.bin': [0, 183], 'props/2_28_21.bin': [0, 1130]}, of={'props/0_7_5.bin': 17338, 'props/1_14_10.bin': 23004, 'props/2_28_21.bin': 3531})),
    *[dict(cls='bollards', kind='round light grey post with fine rings and a pale top', x=x, z=z, angle=28., look=RINGED, sure='middle' if how else 'high', note=f'{FOOT}{how}; sizes as the row beside it, rings {EYE}')
      for x, z, how in ((1259.15, 1347.9, ', a loose thing beside it'), (1255.85, 1349.6, ', a loose thing beside it'), (1252.65, 1351.3, ', a loose thing beside it'), (1249.45, 1353., ''))],
    dict(cls='bike rack', kind='row of 8 hoops, one level bar in each', x=308.45, z=-176.4, angle=120., facing=120, length=4.8, count=8, look=dict(shape='barred hoops', wide=.5, high=.86, bar=.57),
         note=f'hoops 1 to 6 by their shadows, 7 and 8 by the bikes on them; look {EYE}'),
    dict(cls='hydrant', kind='hydrant', x=303., z=-174.4, note=f'{FOOT}; red with a yellow cap {EYE}'),
    dict(cls='street lamp', kind='post lamp with a flat round disc head, pale round foot', x=427.55, z=-424.95, look=dict(shape='disc lamp', high=3.7, disc=.68, tone='dark', foot='round'), note=f'{FOOT}, disc and height (3.5 to 4.0 m) by the shadow; colours and under side {EYE}'),
    dict(cls='bin', kind='waste station, grey box with green labels', x=116.8, z=-83.57, angle=118., facing=298, length=2.35, width=.7, look=dict(shape='station', high=1.15), note=f'plan by the photo, height 1.12 m by the 2025 survey; look {EYE}'),
    dict(cls='seating group', kind='bleacher with several rows of white seats, 2.6 m wide', x=704.9, z=948.5, angle=118., facing=118, length=5.9, loose=True, sure='middle', note='length and field side by the 2025 photo, width as the two beside it (a tree hides the rest)'),
    dict(cls='bench', kind='plank bench without back behind the information board', x=-348.82, z=-144.28, angle=118.5, facing=118.5, length=2.7, width=.4, sure='middle', look=dict(shape='plank bench', high=.4),
         note=f'place and height by its shadow on the 2025 photo, good to 0.4 m; width and look {EYE}'),
    dict(cls='seat wall', kind='thin ring of low granite blocks at the edge of the lawn', x=380., z=803., length=90.4, width=.18, path=RING, look=dict(shape='kerb ring', high=.13, every=1.), note=f'line and width by the 2025 photo; height and blocks {EYE}'),
]
# things of the model that are not there: empty sunlit paving on the photo, 0 to 6 cm in the survey
CORNER, FORECOURT = {'props/0_4_-1.bin': 34793, 'props/1_9_-2.bin': 12764, 'props/2_18_-4.bin': 4251}, {'props/0_1_-1.bin': 14656, 'props/1_2_-2.bin': 2770, 'props/2_4_-4.bin': 4848}
GONE = [
    dict(cls='bus stop', x=448.55, z=-78.03, corners={'props/0_4_-1.bin': [34753, 40], 'props/1_9_-2.bin': [12620, 144], 'props/2_18_-4.bin': [4219, 32]}, of=CORNER),
    dict(cls='bin', x=447.38, z=-78.03, corners={'props/0_4_-1.bin': [33673, 168], 'props/1_9_-2.bin': [11722, 816], 'props/2_18_-4.bin': [3979, 240]}, of=CORNER),
    dict(cls='flagpole', x=108.52, z=-95., corners={'props/0_1_-1.bin': [14229, 107], 'props/1_2_-2.bin': [2004, 310], 'props/2_4_-4.bin': [808, 424]}, of=FORECOURT),
    dict(cls='flagpole', x=113.66, z=-85.33, corners={'props/0_1_-1.bin': [14122, 107], 'props/1_2_-2.bin': [1694, 310], 'props/2_4_-4.bin': [384, 424]}, of=FORECOURT),
]


def apply(add, move, hide, stay, lamp):
    """puts all of it into the lists; lamp(number) -> corners, numbers of corners and place of a lamp
    of the model, corners of the street names on it"""
    A, M = {r['id']: r for r in add}, {r['id']: r for r in move}
    for who, f, single in CHANGE:
        for k in ids(who):
            one = single.get(k, {})
            A[k].update({**f, **(one if isinstance(one, dict) else dict(facing=one))})
            order(A[k])
    for a, b in zip(ids('A041-A045'), ids('A042-A046')):        # the chain hangs to the next post
        A[a]['look'] = dict(A[a]['look'], chain=[A[b]['x'], A[b]['z']])
    last = lambda v: max(int(r['id'][1:]) for r in v)
    walk = lambda x, z: min((math.hypot(r['x']-x, r['z']-z), r['walk'] or '') for r in A.values())
    a, h = last(add), last(hide)
    here = 'stands at the measured place now, in its real shape'
    for n in NEW:
        a += 1
        n = dict(n)
        old, number, instead = n.pop('moved', None), n.pop('lamp', None), n.pop('instead', None)
        if old:
            m = M[old]
            move.remove(m)
            n.update(x=m['to'][0], z=m['to'][1], walk=m['walk'])
            instead = dict(x=round(m['at'][0], 2), z=round(m['at'][1], 2), corners=m['corners'], of=m['of'])
        if number is not None:
            number, up = number
            corners, of, x, z, blades = lamp(number)
            instead = dict(x=x, z=z, lamp=number, corners=corners, of=of, **(dict(carry=blades, up=up) if blades else {}))
            for m in [m for m in move if m.get('lamp') == number]:
                move.remove(m)
        far, near = walk(n['x'], n['z'])
        r = order(dict(id=f'A{a:03d}', angle=None, length=None, width=None, count=1, **{**dict(walk=near if near and far < 30 else None, sure='high'), **{k: v for k, v in n.items() if k not in ('angle', 'length', 'width', 'count')}}),
                  **{k: n[k] for k in ('angle', 'length', 'width', 'count') if k in n})
        add.append(r)
        if instead:
            h += 1
            hide.append(dict(id=f'H{h:03d}', cls=r['cls'], x=instead['x'], z=instead['z'], why=here, when=r['id'], walk=r['walk'], **{k: instead[k] for k in ('lamp', 'up', 'corners', 'of', 'carry') if k in instead}))
    for g in GONE:
        h += 1
        far, near = walk(g['x'], g['z'])
        hide.append(dict(id=f'H{h:03d}', cls=g['cls'], x=g['x'], z=g['z'], why='clear ground on the photo and in the survey of 2025', walk=near if near and far < 30 else None, corners=g['corners'], of=g['of']))
        stay[:] = [s for s in stay if (s['x'], s['z']) != (g['x'], g['z'])]


def order(r, **k):
    """the fields of a row always in the same order"""
    r.update(k)
    q = {k: r[k] for k in ('id', 'cls', 'kind', 'x', 'z', 'angle', 'facing', 'length', 'width', 'count', 'walk', 'sure', 'loose', 'path', 'road', 'row', 'look', 'note') if k in r}
    r.clear()
    r.update(q)
    return r
