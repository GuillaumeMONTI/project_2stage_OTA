# Convert the adapter grid to explicit physical units for every Magic command.
proc microns {coordinate} {
    return [format %.6fum [expr {$coordinate * $::grid_um}]]
}

proc grid_box {xlo ylo xhi yhi} {
    box values [microns $xlo] [microns $ylo] [microns $xhi] [microns $yhi]
}

proc rectangle {layer xlo ylo xhi yhi} {
    grid_box $xlo $ylo $xhi $yhi
    paint $layer
}

proc draw_device {model parameters} {
    set params [dict merge [sky130::${model}_defaults] $parameters]
    box values 0 0 0 0
    sky130::${model}_draw $params
}

proc place_device {primitive x y orientation} {
    grid_box $x $y $x $y
    set ref [list child 0um 0um parent [microns $x] [microns $y]]
    if {$orientation eq "R180"} {
        lappend ref 180
    }
    getcell $primitive {*}$ref
}

proc paint_primitive {primitive x y} {
    grid_box $x $y $x $y
    dump $primitive child 0um 0um parent [microns $x] [microns $y]
}

proc substrate_ring {x y width height} {
    tap_ring $x $y $width $height psub
}

proc tap_ring {x y width height body} {
    grid_box $x $y $x $y
    if {$body eq "nwell"} {
        set taps {plus_diff_type nsd plus_contact_type nsc sub_type nwell}
    } else {
        set taps {plus_diff_type psd plus_contact_type psc sub_type psub}
    }
    sky130::guard_ring [expr {$width * $::grid_um}] [expr {$height * $::grid_um}] \
        [dict merge $sky130::ruleset $taps]
    # The guard generator sets a primitive abutment box. The assembled
    # coupon's extent must instead follow its final painted geometry.
    property FIXED_BBOX {}
}

proc substrate_tie {x y tap length} {
    grid_box [expr {$x-$tap}] [expr {$y-$length/2}] \
        [expr {$x+$tap}] [expr {$y+$length/2}]
    sky130::mcon_draw vert
}

proc well_tie {x y tap length} {
    grid_box [expr {$x-$length/2}] [expr {$y-$tap}] \
        [expr {$x+$length/2}] [expr {$y+$tap}]
    sky130::mcon_draw horz
}

proc landing {lower upper contact pad via x y} {
    set half [expr {$pad / 2}]
    foreach layer [list $lower $upper] {
        rectangle $layer [expr {$x-$half}] [expr {$y-$half}] \
            [expr {$x+$half}] [expr {$y+$half}]
    }
    set half [expr {$via / 2}]
    rectangle $contact [expr {$x-$half}] [expr {$y-$half}] \
        [expr {$x+$half}] [expr {$y+$half}]
}

proc route_segment {layer width x1 y1 x2 y2} {
    if {$x1 != $x2 && $y1 != $y2} {
        error "expected a Manhattan route segment"
    }
    set half [expr {$width / 2}]
    rectangle $layer [expr {min($x1,$x2)-$half}] [expr {min($y1,$y2)-$half}] \
        [expr {max($x1,$x2)+$half}] [expr {max($y1,$y2)+$half}]
}

proc terminal {layer name index width x y} {
    set half [expr {$width / 2}]
    grid_box [expr {$x-$half}] [expr {$y-$half}] [expr {$x+$half}] [expr {$y+$half}]
    label $name center $layer
    port make $index
}

proc net_label {layer name x y} {
    grid_box $x $y $x $y
    label $name center $layer
}

proc check_and_export {cell} {
    drc style drc(full)
    select top cell
    drc check
    drc catchup
    drc count total
    puts [drc listall why]
    select clear
    save $cell
    gds write $cell.gds
}

proc verify_and_export {cell} {
    check_and_export $cell
    extract all
    ext2spice lvs
    ext2spice merge none
    ext2spice -o extracted.spice
    ext2spice cthresh 0
    ext2spice -o parasitics.spice
}
