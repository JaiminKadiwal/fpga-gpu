// vga_timing.sv: steps through every pixel position of a frame and decodes the sync pulses from it.
// Defaults are 640 x 480 at 60 Hz with a 25.175 MHz clock: 800 x 525 clocks per frame.
module vga_timing #(
    parameter int H_ACTIVE = 640,
    parameter int H_FRONT  = 16,
    parameter int H_SYNC   = 96,
    parameter int H_BACK   = 48,
    parameter int V_ACTIVE = 480,
    parameter int V_FRONT  = 10,
    parameter int V_SYNC   = 2,
    parameter int V_BACK   = 33
) (
    input  logic       clk_i,
    input  logic       rst_i,
    output logic [9:0] x_o,
    output logic [9:0] y_o,
    output logic       active_o,        // this position is visible
    output logic       hsync_n_o,
    output logic       vsync_n_o,
    output logic       vblank_start_o   // one clock: the visible part of the frame has just ended
);
    localparam int H_TOTAL = H_ACTIVE + H_FRONT + H_SYNC + H_BACK;
    localparam int V_TOTAL = V_ACTIVE + V_FRONT + V_SYNC + V_BACK;

    always_ff @(posedge clk_i) begin
        if (rst_i) begin
            x_o <= '0;
            y_o <= '0;
        end else if (x_o == 10'(H_TOTAL - 1)) begin
            x_o <= '0;
            y_o <= (y_o == 10'(V_TOTAL - 1)) ? '0 : y_o + 1'b1;
        end else begin
            x_o <= x_o + 1'b1;
        end
    end

    assign active_o  = (x_o < 10'(H_ACTIVE)) && (y_o < 10'(V_ACTIVE));
    assign hsync_n_o = !((x_o >= 10'(H_ACTIVE + H_FRONT)) && (x_o < 10'(H_ACTIVE + H_FRONT + H_SYNC)));
    assign vsync_n_o = !((y_o >= 10'(V_ACTIVE + V_FRONT)) && (y_o < 10'(V_ACTIVE + V_FRONT + V_SYNC)));
    assign vblank_start_o = (x_o == '0) && (y_o == 10'(V_ACTIVE));
endmodule
