# Workflow and Troubleshooting

**English** | [中文](FLOW.md)

> ⚠️ This project is AI-generated. Modifying cfgdata carries risk — make a full backup first
> and read the "Safety and risks" section in the README.

---

## 1. End-to-end procedure

```mermaid
flowchart TD
    A[Camera OFF + USB-A data cable] --> B[Hold SHUTTER + UP, then power ON]
    B --> C{Blank screen + orange LED?}
    C -- No --> C1[Try another USB-A port / data cable<br/>hold longer / power-cycle and retry]
    C1 --> B
    C -- Yes --> D[Zadig: install WinUSB for 04CB:FF80]
    D --> E["python xt3_cfg.py info"]
    E --> F{product = X-T3?}
    F -- No --> F1[Check cable, driver, close tethering apps]
    F1 --> E
    F -- Yes --> G["python xt3_cfg.py dump cfg.bin<br/>(FULL 4.7 MB BACKUP)"]
    G --> H["python xt3_cfg.py peek 0x8E4D"]
    H --> I{1198 / 1200 / 1797 / 1799?}
    I -- No --> I1[Already patched or different layout<br/>stop and inspect before writing]
    I -- Yes --> J["python xt3_cfg.py patch 0x8E4D 7200 --wait 90"]
    J --> K[Wait 90 s — do NOT cut power]
    K --> L[Power off, remove battery for 10 s]
    L --> M[Boot normally]
    M --> N{4K60p countdown ≈ 2:00:00?}
    N -- No --> N1[Re-enter service mode, peek 0x8E4D<br/>values reverted → retry with a longer wait]
    N1 --> H
    N -- Yes --> O[Record > 20 / 30 min to confirm]
```

---

## 2. Why it works — boot-time data flow

```mermaid
flowchart LR
    EEP[("EEPROM<br/>cfgdata 4,718,592 B")] -->|memcpy at boot| RAM["RAM<br/>0x3E68000"]
    RAM --> GET["config getter<br/>get_config_byte(id) / get_config_word(id)"]
    GET --> MOV["movie module<br/>caps at id = 0x8E4D"]
    MOV --> UI["countdown / stop timer"]
    subgraph untouched
        THERM["thermal manager<br/>CPUTEMP / EXTETEMP / PWBTEMP / BATTTEMP limits"]
    end
```

The camera copies cfgdata from EEPROM to RAM (`0x3E68000`) at boot; modules read values by
offset-as-ID. The recording cap is the 24 u16 at `0x8E4D`. Thermal management is a separate
mechanism and is not touched by this tool.

---

## 3. Patch transaction

```mermaid
sequenceDiagram
    participant PC as PC (xt3_cfg.py)
    participant FW as Camera firmware
    participant RAM as cfgdata RAM copy
    participant EEP as EEPROM
    PC->>FW: write_config_data(0, 0x8E4D, 7200×24)
    FW->>RAM: patch 48 bytes
    PC->>FW: read_config_data(0, 0x8E4D, 48)
    FW-->>PC: 7200 ... (read-back verify)
    PC->>FW: app80 command 0x22 (save)
    FW-->>PC: 0x22 0x00 accepted
    Note over FW,EEP: EEPROM write takes ~90 s
    PC->>PC: sleep 90 s
    Note over PC: power off, pull battery 10 s
    EEP->>RAM: cold boot reloads config
```

- Writing only changes RAM; read-back only proves the RAM copy.
- `save` returning OK only means the request was accepted.
- The EEPROM write takes about 90 seconds; cutting power reverts it.
- A cold boot (battery pull) is required to reload the configuration.

---

## 4. Troubleshooting

```mermaid
flowchart TD
    T1{Camera not found by<br/>xt3_cfg.py info} --> T1a[Check service mode: black screen + orange LED]
    T1a --> T1b[Zadig sees 04CB:FF80?]
    T1b -- No --> T1c[Change USB-A port / data cable<br/>hold buttons longer]
    T1b -- Yes --> T1d[Install WinUSB driver]
    T1d --> T1e[Close Tether App / X Acquire / Capture One]
    T1e --> T1f[Retry info]

    T2{Countdown unchanged<br/>after patch} --> T2a[peek 0x8E4D]
    T2a --> T2b{Values are 7200?}
    T2b -- No --> T2c[Save was interrupted<br/>retry patch, wait 90 s, then battery pull]
    T2b -- Yes --> T2d[Did you pull the battery?<br/>cold boot is required]
    T2d --> T2e[Check 4K 59.94P specifically<br/>1080/4K30 is 29:59 by design]

    T3{Yellow thermometer<br/>during recording} --> T3a[Thermal warning — expected<br/>recording continues]
    T3a --> T3b[At the thermal limit the camera<br/>saves and stops — by design]
```

### Common issues

| Symptom | Cause | Fix |
|---|---|---|
| `camera not found` | not in service mode, or WinUSB missing | re-enter service mode, install driver with Zadig |
| LED blinks twice then off, no device | USB-C-to-C cable or hub | use USB-A port + USB-A→C data cable |
| `save: OK` but values revert | save interrupted (waited < 90 s) | retry `patch ... --wait 90`, then pull battery |
| Countdown unchanged but `peek` = 7200 | battery not pulled | cold boot: remove battery 10 s |
| 1080 still shows 29:59 | 30 min is the stock value for that mode | re-check `peek`; 4K60p is the mode that was 19:59 |
| Yellow thermometer icon | thermal warning (normal) | recording continues; camera stops at the thermal limit |
| Battery drains while USB-C connected | USB-C charges, does not power the camera | use dummy battery + DC coupler for long takes |

---

## 5. Checklist

- [ ] Camera charged, USB-A data cable, direct port (no hub)
- [ ] Service mode confirmed (blank screen + orange LED)
- [ ] `info` shows `X-T3`
- [ ] `dump cfg.bin` saved somewhere safe (contains serial number — do not publish)
- [ ] `peek 0x8E4D` shows the stock 1198/1200/1797/1799 values
- [ ] `patch 0x8E4D 7200 --wait 90` completed, `save: OK`
- [ ] Power off, battery out 10 s, boot
- [ ] 4K60p countdown ≈ 2:00:00
- [ ] Long recording test passed
- [ ] Restore plan known (`backups/` + `cfg.bin` + stock table)
