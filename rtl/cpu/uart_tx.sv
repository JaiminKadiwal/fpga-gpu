// uart_tx.sv: sends one byte: a start bit (0), 8 data bits from bit 0 up, a stop bit (1). The line is 1 when idle.
module uart_tx #(
    parameter int CLKS_PER_BIT = 219        // 25.175 MHz / 115,200 baud
) (
    input  logic       clk_i,
    input  logic       rst_i,
    input  logic       in_valid_i,
    output logic       in_ready_o,          // idle
    input  logic [7:0] in_data_i,
    output logic       tx_o
);
    localparam int CNT_W = $clog2(CLKS_PER_BIT);

    logic [9:0]       bits;                 // bits still to send, the current one at bit 0
    logic [3:0]       left;                 // how many, 0 = idle
    logic [CNT_W-1:0] cnt;

    assign in_ready_o = (left == 4'd0);
    assign tx_o       = bits[0];

    always_ff @(posedge clk_i) begin
        if (rst_i) begin
            bits <= '1;
            left <= '0;
            cnt  <= '0;
        end else if (in_ready_o) begin
            if (in_valid_i) begin
                bits <= {1'b1, in_data_i, 1'b0};
                left <= 4'd10;
                cnt  <= CNT_W'(CLKS_PER_BIT - 1);
            end
        end else if (cnt != '0) begin
            cnt <= cnt - 1'b1;
        end else begin
            bits <= {1'b1, bits[9:1]};
            left <= left - 1'b1;
            cnt  <= CNT_W'(CLKS_PER_BIT - 1);
        end
    end
endmodule
