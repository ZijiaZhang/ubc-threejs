"""Pictures of the views of an area (views.py), present state and run, side by side.
    python pictures.py before [A..H]     the present state, kept in TESTS/before/<A>
    python pictures.py A <run folder>    the run, and sheets in TESTS/<A>/sheets"""
import hashlib
import shutil
import time

from PIL import Image, ImageDraw, ImageFont

from lib import *

SLOTS = Path(SET['data'])
LOOKS = ('day', 'dusk', 'phone')


def views(area):
    """The list of an area; a box of one's own has the views of the eight areas that lie in it, and its own list"""
    out, b = [], AREAS[area]
    for a in [area] if area in EIGHT else EIGHT+[area]:
        for f in (TESTS/'views'/f'{a}.json', TESTS/'views'/f'{a}.more.json'):
            if f.is_file():
                out += [v for v in json.loads(f.read_text(encoding='utf8')) if a == area or b[0] <= v['view'][0] < b[2] and b[1] <= v['view'][1] < b[3]]
    if len({v['id'] for v in out}) != len(out):
        raise ValueError(f'two views of {area} with one id')
    return out


def slot():
    """Takes one of the three places for a browser on this machine. shoot.mjs gives it back when it ends."""
    t = time.time()
    while True:
        for k in (1, 2, 3):
            try:
                (SLOTS/f'browser.{k}').mkdir()
                return str(SLOTS/f'browser.{k}')
            except FileExistsError:
                pass
        if time.time()-t > 3600:
            raise TimeoutError('no place for a browser within an hour; is one of browser.1 to browser.3 left over?')
        time.sleep(4)


def page(run):
    """Folder of the page with the sources of the run, or None if it changes none. Laid ground (ground/cells/laid.bin)
    is drawn by the sources in present_code only, not by the built page of the present state"""
    src = Path(run)/'src'
    files = sorted(p for p in src.rglob('*') if p.is_file()) if src.is_dir() else []
    laid = (Path(run)/'public'/'ground'/'cells'/'laid.bin').is_file()
    if not files and not laid:
        return None
    h = hashlib.md5(b'laid' if laid else b'')
    for p in files:
        h.update(p.relative_to(src).as_posix().encode()+p.read_bytes())
    out = TESTS/'page'/h.hexdigest()[:10]
    if not (out/'index.html').is_file():
        subprocess.run(['node', str(HERE/'page.mjs'), str(run), str(out)], check=True, stdin=subprocess.DEVNULL)
    return out


def shoot(state, V, out, log=True):
    """Takes the pictures that are missing; the browser goes back after every three minutes"""
    env = dict(os.environ)
    p = None if str(state) == 'before' else page(state)
    if p:
        env['PAGE'] = str(p)
    for look in LOOKS:
        W = [v for v in V if v.get('look', 'day') == look]
        if not W:
            continue
        folder = out/look
        folder.mkdir(parents=True, exist_ok=True)
        # A picture of a view that changed since is taken again
        known = folder/'views.json'
        old = {v['id']: v['view'] for v in json.loads(known.read_text())} if known.is_file() else {}
        for v in W:
            if old.get(v['id']) != v['view'] and (folder/f"{v['id']}.jpg").is_file():
                (folder/f"{v['id']}.jpg").unlink()
        old.update({v['id']: v['view'] for v in W})
        known.write_text(json.dumps([dict(id=k, view=q) for k, q in old.items()]))
        todo = folder/'todo.json'
        todo.write_text(json.dumps(W))
        for _ in range(8):
            left = [v for v in W if not (folder/f"{v['id']}.jpg").is_file()]
            if not left:
                break
            env['SLOT'] = slot()
            r = subprocess.run(['node', str(HERE/'shoot.mjs'), str(state), str(folder), str(todo), look], env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf8')
            if log:
                print(r.stdout.strip()[-1500:], r.stderr.strip()[-500:], flush=True)
            if r.returncode not in (0, 3) and 'stopped stuck' not in r.stdout+r.stderr:      # a stuck browser is started again
                raise RuntimeError('shoot.mjs: '+(r.stdout+r.stderr).strip()[-600:])
        todo.unlink()
        left = [v['id'] for v in W if not (folder/f"{v['id']}.jpg").is_file()]
        if left:
            raise RuntimeError(f'no picture of {left}')


def home(v):
    """Pictures of the present state lie by the letter their id begins with"""
    return TESTS/'before'/v['id'].split('-')[0]


def before(area):
    V = views(area)
    for h in dict.fromkeys(home(v) for v in V):
        # Two jobs may want the same pictures: the second waits and finds them there
        lock = h.with_name(h.name+'.lock')
        lock.parent.mkdir(parents=True, exist_ok=True)
        while True:
            try:
                lock.mkdir()
                break
            except FileExistsError:
                if lock.is_dir() and time.time()-lock.stat().st_mtime > 3600:
                    raise TimeoutError(f'{lock} is an hour old; remove it if no job takes pictures there')
                time.sleep(3)
        try:
            shoot('before', [v for v in V if home(v) == h], h)
        finally:
            lock.rmdir()


def sheets(area, run):
    """Pairs, six to a sheet: left the present state, right the run. Returns the rows with a measure of the difference"""
    V, out = views(area), TESTS/area
    shutil.rmtree(out/'sheets', ignore_errors=True)
    (out/'sheets').mkdir(parents=True)
    font = ImageFont.truetype('arial.ttf', 22)
    rows, cards = [], []
    for v in V:
        look = v.get('look', 'day')
        a, b = home(v)/look, out/'shots'/look
        ya, yb = (json.loads((p/'positions.json').read_text())[v['id']] for p in (a, b))
        A, B = (Image.open(p/f"{v['id']}.jpg").convert('RGB') for p in (a, b))
        d = np.abs(np.asarray(A.resize((320, 200)), 'f4')-np.asarray(B.resize((320, 200)), 'f4')).mean(2)
        r = dict(id=v['id'], name=v['name'], look=look, x=v['view'][0], z=v['view'][1], eye=[ya[1], yb[1]], stood=round(float(np.hypot(ya[0]-yb[0], ya[2]-yb[2])), 2), differs_pct=round(100*float((d > 14).mean()), 1))
        rows.append(r)
        w, h = (900, 562) if look != 'phone' else (420, 760)
        c = Image.new('RGB', (2*w+6, h+34), 'white')
        c.paste(A.resize((w, h), Image.LANCZOS), (0, 34))
        c.paste(B.resize((w, h), Image.LANCZOS), (w+6, 34))
        s = f"{v['id']}  {v['name']}  x {r['x']} z {r['z']}  eye {yb[1]-ya[1]:+.2f} m"
        t = ImageDraw.Draw(c)
        t.text((6, 5), s if look != 'phone' else s[:74], 'black', font)
        t.rectangle((6, 40, 108, 68), fill='black')
        t.text((12, 41), 'present', 'white', font)
        t.rectangle((w+12, 40, w+82, 68), fill='black')
        t.text((w+18, 41), 'new', 'white', font)
        cards.append((look == 'phone', c))
    n = 0
    for phone, per in ((False, 6), (True, 2)):
        L = [c for p, c in cards if p == phone]
        for i in range(0, len(L), per):
            part = L[i:i+per]
            cols = 1 if not phone else len(part)
            w, h = part[0].size
            s = Image.new('RGB', (w*cols+10*(cols-1), (h+10)*((len(part)+cols-1)//cols)), 'white')
            for k, c in enumerate(part):
                s.paste(c, ((k % cols)*(w+10), (k//cols)*(h+10)))
            n += 1
            s.save(out/'sheets'/f'{area}-{n:02}.jpg', quality=86)
    return rows


def check(area, run):
    t = time.time()
    before(area)
    # Always new pictures: the files of the run may have changed under the same name
    shutil.rmtree(TESTS/area/'shots', ignore_errors=True)
    shoot(run, views(area), TESTS/area/'shots')
    r = sheets(area, run)
    return dict(views=r, seconds=round(time.time()-t))


if __name__ == '__main__':
    if sys.argv[1] == 'before':
        for a in sys.argv[2:] or EIGHT:
            t = time.time()
            before(a)
            print(a, 'pictures before', round(time.time()-t), 's', flush=True)
    else:
        print(json.dumps(check(sys.argv[1], sys.argv[2]), indent=1))
