// cpu_ram.sv: the program and its data, 32-bit words with byte writes. Read data is valid one clock after en_i.
// Starts with the words of FILE; a reset doesn't change it.
module cpu_ram #(
    parameter     FILE  = "",               // one 32-bit hex word per line
    parameter int BYTES = 32768
) (
    input  logic                       clk_i,
    input  logic                       en_i,
    input  logic [3:0]                 wstrb_i,     // bytes to write; 0 = read
    input  logic [$clog2(BYTES)-3:0]   addr_i,      // word number
    input  logic [31:0]                wdata_i,
    output logic [31:0]                rdata_o      // unknown after a write
);
    (* ram_style = "block" *) logic [31:0] mem [0:BYTES/4-1];

    initial if (FILE != "") $readmemh(FILE, mem);

    always_ff @(posedge clk_i) begin
        if (en_i) begin
            for (int b = 0; b < 4; b++) if (wstrb_i[b]) mem[addr_i][8*b +: 8] <= wdata_i[8*b +: 8];
            rdata_o <= mem[addr_i];
        end
    end
endmodule
