// pixel_walker.sv: visits every pixel of the box, left to right and top to bottom, one per clock. The three edge
// values follow by adding a step, so nothing is multiplied here. A pixel is inside when none is negative.
module pixel_walker #(
    parameter int FB_W = 320
) (
    input  logic               clk_i,
    input  logic               edge_we_i,       // store edge edge_idx_i; edge 0 also moves to the first pixel
    input  logic [1:0]         edge_idx_i,
    input  logic signed [32:0] edge_i,
    input  logic signed [20:0] step_x_i,
    input  logic signed [20:0] step_y_i,
    input  logic [8:0]         first_x_i,       // box, held while walking
    input  logic [8:0]         last_x_i,
    input  logic [8:0]         first_y_i,
    input  logic [8:0]         last_y_i,
    input  logic               walk_i,          // test this pixel and move on
    output logic               inside_o,
    output logic               last_o,          // this is the last pixel of the box
    output logic [16:0]        addr_o           // y * FB_W + x
);
    logic [8:0]         x, y;
    logic [16:0]        row_addr;               // address of the first pixel in this row
    logic signed [32:0] value  [0:2];           // edge values at this pixel
    logic signed [32:0] row    [0:2];           // edge values at the first pixel in this row
    logic signed [20:0] step_x [0:2];
    logic signed [20:0] step_y [0:2];
    logic [16:0]        first_addr;
    logic               row_end;

    assign first_addr = 17'(first_y_i) * 17'(FB_W) + 17'(first_x_i);
    assign row_end    = (x == last_x_i);
    assign last_o     = row_end && (y == last_y_i);
    assign inside_o   = !value[0][32] && !value[1][32] && !value[2][32];

    always_ff @(posedge clk_i) begin
        if (edge_we_i && (edge_idx_i == 2'd0)) begin
            x        <= first_x_i;
            y        <= first_y_i;
            addr_o   <= first_addr;
            row_addr <= first_addr;
        end else if (walk_i) begin
            if (row_end) begin
                x        <= first_x_i;
                y        <= y + 1'b1;
                addr_o   <= row_addr + 17'(FB_W);
                row_addr <= row_addr + 17'(FB_W);
            end else begin
                x      <= x + 1'b1;
                addr_o <= addr_o + 1'b1;
            end
        end
    end

    always_ff @(posedge clk_i) begin
        for (int i = 0; i < 3; i++) begin
            if (edge_we_i && (edge_idx_i == 2'(i))) begin
                value[i]  <= edge_i;
                row[i]    <= edge_i;
                step_x[i] <= step_x_i;
                step_y[i] <= step_y_i;
            end else if (walk_i) begin
                if (row_end) begin
                    value[i] <= row[i] + 33'(step_y[i]);
                    row[i]   <= row[i] + 33'(step_y[i]);
                end else begin
                    value[i] <= value[i] + 33'(step_x[i]);
                end
            end
        end
    end

`ifdef FORMAL
    // While walking, the position stays in the box and the address belongs to it.
    logic f_past_valid = 1'b0;      // the state before the first clock is arbitrary
    always_ff @(posedge clk_i) begin
        f_past_valid <= 1'b1;
        if (f_past_valid && walk_i) begin
            assert ((x >= first_x_i) && (x <= last_x_i));
            assert ((y >= first_y_i) && (y <= last_y_i));
            assert (row_addr == 17'(y) * 17'(FB_W) + 17'(first_x_i));
            assert (addr_o == row_addr + 17'(x) - 17'(first_x_i));
        end
    end
`endif
endmodule
