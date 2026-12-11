# Carrier and Testbed

The carrier holds the FPGA and the host interfaces. Each testbed carries one
memory type and reports itself over an ID EEPROM before the memory bank
supply is enabled.

### Figure 1.1: Carrier and testbed

![Carrier and testbed](../assets/graphviz/01_carrier_testbed.png)

**Source:** [01_carrier_testbed.dot](../assets/graphviz/01_carrier_testbed.dot)

## A captioned table

| Memory | I/O voltage | Side-band ECC |
|--------|-------------|---------------|
| DDR4 | 1.2 V | 72-bit |
| DDR5 | 1.1 V | 2 x 40-bit |

: Example table (the caption line puts it in the List of Tables)

## A waveform

#### Waveform 1.1: ID read before the supply is enabled

![ID read before enable](../assets/wavedrom/01_id_then_enable.png)

**Source:** [01_id_then_enable.json](../assets/wavedrom/01_id_then_enable.json)
