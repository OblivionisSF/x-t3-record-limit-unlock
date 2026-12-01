# X-T3 Record Limit Unlock

**English** | [中文](README.md)

> ⚠️ **Read before use**
>
> - **This project is AI-generated** (code, documentation and analysis). Review the code
>   yourself before running it on a camera.
> - **Modifying camera configuration data is risky**: a wrong value or a power loss during
>   the write can lose settings, break features, or in the worst case require service.
>   **Use at your own risk.**
> - This tool **does not flash firmware**, but it does write the camera's configuration
>   area in service mode. Always make a full backup and follow the steps exactly.

Remove the **20 / 30-minute movie recording cap** on the Fujifilm **X-T3** by editing the
camera's configuration data (`cfgdata`) over the service ("jig") USB interface.

**No firmware is flashed.** Only 48 bytes in the camera's configuration area are changed,
and a backup is taken before every write.

Tested on: **X-T3, firmware 5.11**. The countdown changed from `19:59 / 29:59` to
`2:00:00` and recording continues past the old limits.

---

## Why it works

The recording limit is **not** in the firmware image. It lives in the camera's per-unit
configuration data (4,718,592 bytes, mapped to RAM at `0x3E68000` at boot):

| Field | Value |
|---|---|
| Offset | `0x8E4D` |
| Format | 24 × little-endian **u16, seconds**, one per movie mode |
| Stock values | `1198 1200 1797 1799 1799 1797` × 4 groups (19:58 / 20:00 / 29:57 / 29:59) |
| Patched values | `7200` × 24 (2 hours) |

The camera reads this table at boot, so changing it changes the cap. Thermal protection is
a completely separate mechanism and stays untouched — the camera still warns and aborts
when it gets too hot.

> The same table exists on the X-T4 at the same offset; this tool follows the approach of
> the X-T4 "fujiflake" tool and reuses the `fffw` jig library.

---

## Workflow

```mermaid
flowchart LR
    A[Service mode<br/>SHUTTER + UP] --> B[info]
    B --> C[dump<br/>full backup]
    C --> D[peek 0x8E4D]
    D --> E[patch 7200<br/>--wait 90]
    E --> F[battery pull<br/>cold boot]
    F --> G[verify countdown<br/>record &gt; 20/30 min]
```

Full flowchart, patch sequence diagram, troubleshooting tree and checklist:
**[docs/FLOW.en.md](docs/FLOW.en.md)** (Chinese: [docs/FLOW.md](docs/FLOW.md))

---

## Requirements

- Python 3.9+
- `pip install libusb1`
- A USB **data** cable (not charge-only), plugged into a **USB-A** port on the PC
- Windows: WinUSB driver for `04CB:FF80` (install once with [Zadig](https://zadig.akeo.ie/))
- Linux: udev rules from the `fffw` project, or run as root

---

## Step 1 — Put the camera into service mode

1. Camera **off**, USB cable connected
2. **Hold the shutter button + the UP button**
3. While holding both, turn the camera **on**
4. Keep holding for ~2–5 seconds

Success looks like: **blank screen + orange indicator LED**.

> If the LED blinks twice and dies, or Zadig shows nothing: try another USB-A port and a
> different data cable, and hold the buttons longer.

## Step 2 — Driver (Windows, once)

Open Zadig → `Options → List All Devices` → select **04CB / FF80** → choose **WinUSB** →
`Install Driver`.

## Step 3 — Check the connection

```bash
cd x-t3-record-limit-unlock
python xt3_cfg.py info
```

Expected output:

```
device: {'product': 'X-T3', 'fw': '2.58', 'vendor': 'FUJIFILM'}
cfg size: 4,718,592 bytes   max rw: 256
```

## Step 4 — Back up the configuration (read-only)

```bash
python xt3_cfg.py dump cfg.bin
```

This dumps the whole 4.7 MB configuration area. **Keep this file** — it is a full backup.

You can inspect the cap table before writing:

```bash
python xt3_cfg.py find cfg.bin      # scan a dump for cap-like tables
python xt3_cfg.py peek 0x8E4D       # read the 24 values from the camera
```

## Step 5 — Patch

```bash
python xt3_cfg.py patch 0x8E4D 7200 --wait 90
```

- writes `7200` into all 24 slots,
- reads them back and verifies,
- asks the camera to save the config to EEPROM,
- waits **90 seconds** for the EEPROM write to finish.

> **Do not cut power during the wait.** A 5-second wait is not enough on the X-T3 — the
> write gets interrupted and the values revert at the next boot.

## Step 6 — Power cycle to activate

1. Power the camera off
2. **Remove the battery for ~10 seconds**
3. Reinsert the battery and boot normally

The config is only reloaded from EEPROM on a cold boot.

## Step 7 — Verify

- Movie mode, 4K 59.94P: countdown should show ~`2:00:00` (or `119:59`)
- `python xt3_cfg.py peek 0x8E4D` should print `7200 7200 ...`
- Record for more than 20 / 30 minutes — it should keep going until the camera hits its
  thermal limit

---

## Restore

The original 24 values are:

```
1198 1200 1797 1799 1799 1797
1198 1200 1797 1799 1799 1797
1797 1799 1797 1799 1799 1797
1797 1799 1797 1799 1799 1797
```

Restore by writing this table back at `0x8E4D` (same `patch` flow), or write back the
48-byte backup created in `backups/`, or restore the whole `cfg.bin` dump.

A **factory reset** rewrites the configuration defaults, so the cap comes back.

---

## Notes

- **Thermal protection is untouched.** Long recordings still trigger the yellow
  thermometer warning and, at the thermal limit, the camera aborts the clip and returns to
  standby. That is expected.
- **USB-C charging is not power supply.** While recording, the camera drains the battery
  faster than USB-C can charge it (and charging is throttled when the battery is hot).
  For long takes use a dummy battery + DC coupler, or a battery grip.
- **Firmware updates** normally keep `cfgdata`, but re-run `peek` after an update. If the
  values are back to stock, apply the patch again.

---

## Safety and risks

> **This is not a firmware flash**, but it writes the camera's configuration area (cfgdata)
> in service mode. Understand the risks before you start.

**What it does and does not do**

- changes only 48 bytes of configuration data;
- does not touch firmware, the bootloader, the SD card, or sensor calibration.

**Possible risks and consequences**

| Risk | Consequence | Mitigation |
|---|---|---|
| Wrong offset or value | abnormal config, broken features, lost settings | follow the steps; `dump` a full backup; `peek` to confirm stock values first |
| Power loss during save | incomplete config write, boot problems, defaults restored | charged battery; wait the full **90 seconds** after saving |
| Different firmware / service-mode behaviour | steps do not apply, write fails | confirm model and firmware first; stop if unsure |
| Factory reset | patch is lost, cap returns | re-apply the patch |
| Worst case | reflash or service repair | keep the full `cfg.bin` backup |

**What can be restored**

- the 48 bytes: write back the backup from `backups/`;
- the whole configuration area: write back `cfg.bin`;
- the stock values are known (see "Restore").

**This project is AI-generated**; review the code, docs and conclusions yourself. The author
is not responsible for any device damage or data loss.
**Use at your own risk.** Unofficial tool, not affiliated with Fujifilm. Not recommended for
people without modding experience.

---

## Repository layout

```
.
├─ xt3_cfg.py              patcher: info / dump / find / peek / patch
├─ fffw/ff80/              jig-mode USB library (vendored, MIT)
├─ docs/
│  ├─ FLOW.md              workflow diagrams, troubleshooting (Chinese)
│  ├─ FLOW.en.md           same, in English
│  ├─ TECHNICAL.md         reverse-engineering notes (Chinese)
│  └─ TECHNICAL.en.md      same, in English
├─ LICENSE                 MIT
└─ NOTICE.md               third-party credits
```

## Credits

- [Reddit post: A tool to remove the 30 minute record limit (X-T4)](https://www.reddit.com/r/FujifilmX/comments/1xdh3xu/a_tool_to_remove_the_30_minute_record_limit_xt4/)
  — fujiflake's X-T4 record limit tool (distributed as a zip, no GitHub repository), which
  first identified the `cfgdata` table and its offset.
- [`tiredboffin/fffw`](https://github.com/tiredboffin/fffw) — the `ff80` jig-mode library
  (MIT), vendored under `fffw/ff80`.

## License

MIT — see [LICENSE](LICENSE). Third-party components keep their own licenses; see
[NOTICE.md](NOTICE.md).
