// uart_rx.sv: receives bytes, each bit sampled in its middle. A start bit that is over by its middle is noise and is
// ignored; a byte without a stop bit is dropped.
module uart_rx #(
    parameter int CLKS_PER_BIT = 219        // 25.175 MHz / 115,200 baud
) (
    input  logic       clk_i,
    input  logic       rst_i,
    input  logic       rx_i,                // straight from the pin
    output logic       out_valid_o,         // one clock per byte
    output logic [7:0] out_data_o
);
    localparam int CNT_W = $clog2(CLKS_PER_BIT);

    (* ASYNC_REG = "TRUE" *) logic [1:0] sync;
    logic [3:0]       left;                 // samples still to take: start bit, 8 data bits, stop bit; 0 = idle
    logic [CNT_W-1:0] cnt;
    logic             rx, rx_q;

    assign rx = sync[1];

    always_ff @(posedge clk_i) begin
        if (rst_i) begin
            sync        <= '1;
            rx_q        <= 1'b1;
            left        <= '0;
            cnt         <= '0;
            out_valid_o <= 1'b0;
            out_data_o  <= '0;
        end else begin
            sync        <= {sync[0], rx_i};
            rx_q        <= rx;
            out_valid_o <= 1'b0;
            if (left == 4'd0) begin
                cnt <= CNT_W'(CLKS_PER_BIT / 2 - 1);
                if (rx_q && !rx) left <= 4'd10;     // the line falls; staying low after a bad byte is no start
            end else if (cnt != '0) begin
                cnt <= cnt - 1'b1;
            end else begin
                cnt  <= CNT_W'(CLKS_PER_BIT - 1);
                left <= left - 1'b1;
                if ((left == 4'd10) && rx) left <= '0;                          // not a start bit
                if ((left != 4'd10) && (left != 4'd1)) out_data_o <= {rx, out_data_o[7:1]};
                if (left == 4'd1) out_valid_o <= rx;
            end
        end
    end
endmodule
