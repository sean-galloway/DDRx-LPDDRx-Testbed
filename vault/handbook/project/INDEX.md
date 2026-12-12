---
title: Project notes
summary: What this repo is building, the settled decisions, the upstream designs and the spec library.
---

# Project

- [[project-overview]] - the goal (two XCKU5P platforms: multi-socket
  DDR2..DDR5 with ECC, soldered-down LPDDR2..LPDDR4), the settled and revised
  decisions, the task sequence
- [[ecc-reed-solomon]] - which modules carry ECC, and why Reed-Solomon chip
  correction on DDR5 needs x4-part EC8 RDIMMs
- [[reference-designs]] - the four Antmicro designs this derives from: what
  each is, where it lives, the commit, the licence
- [[reference-library]] - the JEDEC, DFI and AMD documents the work needs:
  what is on hand and what is still missing
- [[lpddr2-lpddr3-testbeds]] - superseded 2026-12-12 by the soldered-down
  LPDDR platform; kept for the connector pinout facts and the JEDEC rails
