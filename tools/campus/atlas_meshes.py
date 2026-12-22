"""Full-detail campus lightmap receivers, in original web packet vertex order.

IDs are paths relative to public/ without the .bin suffix. Each props tier
contains distinct geometry. Its split cells replace (never supplement) the
parent. Do not sort glass, weld points or compact unused vertices here.
"""
from functools import cache
import gzip
import json
from pathlib import Path
import re
import struct

import numpy as np

if __package__:
    from .atlas_surfaces import building_faces, prop_faces, optical_palette
else:
    from atlas_surfaces import building_faces, prop_faces, optical_palette

ROOT = Path(__file__).resolve().parents[2]
PUBLIC = ROOT / 'public'


def _json(name):
    return json.loads((PUBLIC / name).read_bytes())


def _data(row):
    return gzip.decompress((PUBLIC / (row['id'] + '.bin')).read_bytes())


def list_meshes():
    rows = []
    for b in _json('buildings/index.json'):
        x, _, z = b['origin']
        l, _, t, r, _, d = b['bounds']
        rows.append(dict(id='buildings/'+b['uid'], kind='building',
                         box=[x+l,z+t,x+r,z+d], origin=b['origin'], code=b['code']))
    splits = _json('props/cells/index.json')
    for tier, i, j, *bounds in _json('props/index.json'):
        key = f'{tier}_{i}_{j}'
        for k, part in enumerate(splits.get(key,[bounds])):
            name = f'props/cells/{key}_{k}' if key in splits else 'props/'+key
            rows.append(dict(id=name, kind='prop', box=part[:4]))
    m = _json('beaty/index.json')
    for part in m['meshes']:
        row = dict(id='beaty/'+Path(part['file']).stem, kind='museum',
                   origin=m['origin'], units=m['units'], vertices=part['vertices'])
        xyz = _museum_xyz(_data(row),row)
        row['box'] = [float(f(xyz[:,i])) for f in (np.min,np.max) for i in (0,2)]
        rows.append(row)
    for key, tiles in _json('ground/cells/index.json'):
        for k, part in enumerate(tiles):
            rows.append(dict(id=f'ground/cells/{key}.{k}', kind='ground', box=part[:4]))
    return rows


def _planes(buf, offset, count, width=4):
    channels = np.frombuffer(buf, 'u1', count*width, offset).reshape(width,count)
    value = channels[-1].astype('i4')
    for c in channels[-2::-1]:
        value = (value << 8) | c
    return value


def _zigzag(words):
    return (words.view('u4') >> 1).view('i4') ^ -(words & 1)


def _vertex_tile(buf):
    n, count = struct.unpack_from('<II',buf)
    xyz = np.empty((n,3),'f4')
    for i in range(3):
        p = _zigzag(_planes(buf,8+4*n*i,n)).cumsum(dtype='i4')
        xyz[:,i] = np.where(p < 0, p+1, p) / 8192.
        xyz[p == -1,i] = -0.0
    ink = np.frombuffer(buf,'u1',n*4,8+n*12).reshape(-1,4)
    # Zigzag index deltas wrap modulo 65536 for Uint16 indices.
    idx = _zigzag(_planes(buf,8+19*n+n%4,count,2 if n<65536 else 4)).cumsum(dtype='i4')
    if n<65536:
        idx &= 65535
    return xyz,idx.reshape(-1,3),ink


def _signed24(buf,at,n):
    return ((_planes(buf,at,n,3)<<8)>>8).cumsum(dtype='i4')


def _museum_xyz(buf,row):
    n = row['vertices']
    xyz = np.column_stack([_signed24(buf,3*i*n,n) for i in range(3)])
    return (xyz/row['units'] + row['origin']).astype('f4')


def _museum(buf,row,rgb):
    n = row['vertices']
    xyz = _museum_xyz(buf,row)
    faces = _signed24(buf,n*14,(len(buf)-n*14)//3).reshape(-1,3)
    tint = None
    if rgb:
        p = next(v for v in _json('beaty/index.json')['meshes'] if 'beaty/'+v['name']==row['id'])
        slot = np.frombuffer(buf,'u1',n,12*n)
        tint = np.asarray(p['palette'],'u1')[slot[faces[:,0]],:3]
    return xyz,faces,np.ones(len(faces),bool),tint


def _terrain(buf):
    n,count,paint,used = struct.unpack_from('<4I',buf)
    xyz = np.empty((n,3),'f4')
    for i in range(3):
        xyz[:,i] = np.bitwise_xor.accumulate(_planes(buf,16+4*n*i,n)).view('f4')
    kind = np.frombuffer(buf,'u1',n,16+15*n)
    start = 16 + 17*n
    tags = np.frombuffer(buf,'u1',count,start)
    if tags.max(initial=0)>32 or np.count_nonzero(tags)+used!=count:
        raise ValueError('Invalid terrain stream')
    # Resolve the last-32 index references by pointer doubling.
    ref = np.arange(count,dtype='i4') - tags
    if np.any(ref < 0):
        raise ValueError('Invalid terrain back-reference')
    while True:
        nxt = ref[ref]
        if np.array_equal(nxt,ref):
            break
        ref = nxt
    idx = np.empty(count,'i4')
    idx[tags==0] = _zigzag(_planes(buf,start+count,used)).cumsum(dtype='i4')
    faces = idx[ref].reshape(-1,3)
    return xyz,faces,kind


def _grade_sedgewick(xyz, classes):
    """Match the in-place landing adjustment in src/sedgewick-grade.js."""
    x, _, z = xyz.T
    north = (x >= -75) & (x <= -46) & (z >= -46) & (z <= -16)
    south = (x >= -43) & (x <= -20) & (z >= 5) & (z <= 32)
    ids = np.flatnonzero(north | south)
    x, y, z = xyz[ids].astype('f8').T
    u = .88294759 * (x - 10.44009164) - .46947156 * (z + 55.54872128)
    v = -.46947156 * (x - 10.44009164) - .88294759 * (z + 55.54872128)

    def smooth(t):
        t = np.clip(t, 0., 1.)
        return t*t*(3-2*t)

    w = (smooth((u+83.9)/6) * smooth((-64.6-u)/.6) *
         smooth((v-.75)/5.3) * smooth((22.2-v)/5.3))
    for a, b, r in ((-64.92976,19.90005,4.69), (-64.66566,2.59301,5.26061)):
        w *= smooth((np.hypot(u-a, v-b)-r+1.2)/.95)
    # Upper landing at Stair C, between tree wells 605 and 74.
    w += (smooth((u+78)/5) * smooth((-65.65-u)/.8) *
          smooth((v+57)/5) * smooth((-34-v)/5))
    upper = classes[ids] == 17
    core = (z > 0.) & upper & (w == 1.)
    if np.any(core) and np.all(y[core] == 89.50):
        w[z > 0.] = 0.  # New Blender export with the transitions already graded.
    curb = np.flatnonzero((classes[ids] == 20) & (w > 0.))
    bottom = {}
    for i in curb:
        key = x[i],z[i]
        bottom[key] = min(bottom.get(key,np.inf), y[i])
    for i in curb:
        upper[i] = y[i] - bottom[x[i],z[i]] > .0075
    level = np.where(z > 0., 89.50, 89.34 - .188*np.maximum(0., u+66.27))
    target = level - np.where(upper, 0., .015)
    xyz[ids,1] = y + (target-y)*w


@cache
def _lawn_edges():
    buf = _data({'id':'ground/cells/lawn-edge'})
    edges = {}
    i = 0
    while i < len(buf):
        x, z, part, count = struct.unpack_from('<BBHI',buf,i)
        key = f'ground/cells/SEC_{x:03}_{z:03}.{part}'
        edges[key] = np.frombuffer(buf,'u1',count,i+8)
        i += 8 + count
    return edges


def _shape_ground(row, xyz, classes):
    x0, z0, x1, z1 = row['box']
    if ((x0 < -46 and x1 > -75 and z0 < -16 and z1 > -46) or
            (x0 < -20 and x1 > -43 and z0 < 32 and z1 > 5)):
        _grade_sedgewick(xyz, classes)
    # src/lawn-edge.js adds runtime-only corner and edge splits after the
    # packet's vertices. Keep original topology and adjust the shared prefix.
    codes = _lawn_edges()[row['id']]
    n = len(xyz)
    if len(codes) < n or (len(codes)-n) % 8:
        raise ValueError('Mismatched lawn edge data for '+row['id'])
    sel = (codes[:n] == 250) | (codes[:n] == 253)
    x, y, z = xyz[sel].astype('f8').T
    depth = .014 + .0035*np.sin(3.7*x+2.3*z) + .002*np.sin(11.1*z-8.3*x)
    xyz[sel,1] = y - depth


@cache
def _vegetation():
    source = (ROOT/'src/hedge-swatches.js').read_text('utf8')
    # These audited site.raw swatches use generic paint or timber families
    # despite representing petals, shoots, twigs or water spray. Keep
    # ambiguous matches on signs/bridges out of this global set.
    extra = [
        0x90a1a600,  # Village, Hampton, Brockhouse and Chancellor jets
        0x607e3200, 0x3e3a2600, 0x483a2800, 0x4b3e2f00, 0x4e3d2d05,
        0x4a3a2b00, 0x653f2400, 0x4c3e2e00, 0x4e443a00, 0x4f4b4700,
        0x6b533e05, 0x3e2f1f00, 0x635d4800, 0x694f3d00, 0x4e3e3500,
        0x3a4c2b00, 0x6e341f00, 0x675a4c00, 0x54443a00, 0x4a362600,
        0x886f3105, 0x674a2805, 0x95834905, 0x5f632805, 0x6c533505,
        # Parterre, Roundabout and smaller flowering beds.
        0x444a2200, 0xaa3d6200, 0xae9e8100, 0xa41a2600, 0xac443000,
        0xae793600, 0xad6e7400, 0x93343400, 0xac802400, 0x516f2e00,
        0x576f3100, 0xa7283600, 0xb0414200, 0x9c0c1f00, 0xab182700,
        0xa7363000, 0xb0504000, 0xa5162000, 0xae2b2900, 0xaf863600,
        0xa5233300, 0xaf2f3d00, 0x61469a00, 0xad872c00, 0xada99900,
        0x5e7b4400, 0x293c1200, 0x3d531d00, 0x473d2200, 0x5e2e3300,
        0x44222700, 0x60792900, 0x465e1f00, 0x753f3e00, 0x7a8d3800,
    ]
    return np.array(extra+[int(h,16) for h in re.findall(r'0x([\da-fA-F]{8})\b',source)],'u4')


def _static(xyz,faces,ink):
    # Foliage and boxwood cast shadows but do not receive a lightmap.
    key = ink.view('>u4').ravel().astype('u4')
    skip = np.isin(ink[:,3]&15,[8,10])
    x,_,z = xyz.T
    skip |= (key==0x334c2600) & (((x > -174)&(x < -163)&(z > -228)&(z < -220)) |
                                ((x>1447)&(x<1480)&(z>874)&(z<918)))
    skip |= (key==0x4e683200)&(x>1372)&(x<1397)&(z>1385)&(z<1400)
    a,b,c = faces.T
    planted = np.isin(key,_vegetation())
    return ~(skip[a] | (planted[a] & (key[a]==key[b]) & (key[a]==key[c])))


def _read(row,rgb,*,occluders=False):
    buf = _data(row)
    kind = row['kind']
    if kind=='museum':
        return _museum(buf,row,rgb)
    if kind=='ground':
        xyz,faces,classes = _terrain(buf)
        _shape_ground(row,xyz,classes)
        k = classes[faces[:,0]]
        mask = (k!=18)&(k!=19)
        tint = None
        if rgb:
            table = np.full((256,3),[149,137,126],'u1')
            table[[0,2,3,4,5,7,8]] = [102,125,64]
            table[[11,13,14,15,21,22,23]] = [84,82,81]
            table[16] = [154,119,97]
            table[[18,19]] = [48,68,72]
            tint = table[k]
        return xyz,faces,mask,tint
    xyz,faces,ink = _vertex_tile(buf)
    if kind=='building':
        mask = building_faces(row,xyz,faces,ink,buf)
        xyz += row['origin']
    elif kind=='prop':
        mask = prop_faces(row,xyz,faces,ink)
        if not occluders:
            mask &= _static(xyz,faces,ink)
    else:
        raise ValueError(kind)
    if occluders:
        tint = optical_palette(row,ink[faces[:,0]])
    else:
        tint = ink[faces[:,0],:3] if rgb else None
    return xyz,faces,mask,tint


def read_mesh(row):
    """Return float32 world xyz, int32 source faces and bool receiver mask."""
    return _read(row,False)[:3]


def read_mesh_rgb(row):
    """As read_mesh, with a fourth uint8 array of per-face sRGB swatches."""
    return _read(row,True)


def read_occluders(row):
    """Trace the original indexed faces without the receiver-only vegetation mask."""
    xyz,faces,mask,colors = _read(row,True,occluders=True)
    if not mask.all():
        faces,colors = faces[mask],colors[mask]
    return xyz,faces,colors
