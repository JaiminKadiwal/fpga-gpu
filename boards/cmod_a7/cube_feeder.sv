// cube_feeder.sv: stands in for the CPU. Every frame it sends a background triangle and a cube with the next of 256
// stored matrices to the geometry unit, over the same ports the CPU will use.
module cube_feeder #(
    parameter     FILE       = "boards/cmod_a7/cube_matrices.hex",  // from cube_matrices.py
    parameter int FRAME_STEP = 1                                    // matrices to move on per frame
) (
    input  logic              clk_i,
    input  logic              rst_i,
    output logic              mat_valid_o,
    input  logic              mat_ready_i,
    output logic [1:0]        mat_row_o,
    output logic [1:0]        mat_col_o,
    output logic [15:0]       mat_data_o,
    output logic              vtx_valid_o,
    input  logic              vtx_ready_i,
    output logic [7:0]        vtx_num_o,
    output logic [2:0][15:0]  vtx_o,
    output logic              tri_valid_o,
    input  logic              tri_ready_i,
    output logic [2:0][7:0]   tri_num_o,
    output logic [3:0]        tri_color_o,
    output logic              tri_cull_o,
    output logic              tri_last_o
);
    // One frame, in order. The background is corners 8 to 10, the cube 0 to 7.
    typedef enum logic [2:0] {SCREEN_MATRIX, SCREEN_CORNERS, BACKGROUND, CUBE_MATRIX, CUBE_CORNERS, CUBE_TRIANGLES} part_t;

    localparam logic [15:0] ONE = 16'd256;              // 1.0 in Q8.8

    part_t       part, next_part;
    logic [3:0]  item, next_item, last_item;            // position in the part
    logic [7:0]  frame, next_frame;
    logic        taken;
    logic [15:0] matrices [0:4095];
    logic [15:0] cube_entry, screen_entry;

    initial $readmemh(FILE, matrices);

    assign mat_valid_o = (part == SCREEN_MATRIX) || (part == CUBE_MATRIX);
    assign vtx_valid_o = (part == SCREEN_CORNERS) || (part == CUBE_CORNERS);
    assign tri_valid_o = (part == BACKGROUND) || (part == CUBE_TRIANGLES);
    assign taken       = (mat_valid_o && mat_ready_i) || (vtx_valid_o && vtx_ready_i) || (tri_valid_o && tri_ready_i);

    always_comb begin
        last_item = 4'd15;
        case (part)
            SCREEN_CORNERS: last_item = 4'd2;
            BACKGROUND:     last_item = 4'd0;
            CUBE_CORNERS:   last_item = 4'd7;
            CUBE_TRIANGLES: last_item = 4'd11;
            default:        last_item = 4'd15;
        endcase

        next_part  = part;
        next_item  = item;
        next_frame = frame;
        if (taken) next_item = item + 1'b1;
        if (taken && (item == last_item)) begin
            next_item = '0;
            case (part)
                SCREEN_MATRIX:  next_part = SCREEN_CORNERS;
                SCREEN_CORNERS: next_part = BACKGROUND;
                BACKGROUND:     next_part = CUBE_MATRIX;
                CUBE_MATRIX:    next_part = CUBE_CORNERS;
                CUBE_CORNERS:   next_part = CUBE_TRIANGLES;
                default: begin
                    next_part  = SCREEN_MATRIX;
                    next_frame = frame + 8'(FRAME_STEP);
                end
            endcase
        end
    end

    always_ff @(posedge clk_i) begin
        if (rst_i) begin
            part  <= SCREEN_MATRIX;
            item  <= '0;
            frame <= '0;
        end else begin
            part  <= next_part;
            item  <= next_item;
            frame <= next_frame;
        end
    end

    // Read ahead, so that the entry is there in the clock its item is.
    always_ff @(posedge clk_i) cube_entry <= matrices[{next_frame, next_item}];

    // Screen matrix: X = x, Y = y, W = 1 (16 x 1/16).
    always_comb begin
        screen_entry = '0;
        case (item)
            4'd0, 4'd5: screen_entry = 16'd4096;
            4'd15:      screen_entry = 16'd256;
            default:    screen_entry = '0;
        endcase
    end

    assign {mat_row_o, mat_col_o} = item;
    assign mat_data_o = (part == SCREEN_MATRIX) ? screen_entry : cube_entry;

    // Cube corner n is at (+-1, +-1, +-1), plus where bit 0, 1, 2 of n is set. Screen corners: (0, 0), (640, 0), (0, 480).
    always_comb begin
        vtx_num_o = 8'(item);
        for (int k = 0; k < 3; k++) vtx_o[k] = item[k] ? ONE : -ONE;
        if (part == SCREEN_CORNERS) begin
            vtx_num_o = 8'd8 + 8'(item);
            vtx_o     = '0;
            if (item == 4'd1) vtx_o[0] = 16'd640;
            if (item == 4'd2) vtx_o[1] = 16'd480;
        end
    end

    // Two triangles per face, clockwise seen from outside. Corner numbers from right to left: 0, 1, 2.
    always_comb begin
        case (item)
            4'd0:  {tri_num_o, tri_color_o} = {8'd6, 8'd2, 8'd0, 4'd5};   // x = -1, red
            4'd1:  {tri_num_o, tri_color_o} = {8'd4, 8'd6, 8'd0, 4'd5};
            4'd2:  {tri_num_o, tri_color_o} = {8'd7, 8'd5, 8'd1, 4'd8};   // x = 1, green
            4'd3:  {tri_num_o, tri_color_o} = {8'd3, 8'd7, 8'd1, 4'd8};
            4'd4:  {tri_num_o, tri_color_o} = {8'd5, 8'd4, 8'd0, 4'd11};  // y = -1, blue
            4'd5:  {tri_num_o, tri_color_o} = {8'd1, 8'd5, 8'd0, 4'd11};
            4'd6:  {tri_num_o, tri_color_o} = {8'd7, 8'd3, 8'd2, 4'd12};  // y = 1, yellow
            4'd7:  {tri_num_o, tri_color_o} = {8'd6, 8'd7, 8'd2, 4'd12};
            4'd8:  {tri_num_o, tri_color_o} = {8'd3, 8'd1, 8'd0, 4'd13};  // z = -1, cyan
            4'd9:  {tri_num_o, tri_color_o} = {8'd2, 8'd3, 8'd0, 4'd13};
            4'd10: {tri_num_o, tri_color_o} = {8'd7, 8'd6, 8'd4, 4'd14};  // z = 1, magenta
            4'd11: {tri_num_o, tri_color_o} = {8'd5, 8'd7, 8'd4, 4'd14};
            default: {tri_num_o, tri_color_o} = '0;
        endcase
        if (part == BACKGROUND) {tri_num_o, tri_color_o} = {8'd10, 8'd9, 8'd8, 4'd9};      // dark blue
    end
    assign tri_cull_o = 1'b1;
    assign tri_last_o = (part == CUBE_TRIANGLES) && (item == 4'd11);
endmodule
