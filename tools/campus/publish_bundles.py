"""Publish a staged lightmap distribution to the ubc-lightmaps checkout.

    python -B tools/campus/publish_bundles.py path/to/bundled/v3 [--dry-run]

The name of the folder is the version and its place in the checkout. Run
stage_atlas.py first, and `git pull --ff-only` in the checkout if --dry-run says
that it is behind. Meshes go out in several commits and pushes, with the
index.bin in the last one, so the index never names a file that is not yet
online. Rerun the same command after a disconnection. Files already committed
are compared with the staged ones and are never replaced.
"""
import argparse
import gzip
from hashlib import sha1
import json
import os
from pathlib import Path
import subprocess
import sys

if __package__:
    from . import atlas_bundle as bundle, publish_lightmaps as v1
else:
    import atlas_bundle as bundle
    import publish_lightmaps as v1

check = v1.check
SUBJECT = 'Publish campus lightmaps'
ROOM = 10_000_000_000   # what GitHub advises a repository to stay below
BATCH = 400 * v1.MIB   # GitHub refuses a push over 2 GB.
# The packs are already compressed. Trying to deflate them again takes longer
# than sending them.
FAST = ('-c', 'core.autocrlf=false', '-c', 'core.safecrlf=false', '-c', 'core.compression=0',
        '-c', 'pack.window=0', '-c', 'gc.auto=0', '-c', 'maintenance.auto=false')


def git(repo, *args, data=None, timeout=300):
    env = dict(os.environ, GIT_TERMINAL_PROMPT='0', GCM_INTERACTIVE='never')
    proc = subprocess.run(['git', *FAST, *args], cwd=repo, input=data, capture_output=True,
                          env=env, timeout=timeout)
    if proc.returncode:
        raise RuntimeError(proc.stderr.decode(errors='replace').strip() or f'git {args[0]} failed')
    return proc.stdout


def committed(repo, name):
    """Map each published path of one version to its Git blob ID."""
    rows = git(repo, 'ls-tree', '-r', '-z', 'HEAD', '--', name).decode().split('\0')[:-1]
    return {path: info.split()[2] for info, path in (row.split('\t', 1) for row in rows)}


def blob(data):
    return sha1(b'blob %d\0' % len(data) + data).hexdigest()


def units(source):
    """Return [(folder, {name: size})] in index order after checking the file list."""
    v1.plain(source, folder=True)
    check(source.name in ('v2', 'v3', 'v4'), 'Expected a folder v2, v3 or v4')
    version = int(source.name[1:])
    doc = json.loads(gzip.decompress((source / 'index.bin').read_bytes()))
    check(set(doc) == {'version', 'meshes'} and doc['version'] == version and doc['meshes'], f'Not a v{version} index')
    bundle.validate_manifest([m[1], *m[4]] for m in doc['meshes'])
    result = []
    for mesh in doc['meshes']:
        v1.groups(mesh[:4])
        folder = source / str(mesh[1])
        sizes = {p.name: v1.plain(p) for p in folder.iterdir()}
        packs = {f'pack-{i}.bin': n for i, n in enumerate(mesh[4][0])}
        check(set(sizes) == packs.keys() | {f'uv-{i}.bin' for i in range(mesh[2])} and
              all(sizes[k] == n for k, n in packs.items()) and all(sizes.values()),
              f'Staged files differ from the index at {mesh[1]}')
        result.append((folder.name, sizes))
    check({p.name for p in source.iterdir()} == {name for name, _ in result} | {'index.bin'},
          'Unexpected staged files')
    return result


def push(repo):
    if v1.revision(repo, 'HEAD') != v1.revision(repo, 'refs/remotes/origin/main'):
        git(repo, 'merge-base', '--is-ancestor', 'refs/remotes/origin/main', 'HEAD')
        git(repo, 'push', 'origin', 'HEAD:refs/heads/main', timeout=1800)


def publish(source, repo, dry_run=False):
    source, repo = Path(source).resolve(), Path(repo).resolve()
    rows = units(source)
    v1.verify_repo(repo)
    place = source.name
    if dry_run:
        size = sum(sum(f.values()) for _, f in rows) + (source / 'index.bin').stat().st_size
        packed = dict(r.split(': ') for r in git(repo, 'count-objects', '-v').decode().splitlines())
        before = 1024*(int(packed['size-pack']) + int(packed['size']))
        behind = int(git(repo, 'rev-list', '--count', 'HEAD..refs/remotes/origin/main'))
        return dict(meshes=len(rows), files=sum(len(f) for _, f in rows) + 1,
                    bytes=size, published=place + '/index.bin' in committed(repo, place),
                    repository_before=before, repository_after=before + size,
                    room_left=ROOM - before - size, commits_behind=behind)
    with v1.writer(repo):
        done = committed(repo, place)
        batches, size = [[]], 0
        for name, files in rows:
            paths = [f'{name}/{key}' for key in files]
            if all(place + '/' + p in done for p in paths):
                for p in paths:
                    check(done[place + '/' + p] == blob((source / p).read_bytes()), f'Published file differs: {p}')
                continue
            total = sum(files.values())
            if size + total > BATCH:
                batches.append([])
                size = 0
            batches[-1] += paths
            size += total
        if place + '/index.bin' in done:
            check(batches == [[]] and done[place + '/index.bin'] == blob((source / 'index.bin').read_bytes()),
                  f'A different {place} index is already published')
        else:
            batches[-1].append('index.bin')
        push(repo)   # A commit left over from an interrupted run.
        for i, paths in enumerate(filter(None, batches)):
            expected = {}
            for p in paths:
                data = (source / p).read_bytes()
                target = repo / place / p
                target.parent.mkdir(parents=True, exist_ok=True)
                v1.replace(target, data)
                expected[place + '/' + p] = blob(data)
            spec = ('\0'.join(expected) + '\0').encode()
            git(repo, 'add', '--pathspec-from-file=-', '--pathspec-file-nul', data=spec)
            staged = git(repo, 'diff', '--cached', '--name-only', '-z', '--no-renames')
            check(set(staged.decode().split('\0')[:-1]) == expected.keys(), 'Unexpected staged changes')
            git(repo, 'commit', '-q', '-m', f'{SUBJECT} {place} ({i + 1}/{len(batches)})')
            now = committed(repo, place)
            check(all(now[p] == h for p, h in expected.items()), 'Git stored different bytes')
            push(repo)
            print(f'Published part {i + 1}/{len(batches)}', file=sys.stderr, flush=True)
    return dict(meshes=len(rows), commit=v1.revision(repo, 'HEAD'))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('--repo', type=Path, default=v1.REPO)
    parser.add_argument('--dry-run', action='store_true', help='Check the staged files and the checkout only')
    args = parser.parse_args()
    print(json.dumps(publish(args.source, args.repo, args.dry_run)))
