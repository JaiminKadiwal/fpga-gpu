// swap_ctrl.sv: swaps the two pictures at the start of vertical blanking, when the drawing side asks.
// Four-step handshake of held levels: swap_req_i up, swap + swap_ack_o up, swap_req_i down, swap_ack_o down.
module swap_ctrl (
    input  logic clk_i,
    input  logic rst_i,
    input  logic vblank_start_i,
    input  logic swap_req_i,     // picture finished; hold until swap_ack_o
    output logic swap_ack_o,     // swapped; held until swap_req_i drops
    output logic front_o         // picture on screen
);
    always_ff @(posedge clk_i) begin
        if (rst_i) begin
            swap_ack_o <= 1'b0;
            front_o    <= 1'b0;
        end else if (!swap_req_i) begin
            swap_ack_o <= 1'b0;
        end else if (vblank_start_i && !swap_ack_o) begin
            swap_ack_o <= 1'b1;      // one swap per request, however long the request is held
            front_o    <= !front_o;
        end
    end
endmodule
