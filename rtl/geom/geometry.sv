// geometry.sv: from a matrix, vertices and corner numbers to screen triangles for the rasterizer.
// vertex_transform -> persp_divide -> tri_assembly. The sender only follows ready/valid: a triangle waits until the
// vertices before it are finished, a matrix entry until they have been through the matrix engine.
module geometry (
    input  logic              clk_i,
    input  logic              rst_i,
    // matrix entry, Q4.12
    input  logic              mat_valid_i,
    output logic              mat_ready_o,
    input  logic [1:0]        mat_row_i,
    input  logic [1:0]        mat_col_i,
    input  logic [15:0]       mat_data_i,
    // vertex: x, y, z are lanes 0, 1, 2, Q8.8
    input  logic              vtx_valid_i,
    output logic              vtx_ready_o,
    input  logic [7:0]        vtx_num_i,
    input  logic [2:0][15:0]  vtx_i,
    // triangle: three corner numbers
    input  logic              tri_valid_i,
    output logic              tri_ready_o,
    input  logic [2:0][7:0]   tri_num_i,
    input  logic [3:0]        tri_color_i,
    input  logic              tri_cull_i,
    input  logic              tri_last_i,
    // rasterizer
    output logic              out_valid_o,
    input  logic              out_ready_i,
    output logic [2:0][15:0]  out_x_o,
    output logic [2:0][15:0]  out_y_o,
    output logic [3:0]        out_color_o,
    output logic              out_cull_o,
    output logic              out_last_o
);
    localparam int SUM_W = tmac_pkg::acc_w(16, 4);      // the matrix engine's sums, 34 bits

    logic        empty, div_valid, div_ready, div_busy, wr_en, wr_ok;
    logic [7:0]  div_num, wr_num;
    logic [SUM_W-1:0] sum_x, sum_y, sum_w;
    logic [15:0] wr_x, wr_y;

    vertex_transform u_transform (
        .clk_i(clk_i), .rst_i(rst_i),
        .mat_valid_i(mat_valid_i), .mat_ready_o(mat_ready_o),
        .mat_row_i(mat_row_i), .mat_col_i(mat_col_i), .mat_data_i(mat_data_i),
        .vtx_valid_i(vtx_valid_i), .vtx_ready_o(vtx_ready_o), .vtx_num_i(vtx_num_i), .vtx_i(vtx_i),
        .flush_i(tri_valid_i), .empty_o(empty),
        .out_valid_o(div_valid), .out_ready_i(div_ready), .out_num_o(div_num),
        .out_x_o(sum_x), .out_y_o(sum_y), .out_w_o(sum_w)
    );

    persp_divide #(.IN_W(SUM_W)) u_divide (
        .clk_i(clk_i), .rst_i(rst_i),
        .in_valid_i(div_valid), .in_ready_o(div_ready), .num_i(div_num),
        .x_i(sum_x), .y_i(sum_y), .w_i(sum_w), .busy_o(div_busy),
        .out_valid_o(wr_en), .num_o(wr_num), .ok_o(wr_ok), .x_o(wr_x), .y_o(wr_y)
    );

    tri_assembly u_assembly (
        .clk_i(clk_i), .rst_i(rst_i),
        .wr_en_i(wr_en), .wr_num_i(wr_num), .wr_ok_i(wr_ok), .wr_x_i(wr_x), .wr_y_i(wr_y),
        .corners_done_i(empty && !div_busy),
        .tri_valid_i(tri_valid_i), .tri_ready_o(tri_ready_o), .tri_num_i(tri_num_i),
        .tri_color_i(tri_color_i), .tri_cull_i(tri_cull_i), .tri_last_i(tri_last_i),
        .out_valid_o(out_valid_o), .out_ready_i(out_ready_i), .out_x_o(out_x_o), .out_y_o(out_y_o),
        .out_color_o(out_color_o), .out_cull_o(out_cull_o), .out_last_o(out_last_o)
    );

`ifdef FORMAL
    initial assume (rst_i);
`endif
endmodule
