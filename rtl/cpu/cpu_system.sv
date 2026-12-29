// cpu_system.sv: the RISC-V core with its memory, registers, UART and the queue to the geometry unit. Register map and
// timing: docs/cpu.md.
module cpu_system #(
    parameter     FILE         = "fw/cube/cube.hex",    // the program
    parameter int RAM_BYTES    = 32768,
    parameter int CLKS_PER_BIT = 219                    // UART
) (
    input  logic              clk_i,
    input  logic              rst_i,
    // geometry
    output logic              mat_valid_o,
    input  logic              mat_ready_i,
    output logic [1:0]        mat_row_o,
    output logic [1:0]        mat_col_o,
    output logic [15:0]       mat_data_o,
    output logic              vtx_valid_o,
    input  logic              vtx_ready_i,
    output logic [7:0]        vtx_num_o,
    output logic [2:0][15:0]  vtx_o,
    output logic              tri_valid_o,
    input  logic              tri_ready_i,
    output logic [2:0][7:0]   tri_num_o,
    output logic [3:0]        tri_color_o,
    output logic              tri_cull_o,
    output logic              tri_last_o,
    // video
    output logic              pal_wr_en_o,
    output logic [3:0]        pal_wr_idx_o,
    output logic [11:0]       pal_wr_rgb_o,
    input  logic              swap_ack_i,
    input  logic              vblank_start_i,
    // board
    input  logic [7:0]        buttons_i,
    input  logic              uart_rx_i,
    output logic              uart_tx_o,
    output logic              trap_o                    // the core has stopped: illegal instruction or misaligned access
);
    logic        mem_valid, mem_ready;
    logic [31:0] mem_addr, mem_wdata, mem_rdata, ram_rdata, regs_rdata;
    logic [3:0]  mem_wstrb;
    logic        ram_en, queue_valid, queue_ready, error_clear, bad;
    logic        tx_valid, tx_ready, tx_byte_valid, tx_byte_ready, rx_valid, rx_ready, rx_byte_valid;
    logic [7:0]  tx_byte, rx_data, rx_byte;
    logic        unused_rx_ready;

    /* verilator lint_off PINCONNECTEMPTY */
    picorv32 #(
        .ENABLE_COUNTERS64(0), .BARREL_SHIFTER(1), .ENABLE_FAST_MUL(1), .ENABLE_DIV(1)
    ) u_core (
        .clk(clk_i), .resetn(!rst_i), .trap(trap_o),
        .mem_valid(mem_valid), .mem_instr(), .mem_ready(mem_ready),
        .mem_addr(mem_addr), .mem_wdata(mem_wdata), .mem_wstrb(mem_wstrb), .mem_rdata(mem_rdata),
        .mem_la_read(), .mem_la_write(), .mem_la_addr(), .mem_la_wdata(), .mem_la_wstrb(),
        .pcpi_valid(), .pcpi_insn(), .pcpi_rs1(), .pcpi_rs2(),
        .pcpi_wr(1'b0), .pcpi_rd(32'd0), .pcpi_wait(1'b0), .pcpi_ready(1'b0),
        .irq(32'd0), .eoi(), .trace_valid(), .trace_data()
    );
    /* verilator lint_on PINCONNECTEMPTY */

    cpu_bus #(.RAM_BYTES(RAM_BYTES)) u_bus (
        .clk_i(clk_i), .rst_i(rst_i),
        .mem_valid_i(mem_valid), .mem_ready_o(mem_ready), .mem_addr_i(mem_addr),
        .mem_wstrb_i(mem_wstrb), .mem_rdata_o(mem_rdata),
        .ram_en_o(ram_en), .ram_rdata_i(ram_rdata),
        .queue_valid_o(queue_valid), .queue_ready_i(queue_ready),
        .pal_en_o(pal_wr_en_o), .error_clear_o(error_clear), .regs_rdata_i(regs_rdata),
        .tx_valid_o(tx_valid), .tx_ready_i(tx_ready),
        .rx_ready_o(rx_ready), .rx_valid_i(rx_valid), .rx_data_i(rx_data),
        .bad_o(bad)
    );
    assign pal_wr_idx_o = mem_addr[5:2];
    assign pal_wr_rgb_o = mem_wdata[11:0];

    cpu_ram #(.FILE(FILE), .BYTES(RAM_BYTES)) u_ram (
        .clk_i(clk_i), .en_i(ram_en), .wstrb_i(mem_wstrb),
        .addr_i(mem_addr[$clog2(RAM_BYTES)-1:2]), .wdata_i(mem_wdata), .rdata_o(ram_rdata)
    );

    gpu_queue #(.DEPTH(1024)) u_queue (
        .clk_i(clk_i), .rst_i(rst_i),
        .in_valid_i(queue_valid), .in_ready_o(queue_ready), .in_reg_i(mem_addr[6:2]), .in_data_i(mem_wdata),
        .mat_valid_o(mat_valid_o), .mat_ready_i(mat_ready_i),
        .mat_row_o(mat_row_o), .mat_col_o(mat_col_o), .mat_data_o(mat_data_o),
        .vtx_valid_o(vtx_valid_o), .vtx_ready_i(vtx_ready_i), .vtx_num_o(vtx_num_o), .vtx_o(vtx_o),
        .tri_valid_o(tri_valid_o), .tri_ready_i(tri_ready_i), .tri_num_o(tri_num_o),
        .tri_color_o(tri_color_o), .tri_cull_o(tri_cull_o), .tri_last_o(tri_last_o)
    );

    sys_regs u_regs (
        .clk_i(clk_i), .rst_i(rst_i), .reg_i(mem_addr[3:2]), .rdata_o(regs_rdata),
        .bad_i(bad), .error_clear_i(error_clear),
        .swap_ack_i(swap_ack_i), .vblank_start_i(vblank_start_i), .buttons_i(buttons_i)
    );

    fifo #(.WIDTH(8), .DEPTH(64)) u_tx_fifo (
        .clk_i(clk_i), .rst_i(rst_i),
        .in_valid_i(tx_valid), .in_ready_o(tx_ready), .in_data_i(mem_wdata[7:0]),
        .out_valid_o(tx_byte_valid), .out_ready_i(tx_byte_ready), .out_data_o(tx_byte)
    );
    uart_tx #(.CLKS_PER_BIT(CLKS_PER_BIT)) u_tx (
        .clk_i(clk_i), .rst_i(rst_i),
        .in_valid_i(tx_byte_valid), .in_ready_o(tx_byte_ready), .in_data_i(tx_byte), .tx_o(uart_tx_o)
    );

    uart_rx #(.CLKS_PER_BIT(CLKS_PER_BIT)) u_rx (
        .clk_i(clk_i), .rst_i(rst_i), .rx_i(uart_rx_i), .out_valid_o(rx_byte_valid), .out_data_o(rx_byte)
    );
    fifo #(.WIDTH(8), .DEPTH(64)) u_rx_fifo (                        // a byte that finds it full is lost
        .clk_i(clk_i), .rst_i(rst_i),
        .in_valid_i(rx_byte_valid), .in_ready_o(unused_rx_ready), .in_data_i(rx_byte),
        .out_valid_o(rx_valid), .out_ready_i(rx_ready), .out_data_o(rx_data)
    );
endmodule
