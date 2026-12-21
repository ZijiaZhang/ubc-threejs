"""Publish one validated batch of baked lightmaps, or retry a previous push.

Run with Python 3.12 + Pillow. Defaults are relative to the web checkout.
The only stdout line is a JSON summary. --dry-run does not write or use the
network. A later invocation can retry a completed commit after disconnection.
"""
import argparse
from contextlib import contextmanager, nullcontext
import gzip
import io
import json
import math
import os
from pathlib import Path
import re
import stat
import struct
import subprocess
import sys
import tempfile
import zlib

from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / 'test-results/atlas/out'
REPO = ROOT.parent / 'ubc-lightmaps'
ORIGIN = 'https://github.com/ZijiaZhang/ubc-lightmaps.git'
INDEX = 'v1/index.bin'
SUBJECT = 'Publish campus lightmaps v1'
LAYERS = ('sky', 'sun', 'gold', 'night')
PART = 384 * 1024
MIB = 1024 * 1024
MAX_BATCH = 100 * MIB
# Leave headroom for the index history and Git metadata below 10 GB.
MAX_TREE = 9_500_000_000
SPAN = 416  # v1 virtual page slots per mesh, shared with atlas_layout.py


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def positive(value):
    return type(value) is int and value > 0


def plain(path, folder=False):
    """Reject symlinks, Windows junctions and devices before opening inputs."""
    info = path.lstat()
    regular = stat.S_ISDIR if folder else stat.S_ISREG
    check(regular(info.st_mode) and not getattr(info, 'st_file_attributes', 0)
          & stat.FILE_ATTRIBUTE_REPARSE_POINT, f'Unsafe path {path.name!r}')
    return info.st_size


def groups(row):
    """Return only generated file prefixes, never filesystem paths from mesh IDs."""
    check(isinstance(row, list) and len(row) == 4, 'Invalid mesh record')
    name, base, count, pages = row
    check(isinstance(name, str) and len(name) <= 256 and '/' in name
          and all(re.fullmatch(r'[A-Za-z0-9_-][A-Za-z0-9_.-]*', p) and not p.endswith('.')
                  for p in name.split('/')) and not name.lower().endswith('.bin'), 'Invalid mesh ID')
    check(positive(base) and positive(count), 'Invalid base or UV count')
    check(isinstance(pages, list) and pages, 'No receiver pages')
    result = [('uv', count)]
    seen = set()
    for page in pages:
        check(isinstance(page, list) and len(page) == 11, 'Invalid page record')
        number, box, parts = page[0], page[1:7], page[7:]
        check(type(number) is int and 0 <= number < SPAN and number not in seen, 'Invalid page number')
        seen.add(number)
        check(all(type(x) in (int, float) and math.isfinite(x) for x in box)
              and all(lo <= hi for lo, hi in zip(box, box[3:])), 'Invalid page bounds')
        check(all(map(positive, parts)), 'Missing page layer')
        result.extend((f'{number}-{layer}', n) for layer, n in zip(LAYERS, parts))
    return result


def validate_uv(data):
    # Stream the expanded data. Checking EOF also verifies the gzip CRC.
    with gzip.GzipFile(fileobj=io.BytesIO(data)) as stream:
        header = stream.read(16)
        check(len(header) == 16, 'Truncated UV header')
        n, m, k, version = struct.unpack('<4I', header)
        check(n > 0 and version == 1, 'Invalid UV header')
        left = 4 * (n + m) + 4 * m + 24 * k
        while left:
            block = stream.read(min(left, MIB))
            check(block, 'Short UV payload')
            left -= len(block)
        check(not stream.read(1), 'Extra UV data')


def validate_image(data, key):
    check(data[:4] == b'RIFF' and data[8:12] == b'WEBP'
          and int.from_bytes(data[4:8], 'little') + 8 == len(data), f'Invalid WebP {key}')
    with Image.open(io.BytesIO(data), formats=['WEBP']) as image:
        check(image.size == (642, 642) and image.n_frames == 1, f'Invalid image size {key}')
        check(not image.info.keys() & {'exif', 'xmp', 'icc_profile'}, f'Unexpected metadata {key}')
        image.load()
        if 'A' in image.getbands():
            check(image.getchannel('A').getbbox(), f'Empty image {key}')


def read_unit(folder, row, remaining, *, committed=False):
    """Retain the verified bytes so rebaking cannot change the published files."""
    parts = groups(row)
    check(folder.name == str(row[1]), 'Folder/base mismatch')
    files = {p.name for p in folder.iterdir()}
    check(sum(n for _, n in parts) + (not committed) == len(files), 'Missing or unexpected unit files')
    blobs = {}
    for key, count in parts:
        chunks = []
        for i in range(count):
            name = f'{key}-{i}.bin'
            check(name in files, f'Missing {name}')
            path = folder / name
            size = plain(path)
            check(0 < size <= PART, f'Invalid part size {name}')
            remaining -= size
            if remaining < 0:
                raise BatchFull
            data = path.read_bytes()
            check(len(data) == size, f'File changed {name}')
            blobs[f'v1/{folder.name}/{name}'] = data
            chunks.append(data)
        data = b''.join(chunks)
        if key == 'uv':
            validate_uv(data)
        else:
            validate_image(data, key)
    return blobs


def encode(rows):
    raw = json.dumps({'version': 1, 'meshes': rows}, allow_nan=False, separators=(',', ':'))
    return gzip.compress(raw.encode(), compresslevel=6, mtime=0)


def decode(data):
    if data is None:
        return []
    doc = json.loads(gzip.decompress(data))
    check(isinstance(doc, dict) and set(doc) == {'version', 'meshes'}
          and type(doc['version']) is int and doc['version'] == 1, 'Invalid v1 index')
    rows = doc['meshes']
    check(isinstance(rows, list), 'Invalid mesh list')
    pages = set()
    for row in rows:
        groups(row)
        keys = {row[1] + page[0] for page in row[3]}
        check(not pages.intersection(keys), 'Duplicate published page')
        pages.update(keys)
    check(len({row[0] for row in rows}) == len({row[1] for row in rows}) == len(rows),
          'Duplicate published ID or base')
    return rows


def names(rows):
    return {f'v1/{row[1]}/{key}-{i}.bin'
            for row in rows for key, count in groups(row) for i in range(count)}


def git(repo, *args, data=None, optional=False):
    cmd = ['git', '--no-optional-locks', *args]
    env = dict(os.environ, GIT_TERMINAL_PROMPT='0', GCM_INTERACTIVE='never')
    proc = subprocess.run(cmd, cwd=repo, input=data, capture_output=True, env=env,
                          timeout=300 if args[0] == 'push' else 90)
    if proc.returncode and not (optional and proc.returncode == 1):
        raise RuntimeError(proc.stderr.decode(errors='replace').strip() or f'git {args[0]} failed')
    return proc.stdout


def revision(repo, ref):
    return git(repo, 'rev-parse', '--verify', '--quiet', ref, optional=True).strip().decode()


def verify_repo(repo):
    plain(repo, folder=True)
    plain(repo / '.git', folder=True)
    check(Path(git(repo, 'rev-parse', '--show-toplevel').decode().strip()).resolve() == repo.resolve(),
          'Use a dedicated checkout')
    check(git(repo, 'branch', '--show-current').strip() == b'main', 'Expected branch main')
    for flags in ([], ['--push']):
        urls = git(repo, 'remote', 'get-url', *flags, '--all', 'origin').decode().splitlines()
        check(urls == [ORIGIN], 'Unexpected origin URL')
    check(not git(repo, 'status', '--porcelain', '-z', '--untracked-files=normal'),
          'Lightmap checkout must be clean')


@contextmanager
def writer(repo):
    # Released by the OS if the process exits during a push.
    with (repo / '.git/publish-lightmaps.lock').open('a+b') as lock:
        lock.seek(0)
        if os.name == 'nt':
            import msvcrt
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def inventory(repo):
    index = repo / INDEX
    if index.parent.exists():
        plain(index.parent, folder=True)
    old = index.read_bytes() if index.is_file() and plain(index) else None
    rows = decode(old)
    tracked = set(git(repo, 'ls-files', '-z', '--', 'v1').decode().split('\0')[:-1])
    check(sum(n for row in rows for _, n in groups(row)) <= len(tracked), 'Missing published parts')
    expected = names(rows)
    if old is not None:
        expected.add(INDEX)
    check(expected == tracked, 'Index and committed lightmap paths disagree')
    size = 0

    def walk(folder):
        nonlocal size
        for item in folder.iterdir():
            if item == repo / '.git':
                continue
            if item.is_dir():
                plain(item, folder=True)
                walk(item)
            else:
                length = plain(item)
                size += length
                if repo / 'v1' in item.parents:
                    check(item.relative_to(repo).as_posix() in tracked and length,
                          'Unexpected or empty file in v1')
    walk(repo)
    check(size <= MAX_TREE, 'Lightmap working tree exceeds the configured 9.5 GB budget')
    return old, rows, size


def pending(repo, head, rows):
    upstream = revision(repo, 'refs/remotes/origin/main')
    if upstream == head:
        return False
    # A retry can only publish one direct child that added the exact new units.
    parents = git(repo, 'show', '-s', '--format=%P', 'HEAD').decode().strip()
    subject = git(repo, 'show', '-s', '--format=%s', 'HEAD').decode().strip()
    check(parents == upstream and subject.startswith(SUBJECT + ' '),
          'Local main and origin/main differ outside a publisher retry')
    had_index = bool(upstream and git(repo, 'ls-tree', '--name-only', upstream, '--', INDEX).strip())
    before = decode(git(repo, 'show', f'{upstream}:{INDEX}')) if had_index else []
    check(len(rows) > len(before) and rows[:len(before)] == before, 'Pending index is not append-only')
    delta = git(repo, 'diff-tree', '--root', '--no-commit-id', '-r', '--no-renames',
                '--name-status', '-z', 'HEAD').decode().split('\0')[:-1]
    changes = dict(zip(delta[1::2], delta[::2]))
    expected = dict.fromkeys(names(rows[len(before):]), 'A')
    expected[INDEX] = 'M' if had_index else 'A'
    check(changes == expected, 'Unexpected files in pending commit')
    remaining = MAX_BATCH - (repo / INDEX).stat().st_size
    try:
        for row in rows[len(before):]:
            parts = read_unit(repo / 'v1' / str(row[1]), row, remaining, committed=True)
            remaining -= sum(map(len, parts.values()))
    except BatchFull as exc:
        raise ValueError('Pending commit exceeds 100 MiB') from exc
    return True

class BatchFull(Exception):
    pass


def select(source, rows, budget):
    plain(source, folder=True)
    by_base = {r[1]: r for r in rows}
    ids = {r[0] for r in rows}
    pages = {r[1] + page[0] for r in rows for page in r[3]}
    chosen, invalid = [], []
    remaining = budget
    more = False
    folders = sorted((p for p in source.iterdir() if re.fullmatch('[1-9][0-9]*', p.name)),
                     key=lambda p: (len(p.name), p.name))
    for folder in folders:
        try:
            plain(folder, folder=True)
            marker = folder / 'done.json'
            if not marker.exists():
                continue
            plain(marker)
            raw = marker.read_bytes()
            row = json.loads(raw)
            base = int(folder.name)
            if base in by_base:
                check(by_base[base] == row, 'Base already published with a different record')
                continue
            groups(row)
            check(row[0] not in ids, 'Mesh already indexed under another base')
            keys = {base + page[0] for page in row[3]}
            check(not pages.intersection(keys), 'Page already indexed under another base')
            blobs = read_unit(folder, row, remaining)
            check(raw == marker.read_bytes(), 'Completion marker changed while reading')
            remaining -= sum(map(len, blobs.values()))
            ids.add(row[0])
            pages.update(keys)
            chosen.append((row, blobs))
        except BatchFull:
            if chosen:
                more = True
                break
            invalid.append({'base': folder.name, 'error': 'Unit exceeds available budget'})
        except (ValueError, OSError, EOFError, OverflowError, zlib.error, Image.DecompressionBombError) as exc:
            invalid.append({'base': folder.name, 'error': str(exc)})
    while chosen:
        index = encode(rows + [r for r, _ in chosen])
        if len(index) <= remaining:
            break
        row, blobs = chosen.pop()
        remaining += sum(map(len, blobs.values()))
        if chosen:
            more = True
        else:
            invalid.append({'base': row[1], 'error': 'Unit plus index exceeds available budget'})
    return chosen, index if chosen else None, more, invalid


def replace(path, data):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
        f.write(data)
    try:
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def commit(repo, head, old, chosen, index):
    path = repo / INDEX
    paths = [key for _, blobs in chosen for key in blobs] + [INDEX]
    spec = ('\0'.join(paths) + '\0').encode()
    options = ['--pathspec-from-file=-', '--pathspec-file-nul']
    created, folders = [], []
    written = staged = False
    verify_repo(repo)
    check(head == revision(repo, 'HEAD'), 'HEAD changed during validation')
    try:
        if not path.parent.exists():
            path.parent.mkdir()
            folders.append(path.parent)
        for row, blobs in chosen:
            folder = path.parent / str(row[1])
            folder.mkdir()  # Never reuse an existing base, even one ignored by Git.
            folders.append(folder)
            for name, blob in blobs.items():
                target = repo / name
                with target.open('xb') as out:
                    created.append(target)
                    out.write(blob)
        replace(path, index)
        written = True
        staged = True
        git(repo, 'add', *options, data=spec)
        actual = git(repo, 'diff', '--cached', '--name-only', '-z', '--no-renames')
        check(set(actual.decode().split('\0')[:-1]) == set(paths), 'Unexpected staged changes')
        git(repo, 'commit', '--only', '-m', f'{SUBJECT} (+{len(chosen)} meshes)', *options, data=spec)
    except BaseException:
        # Once committed the files are durable. A failed push must leave them
        # alone so the next invocation can verify and retry the same commit.
        if revision(repo, 'HEAD') == head:
            if staged:
                cmd = ['restore', '--staged'] if head else ['rm', '--cached', '-q']
                staged_names = git(repo, 'diff', '--cached', '--name-only', '-z', '--no-renames')
                ours = set(paths).intersection(staged_names.decode().split('\0'))
                if ours:
                    git(repo, *cmd, *options, data=('\0'.join(ours) + '\0').encode())
            if written:
                if old is None:
                    path.unlink()
                else:
                    replace(path, old)
            for target in created:
                target.unlink(missing_ok=True)
            for folder in reversed(folders):
                folder.rmdir()
        raise
    return revision(repo, 'HEAD')


def push(repo, head):
    check(head == revision(repo, 'HEAD'), 'HEAD changed during publication')
    git(repo, 'push', 'origin', f'{head}:refs/heads/main')


def publish(source=SOURCE, repo=REPO, *, dry_run=False, max_bytes=MAX_BATCH):
    source, repo = Path(source).absolute(), Path(repo).absolute()
    check(positive(max_bytes) and max_bytes <= MAX_BATCH, 'Batch limit must be 1 byte to 100 MiB')
    check(not (repo.resolve().is_relative_to(source.resolve()) or
               source.resolve().is_relative_to(repo.resolve())), 'Source and checkout must be separate')
    verify_repo(repo)
    with nullcontext() if dry_run else writer(repo):
        old, rows, size = inventory(repo)
        head = revision(repo, 'HEAD')
        result = dict(action='idle', dry_run=dry_run, added=0, total=len(rows), batch_bytes=0,
                      tree_bytes=size, more=False, invalid=[], commit=head or None)
        if pending(repo, head, rows):
            result.update(action='retry', more=True)
            if not dry_run:
                push(repo, head)
            return result
        budget = min(max_bytes, MAX_TREE - size + len(old or b''))
        chosen, index, more, invalid = select(source, rows, budget)
        result.update(more=more, invalid=invalid)
        if not chosen:
            return result
        batch_size = sum(len(b) for _, blobs in chosen for b in blobs.values()) + len(index)
        result.update(action='publish', added=len(chosen), total=len(rows) + len(chosen),
                      batch_bytes=batch_size, tree_bytes=size - len(old or b'') + batch_size)
        if not dry_run:
            head = commit(repo, head, old, chosen, index)
            result['commit'] = head
            push(repo, head)
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=SOURCE)
    parser.add_argument('--repo', type=Path, default=REPO)
    parser.add_argument('--max-mib', type=int, default=100, help='1 to 100, including the new index')
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args()
    try:
        summary = publish(args.source, args.repo, dry_run=args.dry_run, max_bytes=args.max_mib * MIB)
    except (OSError, ValueError, RuntimeError, EOFError, OverflowError, zlib.error, subprocess.TimeoutExpired) as exc:
        print(f'Lightmap publish failed: {exc}', file=sys.stderr)
        return 1
    print(json.dumps(summary, separators=(',', ':')))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
