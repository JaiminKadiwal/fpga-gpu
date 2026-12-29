// cpu_pkg.sv: the register map of the CPU system (docs/cpu.md). fw/lib/regs.h has the same addresses for C.
package cpu_pkg;
    // Each block uses only its own part of the map.
    // verilator lint_off UNUSEDPARAM
    // Queue to the geometry unit: matrix entries 0 to 15, then these word numbers.
    localparam logic [31:0] QUEUE_BASE    = 32'h1000_0000;
    localparam logic [4:0]  REG_VERTEX_XY = 5'd16;
    localparam logic [4:0]  REG_VERTEX_Z  = 5'd17;
    localparam logic [4:0]  REG_TRIANGLE  = 5'd18;      // the last one

    localparam logic [31:0] PALETTE_BASE  = 32'h2000_0000;  // 16 words

    localparam logic [31:0] SYS_BASE      = 32'h3000_0000;  // 4 words
    localparam logic [1:0]  REG_SWAPS     = 2'd0;
    localparam logic [1:0]  REG_REFRESHES = 2'd1;
    localparam logic [1:0]  REG_BUTTONS   = 2'd2;
    localparam logic [1:0]  REG_ERROR     = 2'd3;

    localparam logic [31:0] UART_BASE     = 32'h4000_0000;  // 1 word
    // verilator lint_on UNUSEDPARAM
endpackage
