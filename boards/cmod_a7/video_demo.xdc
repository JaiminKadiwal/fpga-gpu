# Cmod A7-35T pins for video_demo and gpu_top: 12 MHz clock, BTN0, VGA Pmod (2 bits per color) on JA.
set_property -dict { PACKAGE_PIN L17 IOSTANDARD LVCMOS33 } [get_ports clk12_i]
create_clock -name clk12 -period 83.333 [get_ports clk12_i]

set_property -dict { PACKAGE_PIN A18 IOSTANDARD LVCMOS33 } [get_ports btn0_i]
set_false_path -from [get_ports btn0_i]

set_property -dict { PACKAGE_PIN G17 IOSTANDARD LVCMOS33 } [get_ports {vga_r_o[0]}]
set_property -dict { PACKAGE_PIN H17 IOSTANDARD LVCMOS33 } [get_ports {vga_r_o[1]}]
set_property -dict { PACKAGE_PIN G19 IOSTANDARD LVCMOS33 } [get_ports {vga_g_o[0]}]
set_property -dict { PACKAGE_PIN H19 IOSTANDARD LVCMOS33 } [get_ports {vga_g_o[1]}]
set_property -dict { PACKAGE_PIN N18 IOSTANDARD LVCMOS33 } [get_ports {vga_b_o[0]}]
set_property -dict { PACKAGE_PIN J19 IOSTANDARD LVCMOS33 } [get_ports {vga_b_o[1]}]
set_property -dict { PACKAGE_PIN K18 IOSTANDARD LVCMOS33 } [get_ports vga_hsync_n_o]
set_property -dict { PACKAGE_PIN L18 IOSTANDARD LVCMOS33 } [get_ports vga_vsync_n_o]
# A monitor samples these with its own clock, 39.7 ns per pixel: no board timing to meet.
set_false_path -to [get_ports vga_*]

set_property CFGBVS VCCO [current_design]
set_property CONFIG_VOLTAGE 3.3 [current_design]
