// scanout.sv: fetches the color of the current position and drives the VGA pins. The memory takes one
// clock and the output register one more, so color and sync reach the pins 2 clocks after vga_timing.
// Every framebuffer pixel covers 2 x 2 screen pixels.
module scanout #(
    parameter int FB_WIDTH = 320
) (
    input  logic        clk_i,
    input  logic        rst_i,
    input  logic        pattern_i,      // show the test pattern instead of the framebuffer
    /* verilator lint_off UNUSEDSIGNAL */   // bit 0 only picks a screen pixel inside the 2 x 2 square
    input  logic [9:0]  x_i,
    input  logic [9:0]  y_i,
    /* verilator lint_on UNUSEDSIGNAL */
    input  logic        active_i,
    input  logic        hsync_n_i,
    input  logic        vsync_n_i,
    output logic        rd_en_o,
    output logic [16:0] rd_addr_o,
    input  logic [3:0]  rd_data_i,      // answers rd_addr_o one clock later
    input  logic [3:0]  pattern_idx_i,  // also one clock after the position
    output logic [3:0]  idx_o,          // to the palette, which answers in the same clock
    input  logic [11:0] rgb_i,
    output logic [11:0] vga_rgb_o,
    output logic        vga_hsync_n_o,
    output logic        vga_vsync_n_o
);
    logic active_q, hsync_n_q, vsync_n_q, pattern_q;   // travel with the memory read

    assign rd_en_o   = active_i;
    assign rd_addr_o = 17'(y_i[9:1]) * 17'(FB_WIDTH) + 17'(x_i[9:1]);
    assign idx_o     = pattern_q ? pattern_idx_i : rd_data_i;

    always_ff @(posedge clk_i) begin
        if (rst_i) begin
            active_q      <= 1'b0;
            hsync_n_q     <= 1'b1;
            vsync_n_q     <= 1'b1;
            pattern_q     <= 1'b0;
            vga_rgb_o     <= '0;
            vga_hsync_n_o <= 1'b1;
            vga_vsync_n_o <= 1'b1;
        end else begin
            active_q      <= active_i;
            hsync_n_q     <= hsync_n_i;
            vsync_n_q     <= vsync_n_i;
            pattern_q     <= pattern_i;
            vga_rgb_o     <= active_q ? rgb_i : '0;    // the monitor needs black outside the picture
            vga_hsync_n_o <= hsync_n_q;
            vga_vsync_n_o <= vsync_n_q;
        end
    end
endmodule
