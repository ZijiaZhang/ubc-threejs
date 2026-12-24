"""Pack the gzip files of a finished build tighter. Every page reads them as before.

    python3 tools/repack.py dist --cache .repack

The exporters write gzip at ordinary settings. libdeflate at level 12 makes the
same data about a tenth smaller, but takes minutes for the whole site, so this
runs on the built site only and public/ keeps its files. Every new file is
unpacked and compared with the old one before it takes its place. The cache
holds finished files by the hash of what they replace; entries that a build
does not use are dropped.

shore/, outer/ and beaty/ stay as they are: their indexes name the packed size
or checksum of each file.
"""
import argparse, ctypes, ctypes.util, hashlib, os, sys, threading, time, zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

SKIP = ('shore/', 'outer/', 'beaty/')
LEVEL = 12


def library():
    name = os.environ.get('LIBDEFLATE') or ctypes.util.find_library('deflate') or 'libdeflate.so.0'
    lib = ctypes.CDLL(name)
    lib.libdeflate_alloc_compressor.restype = ctypes.c_void_p
    lib.libdeflate_alloc_compressor.argtypes = [ctypes.c_int]
    lib.libdeflate_gzip_compress_bound.restype = ctypes.c_size_t
    lib.libdeflate_gzip_compress_bound.argtypes = [ctypes.c_void_p, ctypes.c_size_t]
    lib.libdeflate_gzip_compress.restype = ctypes.c_size_t
    lib.libdeflate_gzip_compress.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_size_t, ctypes.c_void_p, ctypes.c_size_t]
    return lib


def unpack(data):
    """The content of a file that is one whole gzip stream and nothing else, or None."""
    stream = zlib.decompressobj(31)
    try:
        raw = stream.decompress(data)
    except zlib.error:
        return None
    return raw if stream.eof and not stream.unused_data else None


def replace(path, data):
    # A new file under the old name: the build may be hard-linked to its sources.
    fresh = path.with_name(path.name + '.new')
    fresh.write_bytes(data)
    os.replace(fresh, path)


def main():
    args = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    args.add_argument('site', type=Path)
    args.add_argument('--cache', type=Path)
    args.add_argument('--workers', type=int, default=os.cpu_count())
    args = args.parse_args()
    if not (args.site / 'index.html').is_file():
        sys.exit(f'{args.site} is not a finished build')
    lib, own, turns, begun = library(), threading.local(), {}, time.time()
    store = args.cache and args.cache / str(LEVEL)
    if store:
        store.mkdir(parents=True, exist_ok=True)

    def pack(raw):
        if not hasattr(own, 'encoder'):
            own.encoder = lib.libdeflate_alloc_compressor(LEVEL)
        room = lib.libdeflate_gzip_compress_bound(own.encoder, len(raw))
        out = ctypes.create_string_buffer(room)
        size = lib.libdeflate_gzip_compress(own.encoder, raw, len(raw), out, room)
        if not size:
            raise RuntimeError('libdeflate gave no result')
        return ctypes.string_at(out, size)

    def one(path):
        old = path.read_bytes()
        if old[:3] != b'\x1f\x8b\x08':
            return None
        raw = unpack(old)
        if raw is None:
            raise RuntimeError(f'{path} is not one gzip stream')
        name = hashlib.sha256(old).hexdigest()
        kept = store and store / name
        with turns.setdefault(name, threading.Lock()):  # equal files share an entry
            new = kept.read_bytes() if kept and kept.is_file() else None
            known = new is not None and unpack(new) == raw
            if not known:
                new = pack(raw)
                if unpack(new) != raw:
                    raise RuntimeError(f'{path} changed when packed')
                if kept:
                    replace(kept, new)
        if len(new) < len(old):
            replace(path, new)
        return len(old), min(len(old), len(new)), known, name

    files = [p for p in args.site.rglob('*.bin') if not p.relative_to(args.site).as_posix().startswith(SKIP)]
    files.sort(key=lambda p: -p.stat().st_size)
    with ThreadPoolExecutor(args.workers) as pool:
        done = [r for r in pool.map(one, files) if r]
    if store:
        used = {r[3] for r in done}
        for entry in store.iterdir():
            if entry.name not in used:
                entry.unlink()
    before, after = sum(r[0] for r in done), sum(r[1] for r in done)
    print(f'Packed {len(done)} files from {before} to {after} bytes, {(before - after) / 1e6:.1f} MB less, '
          f'{sum(r[2] for r in done)} from the cache, all compared, in {time.time() - begun:.0f} s')


if __name__ == '__main__':
    main()
