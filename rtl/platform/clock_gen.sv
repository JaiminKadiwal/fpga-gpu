// clock_gen.sv: 25.175 MHz pixel clock from the board's 12 MHz, and a reset that lasts until it is stable.
// Xilinx 7-series only (MMCM), so it is not in files.f: Vivado builds it, the simulators don't.
module clock_gen (
    input  logic clk12_i,
    output logic clk_o,
    output logic rst_o        // synchronous to clk_o, high until the MMCM has locked
);
    logic clk_mmcm, clk_fb, locked;

    // VCO = 12 x 50.875 = 610.5 MHz (allowed: 600 to 1200), / 24.25 = 25.175 MHz.
    MMCME2_BASE #(
        .CLKIN1_PERIOD(83.333),
        .CLKFBOUT_MULT_F(50.875),
        .CLKOUT0_DIVIDE_F(24.250)
    ) u_mmcm (
        .CLKIN1(clk12_i), .CLKFBIN(clk_fb), .CLKFBOUT(clk_fb), .CLKFBOUTB(),
        .CLKOUT0(clk_mmcm), .CLKOUT0B(), .CLKOUT1(), .CLKOUT1B(), .CLKOUT2(), .CLKOUT2B(),
        .CLKOUT3(), .CLKOUT3B(), .CLKOUT4(), .CLKOUT5(), .CLKOUT6(),
        .LOCKED(locked), .PWRDWN(1'b0), .RST(1'b0)
    );

    BUFG u_bufg (.I(clk_mmcm), .O(clk_o));

    // LOCKED is asynchronous: two flip-flops, starting in reset.
    (* ASYNC_REG = "TRUE" *) logic [1:0] sync = 2'b11;
    always_ff @(posedge clk_o) sync <= {sync[0], !locked};
    assign rst_o = sync[1];
endmodule
