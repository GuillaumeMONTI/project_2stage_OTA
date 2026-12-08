if {[catch {
load ota_2stage_transistor
extract do coupling
extract do resistance
extract all
ext2spice lvs
ext2spice merge none
ext2spice -o devices_only.spice
ext2spice cthresh 0
ext2spice -o coupling_only.spice
extresist threshold 10
extresist minres 1
extresist mindelay 0
ext2spice extresist on
ext2spice -o distributed_rc.spice
} message options]} {
    puts stderr [dict get $options -errorinfo]
    exit 1
}
quit -noprompt
