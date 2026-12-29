# fpga-gpu: `make` runs everything. Targets: lint sim cocotb formal clean, and firmware (needs a RISC-V GCC)
RTL    := $(shell grep -v -e "^\s*\#" -e "^\s*$$" rtl/files.f)
TOPS   := mac pe systolic_array ctrl skew_feeder tile_engine \
          vertex_transform persp_divide tri_assembly geometry \
          tri_setup pixel_walker rasterizer \
          vga_timing framebuffer swap_ctrl palette test_pattern scanout video triangle_demo cube_feeder cube_demo \
          cpu_bus cpu_ram gpu_queue sys_regs fifo uart_tx uart_rx buttons cpu_system gpu
PYTHON ?= python3
JOBS   ?= 4
WAIVE  := third_party/picorv32/lint.vlt

# Programs: fw/lib and fw/<name>, compiled into fw/<name>/<name>.hex, which is what the RAM starts with.
PROGRAMS := cube selftest
RISCV    ?= riscv64-unknown-elf-
FW_FLAGS := -march=rv32im_zicsr -mabi=ilp32 -O2 -Wall -Wextra -Werror -std=c11 -ffreestanding -nostdlib \
            -ffunction-sections -fdata-sections -Wl,--gc-sections -Wl,--fatal-warnings -Wl,--no-warn-rwx-segments

# A 32 x 24 screen on a 40 x 30 frame: small enough to run many frames.
SMALL := H_ACTIVE=32,H_FRONT=2,H_SYNC=3,H_BACK=3,V_ACTIVE=24,V_FRONT=1,V_SYNC=2,V_BACK=3

# cocotb runs as top[:PARAMS]. Each block runs at its defaults, then at the sizes that matter:
# N=1 (one PE), K=1 (load_o only in the start cycle), N=3 (odd size), and N=4 DW=16 K=4 (the transform unit size).
# The longest runs come first, so that none of them is left over at the end.
COCOTB_RUNS := gpu rasterizer cpu_system:CLKS_PER_BIT=16 cube_demo cube_demo:FRAME_STEP=51 cube_demo:FRAME_STEP=113 \
               rasterizer:FB_W=32,FB_H=24 video triangle_demo \
               mac pe \
               systolic_array systolic_array:N=3,K=4 \
               ctrl ctrl:N=1,K=3 ctrl:N=3,K=4 \
               skew_feeder skew_feeder:N=4,DW=16 \
               tile_engine tile_engine:N=1,K=3 tile_engine:N=2,K=1 tile_engine:N=3,K=4 tile_engine:N=4,DW=16,K=4 \
               vertex_transform persp_divide tri_assembly geometry \
               vga_timing:$(SMALL) framebuffer framebuffer:WIDTH=16,HEIGHT=12 swap_ctrl palette \
               video:$(SMALL) \
               cpu_bus cpu_ram:FILE=fw/selftest/selftest.hex gpu_queue gpu_queue:DEPTH=8 sys_regs fifo fifo:DEPTH=5 \
               uart_tx uart_tx:CLKS_PER_BIT=16 uart_rx uart_rx:CLKS_PER_BIT=16 buttons:PERIOD=20 buttons:N=8,PERIOD=20 \
               cpu_system:CLKS_PER_BIT=16,FILE=fw/selftest/selftest.hex

.PHONY: all lint sim cocotb formal clean firmware firmware-check
all: lint sim firmware-check cocotb formal

firmware: $(PROGRAMS:%=firmware-%)
firmware-%:
	@mkdir -p build/fw
	$(RISCV)gcc $(FW_FLAGS) -Ifw/lib -T fw/lib/link.ld -o build/fw/$*.elf \
	    fw/lib/start.S $(wildcard fw/lib/*.c fw/$*/*.c) -lgcc
	$(RISCV)objdump -d build/fw/$*.elf > build/fw/$*.lst
	$(RISCV)size build/fw/$*.elf
	$(RISCV)objcopy -O binary build/fw/$*.elf build/fw/$*.bin
	$(PYTHON) fw/hex.py build/fw/$*.bin $* fw/$*/$*.hex "$(FW_FLAGS)" "$$($(RISCV)gcc -dumpfullversion)"

firmware-check:
	@for p in $(PROGRAMS); do $(PYTHON) fw/hex.py --check $$p "$(FW_FLAGS)" || exit 1; done

lint:
	@for t in $(TOPS); do verilator --lint-only -Wall -Wno-TIMESCALEMOD --top-module $$t $(WAIVE) $(RTL) || exit 1; done
	@for t in ctrl tile_engine; do verilator --lint-only -Wall -Wno-TIMESCALEMOD -GN=1 -GK=1 --top-module $$t $(WAIVE) $(RTL) || exit 1; done
	@echo "lint clean: $(TOPS), and the control path at N=1 K=1"

sim:
	@mkdir -p sim
	iverilog -g2012 -o sim/mac.vvp $(RTL) tb/mac_tb.sv
	vvp -n sim/mac.vvp

# JOBS runs at a time. Each one's output is printed whole when it ends.
cocotb:
	@printf '%s\n' $(COCOTB_RUNS) | xargs -P $(JOBS) -I RUN sh -c '\
	    run="RUN"; top=$${run%%:*}; params=$${run#$$top}; \
	    out=$$(cd dv && MODULE=test_$$top TOPLEVEL=$$top PARAMS=$${params#:} $(PYTHON) sim.py 2>&1); code=$$?; \
	    printf "=== cocotb %s\n%s\n" "$$run" "$$out"; exit $$code'

formal:
	cd formal && sby -f --prefix out/mac mac.sby
	cd formal && sby -f --prefix out/rasterizer rasterizer.sby
	cd formal && sby -f --prefix out/persp_divide persp_divide.sby
	cd formal && sby -f --prefix out/geometry geometry.sby
	cd formal && sby -f --prefix out/cpu_bus cpu_bus.sby
	cd formal && sby -f --prefix out/gpu_queue gpu_queue.sby

clean:
	rm -rf sim dv/sim_build dv/__pycache__ formal/out
