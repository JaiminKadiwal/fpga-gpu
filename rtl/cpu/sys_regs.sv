// sys_regs.sv: the registers that count and report: SWAPS, REFRESHES, BUTTONS, ERROR (docs/cpu.md).
module sys_regs (
    input  logic        clk_i,
    input  logic        rst_i,
    input  logic [1:0]  reg_i,              // which one to show
    output logic [31:0] rdata_o,            // same clock
    input  logic        bad_i,              // a bad access: set ERROR
    input  logic        error_clear_i,
    input  logic        swap_ack_i,         // rises once per picture
    input  logic        vblank_start_i,     // one clock per refresh
    input  logic [7:0]  buttons_i
);
    logic [31:0] swaps, refreshes;
    logic        error, swap_ack_q;

    always_ff @(posedge clk_i) begin
        if (rst_i) begin
            swaps      <= '0;
            refreshes  <= '0;
            error      <= 1'b0;
            swap_ack_q <= 1'b0;
        end else begin
            swap_ack_q <= swap_ack_i;
            if (swap_ack_i && !swap_ack_q) swaps <= swaps + 1'b1;
            if (vblank_start_i) refreshes <= refreshes + 1'b1;
            if (bad_i) error <= 1'b1;
            else if (error_clear_i) error <= 1'b0;
        end
    end

    always_comb begin
        case (reg_i)
            cpu_pkg::REG_SWAPS:     rdata_o = swaps;
            cpu_pkg::REG_REFRESHES: rdata_o = refreshes;
            cpu_pkg::REG_BUTTONS:   rdata_o = 32'(buttons_i);
            default:                rdata_o = 32'(error);        // REG_ERROR
        endcase
    end
endmodule
