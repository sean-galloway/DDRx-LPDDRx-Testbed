---
title: Layout flow - schematic sync, placement, pcb-router, length check
summary: How the DDR platform board is laid out (TASK-005) - the scripted schematic-to-board sync and its checker, pcb-router for routing drafts and what it cannot do, and the pcbnew traps that crash a script.
---

# Layout flow

Adopted for DramTester-KU5P TASK-005 (Micro Architect, 2026-12-17: add the
pcb-router flow, otherwise follow the recommended setup-then-route plan).

## The steps

| Step | Tool | Checked by |
|---|---|---|
| 1. Board follows the schematic | `analysis/task-005/sync_board.py` | `check_board.py`: parts, footprints, symbol paths and every pad net against the netlist, plus KiCad DRC with schematic parity |
| 2. Outline, stackup, net classes, length rules | `set_netclasses.py` (patterns in `netclasses.py`), `grow_outline.py`, `gen_length_rules.py` | `check_netclasses.py`: KiCad's resolved class against the expected one, no unused pattern; KiCad DRC (the skew rules; a tightened copy must fire on every byte) |
| 3. Placement | `place_sockets.py` (sockets), `place_parked.py` (the added parts: power stage to targets, the rest by net anchors on a free-space raster) | courtyard DRC; `check_board.py` |
| 4. Routing drafts | `route_bus.py` (the shared bus, extending Antmicro's copper); pcb-router's planes stage (`route.json`) taken by `apply_planes.py`; `route_local.py` (the added parts' signals, open plane-net pads); `route_bus.py --trim --all-nets` (dead stubs); `stretch_board.py` and `place_strip.py` (room for the supply parts); `dimm_rails.py` (rail and strip pours), checked by `rail_drop.py`; the rest of power by hand | KiCad DRC against the baseline; `check_board.py` |
| 5. Length matching | a length report (pcb-router does none) | the UG583 rules |

: Layout steps

kicad-cli has no "Update PCB from Schematic", so step 1 is a script. It
does what KiCad's update does: delete parts gone from the schematic,
replace changed footprints in place, add new parts (parked in rows below
the board, one row per sheet), set every pad net, the symbol path, the
symbol's fields and its BOM/DNP flags. Copper on a renamed net follows the
rename; copper on a net that is gone is deleted. Copper left shorting a pad
whose net changed is left for the DRC to find, not guessed at.

## pcb-router

[embeddedci-com/pcb-router](https://github.com/embeddedci-com/pcb-router),
0.1.2 at `ef3db3f`, installed into the repo `.venv` from the local checkout
`/mnt/data/github/pcb-router` (`.venv/bin/pip install /mnt/data/github/pcb-router`).
It runs in any python; its board scripts run in KiCad's (`/usr/bin/python3`).

What it does for this board: BGA escapes from U34, buses between two parts,
power balls onto their planes, finish rounds checked by KiCad's DRC, and a
per-net "why still open" report. It never writes the input board; the result
is `route-out/routed.kicad_pcb`.

What it does not do, by its own README (Limits):

- **no length matching** - step 5 is ours;
- placement is ours; it only nudges small parts up to 1.5 mm;
- through vias only, one via size;
- **pin swaps are off for this board.** The FPGA balls are fixed by the
  shared four-socket pin map ([[shared-pin-map]]); a swap would break the
  other generations' XDCs. Give the U34 banks no `flexible` group.

`detect` on Antmicro's board (2026-12-17): 12 copper layers, U34 found as
the 26 x 26 BGA, 15 buses including Antmicro's DDR5 routing.

## Routing the shared bus (2026-12-18)

- pcb-router's bus stage routes a whole net between its terminals and rips
  the net's existing copper: unusable on nets whose FPGA routing is
  Antmicro's and length matched. Its `window` must hold every terminal of
  a net, or the net fails as "blocked". Its `planes` stage runs unless
  `"planes": false`, even with `"fanout": []`.
- `route_bus.py` extends the existing copper instead. Its traps: a pad of
  shape CUSTOM has its anchor as `GetSize()` (use the bounding box); NPTH
  pads have no copper layers but are board edge (0.2 mm); arc tracks need
  their real curve; `GetConnectedItems(pad)` (one argument) gives the
  copper truly joined to a pad, where nearby stubs may not be.
- kicad-cli's JSON gave exactly 499 unconnected items and 199
  `track_dangling` on every run of 2026-12-18, routed or not: read it as
  a cap and count per net, not the total.
  For true totals ask pcbnew: `GetConnectivity().GetUnconnectedCount(True)`
  after `RecalculateRatsnest()`, and
  `CONNECTIVITY_DATA.TestTrackEndpointDangling(track, False, pos)` per
  track (2026-12-19: 628 unconnected and 424 dangling where the JSON said
  499 and 199).
- To clean up copper, use KiCad's connectivity, not your own geometry
  test. A hand-written "open end" test in `trim_stubs` disconnected 9 bus
  nets on its first run (2026-12-19). The version kept uses KiCad's
  dangling test and refuses to save if the unconnected count rises.

## pcb-router's planes stage (2026-12-19)

- Keep `route.json` in git, next to the scripts (`analysis/task-005/`).
  It was not committed on 2026-12-18 and was lost; only
  `route-out/compiled.json` was left to rebuild it from.
- `planes.refs` entries are reference names, not patterns: `[".*"]` was
  escaped to `^(\.\*)$` and matched no part ("fanout: 0 of 0 pads").
  List the parts by name.
- The planes stage's hotspot phase rips and re-routes copper that is in
  its way (an Antmicro INT_CB via). Its courtyard step moves parts even
  with `"movable_refs": "^$"` (R142). Don't take `routed.kicad_pcb` on a
  board whose copper you keep. `apply_planes.py` takes only the stage's
  added items (`routed_0.added.json`) and lets KiCad's DRC drop the bad
  ones.
- A board checked outside `kicad/` needs its `.kicad_pro` and
  `.kicad_dru` beside it with the same name. Without them kicad-cli uses
  KiCad's default rules (499 false clearance errors).
- A new via within a via diameter of an old one makes DRC blame the old
  via against the refilled plane, not the new copper. Check for it
  separately.

## pcb-router to unwall a pad group (U50, 2026-12-21: not kept)

A compiled-form config (`stages`) to rip the tracks walling U50's +2V5_AUX
pads in a band and route them again, every other net protected:

- `rip_existing: {nets: [...]}` on nets the stage also routes rips **all**
  their board copper, not only the `rip` region's: 3932 tracks of GND,
  VDDQ and two interlock nets went (unconnected 499 on its copy).
- Its cleanup deleted Antmicro's 2 mm +2V5_AUX trunk and the J18.284 feed
  as dangling.
- A stage routes a selected net as a whole between all its terminals, so a
  net spanning the board (+2V5_AUX: TP11 to J18) failed as "walled in".
- The courtyard step moved R142 again (0.40, -1.30 mm), past
  `movable_refs: "^$"` and `move_max: 0.01`.
- Compiled form: `window` must be `[x0, y0, x1, y1]` ("board" crashes the
  model), `seeds` a list (an int passes `check` and crashes `explain`).

Nothing was taken; the repo board is never written by it. Use it on a copy
of a board region only through an importer like `apply_planes.py`.

## A grid router over the whole board (2026-12-20)

`route_local.py` reuses `route_bus.py`'s A* over the whole board. Its
first full run failed DRC on obstacles `route_bus.py` never needed,
because its window stayed inside the outline and on the bus classes:

- **the board edge** (Edge.Cuts, and J10's card-edge cut) at the 0.2 mm
  copper-to-edge clearance: 7 errors;
- **other nets' zones** on a routed layer: a track through a small local
  pour can cut a pad off it;
- **rule areas**, the board's and the footprints' (`FOOTPRINT.Zones()`;
  `BOARD.Zones()` leaves those out). A via keepout on any copper layer
  stops a through via. Paint the outline inflated by the via radius or
  half the track width, not only the cells inside (a via centred on the
  edge of the B.Cu keepout at x 105.1);
- **per-class clearance**: the 12V class needs 0.2 mm (VDC), not the
  0.1 mm the bus classes use;
- **hole to hole is for any net**: `route_bus.py` painted a pad hole and
  its own new vias' holes with their net, so a same-net via could land
  too close (2 errors; fixed in `route_bus.py`).

Cap the A* (`limit`, cells expanded): with no cap, a net with no path
searched a box the size of the board on six layers for over 30 minutes.
At 1M cells a hopeless search stops in under a minute. A larger cap
mostly finds bad routes (VREF_DDR3 at 8M: 185 segments, 22 vias).

Deleting dangling stubs can lower KiCad's unconnected count (230 to 224
on 2026-12-20): a loose piece of copper on a net counts as an item still
to connect.

## Zone fills are not committed (2026-12-20)

The board reached 89.4 MB, near GitHub's 100 MB limit. Git stores it
without zone fills: `.gitattributes` runs `bin/kicad_strip_fills.py` as a
clean filter on `DramTester-KU5P/kicad/*.kicad_pcb`. Fills were 22 MB;
the stored board is 66.9 MB. The working copy keeps its fills.

- Once per clone: `python3 bin/kicad_strip_fills.py --install` (git
  config is not cloned; without it a commit stores the fills again).
- A fresh checkout has no fills. Refill before any pcbnew script that
  counts connections: `kicad-cli pcb drc --refill-zones --save-board
  BOARD` (or B in pcbnew). `check_board.py` refills for its DRC itself.
- Checked: DRC on the stripped board with `--refill-zones` gives the same
  counts as on the filled one (217 unconnected, same violations).
- The other 60 MB is mostly Antmicro's footprint drawings on User.9
  (~680 lines per 0402 capacitor). They are library data, so they stay.
  Routing adds little (23k segments are 4 MB).

## Power pours: check the drop, not the picture (2026-12-20)

`dimm_rails.py` drew the DIMM rails on In8 and B.Cu, and the fills looked
solid. `rail_drop.py` (a resistor grid from the fills) found 167 mV at 8 A
on DDR2 against +-100 mV:

- **A second layer only helps where it meets the first.** B.Cu touched In8
  only at the socket pins, at the far end, so it carried almost nothing.
  Stitch the layers along the run (a via every ~2.5 mm where the raster
  has room): DDR2 167 -> 74 mV.
- **A through-hole socket's pin field is a sieve** on every layer. A band
  through it is several times worse than its outline suggests. A solid
  strip beside the field helps more than more stitching (DDR2 74 -> 55 mV
  with 3.5 mm below J20).
- A pour widened where no current flows does nothing (DDR4's In4 west of
  its column sat at one voltage). The drop map shows where current goes.
- pcbnew's Python has no stackup accessor: read the copper thicknesses
  from the file's `(stackup` block.
- A through-hole pad with a thermal relief is not inside its fill polygon;
  model its spokes, or the pin looks unconnected.

- A long power feed across a routed board: the grid router takes tens of
  minutes to say "no path". Look at the free layers first and draw a
  strip round the obstacle (VDC: an In9 strip round the socket band).
- New vias of a wide-clearance class (12V, 0.2 mm) need that clearance
  checked against the 0.1 mm raster: sample two rings of 16 points;
  one ring of 8 missed a diagonal track.

## Making room: stretch, do not push an edge (2026-12-21)

When an edge carries mechanics (a bracket's connector and LEDs, an edge
connector), grow the board at an internal cut instead (`stretch_board.py`):
everything on one side moves, tracks across the cut get a straight bridge,
zone and Edge.Cuts vertices move, and the copper stays valid.

- Assign parts by courtyard centre, then name the exceptions (parts whose
  copper must not stretch, a row that must stay together).
- A track end or via inside a part's courtyard goes with that part, not
  with its side of the cut.
- No bridge through parts that stay: delete those crossings and re-route.
- `ZONE.SetOutline` keeps the pointer it is given; Python frees it and the
  next fill crashes. Edit `zone.Outline()` in place.
- Placing a part on routed copper: let KiCad's DRC name the conflicts
  (shorting, clearance, hole clearance against the placed pads) and delete
  only those. A pad-size distance rule deletes good copper too.
- A placement script must skip parts already in place, or a re-run strips
  the copper routed to them since.

## A part under an SMD socket (U52, 2026-12-21)

- Check the footprint for through-holes before choosing the spot: U52's
  exposed pad carries four thermal vias, and the inner-layer escapes of the
  socket's pins (CK_N on In2 here) run under the socket body. The first spot
  put two holes on CK_N; DRC-based conflict clearing then deleted CK copper.
  Fit the holes between the escapes instead (here a 0.7 mm move).
- `route_local.py` paints other nets' zone outlines as obstacles, so a pin
  inside a rail pour's outline (B.Cu and In8 under J18) gets "no path": give
  it an escape via by script, at a spot clear of every layer's copper, and
  route on from the via.
- An old route whose two ends are vias is not dangling, so `trim_stubs`
  leaves it after its part moves. Delete copper whose connected group holds
  no pad (`GetConnectedItems`, not `GetConnectedPads`: the latter is only
  what the item touches). A via that no track of its net ends on, under a
  new track's body, is an old route's via too.

## When the grid router says "no path" (+2V5_AUX, 2026-12-21)

- Before a long `--power` search, ask why. `route_local.py --power` tries
  reaches up to 160 mm for every island and printed nothing for 20 min;
  `--reach 8` answers in 2 min when the islands are near the net.
- A pour's fill can be in pieces. A signal track or a row of vias across a
  narrow rail strip cuts it (MASTER_n on In4 cut 4.6 mm off the top of the
  +2V5_AUX strip): a link into the cut piece is copper on the net and still
  unconnected. Check `GetFilledPolysList(layer).OutlineCount()` and which
  piece the link lands in; land on a pad the main piece feeds instead.
- Read the raster, not the picture: print the via raster and each layer's
  track raster around the pad (free = 0 or the net's code). Over the DDR5
  bus fanout (In2/In6/In9/B.Cu all used) almost no cell takes a via, and
  thin local tracks routed earlier (WA_VCCO_DDR2, VDDQ, GND stubs) can wall
  a pad group off on F.Cu. The grid A* does not shove; KiCad's interactive
  router does, so that is hand work, or a rip-up of the walling nets.

## pcbnew traps (all hit 2026-12-17 writing `sync_board.py`)

- `BOARD.Remove()` on many footprints breaks the SWIG bindings: about 200
  removals in, every later call fails with `'SwigPyObject' object has no
  attribute ...`. Use `BOARD.Delete()`.
- `FOOTPRINT.Flip()` on a footprint not yet added to a board segfaults.
  `BOARD.Add()` it first.
- `pcbnew.SaveBoard()` also rewrites the `.kicad_pro` beside the board,
  dropping its schematic settings section and the DRC exclusions. Save the
  project file's bytes before and write them back after.
- Re-running `sync_board.py` on an already-synced board gives every
  footprint field a new UUID (about 43,000 changed lines, 2026-12-18), even
  when no field value changed. For a field-only change (a Value or MPN),
  edit the field in the schematic and the same field in the board file, then
  run `check_board.py`: the parity check catches a mismatch.
- The first `pcbnew.SaveBoard()` of a board last written by another tool
  reorders it (about 90,000 changed lines here, 2026-12-18) and drops each
  footprint's `Footprint` property, which the library ID in
  `(footprint "lib:name"` already carries; a second save changes nothing.
  Commit that normalising save on its own, checked, before a scripted edit,
  so the edit's diff stays readable.
