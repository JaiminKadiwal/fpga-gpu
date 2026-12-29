# Builds build/<top>/<top>.bit. From the repo root:
#   vivado -mode batch -source boards/cmod_a7/build.tcl                       the GPU with its CPU, gpu_top
#   vivado -mode batch -source boards/cmod_a7/build.tcl -tclargs video_demo   the display path and stored cube, no CPU
set top [expr {$argc > 0 ? [lindex $argv 0] : "gpu_top"}]
set out build/$top
file mkdir $out
read_verilog third_party/picorv32/picorv32.v
read_verilog -sv [concat [glob rtl/pkg/*.sv] [glob rtl/tensor/*.sv] [glob rtl/geom/*.sv] [glob rtl/raster/*.sv] [glob rtl/video/*.sv] [glob rtl/cpu/*.sv] [glob rtl/top/*.sv] [glob rtl/platform/*.sv] [glob boards/cmod_a7/*.sv]]
read_xdc boards/cmod_a7/video_demo.xdc
if {$top eq "gpu_top"} { read_xdc boards/cmod_a7/gpu_top.xdc }
synth_design -top $top -part xc7a35tcpg236-1
opt_design
place_design
route_design
report_timing_summary -file $out/timing.rpt
report_utilization -file $out/utilization.rpt
report_utilization -hierarchical -file $out/hierarchy.rpt
report_drc -file $out/drc.rpt
set setup [get_property SLACK [get_timing_paths -setup]]
set hold  [get_property SLACK [get_timing_paths -hold]]
if {$setup < 0 || $hold < 0} { error "timing not met: setup $setup ns, hold $hold ns" }
write_bitstream -force $out/$top.bit
puts "DONE $out/$top.bit: setup slack $setup ns, hold slack $hold ns"
