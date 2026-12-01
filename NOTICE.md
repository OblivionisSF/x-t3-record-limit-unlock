# Third-party components

This repository contains or derives from third-party work. Their licenses apply to the
respective parts.

## fffw / ff80 — jig-mode library

- Source: https://github.com/tiredboffin/fffw
- Files: `fffw/ff80/**`
- License: MIT (see the upstream repository's `LICENSE.md`)
- Purpose: USB transport and the ff80 "jig" protocol used to read/write the camera's
  configuration data.

Vendored unmodified, with `__pycache__` removed.

## fujiflake — X-T4 video limit tool

- Source: https://github.com/fujiflake (X-T4 video limit tool)
- Used as: reference for the `cfgdata` offset (`0x8E4D`), the 24 × u16 layout, the
  service-mode entry procedure, and the save/verify flow.
- License: MIT

This repository does not include the fujiflake source; `xt3_cfg.py` is an independent
implementation that reuses the `fffw` library for transport.

## Fujifilm

Fujifilm, X-T3 and related marks are trademarks of FUJIFILM Corporation. This project is
unofficial and not affiliated with or endorsed by FUJIFILM.
