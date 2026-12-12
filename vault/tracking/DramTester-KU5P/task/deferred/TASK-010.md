# TASK-010: find an FPGA that runs LPDDR5/5X under our own controller

**Priority:** P3
**Status:** deferred
**Owner:** TBD

Filed 2026-12-12 at the Micro Architect's request (see the area INDEX,
"Revised 2026-12-12").

LPDDR5/5X cannot run on the KU5P (about 0.5 V I/O, 6400+ Mb/s per pin,
below and beyond the HP banks). Find a device that can, without forcing a
vendor hard memory controller in front of the DRAM.

Scope:

- candidates: AMD Versal Gen 2 (DDRMC5) and Altera Agilex 5, plus anything
  newer; for each, whether a custom controller can drive the PHY directly
  (soft controller on a hard or soft PHY), the supported rates, and the
  cheapest device and package;
- whether an LPCAMM2 socket (LPDDR5X modules) is viable on that device, so
  the LPDDR5 platform can be socketed;
- the LPDDR5 spec is on hand (JESD209-5C).

Done when: a written recommendation (device, PHY path, socket or soldered)
is reviewed by the Micro Architect, or the task records that no device fits.

## Deferred 2026-12-12

The Micro Architect: "let's prioritize the ddr board first. I will have that
one manufactured first so we can know we have a solid design before working
on lpddr." Resume when the DDR platform board is built and has passed
bring-up; the shared FPGA, power and configuration sections then carry over
as a proven design.
