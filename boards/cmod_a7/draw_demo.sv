// draw_demo.sv: stands in for the rasterizer until there is one. Draws a full picture per frame, a box
// bouncing over a checkerboard with a border, and swaps it in with the four-step handshake.
module draw_demo #(
    parameter int WIDTH  = 320,
    parameter int HEIGHT = 240,
    parameter int BOX    = 40
) (
    input  logic        clk_i,
    input  logic        rst_i,
    output logic        wr_en_o,
    output logic [16:0] wr_addr_o,
    output logic [3:0]  wr_data_o,
    output logic        swap_req_o,
    input  logic        swap_ack_i
);
    typedef enum logic [1:0] {
        DRAW,       // one pixel per clock, left to right, top to bottom
        REQUEST,    // picture finished, waiting for the swap
        RELEASE     // swapped, waiting for swap_ack_i to drop
    } state_t;

    state_t     state;
    logic [8:0] x, y;                   // pixel being drawn
    logic [8:0] box_x, box_y;           // top left corner of the box
    logic       left, up;               // direction of the box
    logic       in_box, border, last;

    assign last   = (x == 9'(WIDTH - 1)) && (y == 9'(HEIGHT - 1));
    assign border = (x == '0) || (x == 9'(WIDTH - 1)) || (y == '0) || (y == 9'(HEIGHT - 1));
    assign in_box = (x >= box_x) && (x < box_x + 9'(BOX)) && (y >= box_y) && (y < box_y + 9'(BOX));

    assign wr_en_o    = (state == DRAW);
    assign swap_req_o = (state == REQUEST);
    assign wr_data_o  = in_box ? 4'd5 : border ? 4'd15 : (x[4] ^ y[4]) ? 4'd9 : 4'd0;

    always_ff @(posedge clk_i) begin
        if (rst_i) begin
            state     <= DRAW;
            x         <= '0;
            y         <= '0;
            wr_addr_o <= '0;
            box_x     <= '0;
            box_y     <= '0;
            left      <= 1'b0;
            up        <= 1'b0;
        end else begin
            case (state)
                DRAW: begin
                    wr_addr_o <= last ? '0 : wr_addr_o + 1'b1;
                    if (x == 9'(WIDTH - 1)) begin
                        x <= '0;
                        y <= last ? '0 : y + 1'b1;
                    end else begin
                        x <= x + 1'b1;
                    end
                    if (last) state <= REQUEST;
                end
                REQUEST: if (swap_ack_i) begin
                    state <= RELEASE;
                    // one pixel per frame, turning around at the edges
                    if (left ? (box_x == '0) : (box_x == 9'(WIDTH - BOX))) begin
                        left  <= !left;
                        box_x <= left ? box_x + 1'b1 : box_x - 1'b1;
                    end else begin
                        box_x <= left ? box_x - 1'b1 : box_x + 1'b1;
                    end
                    if (up ? (box_y == '0) : (box_y == 9'(HEIGHT - BOX))) begin
                        up    <= !up;
                        box_y <= up ? box_y + 1'b1 : box_y - 1'b1;
                    end else begin
                        box_y <= up ? box_y - 1'b1 : box_y + 1'b1;
                    end
                end
                RELEASE: if (!swap_ack_i) state <= DRAW;
                default: state <= DRAW;
            endcase
        end
    end
endmodule
