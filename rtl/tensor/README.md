# rtl/tensor

The matrix engine, used as the vertex transform unit. Design: `docs/tensor_core.md`.

| File | Block |
|---|---|
| `mac.sv` | signed DW x DW multiply, product register, ACC_W accumulator, sync clear and enable |
| `pe.sv` | `mac` + registered A (east) and B (south) relays |
| `systolic_array.sv` | N x N `pe` grid |
| `ctrl.sv` | tile FSM: IDLE, FEED, DRAIN, DONE |
| `skew_feeder.sv` | lane i delayed 1 + i cycles, zero padding |
| `tile_engine.sv` | `ctrl` + 2 `skew_feeder` + `systolic_array` |
