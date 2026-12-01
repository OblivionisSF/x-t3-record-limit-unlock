# Workflow and Troubleshooting

**English** | [中文](FLOW.md)

> ⚠️ This project is AI-generated. Modifying cfgdata carries risk — make a full backup first
> and read the "Safety and risks" and "Disclaimer" sections in the README.

---

## 1. End-to-end procedure

**Step 1 — Service mode**

1. Camera **off**, USB data cable connected (USB-A port, no hub)
2. **Hold SHUTTER + UP**
3. Power the camera **on** while holding, keep holding for 2–5 seconds
4. Success: **blank screen + orange indicator LED**

If it fails (LED blinks twice and dies, PC sees nothing): try another USB-A port, another
data cable, hold longer. See the troubleshooting table in section 4.

**Step 2 — Check the connection**

```
python xt3_cfg.py info
```

Expect `product: 'X-T3'` and `cfg size: 4,718,592`.

If it fails: check the WinUSB driver (Zadig), close Tether App / X Acquire / Capture One.

**Step 3 — Full backup (read-only)**

```
python xt3_cfg.py dump cfg.bin
```

Produces a 4.7 MB `cfg.bin`. **Keep it** — it is the most complete recovery option.
It contains the camera serial number; do not publish it.

**Step 4 — Confirm the stock values**

```
python xt3_cfg.py peek 0x8E4D
```

Expect `1198 1200 1797 1799 1799 1797 ...` (24 values).

If they are already `7200`, the patch was applied before. If they are something else, stop
and inspect before writing.

**Step 5 — Patch**

```
python xt3_cfg.py patch 0x8E4D 7200 --wait 90
```

The script writes 7200 into all 24 slots, reads them back, requests a save, then waits
90 seconds. **Do not cut power or unplug during the wait.**

**Step 6 — Cold boot**

1. Power off
2. **Remove the battery for ~10 seconds**
3. Reinsert and boot normally

The config is only reloaded from EEPROM on a cold boot.

**Step 7 — Verify**

| Check | Expectation |
|---|---|
| `peek 0x8E4D` | `7200 7200 ...` |
| 4K60p countdown | no longer starts at `19:59`; the number depends on free card space (close to `2:00:00` on a large empty card) |
| Recording | goes past 20 / 30 minutes, until the card fills or thermal protection stops it |

> The criterion is "the cap is no longer 20/30 minutes", not "it always shows 2:00:00".

---

## 2. How it works (text)

- At boot the camera copies the configuration data (cfgdata, 4,718,592 bytes) from EEPROM
  to RAM at `0x3E68000`.
- Modules read config values by offset: `get_config_byte(id)` / `get_config_word(id)`.
- The recording cap is **24 little-endian u16 seconds** at offset `0x8E4D`, one per movie mode.
- Stock: `1198 1200 1797 1799 1799 1797` × 4 groups (19:58 / 20:00 / 29:57 / 29:59).
- With `7200` (2 hours) the camera stops enforcing the old cap and counts down from the
  card-estimated available time instead.
- **Thermal management is a separate mechanism** (CPU / body / board / battery temperature
  limits) and is not touched by this tool.

---

## 3. Patch sequence (text)

1. PC calls `write_config_data(0, 0x8E4D, 7200×24)`.
2. The camera patches its **RAM copy** of the configuration.
3. PC reads back 48 bytes to confirm the RAM change.
4. PC sends the save command (app80 command `0x22`).
5. The camera acknowledges (`0x22 0x00`) — **the EEPROM is not written yet**.
6. The actual EEPROM write takes about **90 seconds**.
7. A power loss during the write interrupts it; the values revert at the next boot.
8. Only after a cold boot (battery pull) does the camera reload the new config.

---

## 4. Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| `camera not found` | not in service mode; WinUSB missing | re-enter service mode; install the driver with Zadig |
| LED blinks twice, no device | USB-C-to-C cable, hub, too short a hold | USB-A port + USB-A→C data cable; hold 5–10 s |
| `info` reports busy / access denied | another app owns the camera | close Tether App, X Acquire, Capture One |
| `save: OK` but values revert | save interrupted (< 90 s wait) | retry `patch ... --wait 90`, then pull the battery |
| Countdown unchanged, `peek` = 7200 | battery not pulled | cold boot: remove battery 10 s |
| 1080 still shows 29:59 | that mode is 30 min by stock design | check `peek`; 4K60p was the 19:59 mode |
| Countdown shorter than 2 hours | not enough free card space | normal; use a larger/emptier card |
| Yellow thermometer while recording | thermal warning (normal) | keep recording; the camera saves and stops at the thermal limit |
| Battery drains while USB-C connected | USB-C charges, does not power the camera | dummy battery + DC coupler for long takes |
| Limit is back to 20/30 minutes | factory reset overwrote the config | re-apply the patch |

---

## 5. Checklist

- [ ] Battery charged, USB-A data cable, direct port (no hub)
- [ ] Service mode confirmed (blank screen + orange LED)
- [ ] `info` shows `X-T3`
- [ ] `dump cfg.bin` saved somewhere safe (contains serial number — do not publish)
- [ ] `peek 0x8E4D` shows the stock `1198 1200 1797 1799 ...`
- [ ] `patch 0x8E4D 7200 --wait 90` completed with `save: OK`
- [ ] Power off, battery out 10 s, boot
- [ ] `peek 0x8E4D` shows `7200 ...`
- [ ] Countdown no longer starts at `19:59 / 29:59`
- [ ] Long recording test passed
- [ ] Restore method known (`backups/` + `cfg.bin` + stock table)
