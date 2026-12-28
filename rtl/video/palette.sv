// palette.sv: turns a 4-bit color number into a 12-bit color {r, g, b}, 4 bits each. Reset loads 16
// default colors. They use only the levels 0, 5, 10 and 15, so the top 2 bits of a channel show them too.
module palette (
    input  logic        clk_i,
    input  logic        rst_i,
    input  logic        wr_en_i,
    input  logic [3:0]  wr_idx_i,
    input  logic [11:0] wr_rgb_i,
    input  logic [3:0]  idx_i,
    output logic [11:0] rgb_o           // same clock as idx_i
);
    // Flat, 12 bits per color: Icarus crashes on a two-dimensional packed constant.
    localparam logic [16*12-1:0] DEFAULTS = {
        12'hFFF, 12'hF0F, 12'h0FF, 12'hFF0,   // 15 white, 14 magenta, 13 cyan, 12 yellow
        12'h00F, 12'h00A, 12'h005, 12'h0F0,   // 11 to 9 blue, 8 to 6 green, 5 to 3 red: bright to dark
        12'h0A0, 12'h050, 12'hF00, 12'hA00,
        12'h500, 12'hAAA, 12'h555, 12'h000    // 2 light gray, 1 dark gray, 0 black
    };

    logic [11:0] colors [0:15];

    always_ff @(posedge clk_i) begin
        if (rst_i) begin
            for (int i = 0; i < 16; i++) colors[i] <= DEFAULTS[12*i +: 12];
        end else if (wr_en_i) begin
            colors[wr_idx_i] <= wr_rgb_i;
        end
    end

    assign rgb_o = colors[idx_i];
endmodule
