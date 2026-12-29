// rasterizer.sv: triangles in, pixel writes to the back picture out. A box of P pixels takes 5 + P clocks, a
// skipped triangle 3. After a triangle with last_i set, it swaps the pictures and takes nothing until that is over.
module rasterizer #(
    parameter int FB_W = 320,
    parameter int FB_H = 240
) (
    input  logic              clk_i,
    input  logic              rst_i,
    // triangle
    input  logic              in_valid_i,
    output logic              in_ready_o,
    input  logic [2:0][15:0]  x_i,          // corners, signed Q12.4 pixels
    input  logic [2:0][15:0]  y_i,
    input  logic [3:0]        color_i,
    input  logic              cull_i,       // skip if seen from behind
    input  logic              last_i,       // final triangle of the frame
    // framebuffer
    output logic              wr_en_o,
    output logic [16:0]       wr_addr_o,
    output logic [3:0]        wr_data_o,
    // swap_ctrl
    output logic              swap_req_o,
    input  logic              swap_ack_i
);
    typedef enum logic [2:0] {
        IDLE,       // waiting for a triangle
        AREA,       // area and box
        EDGES,      // skip, or one edge per clock
        DRAW,       // one pixel per clock
        REQUEST,    // frame finished, waiting for the swap
        RELEASE     // swapped, waiting for swap_ack_i to drop
    } state_t;

    state_t             state, after;
    logic [1:0]         edge_idx;
    logic               last_tri, accept, skip, pixel_in, last_pixel;
    logic [8:0]         first_x, last_x, first_y, last_y;
    logic signed [32:0] edge_value;
    logic signed [20:0] step_x, step_y;

    assign in_ready_o = (state == IDLE);
    assign swap_req_o = (state == REQUEST);
    assign wr_en_o    = (state == DRAW) && pixel_in;
    assign accept     = in_valid_i && in_ready_o;

    always_comb begin
        after = IDLE;
        if (last_tri) after = REQUEST;
    end

    always_ff @(posedge clk_i) begin
        if (rst_i) begin
            state     <= IDLE;
            edge_idx  <= '0;
            last_tri  <= 1'b0;
            wr_data_o <= '0;
        end else begin
            case (state)
                IDLE: if (accept) begin
                    state     <= AREA;
                    edge_idx  <= '0;
                    last_tri  <= last_i;
                    wr_data_o <= color_i;
                end
                AREA: state <= EDGES;
                EDGES: begin
                    if (edge_idx != 2'd2) edge_idx <= edge_idx + 1'b1;
                    if (skip)                  state <= after;
                    else if (edge_idx == 2'd2) state <= DRAW;
                end
                DRAW:    if (last_pixel)  state <= after;
                REQUEST: if (swap_ack_i)  state <= RELEASE;
                RELEASE: if (!swap_ack_i) state <= IDLE;
                default: state <= IDLE;
            endcase
        end
    end

    tri_setup #(.FB_W(FB_W), .FB_H(FB_H)) u_setup (
        .clk_i(clk_i), .load_i(accept), .area_i(state == AREA), .edge_idx_i(edge_idx),
        .x_i(x_i), .y_i(y_i), .cull_i(cull_i), .skip_o(skip),
        .first_x_o(first_x), .last_x_o(last_x), .first_y_o(first_y), .last_y_o(last_y),
        .edge_o(edge_value), .step_x_o(step_x), .step_y_o(step_y)
    );

    pixel_walker #(.FB_W(FB_W)) u_walker (
        .clk_i(clk_i), .edge_we_i(state == EDGES), .edge_idx_i(edge_idx),
        .edge_i(edge_value), .step_x_i(step_x), .step_y_i(step_y),
        .first_x_i(first_x), .last_x_i(last_x), .first_y_i(first_y), .last_y_i(last_y),
        .walk_i(state == DRAW), .inside_o(pixel_in), .last_o(last_pixel), .addr_o(wr_addr_o)
    );

`ifdef FORMAL
    logic f_past_valid = 1'b0;
    always_ff @(posedge clk_i) f_past_valid <= 1'b1;
    initial assume (rst_i);

    always_ff @(posedge clk_i) if (f_past_valid) begin
        // The other side of the handshake: ack rises only on a request and drops only after it is lowered.
        if ($past(rst_i))                               assume (!swap_ack_i);
        else if (!$past(swap_req_o) && !$past(swap_ack_i)) assume (!swap_ack_i);
        else if ($past(swap_req_o) && $past(swap_ack_i))   assume (swap_ack_i);

        // Never write outside the picture.
        if (wr_en_o) assert (wr_addr_o < 17'(FB_W * FB_H));
        // Never write, or take a triangle, from the request until the acknowledge has dropped.
        if (swap_req_o || swap_ack_i) assert (!wr_en_o && !in_ready_o);
        // The request is held until it is acknowledged, and dropped after.
        if (!$past(rst_i) && $past(swap_req_o)) assert (swap_req_o == !$past(swap_ack_i));

        // Reset returns to waiting from any state.
        if ($past(rst_i)) assert (in_ready_o && !swap_req_o && !wr_en_o);

        // Needed by the induction: the box is real while drawing, and an acknowledge only comes in a swap.
        if ((state == EDGES) && !skip || (state == DRAW)) begin
            assert ((first_x <= last_x) && (last_x < 9'(FB_W)));
            assert ((first_y <= last_y) && (last_y < 9'(FB_H)));
        end
        assert (edge_idx <= 2'd2);
        if (swap_ack_i) assert ((state == REQUEST) || (state == RELEASE));

        cover (wr_en_o && (wr_addr_o == 17'(FB_W * FB_H - 1)));
        cover ((state == IDLE) && $past((state == RELEASE) && !rst_i));
    end
`endif
endmodule
