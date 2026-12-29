// buttons.sv: brings push buttons into the clock domain and removes their bounce: all are read together every PERIOD
// clocks, and a level counts once two reads in a row agree.
module buttons #(
    parameter int N      = 2,               // 1 to 8
    parameter int PERIOD = 125_875          // 5 ms at 25.175 MHz
) (
    input  logic         clk_i,
    input  logic         rst_i,
    input  logic [N-1:0] btn_i,             // straight from the pins, 1 while pressed
    output logic [7:0]   buttons_o          // buttons that don't exist are 0
);
    localparam int CNT_W = $clog2(PERIOD);

    (* ASYNC_REG = "TRUE" *) logic [N-1:0] sync0, sync1;
    logic [N-1:0]     last, level;
    logic [CNT_W-1:0] cnt;

    always_ff @(posedge clk_i) begin
        if (rst_i) begin
            sync0 <= '0;
            sync1 <= '0;
            last  <= '0;
            level <= '0;
            cnt   <= '0;
        end else begin
            sync0 <= btn_i;
            sync1 <= sync0;
            cnt   <= cnt + 1'b1;
            if (cnt == CNT_W'(PERIOD - 1)) begin
                cnt   <= '0;
                last  <= sync1;
                level <= (sync1 & last) | (level & (sync1 | last));     // both 1: 1, both 0: 0, else hold
            end
        end
    end
    assign buttons_o = 8'(level);
endmodule
