# Third-party components

This repository contains or derives from third-party work. Their licenses apply to the
respective parts.

## AI-generated content

This repository was produced with **AI assistance** — code, documentation and analysis.
Review everything yourself before using it on hardware.

## No official firmware or copyrighted material

This repository does **not** contain any Fujifilm firmware (for example `FWUP0019.DAT`),
firmware images, keys, calibration data, or other copyrighted or licensed material. It
contains only tooling that operates on the configuration area of a camera you own.

## Risk

Modifying the camera's configuration data (`cfgdata`) can lose settings, break features, or,
in the worst case, require a reflash or service repair. This tool does not flash firmware,
but it does write the camera's configuration area in service mode. **Use at your own risk.**

## fffw / ff80 — jig-mode library

- Source: https://github.com/tiredboffin/fffw
- Files: `fffw/ff80/**`
- License: MIT — copyright notice reproduced in `fffw/ff80/LICENSE.md`
- Purpose: USB transport and the ff80 "jig" protocol used to read/write the camera's
  configuration data.

Vendored unmodified, with `__pycache__` removed.

## fujiflake — X-T4 video limit tool (prior work, not redistributed)

- Source: [Reddit post — "A tool to remove the 30 minute record limit (X-T4)"](https://www.reddit.com/r/FujifilmX/comments/1xdh3xu/a_tool_to_remove_the_30_minute_record_limit_xt4/)
  (distributed as a zip; the project has no GitHub repository)
- Role: this project **follows their approach** and uses the cfgdata offset, the 24 × u16
  layout, the service-mode entry procedure and the save/verify flow they documented.
- License: the distributed zip contains **no explicit license** for their own code, so this
  repository does **not redistribute it**. `xt3_cfg.py` is an independent X-T3
  implementation and only reuses the MIT-licensed `fffw` library for transport.
- If you are the author and would like different attribution, wording or removal, please
  open an issue — it will be handled promptly.

## Fujifilm

Fujifilm, X-T3 and related marks are trademarks of FUJIFILM Corporation. This project is
unofficial and not affiliated with or endorsed by FUJIFILM.
