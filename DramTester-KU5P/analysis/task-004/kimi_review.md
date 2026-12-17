# TASK-004 independent schematic and BOM review

Reviewed revision: `58dc801f0fa972310421c15332117ad161378db2` (`58dc801`).

Scope follows `kimi_review_brief.md`: schematic design intent, component values and schematic-derived BOM. PCB layout is outside scope. Findings are ordered by severity; style observations are excluded.

## Findings

### F1 — Major: comparator tolerances defeat the guaranteed one-socket/window interlock

**Location:** `kicad/generated/dimm-interlock.kicad_sch`, DDR5 VCCO detector U65 and R316–R318; DDR4 VCCO detector U57 and R294–R296; DDR3 VCCO detector U61 and R303–R305. The same resistor pairs are repeated in the corresponding VDD detectors U56/U60. DDR5 enable return Q35 has no FPGA socket-select input.

**Observed:** The nominal resistor ratios are correct, but the guaranteed windows are not disjoint after the TPS3700's ±1% threshold, 0.1% resistor tolerances, input current and hysteresis are included. For example, a permissible U65 upper threshold is 1.14335 V while a permissible U57 lower threshold is below 1.142 V. At VCCO = 1.142 V, both comparators can therefore release their outputs. This voltage is inside the specified DDR4 window (1.14–1.26 V) but above the specified DDR5 window (1.06–1.13 V). With SW6 on, selecting DDR4 can then also enable the DDR5 12 V/3.3 V switches through Q35. Similarly, DDR4 and DDR3 can both be enabled around 1.27 V: U61's lower threshold can be 1.26405 V and U57's upper threshold can be 1.27404 V, although 1.27 V is above DDR4's 1.26 V limit and below DDR3's 1.28 V limit.

This needs no failed component. It contradicts the design requirement that adjacent windows only overlap at voltages suitable for both modules and that at most one socket can be enabled regardless of software. Hysteresis also permits a wider overlap while changing from DDR3 to DDR4: the DDR3 lower disable threshold can be 1.28264 V while the DDR4 upper release threshold can be 1.26143 V.

**Authority:** TPS3700 SBVS187G, page 5, Electrical Characteristics: `VIT+` = 396–404 mV, `VIT−` = 387–400 mV, hysteresis up to 12 mV, INA+ current ±25 nA and INB− current ±15 nA; page 10, Table 1, output truth table. The resistor equations are in section 8.2.2. The required non-overlap behavior is in `docs/ddr_platform_spec/ch04_power/04_power.md`, Interlock.

**Impact:** Software can power a socket outside its stated fixed window and can enable two sockets during a voltage transition. The numerical excursions at these boundaries are small, so immediate damage is not established; the defect is loss of the hardware guarantee on which module protection is based.

**Recommended correction:** Add a hardware one-hot/select path that includes DDR5, and make all voltage changes break-before-make with SW6 off until both rails settle. If the stated voltage windows themselves must be guaranteed, use a tighter-reference detector and choose nominal thresholds with worst-case guardbands; TPS3700's ±1% reference and hysteresis are too large for the 10 mV DDR5/DDR4 gap. Add tolerance-corner tests, including falling thresholds, to the interlock checker.

### F2 — Major: U51 is missing the datasheet-required switch-node snubber

**Location:** `kicad/generated/dimm-vdd.kicad_sch`, U51 TPS546B24A, SW pins 8–12 and PGND pins 13–20/36/37 plus thermal pad 41. L11 is the only part connected to `SW`; no series R–C branch connects `SW` to PGND. The generated BOM confirms that no such parts exist.

**Observed:** The power stage copied the example's inductor and capacitor bank but omitted its R–C snubber.

**Authority:** TPS546B24A SLUSE15A, page 162, section 8.2.2.8 “R-C Snubber”: “An R-C snubber must be placed between the switching node and PGND to reduce voltage spikes on the switching node.” The example starting values are 1 nF and 1 Ω, with an 0805, 0.125 W resistor.

**Impact:** Switch-node spikes and ringing are uncontrolled by the omitted damping branch, reducing confidence in power-device voltage stress, EMI and regulation behavior.

**Recommended correction:** Add a series 1 nF + 1 Ω branch from `SW` to PGND as the datasheet starting point, with the resistor's pulse/power rating verified, then tune it from measured switch-node waveforms during bring-up.

## Open verification items

### V1 — DDR4 VPP/VDD shutdown order is favored by the circuit but not proven by available data

**Location:** `dimm-interlock.kicad_sch`, U55 pins 5/7 and U58 pins 3/5/6. Both switches share `EN_DDR4`; U58 QOD pin 5 is open, while U55 has its integrated output pull-down.

At disable, VPP starts at 2.5 V and its output floats except for module loading; VDD starts at 1.2 V and discharges through the module plus TPS22990's 218 Ω typical/253 Ω maximum pull-down. U58's output capacitance is 10 µF, and VDD_DDR4 also has the VTT regulator's 20 µF nominal VLDOIN capacitance. This asymmetry strongly favors VPP remaining above VDD. However, neither load-switch datasheet supplies the DDR4 module's VPP and VDD shutdown currents, so a load-independent proof is not possible from the schematics and local datasheets.

**Authorities:** TPS22990 SLVSDK1C, page 6, output pull-down resistance; page 7, switching-characteristics note 1; section 9.1. TPS22918 SLVSD76C, page 3, QOD pin description; page 13, section 8.3.2: floating QOD leaves the output floating after disable. The DDR4 requirement that VPP remain greater than or equal to VDD during power-down is cited from JEDEC DDR4 knowledge; no local JESD79-4 copy is available.

**Required closure:** Measure VPP and VDD together at shutdown across representative modules and operating states. If a guaranteed hardware sequence is required rather than a bring-up check, split the enables: disable VDD first, confirm VDD is below the DDR4 threshold, then disable VPP while keeping QOD disabled or appropriately controlled.

### V2 — DDR2 A15 on pin 173 remains module-dependent

**Location:** `ddr2-socket.kicad_sch`, J20 pin 173; `socket_nets.csv` row DDR2/173/A15/R21/B.CB5.

Both local Micron tables (`pinouts/ddr2_rdimm_micron_MT18HTF.csv` and `ddr2_udimm_micron_MT18HTF_AY.csv`) mark pin 173 NC. The assignment is an explicit `UNCONFIRMED` override in `build_pin_map.py`. Other published DDR2 material identifies pin 173 as A15 on modules that implement that address bit, so the local NC entries do not prove the assignment wrong; they also do not establish it for every supported module. A secondary example is the [Stratix III 3SL150 development-board manual](https://www.allelcoelec.in/datasheets.b6/dk-dev-3sl150n-es.pdf), whose J19 pin 173 is DDR2_DIMM_A15. The general [DDR2 pinout reference](https://allpinouts.org/pinouts/connectors/memory/ddr2-sdram-dimm-240-pin/) lists pin 173 NC for its referenced lower-density Micron modules.

**Required closure:** Confirm pin 173 against the JEDEC DDR2 module standard and the exact high-density DDR2 modules to be supported. Keep it flagged as a compatibility limitation until then. No local DIMM standard is available, so this review does not assign a JEDEC page citation.

## Independent calculations and detailed results

### TPS3700 window corners

For each divider, R1 is rail-to-INA+, R2 is INA+-to-INB− and R3 is INB−-to-ground:

- lower threshold = `(Vthreshold + IINA × RthA) × (R1+R2+R3)/(R2+R3)`;
- upper threshold = `(Vthreshold + IINB × RthB) × (R1+R2+R3)/R3`.

The corners below enumerate all ±0.1% resistor combinations, the datasheet threshold limits and both input-current signs. “Lower falling” is where undervoltage is asserted on a falling rail; “upper falling” is where overvoltage is released on a falling rail. All values are volts.

| Window | Nominal lower–upper | Lower rising min–max | Upper rising min–max | Lower falling min–max | Upper falling min–max |
|---|---:|---:|---:|---:|---:|
| DDR2 | 1.69825–1.89804 | 1.67777–1.71878 | 1.87552–1.92062 | 1.63962–1.70177 | 1.83288–1.90161 |
| DDR3/DDR3L | 1.27973–1.58036 | 1.26405–1.29546 | 1.56147–1.59929 | 1.23529–1.28264 | 1.52596–1.58347 |
| DDR4 | 1.14025–1.25927 | 1.12669–1.15385 | 1.24454–1.27404 | 1.10106–1.14243 | 1.21624–1.26143 |
| DDR5 VCCO | 1.06012–1.13005 | 1.04737–1.07289 | 1.11679–1.14335 | 1.02355–1.06228 | 1.09139–1.13204 |

The nominal values match the brief. The corner results are the evidence for F1.

### DIMM VDD regulator

- R268/R269 = 7.15 kΩ/4.64 kΩ selects VSEL divider code 4 and ground-resistor code 4: 1.2 V boot, `VOUT_SCALE_LOOP = 0.25`, 1–3 V range, per SLUSE15A Tables 7-12/7-13.
- R273 = 10 kΩ to AGND selects ADRSEL code 4 and address 0x14 with automatic SYNC detection, per Tables 7-14/7-15. Schematic power-bus notes enumerate 0x10, 0x18, 0x30, 0x31, 0x4C, 0x4D, 0x50, 0x58, 0x60, 0x68 and 0x69; 0x14 is unique.
- R272 = 10 kΩ selects MSEL2 code 4: standalone, 15 A fault/19 A warn as printed in Table 7-11's `OC_FAULT/OC_WARN` column, and 3 ms `TON_RISE` because no divider is fitted. The task record describes the same pair as “OC warn/fault 15/19 A”; the electrical limits are the table's 15 A fault and 19 A warn values.
- R270/R271 = 17.8 kΩ/26.1 kΩ selects MSEL1 divider code 8 and ground-resistor code 9: 650 kHz and compensation setting 9, current-loop gain 3 and voltage-loop gain 4, per Tables 7-8/7-9 and section 8.2.2.10.
- Repeating equations 26–30 with the selected 300 nH/650 kHz power stage gives current-loop target 3.9. Voltage-loop target scales as `1/VOUT_SCALE_LOOP`; with 0.25, the 40 mΩ-per-capacitor T520B bank and ceramic DC-bias derating, setting 9 is a conservative selection consistent with TI's own bench reduction from calculated voltage gain 8 to 4. Final stability still requires bench transient verification, as TI states in section 8.2.2.10.
- L11 SLC1175-301MEC is 300 nH ±20%, 27 A at 10% inductance drop and 58 A for 20°C rise (Coilcraft Document 838, page 1). Worst-case ideal ripple at 12 V input/1.8 V output is about 7.85 A peak-to-peak; even the 19 A fault level plus half the ripple remains below the 27 A 10%-drop point.
- Input/output/bypass capacitor values and voltage ratings agree with the application requirements except for the omitted snubber in F2. CT capacitors C379/C386/C391 are Murata GRM155R71H103KA88D, 50 V rated, satisfying TPS22990 section 9.3.2's 25 V minimum.

### VTT/VREF and SPD

- TPS51200 SLUS812E sections 6.3.3/6.3.5 explicitly state that REFOUT is independent of EN and remains on with EN low. It activates above REFIN = 0.390 V and disables/discharges below 0.375 V. U54's DDR2 VREF-only wiring is therefore correct.
- U52–U54 use the required REFIN divider, VOSNS connection, output discharge behavior and capacitor counts. The 10 kΩ PGOOD pull-ups are within section 6.3.6's 1–100 kΩ range; EN cannot exceed VIN because both use +3V3.
- U50's PCA9517A A side is at 2.5 V and B side at 3.3 V, with pull-ups on both segments and EN tied to VCC(A). This agrees with [NXP PCA9517A rev. 4.1](https://www.nxp.com/docs/en/data-sheet/PCA9517A.pdf), sections 4–7: port A supports 0.9–5.5 V, port B 2.7–5.5 V, EN is active high and either supply order is allowed.
- SA straps decode as DDR4 = 0 (0x50), DDR3 = 1 (0x51), DDR2 = 2 (0x52). VDDSPD is 2.5 V for DDR4 and 3.3 V for DDR3/DDR2. EVENT_n pull-ups use the corresponding module SPD rail.
- R321 and R322 are marked DNP and excluded from BOM in `gen_spd_sheet.py`; R322 therefore does not feed VDC to DDR4_12V in the default assembly. Fitting it intentionally bypasses the socket power interlock and must remain an NVDIMM-only assembly option.

## Coverage and verification

| Brief area | Result | Evidence |
|---|---|---|
| 1. Interlock and sequencing | **F1; V1** | Full enable/return trace, 4096-state script check, independent threshold corners, AMD/UG570 reset behavior, load-switch datasheets |
| 2. DIMM VDD regulator | **F2** | Strap decode, address audit, equations 26–30, inductor/capacitor audit |
| 3. VTT/VREF | No additional defect found | U52–U54 wiring and TPS51200 sections 6.3/6.4/7.4 |
| 4. Legacy SPD | No additional defect found | PCA9517A supplies/EN/pull-ups, straps, EVENT_n and DNP NVDIMM hooks |
| 5. Socket sheets | **V2; no other mismatch found** | All 768 DDR4/DDR3/DDR2 pins compared with extracted tables; 438 FPGA-ball-mapped socket pins cross-checked to `pin_map.csv` and the AMD package file |
| 6. Antmicro edits | No additional defect found | `git diff fa0165e~1 HEAD`, net-equivalence checker, UG578 Table 5-6, MPM54304 register map |
| 7. FPGA plan and XDCs | No defect found | 617 XDC pin properties independently checked; fresh Vivado DRC for all four generations and negative control |

Commands run at the reviewed revision:

- `python3 check_netlist.py`: **PASS**; 792 nets, 585 ball-mapped socket pins, VDD/VTT/interlock/SPD/GTY checks all zero errors; every negative control fired, including 384 errors when the master switch is bypassed.
- `python3 check_drop_blocks.py`: **PASS**; 827 → 650 parts, zero unexpected net differences; negative controls produced 81 and 1 errors.
- `kicad-cli sch erc --format json --severity-all`: **1 violation**, the documented MODE2 `same_local_global_label` warning only.
- `vivado -mode batch -nolog -nojournal -source xdc/io_drc.tcl` on a temporary copy: DDR4 **158 ports/0 violations**; DDR3 **153/0**; DDR3L **153/0**; DDR2 **153/0**; negative control **4 violations**.
- Independent package audit: **0 mismatches** for socket-to-pin-map balls, XDC package balls, DQS/CK DBC/QBC capability and P/N polarity, and LVCMOS33 bank/type restrictions.

### Antmicro-specific read-back

- UG578 v1.4 Table 5-6 requires permanently unused RX pairs on GND and unused TX/reference-clock pairs open. Quad 226 matches: M1/M2, K1/K2, H1/H2 and F1/F2 are grounded; the eight TX balls and M6/M7 reference-clock balls are unconnected. Its power group remains required by PCIe quads 224/225.
- Ethernet, HyperRAM, microSD and HDMI removals leave the intended no-connects. QSPI flash U27 and its connections remain. The net-equivalence check found no collateral connectivity changes.
- U20 register 0x0B = 0x9C sets `Vout_Select4 = 1` and `V_Ref4 = 0x1C`; MPM54304's 10 mV/step encoding gives 0.55 V + 28 × 0.01 V = 0.83 V, and tripled feedback gives 2.49 V. The factory default remains 1.5 V, an undervoltage condition for this use. Programming U20 before DDR4 insertion remains a bring-up requirement.
- R276/R277 restore 2.2 kΩ pull-ups from HDMI_CTL.SCL/SDA to +3V3 for SI5319 U39 after the HDMI sheet removal.

### FPGA reset behavior

The legacy select pins do not acquire configuration pull-ups: [AMD UG570, Configuration Pin Definitions](https://docs.amd.com/r/en-US/ug570-ultrascale-configuration/Configuration-Pin-Definitions) states that PUDC_B high disables SelectIO pull-ups after power-up and during configuration. With the board's PUDC_B high strap, AB15/AB14/AC13 float and R289/R298/R307 hold the enables low. No wrong-voltage legacy-socket enable was found for an unconfigured FPGA.

## Limitations

- No PCB placement, routing, stackup or signal-integrity review was performed, as directed by the brief.
- DDR3/DDR4 JEDEC requirements not present in local standards are identified as knowledge-based or secondary-source statements; no page numbers are invented.
- Compensation stability and DDR4 shutdown ordering require bench measurements on the assembled power stages and representative modules.
