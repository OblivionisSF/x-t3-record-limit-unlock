# Technical Notes: Reverse-Engineering and Removing the X-T3 Recording Cap

**English** | [中文](TECHNICAL.md)

This document is the technical background for `xt3-record-limit-unlock`: the findings, how
they were verified, and the dead ends.

> The direction comes from fujiflake's X-T4 tool
> ([Reddit post](https://www.reddit.com/r/FujifilmX/comments/1xdh3xu/a_tool_to_remove_the_30_minute_record_limit_xt4/)):
> the cfgdata approach, offset `0x8E4D`, 24 u16 seconds, service-mode entry and save flow
> were identified by them. This project does not include their code; it applies the same
> idea to the X-T3.

---

## 1. Symptoms

| Mode | Stock cap | Countdown |
|---|---|---|
| 4K 59.94P | 20 minutes | 19:59 |
| 4K 29.97P / 1080 / others | 30 minutes | 29:59 |

Verified by experiment:

- the cap is a **fixed value**, independent of body temperature (a pre-warmed camera still
  starts at 19:59);
- independent of bitrate (200 Mbps and 100 Mbps both give 19:59);
- **thermal protection is a separate mechanism**, it does not share code with the cap.

---

## 2. Two data layers in the camera

| Layer | Content | Location |
|---|---|---|
| Firmware | program code (5.11) | body flash, update package `FWUP0019.DAT` |
| **cfgdata** | per-unit configuration/calibration data (4,718,592 B = `0x480000`) | body EEPROM/NAND |

Boot flow:

```
EEPROM(cfgdata) → copy to RAM(0x3E68000, 0x480000 B) → modules read by offset
```

The firmware's config API is of the form `get_config_byte(id)` / `get_config_word(id)`,
where `id` is the offset inside cfgdata. The recording cap lives in this table.

---

## 3. The cap table

| Field | Value |
|---|---|
| Offset | `0x8E4D` |
| Format | 24 × little-endian **u16, seconds** |
| Stock | `1198 1200 1797 1799 1799 1797` × 4 groups |
| Patched | `7200` × 24 |

Stock sequence:

```
1198 1200 1797 1799 1799 1797
1198 1200 1797 1799 1799 1797
1797 1799 1797 1799 1799 1797
1797 1799 1797 1799 1799 1797
```

As displayed:

```
19:58 20:00 29:57 29:59 29:59 29:57
19:58 20:00 29:57 29:59 29:59 29:57
29:57 29:59 29:57 29:59 29:59 29:57
29:57 29:59 29:57 29:59 29:59 29:57
```

> The same offset and the same stock values exist on the X-T4. This tool follows the
> X-T4 tool by fujiflake.

---

## 4. Write flow

```
PC (ff80/USB) → camera firmware → config service → patch RAM copy → save command → EEPROM
```

Key details:

1. `write_config_data` only changes RAM; a read-back sees the new values but they are
   **not persisted**;
2. `save` (app80 command `0x22`) returning OK only means the request was **accepted**;
3. cfgdata is 4.7 MB; the actual EEPROM write takes time — **wait about 90 seconds**;
4. cutting power interrupts the write and the values revert at the next boot;
5. a **battery pull (cold boot)** is required before the camera reloads the config.

The first attempt failed because power was cut after only 5 seconds.

---

## 5. Verification

```bash
python xt3_cfg.py peek 0x8E4D     # should print 7200 ...
```

- the 4K60p countdown **no longer starts at `19:59`**; the exact value depends on free card
  space (close to `2:00:00` on a large empty card, shorter on a small or nearly full one);
- recording goes past 20/30 minutes and only stops when the card fills or thermal protection
  triggers.

> The criterion is that the cap is no longer 20/30 minutes, not that the display always
> shows 2:00:00.

---

## 6. Thermal management (firmware structure, untouched)

**Temperature limits (4)**

```
CPUTEMP_LIMIT   CPU temperature limit
EXTETEMP_LIMIT  exterior temperature limit
PWBTEMP_LIMIT   board (PWB) temperature limit
BATTTEMP_LIMIT  battery temperature limit
```

**Sensors:** `CPU_THERM` / `CMOS_THERM` / `BATTERY_THERM`

**States and warnings**

```
WRN_CMOS_HEATINGUP_F        CMOS overheat warning (yellow thermometer)
X_WRN_CANNOT_PIXELMAP_HEAT  pixel mapping disabled when hot
REC_HEATING                 recording overheat state
BATT_THERM_STS_NORMAL / HIGH / LIMIT
UI_EVT_BATTTEMP_LIMIT
```

**Actions**

```
UI_EVT_TO_MOVIE_HEAT_ABORT  heat abort: stop, save, return to standby
UI_TIMER_MOVIE_HEAT_ABORT   associated timer
```

**Behavior model**

```
normal
 └─ first threshold → yellow thermometer (warning only, keeps recording)
     └─ keeps heating → REC_HEATING / features limited
         └─ any *TEMP_LIMIT → heat abort
             └─ more severe → possible forced shutdown
```

Exact temperatures have not been extracted from the firmware.

---

## 7. Dead ends

1. **Searching the firmware image for the cap value**: tried u16/u32/big-endian/BCD/float/
   shifted encodings, resource area and string tables — nothing. The value is not in the
   firmware.
2. **Decompiling the firmware to find a timer**: fully decompiled seg0 (≈12,700 functions)
   and seg1 (≈11,000 functions), located the record state machine, the `reccont` task, the
   message dispatch tables and the VPU/RPC driver — but no duration constant anywhere.
3. **SD fast-boot probe**: patched the firmware to speed up global timers, hoping the
   countdown would run fast. The camera hung after lens self-test (battery pull to
   recover) — system timers are also used in boot sequencing. Abandoned.
4. **Backup route**: X Acquire has been replaced by the new Tether App and has no backup
   function; the XApp backup file was not accessible.
5. **[fujiflake's X-T4 tool](https://www.reddit.com/r/FujifilmX/comments/1xdh3xu/a_tool_to_remove_the_30_minute_record_limit_xt4/)**
   pointed to the right layer: the value is in cfgdata. On the X-T3 it is the **same offset
   and the same stock values** — first try worked.

### Lesson

> Vendors implement regulatory limits as **configuration items**, not code logic. For a
> similar limit, the right order is: **dump the config area and search for the number shown
> in the UI**, not decompile the firmware.

---

## 8. Known cfgdata fields

| Offset | Content |
|---|---|
| `0x100` | USB Vendor ID |
| `0x102` | USB default Product ID |
| `0x106` | USB camera name |
| `0x11B` | USB serial number |
| `0x13A` | USB JIG Product ID (service mode `0xFF80`) |
| `0x13E` | USB PTP Product ID |
| `0x15C` | Exif camera name |
| `0x8E4D` | 24 × u16 recording cap (seconds) |

> `fw: 2.58` reported by the jig is the config/EEP version, not the main firmware.

---

## 9. Power

The X-T3 USB-C port is a **charging port**, not a power-supply port for shooting:

| Item | Magnitude |
|---|---|
| 4K60p recording power draw | ~5–7 W |
| USB-C charging power | ~2.5–5 W |
| PC USB port | 0.5–0.9 A |

During recording the drain exceeds the charge, and battery heat throttles charging. For long
takes use a **dummy battery + DC coupler** or a battery grip.

---

## 10. Disclaimer and risks

- **This project is AI-generated**: review the code, documentation and conclusions before
  using it.
- Personal research project, not affiliated with FUJIFILM.
- Modifying cfgdata is risky: a wrong value or a power loss during the write can lose
  settings, break features, or in the worst case require a reflash or service repair.
- The tool does not flash firmware, but it writes the configuration area in service mode;
  make a full backup first and follow the steps exactly.
- **Use at your own risk.**
