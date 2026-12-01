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

**No firmware is flashed.** Only 48 bytes in the camera's configuration area are changed;
the tool backs up those 48 bytes before every write, but **you must dump the full
configuration area yourself first**.

Tested on: **X-T3, firmware 5.11, Windows only** (once). Linux / macOS are untested; other
models and firmware versions are unverified.

**What you get:** the countdown is **no longer capped at the stock 20/30 minutes**; it is
computed from the card-estimated available recording time, with a ceiling of 7200 seconds
(2 hours) from the config:

- on a large, empty card the countdown is close to `2:00:00`;
- on a small or nearly full card it shows less (e.g. 40 minutes) — that is the card limit,
  not the old cap still being enforced;
- what is certain is that it **no longer starts at 19:59 / 29:59**, not that it always
  shows exactly 2:00:00.

---

## Prior work and credits

The **direction of this project is not ours**. It comes from the X-T4 record limit tool
published by fujiflake on Reddit:

- [A tool to remove the 30 minute record limit (X-T4)](https://www.reddit.com/r/FujifilmX/comments/1xdh3xu/a_tool_to_remove_the_30_minute_record_limit_xt4/)
- They identified that the limit lives in cfgdata at offset `0x8E4D` as 24 u16 seconds, plus
  the service-mode entry and the save/verify flow.
- This repository **does not contain or modify their code**. It applies the same idea to the
  X-T3 and reuses the MIT-licensed [tiredboffin/fffw](https://github.com/tiredboffin/fffw)
  jig library.

If you think the attribution is wrong, or want it changed, extended or removed, please open
an issue and it will be handled promptly.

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

## Workflow (overview)

1. Put the camera into service mode: power off, connect USB, hold **SHUTTER + UP**, power on
   and keep holding 2-5 s (blank screen + orange LED).
2. python xt3_cfg.py info — confirm it connects and reports X-T3.
3. python xt3_cfg.py dump cfg.bin — **full backup** (4.7 MB).
4. python xt3_cfg.py peek 0x8E4D — confirm the stock values 1198 1200 1797 1799 ....
5. python xt3_cfg.py patch 0x8E4D 7200 --wait 90 — write and save; **wait the full 90 s**.
6. Power off, **remove the battery for 10 s**, reinsert, boot normally.
7. Verify: peek shows 7200 ...; the countdown no longer starts at 19:59 / 29:59;
   recording goes past 20/30 minutes.

What to do when a step fails: see the troubleshooting table in
**[docs/FLOW.en.md](docs/FLOW.en.md)** (Chinese: [docs/FLOW.md](docs/FLOW.md)).

---

## Requirements and test status

| Platform | Status |
|---|---|
| Windows 10/11 + Zadig (WinUSB) | tested once (X-T3 / 5.11) |
| Linux (udev rules or root) | **untested** (should work via libusb, but not verified) |
| macOS | **untested** |
| other models / firmware | **unverified** — do not assume it works |

- Python 3.9+
- `pip install libusb1`
- A USB **data** cable (not charge-only), plugged into a **USB-A** port on the PC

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

> `fw: 2.58` here is the config/EEP version, not the main firmware (5.11).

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

- `python xt3_cfg.py peek 0x8E4D` should print `7200 7200 ...` (the most reliable check)
- Movie mode, 4K 59.94P: the countdown **no longer starts at 19:59**; the exact number
  depends on the free space on the card (close to `2:00:00` on a large empty card, shorter
  on a small or nearly full one)
- Record for more than 20 / 30 minutes — it should keep going until the card fills or the
  camera hits its thermal limit

> The criterion is that the cap is no longer 20/30 minutes, not that the display always
> shows 2:00:00.

---

## Restore

The original 24 values are:

```
1198 1200 1797 1799 1799 1797
1198 1200 1797 1799 1799 1797
1797 1799 1797 1799 1799 1797
1797 1799 1797 1799 1799 1797
```

Write a backup back (the current values are backed up again before writing):

```bash
python xt3_cfg.py restore backups/caps-YYYYMMDD-HHMMSS.bin --wait 90
```

You can also build a 48-byte file from the 24 values above (little-endian u16) and
`restore` it; the whole configuration area can be restored from `cfg.bin`. A **battery pull
(cold boot)** is required afterwards as well.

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

**This project is AI-generated**; review the code, docs and conclusions yourself. The full
terms are in the [Disclaimer](#disclaimer) below.

---

## Disclaimer

> By using this project you acknowledge that you have read, understood and agreed to all of
> the following. Do not use it if you disagree.

**1. Unofficial**

This is a personal research project. It is **not affiliated with, endorsed by, or supported
by FUJIFILM**. "FUJIFILM", "X-T3" and related marks belong to their respective owners and are
used only to describe compatibility.

**2. No official firmware or copyrighted material**

This repository **does not contain** any Fujifilm firmware (e.g. `FWUP0019.DAT`), firmware
images, keys, calibration data, or other copyrighted/licensed material. The tool only
contains scripts that operate on the configuration area of **your own** camera, which you
must legally own.

**3. No warranty**

The project is provided **"AS IS"**, without warranty of any kind, express or implied,
including but not limited to merchantability, fitness for a particular purpose,
non-infringement, or freedom from errors or interruption. The author does not guarantee
correctness, safety, or suitability for any purpose.

**4. Use at your own risk**

Writing the camera configuration area in service mode is risky. Possible consequences
include, but are not limited to:

- corrupted configuration, lost settings, broken features;
- the camera failing to boot, requiring a reflash or service repair;
- voiding the warranty;
- loss of recorded data.

**The author accepts no liability for any direct or indirect damage (device, data, time,
income, etc.) resulting from the use of this project.**

**5. Scope of use**

- only on devices **you own**;
- not for modifying devices on behalf of others, commercial services, or any use without the
  owner's consent;
- not for unlawful purposes.

**6. Legal compliance**

Rules about recording duration, radio equipment, firmware modification and warranty terms
vary by country/region. **You are responsible for checking and complying with local laws,
regulations and warranty terms.** This project does not encourage or assist in circumventing
any legal restriction.

**7. No guarantee of results**

- the countdown depends on **free card space** and the actual bitrate; it is not guaranteed
  to equal 2 hours;
- the camera may stop earlier due to **overheating, battery, or a full card** — that is the
  camera's own protection;
- configuration layouts may differ between firmware versions, models and regions; **no
  guarantee of compatibility**.

**8. Limited testing**

Tested **once** on **X-T3, firmware 5.11, Windows**. **Linux and macOS are untested**; other
models and firmware versions are unverified. Do not generalise "works on X-T3 5.11" to other
combinations.

**9. Third-party components**

`fffw/ff80` comes from [tiredboffin/fffw](https://github.com/tiredboffin/fffw) (MIT); the
cfgdata approach and offset reference fujiflake's X-T4 tool. See [NOTICE.md](NOTICE.md).

**10. AI-generated content**

The code, documentation and analysis were produced with **AI assistance** and may contain
errors or outdated information. Review and verify before use.

**11. Miscellaneous**

No official support or guaranteed fixes are provided. The author may change or discontinue
the project at any time. If you disagree with any of the above, do not use the project.

---

## Repository layout

```
.
├─ xt3_cfg.py              patcher: info / dump / find / peek / patch / restore
├─ fffw/ff80/              jig-mode USB library (vendored, MIT)
├─ docs/
│  ├─ FLOW.md              workflow steps, troubleshooting (Chinese)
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
