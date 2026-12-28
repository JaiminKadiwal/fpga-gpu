// video_demo.sv: board top for the display path. Shows the test pattern; while BTN0 is held, the
// framebuffer with the bouncing box. The VGA Pmod has 2 bits per channel and gets the top 2 of 4.
module video_demo (
    input  logic       clk12_i,
    input  logic       btn0_i,          // high while pressed
    output logic [1:0] vga_r_o,
    output logic [1:0] vga_g_o,
    output logic [1:0] vga_b_o,
    output logic       vga_hsync_n_o,
    output logic       vga_vsync_n_o
);
    logic        clk, rst;
    logic        wr_en, swap_req, swap_ack;
    logic [16:0] wr_addr;
    logic [3:0]  wr_data;
    logic [11:0] rgb;

    (* ASYNC_REG = "TRUE" *) logic [1:0] btn_sync;
    always_ff @(posedge clk) btn_sync <= {btn_sync[0], btn0_i};

    clock_gen u_clock_gen (.clk12_i(clk12_i), .clk_o(clk), .rst_o(rst));

    draw_demo u_draw (
        .clk_i(clk), .rst_i(rst), .wr_en_o(wr_en), .wr_addr_o(wr_addr), .wr_data_o(wr_data),
        .swap_req_o(swap_req), .swap_ack_i(swap_ack)
    );

    video u_video (
        .clk_i(clk), .rst_i(rst), .pattern_i(!btn_sync[1]),
        .wr_en_i(wr_en), .wr_addr_i(wr_addr), .wr_data_i(wr_data),
        .swap_req_i(swap_req), .swap_ack_o(swap_ack), .vblank_start_o(),
        .pal_wr_en_i(1'b0), .pal_wr_idx_i('0), .pal_wr_rgb_i('0),
        .vga_rgb_o(rgb), .vga_hsync_n_o(vga_hsync_n_o), .vga_vsync_n_o(vga_vsync_n_o)
    );

    assign vga_r_o = rgb[11:10];
    assign vga_g_o = rgb[7:6];
    assign vga_b_o = rgb[3:2];
endmodule
