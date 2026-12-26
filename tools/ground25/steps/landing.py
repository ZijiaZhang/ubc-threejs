"""Who lands at a place of the menu or of a picture, not walking there, takes the ground there. Beside new steps and
walls the ground lies lower and the paving above it is an object of its own: one would stand in the hollow
below. Such places get the height to land at. (Lawn and earth are laid into the ground itself, lib.Sod.)
    python landing.py <run folder>          as area.sh writes it (area.py finish does it): public/places.json with "landing"
                                            where it is needed
    python landing.py <run folder> <file>   the same for a list of views [{x, z, view: [x, z, ..]}, ..] of tests/pairs.py"""
from lib import *
from old import codec


def height(run, x, z, least=.3):
    """top of what was laid above the ground at x, z; nan where nobody could end below it"""
    x, z = np.atleast_1d(np.asarray(x, 'f8')), np.atleast_1d(np.asarray(z, 'f8'))
    W, pub, faces = run/'steps', run/'public', []
    for t in json.loads((W/'new.json').read_text())['tiles']:
        q = codec.Tile(codec.load('props/'+'_'.join(map(str, t['key']))+'.bin', pub).raw)
        c = q.xyz[q.index].astype('f8')
        n = np.cross(c[:, 1]-c[:, 0], c[:, 2]-c[:, 0])
        faces.append(c[np.abs(n[:, 1]) > .7*np.linalg.norm(n, axis=1)])
    p = np.fromfile(W/'xyz.f32', '<f4').reshape(-1, 3).astype('f8')
    i = np.fromfile(W/'index.u32', '<u4').reshape(-1, 3)
    ground = p[i]
    ground[..., 1] = np.fromfile(W/'y.f32', '<f4').astype('f8')[i]
    out = np.full(len(x), np.nan)
    if faces:
        top, low = Mesh(np.concatenate(faces)).hit(x, z)[1], Mesh(ground).hit(x, z)[1]
        k = np.isfinite(top) & (top-low > least) & (top-low < 4)
        out[k] = top[k]
    return out


def give(run, places):
    """the same places, with a height to land at where one is needed"""
    if not places or not (run/'steps'/'new.json').exists():
        return places
    h = height(run, [q['x'] for q in places], [q['z'] for q in places])
    return [{**q, 'landing': round(float(v), 2)} if np.isfinite(v) else q for q, v in zip(places, h)]


def follow(run):
    f = run/'public'/'places.json'
    s = json.loads((f if f.exists() else Path(LOCAL['present'])/'places.json').read_text(encoding='utf8'))
    new = give(run, s['places'])
    names = [q['name'] for q, o in zip(new, s['places']) if q != o]
    if names:
        s['places'] = new
        f.unlink(missing_ok=True)
        f.write_text(json.dumps(s, ensure_ascii=False, separators=(',', ':')), encoding='utf8', newline='\n')
    print('landing:', ', '.join(names) or 'no place of the menu needs a height', flush=True)


if __name__ == '__main__':
    if len(sys.argv) > 2:
        f = Path(sys.argv[2])
        V = json.loads(f.read_text())
        h = give(Path(sys.argv[1]), [dict(x=v['view'][0], z=v['view'][1]) for v in V])
        f.write_text(json.dumps([{**v, 'landing': q['landing']} if 'landing' in q else v for v, q in zip(V, h)]))
    else:
        follow(Path(sys.argv[1]))
