// tile_engine_model.sv: stands in for tile_engine in the geometry proof. It keeps the engine's timing contract at N = 4,
// K = 4 (docs/tensor_core.md: load_o for 4 clocks from the start, done_o 12 clocks after it) and leaves the results
// open: any value while busy, held otherwise. test_tile_engine checks the real engine against the same contract.
module tile_engine #(
    parameter int N  = 4,
    parameter int DW = 16,
    parameter int K  = 4
) (
    input  logic                       clk_i,
    input  logic                       rst_i,
    input  logic                       start_i,
    output logic                       busy_o,
    output logic                       load_o,
    input  logic [N-1:0][DW-1:0]       a_col_i,
    input  logic [N-1:0][DW-1:0]       b_row_i,
    output logic                       done_o,
    output logic [N-1:0][N-1:0][33:0]  c_o
);
    (* anyseq *) logic [N*N*34-1:0] any_result;
    logic [3:0] age;                    // clocks since the start, 0 when idle

    assign busy_o = (age != '0);
    assign load_o = busy_o ? (age < 4'd4) : start_i;
    assign done_o = (age == 4'd12);

    always_ff @(posedge clk_i) begin
        if (rst_i)                    age <= '0;
        else if (busy_o)              age <= done_o ? '0 : age + 1'b1;
        else if (start_i)             age <= 4'd1;
        if ((busy_o && !done_o) || start_i) c_o <= any_result;
    end

    always_ff @(posedge clk_i) if (!rst_i) assert (age <= 4'd12);
endmodule
