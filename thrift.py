"""Minimal Thrift compact-protocol decoder (enough for Parquet PageHeader)."""
class R:
    def __init__(s, b, p=0): s.b, s.p = b, p
    def byte(s): v = s.b[s.p]; s.p += 1; return v
    def varint(s):
        r = sh = 0
        while True:
            x = s.byte(); r |= (x & 0x7f) << sh; sh += 7
            if not x & 0x80: return r
    def zz(s): v = s.varint(); return (v >> 1) ^ -(v & 1)
    def val(s, t):
        if t in (1, 2): return t == 1
        if t == 3: return s.byte()
        if t in (4, 5, 6): return s.zz()
        if t == 7: s.p += 8; return None
        if t == 8: n = s.varint(); v = s.b[s.p:s.p+n]; s.p += n; return v
        if t in (9, 10):
            h = s.byte(); n = h >> 4; et = h & 15
            if n == 15: n = s.varint()
            return [s.val(et) for _ in range(n)]
        if t == 11:
            n = s.varint()
            if n: kv = s.byte(); return [(s.val(kv >> 4), s.val(kv & 15)) for _ in range(n)]
            return []
        if t == 12: return s.struct()
        raise ValueError(t)
    def struct(s):
        d = {}; fid = 0
        while True:
            h = s.byte()
            if h == 0: return d
            t = h & 15; delta = h >> 4
            fid = fid + delta if delta else s.zz()
            d[fid] = s.val(t)
