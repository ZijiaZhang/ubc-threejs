"""Step 13: one picture of every kind as it stands in the tiles today: python sheet.py <folder with kinds.json> -> kinds.jpg

Three quarters from the front (z of the model to the right), a red post of 1 m beside it."""
from concurrent.futures import ThreadPoolExecutor
from live import *
import numpy as np
from PIL import Image
from draw import picture, sheet
from merge import Units

SIZE, COLUMNS = 200, 16


def main(out):
    out = Path(out)
    U = Units('units2.npz')
    P = np.load(WORK/'placed.npz', allow_pickle=True)
    M = json.loads((WORK/'materials.json').read_text(encoding='utf8'))
    C = np.memmap(WORK/'small.u8', 'u1', 'r').reshape(-1, 4)
    K = json.loads((out/'kinds.json').read_text(encoding='utf8'))
    kinds = {k['id']: k for k in K['kinds']}

    def one(name):
        k, u = kinds[name], M[name]['example']
        t = U.tris(u)
        v = np.asarray(U.V[t], 'f8')
        yaw = np.radians(k['example']['yaw'])
        a, b, c = k['size']
        lines = [name, f"{k['count']} x {k['triangles']} t = {k['total']/1000:.1f} k", f'{a:.2f} x {b:.2f} x {c:.2f} m', k['what']]
        return picture(v-v[0, 0], np.asarray(C[t]), SIZE, az=float(yaw)+.6), lines

    parts = []
    for s in K['shares']:
        with ThreadPoolExecutor(3) as e:
            cells = list(e.map(one, s['kinds']))
        n = sum(kinds[k]['count'] for k in s['kinds'])
        parts.append(sheet(cells, COLUMNS, SIZE, 4, f"{s['name']}: {len(cells)} kinds, {n} things, {sum(kinds[k]['total'] for k in s['kinds'])/1000:.0f} thousand triangles"))
        print(s['name'], len(cells), n, flush=True)
    im = Image.new('RGB', (max(p.width for p in parts), sum(p.height+16 for p in parts)), 'white')
    y = 0
    for p in parts:
        im.paste(p, (0, y))
        y += p.height+16
    im.save(out/'kinds.jpg', quality=84)
    print(im.size)


if __name__ == '__main__':
    main(sys.argv[1])
