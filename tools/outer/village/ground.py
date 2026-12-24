"""Heights of the page's ground round every building of data/places.json, taken with ground.mjs of the homes.

python ground.py <work folder>     writes data/ground.npz (millimetres, differences along x); run it again if the terrain changes
"""
import json, os, subprocess, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); work = sys.argv[1]
places = json.load(open(HERE + '/data/places.json')); lots, out = work + '/ground-list.json', work + '/ground.json'
json.dump([dict(id=b['id'], corners=b['outline']) for b in places], open(lots, 'w'))
subprocess.run(['node', HERE + '/../homes/ground.mjs', lots, out], check=True)
data = {}
for id, g in json.load(open(out)).items():
    h = np.array([np.nan if q is None else q for q in g['h']], float).reshape(g['nz'], g['nx'])
    data[id] = np.diff(np.where(np.isnan(h), -1, np.round(h * 1000)).astype('i4'), axis=1, prepend=0)
    data[id + '_at'] = np.array([g['x0'], g['z0'], g['step']], float)
np.savez_compressed(HERE + '/data/ground.npz', **data)
