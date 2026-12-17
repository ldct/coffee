"""Seekable read-only file over HTTP Range requests, with byte counting and an on-disk range cache
so reruns don't re-download anything."""
import io, os, hashlib, urllib.request

class HTTPRangeFile(io.RawIOBase):
    def __init__(self, url, size, cache_dir=".rangecache"):
        self.url, self.size, self.pos = url, size, 0
        self.cache_dir = cache_dir; os.makedirs(cache_dir, exist_ok=True)
        self.bytes_fetched = 0; self.requests = 0
    def readable(self): return True
    def seekable(self): return True
    def tell(self): return self.pos
    def seek(self, off, whence=0):
        self.pos = off if whence == 0 else self.pos + off if whence == 1 else self.size + off
        return self.pos
    def _get(self, start, n):
        key = os.path.join(self.cache_dir, f"{start}-{n}")
        if os.path.exists(key):
            return open(key, "rb").read()
        req = urllib.request.Request(self.url, headers={"Range": f"bytes={start}-{start+n-1}",
                                                        "User-Agent": "boba-map-prototype (xuanji@gmail.com)"})
        data = urllib.request.urlopen(req).read()
        assert len(data) == n, (len(data), n)
        self.bytes_fetched += n; self.requests += 1
        if n >= 4_000_000 or not os.environ.get("NO_RANGE_CACHE"):  # footer always cached
            open(key, "wb").write(data)
        return data
    def read(self, n=-1):
        if n is None or n < 0: n = self.size - self.pos
        n = min(n, self.size - self.pos)
        if n <= 0: return b""
        d = self._get(self.pos, n); self.pos += n
        return d
    def readinto(self, b):
        d = self.read(len(b)); b[:len(d)] = d; return len(d)
