// video.sv: the whole display path, wiring only. The drawing side writes pixels into the back picture and
// asks for a swap; the monitor side runs on its own.
module video #(
    parameter int H_ACTIVE = 640,
    parameter int H_FRONT  = 16,
    parameter int H_SYNC   = 96,
    parameter int H_BACK   = 48,
    parameter int V_ACTIVE = 480,
    parameter int V_FRONT  = 10,
    parameter int V_SYNC   = 2,
    parameter int V_BACK   = 33
) (
    input  logic        clk_i,
    input  logic        rst_i,
    input  logic        pattern_i,
    // drawing side
    input  logic        wr_en_i,
    input  logic [16:0] wr_addr_i,
    input  logic [3:0]  wr_data_i,
    input  logic        swap_req_i,
    output logic        swap_ack_o,
    output logic        vblank_start_o,
    input  logic        pal_wr_en_i,
    input  logic [3:0]  pal_wr_idx_i,
    input  logic [11:0] pal_wr_rgb_i,
    // VGA pins
    output logic [11:0] vga_rgb_o,
    output logic        vga_hsync_n_o,
    output logic        vga_vsync_n_o
);
    localparam int FB_WIDTH  = H_ACTIVE / 2;
    localparam int FB_HEIGHT = V_ACTIVE / 2;

    logic [9:0]  x, y;
    logic        active, hsync_n, vsync_n, front, rd_en;
    logic [16:0] rd_addr;
    logic [3:0]  rd_data, pattern_idx, idx;
    logic [11:0] rgb;

    vga_timing #(
        .H_ACTIVE(H_ACTIVE), .H_FRONT(H_FRONT), .H_SYNC(H_SYNC), .H_BACK(H_BACK),
        .V_ACTIVE(V_ACTIVE), .V_FRONT(V_FRONT), .V_SYNC(V_SYNC), .V_BACK(V_BACK)
    ) u_timing (
        .clk_i(clk_i), .rst_i(rst_i), .x_o(x), .y_o(y), .active_o(active),
        .hsync_n_o(hsync_n), .vsync_n_o(vsync_n), .vblank_start_o(vblank_start_o)
    );

    swap_ctrl u_swap (
        .clk_i(clk_i), .rst_i(rst_i), .vblank_start_i(vblank_start_o),
        .swap_req_i(swap_req_i), .swap_ack_o(swap_ack_o), .front_o(front)
    );

    framebuffer #(.WIDTH(FB_WIDTH), .HEIGHT(FB_HEIGHT)) u_fb (
        .clk_i(clk_i), .front_i(front),
        .wr_en_i(wr_en_i), .wr_addr_i(wr_addr_i), .wr_data_i(wr_data_i),
        .rd_en_i(rd_en), .rd_addr_i(rd_addr), .rd_data_o(rd_data)
    );

    test_pattern #(.H_ACTIVE(H_ACTIVE), .V_ACTIVE(V_ACTIVE)) u_pattern (
        .clk_i(clk_i), .x_i(x), .y_i(y), .idx_o(pattern_idx)
    );

    palette u_palette (
        .clk_i(clk_i), .rst_i(rst_i),
        .wr_en_i(pal_wr_en_i), .wr_idx_i(pal_wr_idx_i), .wr_rgb_i(pal_wr_rgb_i),
        .idx_i(idx), .rgb_o(rgb)
    );

    scanout #(.FB_WIDTH(FB_WIDTH)) u_scanout (
        .clk_i(clk_i), .rst_i(rst_i), .pattern_i(pattern_i),
        .x_i(x), .y_i(y), .active_i(active), .hsync_n_i(hsync_n), .vsync_n_i(vsync_n),
        .rd_en_o(rd_en), .rd_addr_o(rd_addr), .rd_data_i(rd_data), .pattern_idx_i(pattern_idx),
        .idx_o(idx), .rgb_i(rgb),
        .vga_rgb_o(vga_rgb_o), .vga_hsync_n_o(vga_hsync_n_o), .vga_vsync_n_o(vga_vsync_n_o)
    );
endmodule
