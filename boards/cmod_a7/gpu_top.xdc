# Cmod A7-35T pins gpu_top has on top of video_demo.xdc: BTN1, the USB serial port and LED 0.
set_property -dict { PACKAGE_PIN B18 IOSTANDARD LVCMOS33 } [get_ports btn1_i]
set_property -dict { PACKAGE_PIN J17 IOSTANDARD LVCMOS33 } [get_ports uart_rx_i]
set_property -dict { PACKAGE_PIN J18 IOSTANDARD LVCMOS33 } [get_ports uart_tx_o]
set_property -dict { PACKAGE_PIN A17 IOSTANDARD LVCMOS33 } [get_ports trap_led_o]

# Slow signals: the inputs go through synchronizers, the outputs have no clock to meet.
set_false_path -from [get_ports {btn1_i uart_rx_i}]
set_false_path -to [get_ports {uart_tx_o trap_led_o}]
