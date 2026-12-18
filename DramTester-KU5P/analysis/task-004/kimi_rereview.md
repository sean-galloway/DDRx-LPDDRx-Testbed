# TASK-004 schematic re-review

Reviewed revision: `83f1fe9ce1068b1aaa76370539c999c8d16e3b28` (`83f1fe9`).

This report follows `kimi_rereview_brief.md` sections 1–5 in order. Only changes made after the `58dc801` review are covered. PCB layout is outside scope. BUG-001, BUG-002, ISSUE-001 and ISSUE-002 were read before inspecting the sheets.

## 1. Cross-inhibit

**Sheet:** `kicad/generated/dimm-interlock.kicad_sch`  
**Parts checked:** Q36–Q44, R324–R326, the existing EN pull-downs and FPGA selects AB15/AB14/AC13.

### F1 — Major if single-fault tolerance is required: one added-path fault can defeat exclusivity

With working hardware, the new topology is correct in steady state:

- Q36–Q41 make two simultaneous legacy selects disable both sockets.
- Q42–Q44 make any legacy select disable DDR5.
- R324–R326 hold all three selects low while the FPGA is unconfigured.
- The netlist check passes all **4096** digital input combinations.

A single open in an added path removes that path's inhibition. For example, an open Q36 gate or drain removes DDR3's inhibition of DDR4. If software then selects DDR4 and DDR3 together, and both voltage windows release, both EN nodes go high. The checker's Q36 negative control is direct evidence: removing this path gives **32 errors**, including `EN_DDR4 = 1` with both selects asserted. An open in Q42–Q44 similarly permits DDR5 together with the corresponding legacy socket at an overlapping window corner. A gate–source short disables an inhibit path; a gate–drain short can back-drive the target EN directly.

**Authority:** `docs/ddr_platform_spec/ch04_power/04_power.md`, Interlock, requires at most one enabled socket whatever software does. TPS3700 SBVS187G page 5 and Table 1 establish the threshold ranges and output behavior that permit adjacent-window overlap.

**Impact:** A single component/solder fault plus erroneous multiple selects can power two sockets. This is a fault-tolerance limitation; the normal one-hot correction works.

**Recommended correction:** If single-fault tolerance is required, redesign and fault-test the select/inhibit chain for opens and shorts. Otherwise, explicitly limit the guarantee to working hardware and require software one-hot selection.

### Unconfigured FPGA

No two-socket or over-voltage enable was found with working hardware. R324–R326 hold the selects low and all legacy sockets off. DDR5 can still enable at its correct VCCO when the master is on; that is the existing intended behavior.

### FPGA output loading

With EN held at ground, the worst source current is:

`3.3 V / 4.7 kΩ + 3.3 V / 47 kΩ = 0.772 mA`.

AMD DS922 Table 9 supports 4/8/12/16 mA LVCMOS33 drive in HD banks, so even the weakest setting has ample margin. During normal enable, the select's 4.7 kΩ and the EN node's 47 kΩ produce **3.0 V** on EN. That exceeds the required VIH of 1.2 V for TPS22990 at TA < 105°C and 1.0 V for TPS22918.

**Result:** No FPGA drive defect.

### BSS138PW gate drive

Nexperia BSS138PW Table 7 specifies `VGS(th)` = 0.9 V minimum, 1.2 V typical and 1.5 V maximum at 250 µA and 25°C. The product table gives `RDS(on)` max 2 Ω at `VGS = 5 V`, and the characteristics include 2.5/3.0/3.5 V gate curves. The threshold is characterized at 25°C rather than guaranteed over the full temperature range, but a 3.3 V select is more than twice its maximum and the required sink current is below 1 mA.

**Result:** No gate-drive defect found.

## 2. Window corner analysis

**Code:** `analysis/task-004/check_netlist.py`, `window_edges` and `window_corners`  
**Sheet:** `dimm-interlock.kicad_sch`; DDR5 detector U65 and divider R316–R318  
**Datasheet:** TPS3700 SBVS187G page 5, Electrical Characteristics, and Table 1.

### Equations and truth table

The equations are correct for input current defined positive into the TPS3700 pin:

- lower = `(VIT + IINA × RthA) × (R1+R2+R3)/(R2+R3)`;
- upper = `(VIT + IINB × RthB) × (R1+R2+R3)/R3`.

The truth-table reading is also correct: OUTA releases above `VIT+` while rising and asserts below `VIT−` while falling; OUTB asserts above `VIT+` while rising and releases below `VIT−` while falling.

Independent enumeration reproduced the script's corners, in volts:

| Window | Lower rising min–max | Upper rising min–max | Lower falling min–max | Upper falling min–max |
|---|---:|---:|---:|---:|
| DDR2 | 1.677771–1.718779 | 1.875523–1.920622 | 1.639619–1.701771 | 1.832885–1.901612 |
| DDR3/DDR3L | 1.264048–1.295456 | 1.561469–1.599294 | 1.235293–1.282642 | 1.525964–1.583467 |
| DDR4 | 1.126685–1.153851 | 1.244537–1.274042 | 1.101063–1.142434 | 1.216242–1.261432 |
| DDR5 | 1.047372–1.072895 | 1.116785–1.143352 | 1.023549–1.062280 | 1.091392–1.132037 |

### F2 — Moderate: the ±1% acceptance/rejection model understates VDDQ error

The comparison logic is correct for the stated test: own-supply acceptance is approached from below, and rejecting each higher generation's low endpoint also rejects all higher voltages. The problem is the chosen `V_MARGIN = 0.01`.

VDDQ comes from MPM54304 channel 3. MPM54304 Rev. 1.0 page 7 specifies `VFB3` feedback accuracy of **±1.5%** over temperature. This feedback reference applies to the I2C-programmed VDDQ setting and is used here as the setpoint-accuracy limit before ripple and other board errors.

At ±1.5% with the stated ±0.1% resistor corners, the checker still returns zero errors. DDR5's upper-edge acceptance margin is only **0.285 mV**, however:

- VDDQ high = 1.1 × 1.015 = **1.1165 V**;
- minimum DDR5 rising overvoltage-assertion threshold = **1.116785 V**.

The Yageo RT0402BRD07 divider parts are ±0.1%, ±25 ppm/°C. Using a 20°C reference and 125°C endpoint, adding independent drift over 105°C to initial tolerance gives ±0.3625%. At that corner the DDR5 minimum rising overvoltage-assertion threshold falls to **1.1130 V**, so a valid 1.1165 V VDDQ can be rejected. This can prevent DDR5 startup; it fails off and does not create an over-voltage enable.

**Impact:** The current PASS does not cover the MPM54304's datasheet accuracy or resistor temperature drift, and misses a safe-direction DDR5 startup failure.

**Recommended correction:** Use separate total-error budgets for VDDQ and VDD, including regulation/ripple as applicable, and include resistor temperature drift. Revisit the DDR5 upper nominal threshold if full-range startup must be guaranteed.

### Inward guard bands

The spec's DDR4 impossibility argument is correct:

- Keeping the lower falling edge at or above 1.14 V requires nominal lower edge ≥ **1.180573 V**.
- Accepting 1.188 V on a rising approach requires nominal lower edge < **1.173996 V**.

No nominal value satisfies both.

## 3. DDR5 hysteresis procedure

**Spec:** `docs/ddr_platform_spec/ch04_power/04_power.md`, Selection sequence step 4.

The lowest-setting sequence is sufficient if the rails settle before re-enabling. MPM54304's I2C output range reaches 0.55 V, below every relevant VDDQ falling threshold, and legacy VDD is lowered below the applicable upper release points before being raised. This clears the history-dependent upper-comparator state.

At the brief's ±1% rail range, **only DDR5** has the high-end falling-from-above trap. At the MPM54304-supported ±1.5% range, DDR4 also has it: 1.2 × 1.015 = **1.218 V**, while DDR4's minimum upper falling release is **1.216242 V**. The same lowest-setting sequence handles both.

**Result:** The procedure is sufficient with settling; F2 identifies the missing rail-error and resistor-drift corners.

## 4. Snubber

**Sheet:** `kicad/generated/dimm-vdd.kicad_sch`  
**Parts:** R323 ERJ-P6WJ1R0V and C397 GRM155R71H102KA01D  
**Datasheet:** TPS546B24A SLUSE15A section 8.2.2.8.

R323 and C397 implement the required series branch `SW → 1 Ω → 1 nF → GND/PGND`.

For a full 0–12 V square-wave swing, charge and discharge together dissipate `C × V²` per cycle in the resistor:

`1 nF × (12 V)² × 650 kHz = 93.6 mW`.

The estimate is correct. The 1 ns RC time constant is much shorter than the switching half-period. The 0.5 W resistor has **5.34×** nominal margin. At the regulator example's 18 V maximum input, the same estimate is 210.6 mW, still below 0.5 W. Final tuning and switch-node peak verification remain bring-up measurements.

C397 is 1 nF, 50 V, X7R, 0402. Its voltage rating has ample margin over the nominal 12 V swing, and section 8.2.2.8 imposes no larger package requirement.

### F3 — Minor: R323's tolerance metadata is wrong

`kicad/lib/dramtester_ic.kicad_sym:4031-4032,4042-4043,4106` selects ERJ-P6WJ1R0V and describes it as 5%, but the cloned symbol retains `Tolerance = 1%` from `R_0R002_0805`. `gen_ic_symbols.py:219-233` does not replace that property.

**Impact:** The library/BOM metadata contradicts the manufacturer's 5% specification. Electrical operation is unaffected.

**Recommended correction:** Replace the inherited property with `5%` in `snubber_resistor()`, regenerate, and add a field check.

## 5. VPP/VDD measurement

**Record:** `vault/tracking/DramTester-KU5P/issue/deferred/ISSUE-001.md`  
**Sheet:** `dimm-interlock.kicad_sch`, TP29 = VDD_DDR4, TP30 = VPP_DDR4, TP31 = EN_DDR4.

The `VPP_DDR4 >= VDD_DDR4` criterion is the correct DDR4 requirement. Micron DDR4 module datasheets state “VPP must be greater than or equal to VDD at all times”; this agrees with JEDEC DDR4 knowledge. No local JESD79-4 copy was available for a page citation.

The proposed select-release, SW6-off and window-trip cases all begin with EN_DDR4 falling. They do not cover every power-down path. Add:

- pre-trigger capture, with VPP ≥ VDD required through the complete decay;
- full-board/input-power removal;
- separate loss of upstream VDD_DIMM and +2V5_AUX where the fixture permits it.

Retain idle/post-traffic tests and representative RDIMM/UDIMM coverage. The three probe points are correctly connected.

**Result:** The criterion is right for controlled interlock shutdowns; the added cases are needed before using the measurement as a general at-all-times closure. ISSUE-001 remains a deferred measurement item.

## Other changed review item

**ISSUE-002 / DDR2 pin 173:** No electrical connection changed. Micron TN-47-03 Table 8 lists A15/NC for RDIMM and Table 13 lists A15 for UDIMM. `build_pin_map.py` now records that authority in `PIN_OVERRIDES`. Keeping J20 pin 173 as A15 is supported; JESD21-C itself was not read.

## Verification performed at `83f1fe9`

Commands ran from `analysis/task-004/` unless noted:

- `python3 check_netlist.py`: **PASS** — 793 nets, 585 ball-mapped socket pins, 83 interlock parts/242 pins, 4096 logic combinations, zero window errors; every negative control fired.
- `python3 check_drop_blocks.py`: **PASS** — 827 → 650 parts, zero unexpected differences; controls produced 81 and 1 errors.
- `python3 check_ic_symbols.py`: **PASS** — all five ICs and all controls passed.
- `python3 check_antmicro_footprints.py`: **PASS** — 62 footprints, 766 instances, zero errors; both controls fired.
- `python3 check_dimm_symbols.py`: **PASS** — both 240-pin symbols; control fired.
- `.venv/bin/python check_dimm_footprints.py` and `check_ic_footprints.py`: **PASS** — all controls fired.
- `kicad-cli sch erc --format json --severity-all` from `DramTester-KU5P/`: **one message**, the documented MODE2 `same_local_global_label` warning.
- Independent Q36 fault injection: **32 errors**, confirming F1.
- Independent window reruns at ±1.5% rail error and expanded resistor-temperature corners: results reported in F2.
