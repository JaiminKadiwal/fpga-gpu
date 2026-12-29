# Builds build/video_demo.bit. From the repo root: vivado -mode batch -source boards/cmod_a7/build.tcl
file mkdir build
read_verilog -sv [concat rtl/pkg/tmac_pkg.sv [glob rtl/tensor/*.sv] [glob rtl/geom/*.sv] [glob rtl/raster/*.sv] [glob rtl/video/*.sv] rtl/platform/clock_gen.sv [glob boards/cmod_a7/*.sv]]
read_xdc boards/cmod_a7/video_demo.xdc
synth_design -top video_demo -part xc7a35tcpg236-1
opt_design
place_design
route_design
report_timing_summary -file build/timing.rpt
report_utilization -file build/utilization.rpt
report_drc -file build/drc.rpt
set setup [get_property SLACK [get_timing_paths -setup]]
set hold  [get_property SLACK [get_timing_paths -hold]]
if {$setup < 0 || $hold < 0} { error "timing not met: setup $setup ns, hold $hold ns" }
write_bitstream -force build/video_demo.bit
puts "DONE build/video_demo.bit: setup slack $setup ns, hold slack $hold ns"
