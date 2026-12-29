// cpu_bus.sv: finds the block an address belongs to and answers the core. Every access is accepted on exactly one clock
// edge; ready follows one clock later with the read data. Only a full queue or a full UART send FIFO makes an access wait.
// Register map and clock table: docs/cpu.md.
module cpu_bus #(
    parameter int RAM_BYTES = 32768
) (
    input  logic        clk_i,
    input  logic        rst_i,
    // core
    input  logic        mem_valid_i,        // held with address, strobes and data until mem_ready_o
    output logic        mem_ready_o,
    input  logic [31:0] mem_addr_i,         // word address, bits 1:0 are 0
    input  logic [3:0]  mem_wstrb_i,        // bytes to write; 0 = read
    output logic [31:0] mem_rdata_o,
    // blocks; *_en_o are high for the accept clock only
    output logic        ram_en_o,
    input  logic [31:0] ram_rdata_i,        // one clock after ram_en_o
    output logic        queue_valid_o,
    input  logic        queue_ready_i,
    output logic        pal_en_o,
    output logic        error_clear_o,
    input  logic [31:0] regs_rdata_i,       // the register at mem_addr_i[3:2], same clock
    output logic        tx_valid_o,
    input  logic        tx_ready_i,
    output logic        rx_ready_o,
    input  logic        rx_valid_i,
    input  logic [7:0]  rx_data_i,
    output logic        bad_o               // the access accepted in this clock does nothing
);
    typedef enum logic [2:0] {RAM, QUEUE, PALETTE, READ_REG, CLEAR_ERROR, SEND, RECEIVE, BAD} target_t;

    target_t     target;
    logic        read, write_word, active, accept, from_ram;
    logic [31:0] data;

    assign read       = (mem_wstrb_i == 4'b0000);
    assign write_word = (mem_wstrb_i == 4'b1111);

    always_comb begin
        target = BAD;
        if (mem_addr_i < 32'(RAM_BYTES)) begin
            target = RAM;
        end else if ((mem_addr_i[31:7] == cpu_pkg::QUEUE_BASE[31:7]) && (mem_addr_i[6:2] <= cpu_pkg::REG_TRIANGLE)) begin
            if (write_word) target = QUEUE;
        end else if (mem_addr_i[31:6] == cpu_pkg::PALETTE_BASE[31:6]) begin
            if (write_word) target = PALETTE;
        end else if (mem_addr_i[31:4] == cpu_pkg::SYS_BASE[31:4]) begin
            if (read) target = READ_REG;
            else if (write_word && (mem_addr_i[3:2] == cpu_pkg::REG_ERROR)) target = CLEAR_ERROR;
        end else if (mem_addr_i[31:2] == cpu_pkg::UART_BASE[31:2]) begin
            if (read) target = RECEIVE;
            else if (write_word) target = SEND;
        end
    end

    // While ready is high the core still shows the access that is already done.
    assign active        = mem_valid_i && !mem_ready_o && !rst_i;
    assign queue_valid_o = active && (target == QUEUE);
    assign tx_valid_o    = active && (target == SEND);
    assign accept        = active && !((target == QUEUE) && !queue_ready_i) && !((target == SEND) && !tx_ready_i);

    assign ram_en_o      = accept && (target == RAM);
    assign pal_en_o      = accept && (target == PALETTE);
    assign error_clear_o = accept && (target == CLEAR_ERROR);
    assign rx_ready_o    = accept && (target == RECEIVE);
    assign bad_o         = accept && (target == BAD);

    always_ff @(posedge clk_i) begin
        if (rst_i) begin
            mem_ready_o <= 1'b0;
            from_ram    <= 1'b0;
            data        <= '0;
        end else begin
            mem_ready_o <= accept;
            from_ram    <= (target == RAM);
            data        <= '0;
            if (target == READ_REG) data <= regs_rdata_i;
            if (target == RECEIVE)  data <= rx_valid_i ? 32'(rx_data_i) : 32'hFFFF_FFFF;
        end
    end
    assign mem_rdata_o = from_ram ? ram_rdata_i : data;

`ifdef FORMAL
    // The core's side of the contract (assumed): an access doesn't change until it is answered.
    logic f_past = 1'b0;
    always_ff @(posedge clk_i) f_past <= 1'b1;
    initial assume (rst_i);
    always_ff @(posedge clk_i) if (f_past && !$past(rst_i) && $past(mem_valid_i) && !$past(mem_ready_o)) begin
        assume (mem_valid_i);
        assume ($stable(mem_addr_i) && $stable(mem_wstrb_i));
    end

    // What each block sees happen in this clock.
    logic [6:0] f_done;
    assign f_done = {ram_en_o, queue_valid_o && queue_ready_i, pal_en_o, error_clear_o, tx_valid_o && tx_ready_i,
                     rx_ready_o, bad_o};

    // Accesses done by a block and not answered yet: never two, and an answer always belongs to one.
    logic f_open = 1'b0;
    always_ff @(posedge clk_i) begin
        if (rst_i) f_open <= 1'b0;
        else if ((f_done != '0) || (accept && (target == READ_REG))) f_open <= 1'b1;
        else if (mem_ready_o) f_open <= 1'b0;
    end

    always_ff @(posedge clk_i) if (f_past) begin
        assert ((f_done & (f_done - 1'b1)) == '0);              // one block at a time
        assert (f_open == mem_ready_o);                         // answered in the clock after it was done
        if (f_done != '0) assert (mem_valid_i && !f_open);      // done once
        if (rst_i) assert (f_done == '0);
        if (!$past(rst_i) && $past(mem_valid_i && !mem_ready_o && !rst_i
                && !(queue_valid_o && !queue_ready_i) && !(tx_valid_o && !tx_ready_i)))
            assert (mem_ready_o);                               // only an access to a full FIFO waits
        if (queue_valid_o || tx_valid_o) assert (mem_wstrb_i == 4'b1111);   // and that is a write
        cover (mem_ready_o && $past(queue_valid_o) && $past(queue_valid_o && !queue_ready_i, 2));
        cover (mem_ready_o && $past(tx_valid_o) && $past(tx_valid_o && !tx_ready_i, 2));
    end
`endif
endmodule
