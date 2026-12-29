// triangle_demo.sv: one fixed triangle through the rasterizer and the video path. Sends the same two triangles
// every frame: one that covers the screen in the background color, then the visible one, with the swap after it.
module triangle_demo (
    input  logic        clk_i,
    input  logic        rst_i,
    input  logic        pattern_i,      // show the test pattern instead
    output logic [11:0] vga_rgb_o,
    output logic        vga_hsync_n_o,
    output logic        vga_vsync_n_o
);
    logic             second;           // which of the two is being sent
    logic             ready, wr_en, swap_req, swap_ack;
    logic [16:0]      wr_addr;
    logic [3:0]       wr_data;
    logic             unused_vblank;
    logic [2:0][15:0] x, y;             // corners 2, 1, 0 in 1/16 pixel

    // background: (0, 0), (640, 0), (0, 480); visible: (160.5, 20.25), (290, 200.75), (40.125, 170)
    assign x = second ? {16'd642, 16'd4640, 16'd2568} : {16'd0,    16'd10240, 16'd0};
    assign y = second ? {16'd2720, 16'd3212, 16'd324} : {16'd7680, 16'd0,     16'd0};

    always_ff @(posedge clk_i) begin
        if (rst_i)      second <= 1'b0;
        else if (ready) second <= !second;
    end

    rasterizer u_raster (
        .clk_i(clk_i), .rst_i(rst_i), .in_valid_i(1'b1), .in_ready_o(ready),
        .x_i(x), .y_i(y), .color_i(second ? 4'd12 : 4'd9), .cull_i(1'b1), .last_i(second),
        .wr_en_o(wr_en), .wr_addr_o(wr_addr), .wr_data_o(wr_data),
        .swap_req_o(swap_req), .swap_ack_i(swap_ack)
    );

    video u_video (
        .clk_i(clk_i), .rst_i(rst_i), .pattern_i(pattern_i),
        .wr_en_i(wr_en), .wr_addr_i(wr_addr), .wr_data_i(wr_data),
        .swap_req_i(swap_req), .swap_ack_o(swap_ack), .vblank_start_o(unused_vblank),
        .pal_wr_en_i(1'b0), .pal_wr_idx_i('0), .pal_wr_rgb_i('0),
        .vga_rgb_o(vga_rgb_o), .vga_hsync_n_o(vga_hsync_n_o), .vga_vsync_n_o(vga_vsync_n_o)
    );
endmodule
