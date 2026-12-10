# dv

cocotb tests, one `test_<block>.py` per block, each checking against a model written separately
from the RTL and printing its check count. `sim.py` builds `rtl/files.f` with Icarus; `PARAMS`
(e.g. `N=3,K=4`) sets the RTL parameters and, through `tmac_model.py`, the model's sizes. `make
cocotb` runs every entry in the Makefile's `COCOTB_RUNS`.
