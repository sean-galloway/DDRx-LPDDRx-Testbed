# Dump every package pin of one or more AMD parts as TSV: ball, pin function,
# bank, bank type (HP/HD/...). Needs the parts' device support installed in
# Vivado. DramTester-KU5P TASK-002:
#
#   vivado -mode batch -nolog -nojournal -source scripts/fpga_pin_dump.tcl \
#       -tclargs DramTester-KU5P/analysis/task-002 xcau25p-ffvb676-2-i xcku5p-ffvb676-2-e
#
# Writes <outdir>/<part>.tsv per part; exits non-zero if a part is missing.

set outdir [lindex $argv 0]
file mkdir $outdir
set missing 0
foreach part [lrange $argv 1 end] {
    if {[llength [get_parts -quiet $part]] == 0} {
        puts "MISSING $part: install its device family in Vivado"
        incr missing
        continue
    }
    puts "dumping $part ..."
    link_design -part $part -quiet
    set f [open [file join $outdir "$part.tsv"] w]
    puts $f "ball\tfunction\tbank\tbank_type"
    foreach p [get_package_pins] {
        set b [get_property BANK $p]
        set bt ""
        if {$b ne ""} {
            set bo [get_iobanks -quiet $b]
            if {$bo ne ""} { set bt [get_property BANK_TYPE $bo] }
        }
        puts $f "[get_property NAME $p]\t[get_property PIN_FUNC $p]\t$b\t$bt"
    }
    close $f
    close_design
    puts "wrote $part"
}
exit $missing
