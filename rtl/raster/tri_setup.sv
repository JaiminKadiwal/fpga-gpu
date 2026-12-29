// tri_setup.sv: the math done once per triangle: skip or draw, the box of pixels to visit, and the first value
// and steps of each edge. One pair of multipliers does the area first and then one edge per clock.
//   edge from a to b at point p:  E = (xb - xa)(py - ya) - (yb - ya)(px - xa), inside is E >= 0
//   area x 2 is edge 0 at corner 2: positive is clockwise on the screen (y points down)
module tri_setup #(
    parameter int FB_W = 320,
    parameter int FB_H = 240
) (
    input  logic              clk_i,
    input  logic              load_i,       // store the triangle
    input  logic              area_i,       // next clock: compute area and box
    input  logic [1:0]        edge_idx_i,   // otherwise: which edge is on the edge outputs
    input  logic [2:0][15:0]  x_i,          // corners, signed Q12.4
    input  logic [2:0][15:0]  y_i,
    input  logic              cull_i,
    output logic              skip_o,       // nothing to draw; valid from the clock after area_i
    output logic [8:0]        first_x_o,    // box, both ends included
    output logic [8:0]        last_x_o,
    output logic [8:0]        first_y_o,
    output logic [8:0]        last_y_o,
    output logic signed [32:0] edge_o,      // edge value at the first pixel of the box
    output logic signed [20:0] step_x_o,    // change for one pixel right
    output logic signed [20:0] step_y_o     // change for one row down
);
    logic signed [15:0] x [0:2];
    logic signed [15:0] y [0:2];
    logic               cull, back, zero, empty;

    always_ff @(posedge clk_i) begin
        if (load_i) begin
            for (int i = 0; i < 3; i++) begin
                x[i] <= x_i[i];
                y[i] <= y_i[i];
            end
            cull <= cull_i;
        end
    end

    // Box: pixels whose center (16n + 8) lies between the smallest and largest corner, cut to the screen.
    logic signed [15:0] min_x, max_x, min_y, max_y;
    logic signed [16:0] lo_x, hi_x, lo_y, hi_y;

    always_comb begin
        min_x = x[0];
        max_x = x[0];
        min_y = y[0];
        max_y = y[0];
        for (int i = 1; i < 3; i++) begin
            if (x[i] < min_x) min_x = x[i];
            if (x[i] > max_x) max_x = x[i];
            if (y[i] < min_y) min_y = y[i];
            if (y[i] > max_y) max_y = y[i];
        end
        lo_x = (17'(min_x) + 17'sd7) >>> 4;
        hi_x = (17'(max_x) - 17'sd8) >>> 4;
        lo_y = (17'(min_y) + 17'sd7) >>> 4;
        hi_y = (17'(max_y) - 17'sd8) >>> 4;
        if (lo_x < 0) lo_x = '0;
        if (lo_y < 0) lo_y = '0;
        if (hi_x > 17'(FB_W - 1)) hi_x = 17'(FB_W - 1);
        if (hi_y > 17'(FB_H - 1)) hi_y = 17'(FB_H - 1);
    end

    // The shared multipliers. A triangle seen from behind has every edge reversed.
    logic [1:0]         a, b;
    logic signed [15:0] px, py;
    logic signed [16:0] dx, dy, qx, qy;
    logic signed [33:0] prod_1, prod_2;
    logic signed [32:0] value;
    logic               owns_zero;

    always_comb begin
        a = area_i ? 2'd0 : edge_idx_i;
        b = (a == 2'd2) ? 2'd0 : a + 2'd1;
        if (!area_i && back) {a, b} = {b, a};
        px = area_i ? x[2] : signed'({3'b000, first_x_o, 4'b1000});
        py = area_i ? y[2] : signed'({3'b000, first_y_o, 4'b1000});
        dx = 17'(x[b]) - 17'(x[a]);
        dy = 17'(y[b]) - 17'(y[a]);
        qx = 17'(px) - 17'(x[a]);
        qy = 17'(py) - 17'(y[a]);
        prod_1 = dx * qy;
        prod_2 = dy * qx;
        value  = 33'(prod_1 - prod_2);
    end

    // Top-left rule: a pixel exactly on an edge belongs to a left edge or a flat top edge, else it is outside.
    assign owns_zero = (dy < 0) || ((dy == 0) && (dx > 0));
    assign edge_o    = value - (owns_zero ? 33'sd0 : 33'sd1);
    assign step_x_o  = {-dy, 4'b0000};
    assign step_y_o  = {dx, 4'b0000};

    always_ff @(posedge clk_i) begin
        if (area_i) begin
            back      <= (value < 0);
            zero      <= (value == 0);
            empty     <= (lo_x > hi_x) || (lo_y > hi_y);
            first_x_o <= lo_x[8:0];
            last_x_o  <= hi_x[8:0];
            first_y_o <= lo_y[8:0];
            last_y_o  <= hi_y[8:0];
        end
    end

    assign skip_o = zero || empty || (back && cull);
endmodule
