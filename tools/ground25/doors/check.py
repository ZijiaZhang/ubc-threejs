"""Checks of doors.json against what is known and against its own promises.  Exit code 1 when one fails."""
from base import *

D = json.loads((OUT/'doors.json').read_text(encoding='utf8'))
bad = []


def say(name, ok, text=''):
    print('ok  ' if ok else 'BAD ', name, text)
    if not ok:
        bad.append(name)


ids = [q['door'] for q in D]
say('every door once', len(ids) == len(set(ids)), len(ids))
say('all entrances of the register', all(str(k) in set(ids) for k in range(1474)))
say('direction of length 1', all(abs(np.hypot(q['out_x'], q['out_z'])-1) < .001 for q in D))
R = {q['door']: q for q in D}
# Sills measured by hand for the trial
for k, v in (('717', 84.5), ('883', 84.5), ('885', 80.64)):
    say(f'sill of door {k}', abs(R[k]['threshold']-v) < .05, f"{R[k]['threshold']} instead of {v}")
say('place of door 717', np.hypot(R['717']['x']-12.55, R['717']['z']+23.2) < .3, f"{np.hypot(R['717']['x']-12.55, R['717']['z']+23.2):.2f} m off")
T = [q for q in D if not isinstance(q['action'], str)]
step = np.array([[abs(q['step']), abs(q['threshold']-q['action'])] for q in T])
say('typed levels come nearer to the sill', bool((step[:, 1] < step[:, 0]+.001).all()), f'{len(T)} rows, median {np.median(step[:, 0]):.3f} -> {np.median(step[:, 1]):.3f} m')
over = [q['door'] for q in T if q['action'] > max(q['threshold'], q['near'])+.001 or (q['near'] <= q['threshold'] < q['action'])]
say('nothing is raised over a sill', not over, over)
side = [q['door'] for q in T if np.sign(q['action']-q['near']) != np.sign(q['rise'])]
say('typed levels go the way of the map', len(side) < 1, side)
say('rooms stay', all(q['action'] == 'stay' for q in D if q['room']))
say('level doors stay', all(q['action'] == 'stay' for q in D if q['verdict'] in ('fits', 'ease', 'hold the landing')))
E = json.loads((OUT/'floors-edge.json').read_text(encoding='utf8'))
say('values of the edges inside their limits', all(q['low']-.001 <= q['value'] <= q['high']+.001 for q in E), len(E))
# The projection of the register against the entrances that the model has within a metre
o = np.array([[q['x']-q['register'][0], q['z']-q['register'][1]] for q in D if q['found'] == 'leaf' and q.get('register') and (q['away'] or 9) < 1.])
say('register lies over the model', np.abs(np.median(o, 0)).max() < .1, f'median offset {np.median(o, 0).round(3).tolist()} m, {len(o)} doors')
sys.exit(1 if bad else 0)
