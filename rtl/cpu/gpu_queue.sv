// gpu_queue.sv: holds the CPU's matrix entries, vertices and triangles in block RAM and hands them to the geometry
// unit one at a time, in the order they were written. DEPTH must be a power of 2.
module gpu_queue #(
    parameter int DEPTH = 1024
) (
    input  logic              clk_i,
    input  logic              rst_i,
    // CPU
    input  logic              in_valid_i,
    output logic              in_ready_o,
    input  logic [4:0]        in_reg_i,         // word number in the map: 0 to 15 matrix, 16 xy, 17 z, 18 triangle
    input  logic [31:0]       in_data_i,
    // geometry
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
    localparam int PTR_W = $clog2(DEPTH) + 1;   // one bit more than an address: tells full from empty

    typedef enum logic [1:0] {MATRIX, VERTEX_XY, VERTEX_Z, TRIANGLE} kind_t;

    (* ram_style = "block" *) logic [33:0] mem [0:DEPTH-1];

    logic [PTR_W-1:0] wr_ptr, rd_ptr, next_rd_ptr;
    logic             push, pop, head_valid;
    logic [33:0]      in_word, head;
    kind_t            in_kind, kind;
    logic [31:0]      data, xy;

    always_comb begin
        case (in_reg_i)
            cpu_pkg::REG_VERTEX_XY: in_kind = VERTEX_XY;
            cpu_pkg::REG_VERTEX_Z:  in_kind = VERTEX_Z;
            cpu_pkg::REG_TRIANGLE:  in_kind = TRIANGLE;
            default:                in_kind = MATRIX;       // 0 to 15; cpu_bus lets nothing else through
        endcase
    end
    assign in_word = (in_kind == MATRIX) ? {in_kind, 12'd0, in_reg_i[3:0], in_data_i[15:0]} : {in_kind, in_data_i};

    assign in_ready_o  = (wr_ptr - rd_ptr) != PTR_W'(DEPTH);
    assign push        = in_valid_i && in_ready_o;
    assign next_rd_ptr = rd_ptr + PTR_W'(pop);

    // The oldest word is read ahead into head. A word written in this clock can be read in the next one.
    always_ff @(posedge clk_i) begin
        if (push) mem[wr_ptr[PTR_W-2:0]] <= in_word;
        head <= mem[next_rd_ptr[PTR_W-2:0]];
    end

    always_ff @(posedge clk_i) begin
        if (rst_i) begin
            wr_ptr     <= '0;
            rd_ptr     <= '0;
            head_valid <= 1'b0;
        end else begin
            wr_ptr     <= wr_ptr + PTR_W'(push);
            rd_ptr     <= next_rd_ptr;
            head_valid <= (next_rd_ptr != wr_ptr);
        end
    end

    assign kind = kind_t'(head[33:32]);
    assign data = head[31:0];

    assign mat_valid_o = head_valid && (kind == MATRIX);
    assign vtx_valid_o = head_valid && (kind == VERTEX_Z);
    assign tri_valid_o = head_valid && (kind == TRIANGLE);
    assign pop = (mat_valid_o && mat_ready_i) || (vtx_valid_o && vtx_ready_i) || (tri_valid_o && tri_ready_i)
              || (head_valid && (kind == VERTEX_XY));

    always_ff @(posedge clk_i) begin
        if (rst_i) xy <= '0;
        else if (head_valid && (kind == VERTEX_XY)) xy <= data;
    end

    assign {mat_row_o, mat_col_o, mat_data_o} = data[19:0];
    assign vtx_num_o = data[23:16];
    assign vtx_o     = {data[15:0], xy};
    assign tri_num_o = data[23:0];
    assign {tri_last_o, tri_cull_o, tri_color_o} = data[29:24];

`ifdef FORMAL
    // Follow one write, the one that finds the write pointer at f_ptr, from the CPU to the output.
    (* anyconst *) logic [PTR_W-1:0] f_ptr;
    logic [33:0] f_word;
    logic        f_past = 1'b0;
    logic        f_inside;
    assign f_inside = (f_ptr - rd_ptr) < (wr_ptr - rd_ptr);     // written and not handed over yet
    always_ff @(posedge clk_i) begin
        f_past <= 1'b1;
        if (push && (wr_ptr == f_ptr)) f_word <= in_word;
    end
    initial assume (rst_i);

    always_ff @(posedge clk_i) if (f_past) begin
        assert ((wr_ptr - rd_ptr) <= PTR_W'(DEPTH));
        if (head_valid) assert (wr_ptr != rd_ptr);              // never hands over a word that isn't there
        if (f_inside) assert (mem[f_ptr[PTR_W-2:0]] == f_word); // not overwritten while it waits
        if (head_valid && (rd_ptr == f_ptr)) assert (head == f_word);   // comes out unchanged, in its turn
        if ($past(head_valid && !pop && !rst_i)) assert (head_valid && $stable(head));     // an offer is held
        if (!$past(rst_i) && $past(wr_ptr != rd_ptr) && $past(!pop)) assert (head_valid);  // nothing gets stuck
        assert (2'(mat_valid_o) + 2'(vtx_valid_o) + 2'(tri_valid_o) <= 2'd1);
        cover (!in_ready_o);
        cover (wr_ptr == PTR_W'(DEPTH + 1) && (wr_ptr == rd_ptr));
    end
`endif
endmodule
