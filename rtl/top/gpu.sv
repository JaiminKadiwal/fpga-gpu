// gpu.sv: the whole GPU: CPU system -> geometry -> rasterizer -> video. Everything but the clock and the pins.
module gpu #(
    parameter     FILE         = "fw/cube/cube.hex",    // the program
    parameter int CLKS_PER_BIT = 219                    // UART
) (
    input  logic        clk_i,
    input  logic        rst_i,
    input  logic [7:0]  buttons_i,
    input  logic        uart_rx_i,
    output logic        uart_tx_o,
    output logic        trap_o,
    output logic [11:0] vga_rgb_o,
    output logic        vga_hsync_n_o,
    output logic        vga_vsync_n_o
);
    logic             mat_valid, mat_ready, vtx_valid, vtx_ready, tri_valid, tri_ready, tri_cull, tri_last;
    logic [1:0]       mat_row, mat_col;
    logic [15:0]      mat_data;
    logic [7:0]       vtx_num;
    logic [2:0][15:0] vtx, x, y;
    logic [2:0][7:0]  tri_num;
    logic [3:0]       tri_color, color, wr_data, pal_wr_idx;
    logic [11:0]      pal_wr_rgb;
    logic             out_valid, out_ready, cull, last, wr_en, swap_req, swap_ack, vblank_start, pal_wr_en;
    logic [16:0]      wr_addr;

    cpu_system #(.FILE(FILE), .CLKS_PER_BIT(CLKS_PER_BIT)) u_cpu (
        .clk_i(clk_i), .rst_i(rst_i),
        .mat_valid_o(mat_valid), .mat_ready_i(mat_ready),
        .mat_row_o(mat_row), .mat_col_o(mat_col), .mat_data_o(mat_data),
        .vtx_valid_o(vtx_valid), .vtx_ready_i(vtx_ready), .vtx_num_o(vtx_num), .vtx_o(vtx),
        .tri_valid_o(tri_valid), .tri_ready_i(tri_ready), .tri_num_o(tri_num),
        .tri_color_o(tri_color), .tri_cull_o(tri_cull), .tri_last_o(tri_last),
        .pal_wr_en_o(pal_wr_en), .pal_wr_idx_o(pal_wr_idx), .pal_wr_rgb_o(pal_wr_rgb),
        .swap_ack_i(swap_ack), .vblank_start_i(vblank_start),
        .buttons_i(buttons_i), .uart_rx_i(uart_rx_i), .uart_tx_o(uart_tx_o), .trap_o(trap_o)
    );

    geometry u_geometry (
        .clk_i(clk_i), .rst_i(rst_i),
        .mat_valid_i(mat_valid), .mat_ready_o(mat_ready),
        .mat_row_i(mat_row), .mat_col_i(mat_col), .mat_data_i(mat_data),
        .vtx_valid_i(vtx_valid), .vtx_ready_o(vtx_ready), .vtx_num_i(vtx_num), .vtx_i(vtx),
        .tri_valid_i(tri_valid), .tri_ready_o(tri_ready), .tri_num_i(tri_num),
        .tri_color_i(tri_color), .tri_cull_i(tri_cull), .tri_last_i(tri_last),
        .out_valid_o(out_valid), .out_ready_i(out_ready), .out_x_o(x), .out_y_o(y),
        .out_color_o(color), .out_cull_o(cull), .out_last_o(last)
    );

    rasterizer u_raster (
        .clk_i(clk_i), .rst_i(rst_i), .in_valid_i(out_valid), .in_ready_o(out_ready),
        .x_i(x), .y_i(y), .color_i(color), .cull_i(cull), .last_i(last),
        .wr_en_o(wr_en), .wr_addr_o(wr_addr), .wr_data_o(wr_data),
        .swap_req_o(swap_req), .swap_ack_i(swap_ack)
    );

    video u_video (
        .clk_i(clk_i), .rst_i(rst_i), .pattern_i(1'b0),
        .wr_en_i(wr_en), .wr_addr_i(wr_addr), .wr_data_i(wr_data),
        .swap_req_i(swap_req), .swap_ack_o(swap_ack), .vblank_start_o(vblank_start),
        .pal_wr_en_i(pal_wr_en), .pal_wr_idx_i(pal_wr_idx), .pal_wr_rgb_i(pal_wr_rgb),
        .vga_rgb_o(vga_rgb_o), .vga_hsync_n_o(vga_hsync_n_o), .vga_vsync_n_o(vga_vsync_n_o)
    );
endmodule
