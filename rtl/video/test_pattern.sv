// test_pattern.sv: a picture made from the position alone, to check timing, pins and colors without the
// framebuffer. 8 x 2 blocks show color numbers 0 to 15, with a 1-pixel border in color 15.
module test_pattern #(
    parameter int H_ACTIVE = 640,
    parameter int V_ACTIVE = 480
) (
    input  logic       clk_i,
    input  logic [9:0] x_i,
    input  logic [9:0] y_i,
    output logic [3:0] idx_o            // one clock later, like the framebuffer
);
    logic [2:0] col;
    logic       border;

    always_comb begin
        col = '0;
        for (int i = 1; i < 8; i++)
            if (x_i >= 10'(i * (H_ACTIVE / 8))) col = 3'(i);
    end

    assign border = (x_i == '0) || (x_i == 10'(H_ACTIVE - 1)) || (y_i == '0) || (y_i == 10'(V_ACTIVE - 1));

    always_ff @(posedge clk_i)
        idx_o <= border ? 4'd15 : {(y_i >= 10'(V_ACTIVE / 2)), col};
endmodule
