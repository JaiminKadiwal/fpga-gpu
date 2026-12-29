// tri_assembly.sv: keeps up to 256 finished screen corners and builds triangles from them. A triangle names its corners
// by number; reading them takes 3 clocks. A triangle with a corner that can't be drawn is dropped, except that
// one with last set is sent on without area, so that the rasterizer still swaps the pictures.
module tri_assembly (
    input  logic              clk_i,
    input  logic              rst_i,
    // finished corners
    input  logic              wr_en_i,
    input  logic [7:0]        wr_num_i,
    input  logic              wr_ok_i,
    input  logic [15:0]       wr_x_i,
    input  logic [15:0]       wr_y_i,
    // triangles
    input  logic              corners_done_i,   // every vertex sent so far is stored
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
    typedef enum logic [2:0] {IDLE, READ0, READ1, READ2, OFFER} state_t;

    (* ram_style = "block" *) logic [32:0] corners [0:255];     // {ok, y, x}

    state_t            state;
    logic [2:0][7:0]   num;
    logic [1:0][32:0]  first;           // corners 0 and 1; corner 2 stays in the memory's output register
    logic [32:0]       rd_data;
    logic [7:0]        rd_num;
    logic              rd_en, taken, drawable, finished;

    assign drawable    = first[0][32] && first[1][32] && rd_data[32];
    assign out_valid_o = (state == OFFER) && (drawable || out_last_o);
    assign finished    = (state == OFFER) && !out_valid_o;                  // dropped
    assign tri_ready_o = corners_done_i && ((state == IDLE) || finished);
    assign taken       = tri_valid_i && tri_ready_o;

    always_ff @(posedge clk_i) begin
        if (rst_i) begin
            state <= IDLE;
        end else begin
            case (state)
                READ0:   state <= READ1;
                READ1:   state <= READ2;
                READ2:   state <= OFFER;
                OFFER:   if (finished || out_ready_i) state <= IDLE;
                default: state <= IDLE;
            endcase
            if (taken) state <= READ0;
        end
    end

    always_ff @(posedge clk_i) begin
        if (taken) begin
            num         <= tri_num_i;
            out_color_o <= tri_color_i;
            out_cull_o  <= tri_cull_i;
            out_last_o  <= tri_last_i;
        end
        if (state == READ1) first[0] <= rd_data;
        if (state == READ2) first[1] <= rd_data;
    end

    always_comb begin
        rd_en  = 1'b1;
        rd_num = num[0];
        case (state)
            READ0:   rd_num = num[0];
            READ1:   rd_num = num[1];
            READ2:   rd_num = num[2];
            default: rd_en  = 1'b0;
        endcase
    end

    always_ff @(posedge clk_i) begin
        if (wr_en_i) corners[wr_num_i] <= {wr_ok_i, wr_y_i, wr_x_i};
    end

    always_ff @(posedge clk_i) begin
        if (rd_en) rd_data <= corners[rd_num];
    end

    always_comb begin
        out_x_o = '0;                   // three equal corners: no area
        out_y_o = '0;
        if (drawable) begin
            out_x_o = {rd_data[15:0], first[1][15:0], first[0][15:0]};
            out_y_o = {rd_data[31:16], first[1][31:16], first[0][31:16]};
        end
    end

`ifdef FORMAL
    // Proven as part of geometry (formal/geometry.sby).
    logic f_past_valid = 1'b0;
    always_ff @(posedge clk_i) f_past_valid <= 1'b1;

    always_ff @(posedge clk_i) if (f_past_valid) begin
        // A corner is never written while a triangle is reading.
        if ((state == READ0) || (state == READ1) || (state == READ2)) assert (!wr_en_i);
        // A triangle on offer stays, unchanged, until it is taken.
        if (!$past(rst_i) && $past(out_valid_o && !out_ready_i)) begin
            assert (out_valid_o && (out_x_o == $past(out_x_o)) && (out_y_o == $past(out_y_o)));
            assert ((out_color_o == $past(out_color_o)) && (out_cull_o == $past(out_cull_o)) && (out_last_o == $past(out_last_o)));
        end
        // A triangle taken is read in 3 clocks. If it is the frame's last, it is always offered on the 4th.
        if (!$past(rst_i)) begin
            if ($past(taken))          assert ((state == READ0) && (out_last_o == $past(tri_last_i)));
            if ($past(state == READ0)) assert ((state == READ1) && (out_last_o == $past(out_last_o)));
            if ($past(state == READ1)) assert ((state == READ2) && (out_last_o == $past(out_last_o)));
            if ($past(state == READ2)) assert ((state == OFFER) && (out_last_o == $past(out_last_o)) && (out_valid_o || !out_last_o));
        end
        assert (state <= OFFER);
        if ($past(rst_i)) assert (!out_valid_o && (state == IDLE));

        cover (finished && !$past(rst_i));
        cover (out_valid_o && !drawable);
        cover (wr_en_i && !rst_i);
    end
`endif
endmodule
