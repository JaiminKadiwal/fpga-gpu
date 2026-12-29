// vertex_transform.sv: matrix x vertex on the 4 x 4 matrix engine. Collects up to 4 vertices, transforms them together,
// then hands out X, Y and W one vertex at a time. A group starts when it is full, or early when flush_i or a matrix
// entry is waiting, so the sender never sees the groups. The vertex's 4th value is fixed at 16.
module vertex_transform #(
    localparam int SUM_W = tmac_pkg::acc_w(16, 4)       // 34
) (
    input  logic              clk_i,
    input  logic              rst_i,
    // matrix, one Q4.12 entry at a time
    input  logic              mat_valid_i,
    output logic              mat_ready_o,
    input  logic [1:0]        mat_row_i,
    input  logic [1:0]        mat_col_i,
    input  logic [15:0]       mat_data_i,
    // vertices
    input  logic              vtx_valid_i,
    output logic              vtx_ready_o,
    input  logic [7:0]        vtx_num_i,
    input  logic [2:0][15:0]  vtx_i,        // z, y, x in Q8.8
    // order
    input  logic              flush_i,      // don't wait for more vertices
    output logic              empty_o,      // no vertex in here
    // results: signed, 20 fraction bits
    output logic              out_valid_o,
    input  logic              out_ready_i,
    output logic [7:0]        out_num_o,
    output logic [SUM_W-1:0]  out_x_o,
    output logic [SUM_W-1:0]  out_y_o,
    output logic [SUM_W-1:0]  out_w_o
);
    localparam logic [15:0] FOURTH = 16'd4096;          // 16.0 in Q8.8

    logic [15:0][15:0]                mat;              // mat[{row, column}]; row 2 stays 0
    logic [15:0][15:0]                group;            // vertices being collected: group[{vertex, coordinate}]
    logic [3:0][7:0]                  group_num, result_num;
    logic [2:0]                       group_cnt, result_cnt;
    logic                             group_closed;     // full or flushed: takes no more vertices
    logic                             results_held;     // some results are still to be handed out
    logic [1:0]                       step, lane;
    logic                             start, busy, load, done, out_taken, vtx_taken, last_lane;
    logic [3:0][15:0]                 a_col, b_row;
    logic [3:0][3:0][SUM_W-1:0]       c;
    logic                             unused_row2;

    assign mat_ready_o = (group_cnt == '0) && !busy;
    assign vtx_ready_o = !group_closed;
    assign empty_o     = (group_cnt == '0) && !busy && !results_held;
    assign vtx_taken   = vtx_valid_i && vtx_ready_o;
    assign start       = group_closed && !busy && !results_held;    // the start clears the results

    // One operand step per clock while the engine loads: a matrix column, and one coordinate of all 4 vertices.
    always_comb begin
        for (int i = 0; i < 4; i++) begin
            a_col[i] = mat[{2'(i), step}];
            b_row[i] = (step == 2'd3) ? FOURTH : group[{2'(i), step}];
        end
    end

    always_ff @(posedge clk_i) begin
        if (rst_i) begin
            mat          <= '0;
            group_cnt    <= '0;
            group_closed <= 1'b0;
            step         <= '0;
            result_cnt   <= '0;
        end else begin
            if (mat_valid_i && mat_ready_o && (mat_row_i != 2'd2)) mat[{mat_row_i, mat_col_i}] <= mat_data_i;
            if (vtx_taken) group_cnt <= group_cnt + 1'b1;
            if ((vtx_taken && (group_cnt == 3'd3)) || ((flush_i || mat_valid_i) && (group_cnt != '0))) group_closed <= 1'b1;
            if (start) result_cnt <= group_cnt;
            if (load) begin
                step <= step + 1'b1;
                if (step == 2'd3) begin                 // all loaded: collect the next group
                    group_cnt    <= '0;
                    group_closed <= 1'b0;
                end
            end
        end
    end

    always_ff @(posedge clk_i) begin
        if (vtx_taken) begin
            for (int k = 0; k < 3; k++) group[{group_cnt[1:0], 2'(k)}] <= vtx_i[k];
            group_num[group_cnt[1:0]] <= vtx_num_i;
        end
        if (start) result_num <= group_num;
    end

    tile_engine #(.N(4), .DW(16), .K(4)) u_engine (
        .clk_i(clk_i), .rst_i(rst_i), .start_i(start), .busy_o(busy), .load_o(load),
        .a_col_i(a_col), .b_row_i(b_row), .done_o(done), .c_o(c)
    );

    // The engine holds its results until the next start, so they are read straight from it.
    assign out_valid_o = done || results_held;
    assign out_taken   = out_valid_o && out_ready_i;
    assign last_lane   = ({1'b0, lane} == result_cnt - 1'b1);
    assign out_num_o   = result_num[lane];
    assign out_x_o     = c[0][lane];
    assign out_y_o     = c[1][lane];
    assign out_w_o     = c[3][lane];
    assign unused_row2 = &{1'b0, c[2]};

    always_ff @(posedge clk_i) begin
        if (rst_i) begin
            results_held <= 1'b0;
            lane         <= '0;
        end else begin
            if (done)      results_held <= 1'b1;
            if (out_taken) lane <= lane + 1'b1;
            if (out_taken && last_lane) begin
                results_held <= 1'b0;
                lane         <= '0;
            end
        end
    end

`ifdef FORMAL
    // Proven as part of geometry (formal/geometry.sby), with the matrix engine's results left open.
    logic f_past_valid = 1'b0;
    always_ff @(posedge clk_i) f_past_valid <= 1'b1;

    always_ff @(posedge clk_i) if (f_past_valid) begin
        // The matrix and the vertices never change while the engine loads them.
        if (load) assert (!mat_ready_o && !vtx_ready_o);
        // The engine's results are never cleared before they are handed out.
        if (results_held) assert (!start && !busy);
        // Exactly 4 operand steps per group.
        if (!load || start) assert (step == '0);
        // A group closes when it is full and is never empty when it starts.
        assert (group_cnt <= 3'd4);
        if (group_cnt == 3'd4) assert (group_closed);
        if (group_closed) assert (group_cnt != '0);
        if (busy || results_held) assert ((result_cnt >= 3'd1) && (result_cnt <= 3'd4) && ({1'b0, lane} < result_cnt));
        if (!results_held) assert (lane == '0);
        if ($past(rst_i)) assert (empty_o && mat_ready_o && vtx_ready_o && !out_valid_o);

        cover (start && (group_cnt == 3'd2));
    end
`endif
endmodule
