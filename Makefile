# fpga-gpu: `make` runs everything. Targets: lint sim cocotb formal clean
RTL    := $(shell grep -v -e "^\s*\#" -e "^\s*$$" rtl/files.f)
TOPS   := mac pe systolic_array ctrl skew_feeder tile_engine \
          tri_setup pixel_walker rasterizer \
          vga_timing framebuffer swap_ctrl palette test_pattern scanout video triangle_demo
PYTHON ?= python3

# A 32 x 24 screen on a 40 x 30 frame: small enough to run many frames.
SMALL := H_ACTIVE=32,H_FRONT=2,H_SYNC=3,H_BACK=3,V_ACTIVE=24,V_FRONT=1,V_SYNC=2,V_BACK=3

# cocotb runs as top[:PARAMS]. Each block runs at its defaults, then at the sizes that matter:
# N=1 (one PE), K=1 (load_o only in the start cycle), N=3 (odd size), and N=4 DW=16 K=4 (the transform unit size).
COCOTB_RUNS := mac pe \
               systolic_array systolic_array:N=3,K=4 \
               ctrl ctrl:N=1,K=3 ctrl:N=3,K=4 \
               skew_feeder skew_feeder:N=4,DW=16 \
               tile_engine tile_engine:N=1,K=3 tile_engine:N=2,K=1 tile_engine:N=3,K=4 tile_engine:N=4,DW=16,K=4 \
               vga_timing:$(SMALL) framebuffer framebuffer:WIDTH=16,HEIGHT=12 swap_ctrl palette \
               video:$(SMALL) video \
               rasterizer:FB_W=32,FB_H=24 rasterizer triangle_demo

.PHONY: all lint sim cocotb formal clean
all: lint sim cocotb formal

lint:
	@for t in $(TOPS); do verilator --lint-only -Wall --top-module $$t $(RTL) || exit 1; done
	@for t in ctrl tile_engine; do verilator --lint-only -Wall -GN=1 -GK=1 --top-module $$t $(RTL) || exit 1; done
	@echo "lint clean: $(TOPS), and the control path at N=1 K=1"

sim:
	@mkdir -p sim
	iverilog -g2012 -o sim/mac.vvp $(RTL) tb/mac_tb.sv
	vvp -n sim/mac.vvp

cocotb:
	@for run in $(COCOTB_RUNS); do \
	    top=$${run%%:*}; params=$$( [ "$$run" = "$$top" ] || echo "$${run#*:}" ); \
	    echo "=== cocotb $$top $$params"; \
	    (cd dv && MODULE=test_$$top TOPLEVEL=$$top PARAMS=$$params $(PYTHON) sim.py) || exit 1; \
	done

formal:
	cd formal && sby -f --prefix out/mac mac.sby
	cd formal && sby -f --prefix out/rasterizer rasterizer.sby

clean:
	rm -rf sim dv/sim_build dv/__pycache__ dv/results.xml formal/out
