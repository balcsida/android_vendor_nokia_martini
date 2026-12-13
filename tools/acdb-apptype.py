#!/usr/bin/env python3
"""Rename the Windows Phone ACDB app types to the one the Android ACDB loader asks for.

The Nokia ACDB files of the Lumia 930/1520 index the audio processing calibration by app type 0x11134-0x1113F
(even = playback, odd = record). The OPPO msm8974 libacdbloader asks for 0x11130 for every device, so every
lookup fails with -8 and no calibration reaches the ADSP. This rewrites RX_APP and TX_APP to 0x11130 in:
  - ACGILUT0, ACGDLUT0, AVOLLUT0 (5-column tables, app type column detected)
  - the 0x113AD device property (app type -> ADM topology pairs) in DATAPOOL
  - ASTMLUT0 and the 0x113AE property of Global_cal (app type -> ASM stream topology)
RX_APP/TX_APP are the smallest app type of each group, so table order is kept.

usage: acdb-apptype.py <in.acdb> <out.acdb> [rx_app tx_app]
"""
import struct
import sys

TARGET = 0x11130


def chunks(d):
    i = d.find(b"MODIFIED")
    out = {}
    while i + 12 <= len(d):
        nm = d[i:i + 8].decode("latin1")
        sz = struct.unpack_from("<I", d, i + 8)[0]
        out[nm] = (i + 12, sz)
        i = i + 12 + sz
    return out


def main():
    src, dst = sys.argv[1], sys.argv[2]
    rx_app = int(sys.argv[3], 0) if len(sys.argv) > 3 else 0x11134
    tx_app = int(sys.argv[4], 0) if len(sys.argv) > 4 else 0x11135
    names = {rx_app, tx_app}
    d = bytearray(open(src, "rb").read())
    c = chunks(d)
    changed = {}

    def put(off, what):
        struct.pack_into("<I", d, off, TARGET)
        changed[what] = changed.get(what, 0) + 1

    for nm in ("ACGILUT0", "ACGDLUT0", "AVOLLUT0"):
        if nm not in c:
            continue
        o, sz = c[nm]
        n = struct.unpack_from("<I", d, o)[0]
        if n == 0 or sz != 4 + 20 * n:
            continue
        rows = [struct.unpack_from("<5I", d, o + 4 + 20 * k) for k in range(n)]
        col = next(j for j in range(5) if all(0x11134 <= r[j] <= 0x1113F for r in rows))
        for k, r in enumerate(rows):
            if r[col] in names:
                put(o + 4 + 20 * k + 4 * col, nm)

    if "DPROPLUT" in c and "DATAPOOL" in c:
        o, sz = c["DPROPLUT"]
        po, psz = c["DATAPOOL"]
        n = struct.unpack_from("<I", d, o)[0]
        for k in range(n):
            dev, pid, off = struct.unpack_from("<III", d, o + 4 + 12 * k)
            if pid != 0x113AD:
                continue
            ln = struct.unpack_from("<I", d, po + off)[0]
            for j in range(0, ln, 8):
                a = po + off + 4 + j
                if struct.unpack_from("<I", d, a)[0] in names:
                    put(a, "DPROP 0x113AD")

    if "GPROPLUT" in c and "DATAPOOL" in c:
        o, sz = c["GPROPLUT"]
        po, psz = c["DATAPOOL"]
        n = struct.unpack_from("<I", d, o)[0]
        for k in range(n):
            pid, off = struct.unpack_from("<II", d, o + 4 + 8 * k)
            if pid != 0x113AE:  # app type -> ASM stream topology
                continue
            ln = struct.unpack_from("<I", d, po + off)[0]
            for j in range(0, ln, 8):
                a = po + off + 4 + j
                if struct.unpack_from("<I", d, a)[0] == rx_app:
                    put(a, "GPROP 0x113AE")

    if "ASTMLUT0" in c:
        o, sz = c["ASTMLUT0"]
        n = struct.unpack_from("<I", d, o)[0]
        for k in range(n):
            a = o + 4 + 12 * k
            if struct.unpack_from("<I", d, a)[0] == rx_app:
                put(a, "ASTMLUT0")

    open(dst, "wb").write(d)
    print(src, "->", dst, changed)


if __name__ == "__main__":
    main()
