// gpu_top.sv: board top for the whole GPU with its CPU. The VGA Pmod has 2 bits per channel and gets the top 2 of 4.
module gpu_top (
    input  logic       clk12_i,
    input  logic       btn0_i,          // high while pressed
    input  logic       btn1_i,
    input  logic       uart_rx_i,       // from the PC
    output logic       uart_tx_o,
    output logic       trap_led_o,      // on when the program has crashed
    output logic [1:0] vga_r_o,
    output logic [1:0] vga_g_o,
    output logic [1:0] vga_b_o,
    output logic       vga_hsync_n_o,
    output logic       vga_vsync_n_o
);
    logic        clk, rst;
    logic [7:0]  pressed;
    logic [11:0] rgb;

    clock_gen u_clock_gen (.clk12_i(clk12_i), .clk_o(clk), .rst_o(rst));

    buttons #(.N(2)) u_buttons (.clk_i(clk), .rst_i(rst), .btn_i({btn1_i, btn0_i}), .buttons_o(pressed));

    gpu u_gpu (
        .clk_i(clk), .rst_i(rst), .buttons_i(pressed),
        .uart_rx_i(uart_rx_i), .uart_tx_o(uart_tx_o), .trap_o(trap_led_o),
        .vga_rgb_o(rgb), .vga_hsync_n_o(vga_hsync_n_o), .vga_vsync_n_o(vga_vsync_n_o)
    );

    assign vga_r_o = rgb[11:10];
    assign vga_g_o = rgb[7:6];
    assign vga_b_o = rgb[3:2];
endmodule
