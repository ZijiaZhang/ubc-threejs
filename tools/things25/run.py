"""Everything once more on another ground, with one command.

    python run.py <public in> <folder> [--live <folder>] [--no-look] [--report]

<public in>: the joined ground, steps and walls (complete, or changed files only; several folders as "a;b;c", the
first that has a file wins), read only. --live: what visitors have now, see place.py. Into <folder>:
public/ (lay it over <public in>), things25.json, things25-check.json, sheets/ (live and new side by side
beside the air photo, not for a commit) and report.md (--report: only that). About twenty minutes, forty
on a busy machine."""
import argparse
import collections
import json
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
NOTES = HERE/'notes.md'                  # what was seen on the pictures and what stays open


def triangles(folder, placed):
    """triangles of the new object files by class"""
    from site25 import codec, gzip, np
    by, out = collections.defaultdict(list), collections.Counter()
    for n in placed:
        if n['what'] == 'add':
            for f, (a, k) in n['files'].items():
                by[f].append((a, k, n['cls']))
    for f, L in by.items():
        raw = (folder/'public'/f).read_bytes()
        t = codec.Tile(gzip.decompress(raw) if raw[:2] == b'\x1f\x8b' else raw)
        L.sort()
        k = np.searchsorted([a for a, _, _ in L], t.index[:, 0], 'right')-1
        for i, n in zip(*np.unique(k, return_counts=True)):
            out[L[i][2]] += int(n)
    return out


def report(ground, folder, sheets):
    D = json.loads((folder/'things25.json').read_text(encoding='utf8'))
    C = json.loads((folder/'things25-check.json').read_text(encoding='utf8'))
    R, tri = D['report'], triangles(folder, D['placed'])
    N = collections.defaultdict(collections.Counter)
    for n in D['placed']:
        N[n['cls']][n['what']] += 1
    for q in D['left']:
        N[q['cls']]['left' if q['id'][0] == 'A' or q['id'][-1] in 'bcd' else 'stays'] += 1
    main_ = collections.Counter((n['walk'], n['what']) for n in D['placed'] if n['walk'])
    out = ['# Small things of the 2025 photo in the model: what the run did', '', f"Local only. Made by tools/things25/run.py on the ground in `{ground}`.", '',
           '| class | added | moved | taken out | left out | not moved | triangles added |', '|---|---|---|---|---|---|---|']
    keys = ('add', 'move', 'hide', 'left', 'stays')
    for c in sorted(N, key=lambda c: -sum(N[c].values())):
        out.append(f"| {c} | "+' | '.join(str(N[c][k]) for k in keys)+f" | {tri[c]:,} |")
    out.append('| **all** | '+' | '.join(str(sum(v[k] for v in N.values())) for k in keys)+f" | {sum(tri.values()):,} |")
    out += ['', '| walk | added | moved | taken out |', '|---|---|---|---|']
    for w in sorted({k[0] for k in main_}):
        out.append(f"| {w} | "+' | '.join(str(main_[w, k]) for k in keys[:3])+' |')
    a, b = R['changed_files_bytes']
    out += ['', '## Size', '',
            f"- New object files: {R['new_files']}, {R['new_bytes']:,} bytes packed. Changed object files: {b-a:+,} bytes ({a:,} to {b:,}).",
            f"- Triangles: {R['triangles']['far']:,} for the far distance, {R['triangles']['fittings']:,} fittings, {R['triangles']['fine']:,} fine.",
            f"- Lamps: {R['lamps']} new rows, {R['lamps_moved']} moved. Plants: {R['plants_added']} in planters, {R['plants_gone']} of the model gone under new things. Walking cells opened where something went away: {R['barrier_cells_opened']}.",
            '', '## Checks', '', f"- Geometry of {C['things']} things: {json.dumps(C['faults'])}; worst {json.dumps(C['worst'])} (metres)."]
    if 'walk' in C:
        W = C['walk']
        shut = [q for q in W['new'] if q['held'] and q['beside'] is None]
        out.append(f"- The page's walker on {W['ways']} mapped stretches, both ways: {W['stops_before']} stops before, {W['stops_after']} after; {len(W['new'])} new, at {len(shut)} of them the script finds no way past within 3.2 m"+(': '+', '.join(f"{q['next']} ({q['x']:.0f}, {q['z']:.0f})" for q in shut) if shut else '')+'.')
    out += ['', '## Left out, with the reason', '', '| reason | number | which |', '|---|---|---|']
    why = collections.defaultdict(list)
    for q in D['left']:
        why[q['why'].replace(' (the thing of the model stays where it was)', '; it stays where it was')].append(q)
    for k, L in sorted(why.items(), key=lambda q: -len(q[1])):
        out.append(f'| {k} | {len(L)} | '+', '.join(f"{q['id']} {q['cls']} ({q['x']:.0f}, {q['z']:.0f})" for q in L)+' |')
    stay = collections.Counter((r['why'], r['cls']) for r in json.loads((HERE/'list.json').read_text(encoding='utf8'))['stay'])
    out += ['', 'Known from the photo comparison, but not on the list to be done:', '']
    by = collections.defaultdict(list)
    for (w, c), n in stay.items():
        by['the model has this post beside it already' if w.startswith('the model has this post') else w].append(f'{n} {c}')
    out += [f"- {w}: {', '.join(v)}" for w, v in by.items()]
    if NOTES.is_file():
        out += ['', NOTES.read_text(encoding='utf8').strip()]
    out += ['', '## Once more on the final ground', '', '    python tools/things25/run.py <joined public folder> <folder for the result>', '',
            'It must be a ground without things of an earlier run. Lay `<folder>/public` over it as the last step.', '']
    if sheets:
        out += [f"Pictures: {sheets}"]
    (folder/'report.md').write_text('\n'.join(out), encoding='utf8')
    print('report in', folder/'report.md')


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('public'), a.add_argument('out', type=Path), a.add_argument('--no-look', action='store_true')
    a.add_argument('--live')
    a.add_argument('--report', action='store_true', help='only write report.md again')
    a = a.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    over = a.out/'public'

    def go(*s):
        print('>', *s, flush=True)
        subprocess.run([sys.executable, str(HERE/s[0]), a.public, *map(str, s[1:])], check=True)
    if not a.report:
        go('place.py', over, *(['--live', a.live] if a.live else []))
        go('check.py', over)
        go('check.py', over, '--walk')
        shutil.rmtree(a.out/'walk', ignore_errors=True)
        if not a.no_look:
            go('look.py', over, a.out/'sheets')
    report(a.public, a.out, a.out/'sheets' if (a.out/'sheets').is_dir() else None)


if __name__ == '__main__':
    main()
