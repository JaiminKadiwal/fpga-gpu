// persp_divide.sv: screen position of one corner, floor(4096 X / W) and floor(4096 Y / W) in signed Q12.4 pixels, by
// long division, one bit of each per clock. ok_o says the corner can be drawn: W > 0 and both results fit 16 bits.
// 8 W is added to X first, so the division has no signs, and taken off again by inverting the top result bit.
module persp_divide #(
    parameter int IN_W = 34
) (
    input  logic              clk_i,
    input  logic              rst_i,
    input  logic              in_valid_i,
    output logic              in_ready_o,
    input  logic [7:0]        num_i,
    input  logic [IN_W-1:0]   x_i,          // signed, like y_i and w_i, all with the same fraction
    input  logic [IN_W-1:0]   y_i,
    input  logic [IN_W-1:0]   w_i,
    output logic              busy_o,
    output logic              out_valid_o,  // one clock, 17 after the input was taken
    output logic [7:0]        num_o,
    output logic              ok_o,         // x_o and y_o mean nothing when 0
    output logic [15:0]       x_o,
    output logic [15:0]       y_o
);
    localparam int REM_W = IN_W + 3;                    // a remainder is below 16 W

    logic [4:0]       count;                // 16 to 1: dividing, 0: idle or finished
    logic [REM_W:0]   w8, w8_reg;           // 8 W, one bit wider than a remainder
    logic [1:0]       fits;
    logic             accept;

    assign in_ready_o = (count == '0);
    assign accept     = in_valid_i && in_ready_o;
    assign busy_o     = !in_ready_o || out_valid_o;
    assign w8         = {w_i[IN_W-1], w_i, 3'b000};

    always_ff @(posedge clk_i) begin
        if (rst_i) begin
            count       <= '0;
            out_valid_o <= 1'b0;
        end else begin
            out_valid_o <= (count == 5'd1);
            if (accept)            count <= 5'd16;
            else if (count != '0)  count <= count - 1'b1;
        end
    end

    always_ff @(posedge clk_i) begin
        if (accept) begin
            num_o  <= num_i;
            ok_o   <= &fits;
            w8_reg <= w8;
        end
    end

    for (genvar axis = 0; axis < 2; axis++) begin : g_axis      // 0: x, 1: y
        logic [REM_W:0]   value, sum, over, diff;
        logic [REM_W-1:0] rem;
        logic [REM_W-2:0] kept;
        logic [15:0]      quot;

        assign value = (axis == 0) ? {{4{x_i[IN_W-1]}}, x_i} : {{4{y_i[IN_W-1]}}, y_i};
        assign sum   = value + w8;
        assign over  = value - w8;
        // -8 W <= X < 8 W. No X passes when W <= 0, so this checks the sign of W too.
        assign fits[axis] = !sum[REM_W] && over[REM_W];

        assign diff = {1'b0, rem} - w8_reg;
        assign kept = diff[REM_W] ? rem[REM_W-2:0] : diff[REM_W-2:0];     // subtract if it fits

        always_ff @(posedge clk_i) begin
            if (accept) begin
                rem  <= sum[REM_W-1:0];
            end else if (count != '0) begin
                rem  <= {kept, 1'b0};
                quot <= {quot[14:0], !diff[REM_W]};
            end
        end
    end

    assign x_o = {!g_axis[0].quot[15], g_axis[0].quot[14:0]};
    assign y_o = {!g_axis[1].quot[15], g_axis[1].quot[14:0]};

`ifdef FORMAL
    // Every result against its definition, for every input at the width the proof runs at (formal/persp_divide.sby).
    logic f_past_valid = 1'b0;
    always_ff @(posedge clk_i) f_past_valid <= 1'b1;
    initial assume (rst_i);

    logic signed [IN_W-1:0]  f_in [0:2];                // X, Y, W as they were taken
    logic signed [IN_W+20:0] f_x, f_y, f_w, f_qx, f_qy;
    always_ff @(posedge clk_i) if (accept) begin
        f_in[0] <= x_i;
        f_in[1] <= y_i;
        f_in[2] <= w_i;
    end
    always_comb begin
        f_x  = f_in[0];
        f_y  = f_in[1];
        f_w  = f_in[2];
        f_qx = $signed(x_o);
        f_qy = $signed(y_o);
    end

    always_ff @(posedge clk_i) if (f_past_valid) begin
        assert (count <= 5'd16);
        if (out_valid_o) assert (count == '0);
        if ($past(rst_i)) assert (in_ready_o && !out_valid_o && !busy_o);
        if (out_valid_o) begin
            assert (ok_o == ((f_w > 0) && (f_x >= -8 * f_w) && (f_x < 8 * f_w) && (f_y >= -8 * f_w) && (f_y < 8 * f_w)));
            if (ok_o) begin                             // q = floor(4096 X / W): q W <= 4096 X < (q + 1) W
                assert ((f_qx * f_w <= 4096 * f_x) && (4096 * f_x < f_qx * f_w + f_w));
                assert ((f_qy * f_w <= 4096 * f_y) && (4096 * f_y < f_qy * f_w + f_w));
            end
        end
        cover (out_valid_o && ok_o && (f_w > 1) && (f_x < 0) && (f_y > f_w));
    end
`endif
endmodule
