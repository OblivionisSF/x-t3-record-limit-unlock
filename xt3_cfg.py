#!/usr/bin/env python3
"""X-T3 config-data (cfgdata) helper for the video record limit.

!! AI-GENERATED PROJECT - REVIEW BEFORE USE !!
This script was produced with AI assistance. It writes the camera's configuration
area in service mode. A wrong value or a power loss during the EEPROM write can lose
settings or leave the camera in a bad state. Back up first (dump) and use at your own
risk. Not a firmware flash; no firmware/bootloader/SD-card changes.

Uses the ff80 jig protocol (service mode) to read/patch the camera's
configuration blob.  The 30/20-minute caps live there as 24 little-endian
u16 seconds (one per movie mode), exactly like the X-T4 tool by fujiflake.

Put the camera into service mode first:
    power off, connect USB, hold SHUTTER + UP, power on.
    Blank screen + orange LED = service mode.

Commands:
    python xt3_cfg.py info
    python xt3_cfg.py dump  cfg.bin
    python xt3_cfg.py find  cfg.bin
    python xt3_cfg.py patch 0x8E4D 7200          # write + save
    python xt3_cfg.py patch 0x8E4D 7200 --dry-run
    python xt3_cfg.py restore backups/caps-*.bin   # write a backup back
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import os
import struct
import sys
import time
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "fffw", "ff80"))

USB_VID, USB_PID = 0x04CB, 0xFF80
CAP_COUNT = 24
CAP_SIZE = CAP_COUNT * 2


def open_camera():
    import usb1
    import fftlib
    import ffjlib

    ctx = usb1.USBContext()
    h = ctx.openByVendorIDAndProductID(USB_VID, USB_PID, skip_on_error=True)
    if h is None:
        raise SystemExit(
            "camera not found in service mode (04cb:ff80).\n"
            "  - power off, plug USB, hold SHUTTER + UP, power on\n"
            "  - on Windows the interface needs the WinUSB driver (Zadig)"
        )
    fft = fftlib.ftl(h)
    jig = ffjlib.jig(fft)
    h.claimInterface(0)
    fft.open_session()
    return ctx, h, fft, jig


def device_info(jig):
    out = {}
    for name, tag in (("product", 0x04), ("fw", 0x08), ("vendor", 0x01)):
        try:
            out[name] = jig.get_device_info(tag).strip("\x00 ")
        except Exception as exc:  # noqa: BLE001
            out[name] = f"<{exc}>"
    return out


def cfg_geometry(jig):
    max_size, max_rw = jig.get_config_data_size()
    return int(max_size), int(max_rw)


def read_all(jig, size, chunk):
    data = bytearray()
    while len(data) < size:
        n = min(chunk, size - len(data))
        data += jig.read_config_data(0, len(data), n)
        print(f"\r  read {len(data):,}/{size:,}", end="", flush=True)
    print()
    return bytes(data[:size])


def describe(vals):
    return " ".join(f"{v}({v // 60}:{v % 60:02d})" for v in vals)


def find_caps(data: bytes):
    """Return candidate offsets of a 24x u16 seconds table."""
    out = []
    for off in range(0, len(data) - CAP_SIZE):
        # cheap pre-filter: the first value must be a plausible duration
        v0 = data[off] | (data[off + 1] << 8)
        if not 60 <= v0 <= 8 * 3600:
            continue
        vals = struct.unpack_from("<%dH" % CAP_COUNT, data, off)
        if not all(60 <= v <= 8 * 3600 for v in vals):
            continue
        # movie-mode caps cluster near 20 min and 30 min
        near20 = sum(1 for v in vals if 1150 <= v <= 1250)
        near30 = sum(1 for v in vals if 1750 <= v <= 1850)
        if near20 + near30 < CAP_COUNT - 2:
            continue
        if near20 == 0 or near30 == 0:
            continue
        score = near20 + near30
        out.append((score, off, vals))
    out.sort(key=lambda x: (-x[0], x[1]))
    return out


def cmd_info(_args):
    ctx, h, fft, jig = open_camera()
    try:
        print("device:", device_info(jig))
        max_size, max_rw = cfg_geometry(jig)
        print(f"cfg size: {max_size:,} bytes   max rw: {max_rw:,}")
    finally:
        with contextlib.suppress(Exception):
            fft.close_session()
        ctx.close()


def cmd_dump(args):
    ctx, h, fft, jig = open_camera()
    try:
        print("device:", device_info(jig))
        size, rw = cfg_geometry(jig)
        print(f"cfg size: {size:,}  chunk {rw:,}")
        data = read_all(jig, size, rw)
        with open(args.file, "wb") as f:
            f.write(data)
        print(f"wrote {args.file}  {len(data):,} B  sha256={hashlib.sha256(data).hexdigest()}")
    finally:
        with contextlib.suppress(Exception):
            fft.close_session()
        ctx.close()


def cmd_find(args):
    data = open(args.file, "rb").read()
    print(f"{args.file}: {len(data):,} bytes")
    cands = find_caps(data)
    if not cands:
        print("no 24x u16 cap-like table found")
        return
    for score, off, vals in cands[:8]:
        print(f"\noffset 0x{off:X}  score {score}")
        print("  " + describe(vals))


def cmd_peek(args):
    ctx, h, fft, jig = open_camera()
    try:
        for page in (0, 1):
            try:
                r = bytes(jig.read_config_data(page, args.offset, args.count))
                print(f"page {page} @0x{args.offset:X}: {r.hex()}")
                vals = struct.unpack("<%dH" % (len(r) // 2), r[: len(r) // 2 * 2])
                print("   u16:", " ".join(str(v) for v in vals))
            except Exception as exc:  # noqa: BLE001
                print(f"page {page}: error {exc}")
    finally:
        with contextlib.suppress(Exception):
            fft.close_session()
        ctx.close()


def cmd_patch(args):
    off = args.offset
    secs = args.seconds
    print("WARNING: AI-generated tool. Writing cfgdata is risky.")
    print("         Make sure you have a full backup (dump) and a charged battery,")
    print("         and wait the full 90 s after saving before cutting power.")
    ctx, h, fft, jig = open_camera()
    try:
        info = device_info(jig)
        print("device:", info)
        if "X-T3" not in info.get("product", "") and "X-T3" not in info.get("vendor", "") and not args.force:
            raise SystemExit(f"refusing: product is {info.get('product')!r} (use --force to override)")

        cur = bytes(jig.read_config_data(args.page, off, CAP_SIZE))
        vals = struct.unpack("<%dH" % CAP_COUNT, cur)
        print(f"page {args.page} current:", describe(vals))
        if args.page == 0:
            try:
                p1 = bytes(jig.read_config_data(1, off, CAP_SIZE))
                print("page 1 current:", describe(struct.unpack("<%dH" % CAP_COUNT, p1)))
            except Exception as exc:  # noqa: BLE001
                print("page 1:", exc)

        if args.dry_run:
            print("dry run, nothing written")
            return

        backup_dir = os.path.join(HERE, "backups")
        os.makedirs(backup_dir, exist_ok=True)
        stamp = time.strftime("%Y%m%d-%H%M%S")
        with open(os.path.join(backup_dir, f"caps-{stamp}.bin"), "wb") as f:
            f.write(cur)
        print("backup of the 48 bytes saved")

        new = struct.pack("<%dH" % CAP_COUNT, *([secs] * CAP_COUNT))
        jig.write_config_data(args.page, off, bytearray(new))
        back = bytes(jig.read_config_data(args.page, off, CAP_SIZE))
        if back != new:
            raise SystemExit("verify failed: read-back differs")
        print("written:", describe(struct.unpack("<%dH" % CAP_COUNT, back)))

        jig.app80_request(0x22, bytearray([0xFF]))
        wait = getattr(args, "wait", 30)
        print(f"save requested, waiting {wait}s for the EEPROM write ...")
        time.sleep(wait)
        fft.nop()
        r = jig.app80_response()
        ok = r[0] == 0x22 and r[1] == 0
        print("save:", "OK" if ok else f"unexpected response {r[:6].hex()}")
    finally:
        with contextlib.suppress(Exception):
            fft.close_session()
        ctx.close()


def cmd_restore(args):
    """Write a 48-byte backup (from backups/ or the stock table) back to the camera."""
    data = Path(args.file).read_bytes()
    if len(data) != CAP_SIZE:
        raise SystemExit(f"backup must be exactly {CAP_SIZE} bytes, got {len(data)}")
    print("WARNING: AI-generated tool. Restoring cfgdata is risky.")
    print("         Wait the full 90 s after saving before cutting power.")
    ctx, h, fft, jig = open_camera()
    try:
        info = device_info(jig)
        print("device:", info)
        if "X-T3" not in info.get("product", "") and "X-T3" not in info.get("vendor", "") and not args.force:
            raise SystemExit(f"refusing: product is {info.get('product')!r} (use --force to override)")

        cur = bytes(jig.read_config_data(0, args.offset, CAP_SIZE))
        print("current:", describe(struct.unpack("<%dH" % CAP_COUNT, cur)))
        print("restore:", describe(struct.unpack("<%dH" % CAP_COUNT, data)))
        if args.dry_run:
            print("dry run, nothing written")
            return

        backup_dir = os.path.join(HERE, "backups")
        os.makedirs(backup_dir, exist_ok=True)
        stamp = time.strftime("%Y%m%d-%H%M%S")
        with open(os.path.join(backup_dir, f"pre-restore-{stamp}.bin"), "wb") as f:
            f.write(cur)
        print("backup of the current 48 bytes saved")

        jig.write_config_data(0, args.offset, bytearray(data))
        back = bytes(jig.read_config_data(0, args.offset, CAP_SIZE))
        if back != data:
            raise SystemExit("verify failed: read-back differs")
        print("written:", describe(struct.unpack("<%dH" % CAP_COUNT, back)))

        jig.app80_request(0x22, bytearray([0xFF]))
        wait = getattr(args, "wait", 90)
        print(f"save requested, waiting {wait}s for the EEPROM write ...")
        time.sleep(wait)
        fft.nop()
        r = jig.app80_response()
        ok = r[0] == 0x22 and r[1] == 0
        print("save:", "OK" if ok else f"unexpected response {r[:6].hex()}")
    finally:
        with contextlib.suppress(Exception):
            fft.close_session()
        ctx.close()


def main(argv):
    ap = argparse.ArgumentParser(description="X-T3 cfgdata / video-cap helper")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("info")
    p.set_defaults(func=cmd_info)

    p = sub.add_parser("dump")
    p.add_argument("file")
    p.set_defaults(func=cmd_dump)

    p = sub.add_parser("find")
    p.add_argument("file")
    p.set_defaults(func=cmd_find)

    p = sub.add_parser("patch")
    p.add_argument("offset", type=lambda s: int(s, 0))
    p.add_argument("seconds", type=int)
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--force", action="store_true")
    p.add_argument("--page", type=int, default=0)
    p.add_argument("--wait", type=int, default=30)
    p.set_defaults(func=cmd_patch)

    p = sub.add_parser("peek")
    p.add_argument("offset", type=lambda s: int(s, 0))
    p.add_argument("count", type=int, nargs="?", default=48)
    p.set_defaults(func=cmd_peek)

    p = sub.add_parser("restore")
    p.add_argument("file", help="48-byte backup file (e.g. backups/caps-*.bin)")
    p.add_argument("--offset", type=lambda s: int(s, 0), default=0x8E4D)
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--force", action="store_true")
    p.add_argument("--wait", type=int, default=90)
    p.set_defaults(func=cmd_restore)

    args = ap.parse_args(argv[1:])
    args.func(args)


if __name__ == "__main__":
    main(sys.argv)
