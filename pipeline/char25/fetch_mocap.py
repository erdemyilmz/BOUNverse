"""Fetch single members of the 100STYLE archive (CC BY 4.0) over HTTP range requests, without the full 1.4 GB zip.
  python -I fetch_mocap.py <out dir> list [regex]   |   python -I fetch_mocap.py <out dir> get <regex>"""
import io, re, time, sys, zipfile, urllib.request, pathlib
URL = "https://zenodo.org/records/8127870/files/100STYLE.zip?download=1"
class Ranged(io.RawIOBase):
    def __init__(s, url, block=1 << 20):
        s.url, s.pos, s.block, s.cache = url, 0, block, {}
        s.size = int(s._get("bytes=0-0", True))
    def _get(s, rng, size=False):
        for k in range(6):   # Zenodo drops connections now and then
            try:
                r = urllib.request.urlopen(urllib.request.Request(s.url, headers={"Range": rng}), timeout=30)
                return r.headers["Content-Range"].split("/")[1] if size else r.read()
            except Exception as e:
                err = e; time.sleep(1 + k)
        raise err
    def seekable(s): return True
    def readable(s): return True
    def tell(s): return s.pos
    def seek(s, o, w=0): s.pos = o if w == 0 else (s.pos + o if w == 1 else s.size + o); return s.pos
    def readinto(s, b):
        n = min(len(b), s.size - s.pos)
        if n <= 0: return 0
        k = s.pos // s.block
        if k not in s.cache:
            if len(s.cache) > 8: s.cache.pop(next(iter(s.cache)))
            s.cache[k] = s._get(f"bytes={k * s.block}-{min((k + 1) * s.block, s.size) - 1}")
        o = s.pos - k * s.block; d = s.cache[k][o:o + n]; b[:len(d)] = d; s.pos += len(d); return len(d)
out, cmd, rx = pathlib.Path(sys.argv[1]), sys.argv[2], re.compile(sys.argv[3] if len(sys.argv) > 3 else ".")
z = zipfile.ZipFile(Ranged(URL))
for i in z.infolist():
    if not rx.search(i.filename) or i.is_dir(): continue
    print(i.filename, i.file_size, i.compress_size, flush=True)
    if cmd == "get": (out / pathlib.Path(i.filename).name).write_bytes(z.read(i))
