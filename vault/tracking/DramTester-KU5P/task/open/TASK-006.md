# TASK-006: design review and fabrication package

**Priority:** P1
**Status:** open
**Owner:** TBD

Filed 2026-12-06 at the Micro Architect's request (area created the same day; see the area INDEX for the decisions settled at creation).

Revised 2026-12-12: "the carrier" below is now the **DDR platform** (area
INDEX); the LPDDR platform's equivalent is filed once TASK-008 settles.
Assembly is turnkey at the PCB vendor.

Release the carrier for fabrication.

Scope:

- a review pass against a written checklist: power sequencing, the VCCO interlock, JTAG/UART bring-up path, configuration flash boot, testbed connector keying, test points for every rail and the memory reference voltages;
- fab outputs: Gerbers, drill, stackup, BOM with manufacturer part numbers and alternates, pick-and-place, assembly drawings;
- quotes from at least two fab/assembly houses for a small prototype run, with the XCKU5P sourced (or consigned) and the lead time stated;
- the release is tagged in git with the outputs committed.

Done when: the package is committed and tagged and the Micro Architect approves the order. Ordering is the Micro Architect's decision, not this task's.
