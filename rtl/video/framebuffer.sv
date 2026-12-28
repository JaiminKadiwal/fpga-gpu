// framebuffer.sv: two pictures of 4-bit color numbers in one block RAM. front_i names the picture on
// screen: reads come from it, writes go to the other one, so the two ports never touch the same word.
// Address = y * WIDTH + x. Read data is valid one clock after rd_en_i. The memory has no reset.
module framebuffer #(
    parameter int WIDTH  = 320,
    parameter int HEIGHT = 240
) (
    input  logic        clk_i,
    input  logic        front_i,
    input  logic        wr_en_i,
    input  logic [16:0] wr_addr_i,      // past the end of the picture: ignored
    input  logic [3:0]  wr_data_i,
    input  logic        rd_en_i,
    input  logic [16:0] rd_addr_i,
    output logic [3:0]  rd_data_o
);
    localparam int PIXELS = WIDTH * HEIGHT;
    localparam int ADDR_W = $clog2(2 * PIXELS);

    (* ram_style = "block" *) logic [3:0] mem [0:2*PIXELS-1];

    logic [ADDR_W-1:0] wr_word, rd_word;
    assign wr_word = ADDR_W'(wr_addr_i) + (front_i ? '0 : ADDR_W'(PIXELS));
    assign rd_word = ADDR_W'(rd_addr_i) + (front_i ? ADDR_W'(PIXELS) : '0);

    always_ff @(posedge clk_i) begin
        if (wr_en_i && (wr_addr_i < 17'(PIXELS))) mem[wr_word] <= wr_data_i;
    end

    always_ff @(posedge clk_i) begin
        if (rd_en_i) rd_data_o <= mem[rd_word];
    end
endmodule
