# docs

These files are the design. RTL, tests and firmware are written from them; if code and a doc
disagree, the doc wins and the code is the bug (or the doc gets a new decision first).

| File | Holds |
|---|---|
| [spec.md](spec.md) | numbered, testable requirements for the whole GPU and each block, with status |
| [arch.md](arch.md) | system pipeline, clocks, memory and resource budget, folder layout |
| [interfaces.md](interfaces.md) | every block's ports, widths, and when each signal is valid |
| [decisions.md](decisions.md) | every design choice, why, and what it costs; numbered, never deleted |
| [questions.md](questions.md) | design questions still open, with options; an answer becomes a decision |
| [verification.md](verification.md) | how each block is checked, results, mutation tests, how to reproduce |
| [status.md](status.md) | what is built and verified, what is next |
| [video.md](video.md) | per-block design: VGA timing, framebuffer, swap, palette |
| [raster.md](raster.md) | per-block design: triangle setup, edge functions, frame budget |
| [geometry.md](geometry.md) | per-block design: vertex transform, perspective divide, corner memory, the cube |
| [cpu.md](cpu.md) | per-block design: CPU, bus, register map, queue, UART |
| [firmware.md](firmware.md) | the C side: library, building, number formats, the cube program |
| [tensor_core.md](tensor_core.md) | per-block design: matrix engine, tile FSM, skew feeder, cycle tables |

Per-block design files (like `tensor_core.md`) are added as each block is designed.

## How a block gets built

1. **Questions**: the open choices for the block go into [questions.md](questions.md), each with
   options, costs, and a recommendation.
2. **Decide**: each answer moves to [decisions.md](decisions.md) with the reasoning.
3. **Document**: requirements into [spec.md](spec.md), ports into [interfaces.md](interfaces.md),
   cycle tables and math into the block's design file.
4. **Build**: RTL and tests from those docs.
5. **Verify**: regression against a separate model, a printed check count, mutants that must fail.
   Results into [verification.md](verification.md).
6. **Explain**: the block is done when its logic and timing can be explained from memory.
