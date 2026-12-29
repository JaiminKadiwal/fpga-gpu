"""cpu_system with a program in its memory. FILE chooses the program and with it the tests.

fw/selftest: it checks memory, arithmetic, startup code and registers from C and reports over UART. It also sends more triangles
than the queue holds: all must arrive, in order. The Python side decodes the serial line, sends the two keys it waits for and
expects the core to stop at the end. Then a run cut off by a reset, and the whole run again: it must print the same.

fw/cube: 292 frames, more than a whole turn, of everything it sends to the geometry unit, compared with a Python model, with the
pictures shown at once or late. It must never be more than one finished frame ahead, and hold the cube still for the button and the key p."""
import random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge, Timer

import cube_model
from cpu_model import SEED
from test_cube_demo import draw
from video_model import params

P = params(dict(CLKS_PER_BIT=219, FILE="fw/cube/cube.hex"))
BIT, CUBE = P["CLKS_PER_BIT"], "cube" in P["FILE"]
FRAMES = 292                                    # of fw/cube: a whole turn, then the pauses
WORDS = 12 + 3 * 2 + 1 + 12 + 8 * 2 + 12 + 1    # in the queue per frame: background, cube, end
CLOCK = 10                                      # ns
EXPECTED = ("variables ok\nmemory ok\narithmetic ok\nposes ok\nturns ok\nrange ok\n"
            "clocks for ten: add 44, mul 64, load 74, store 74, divide 404\nregisters ok\nqueue sent\n"
            + "0123456789" * 12 + "\nkey {key}, key {key2}, buttons {buttons}, refreshes {refreshes}, pictures {pictures}, lowest -2147483648\nall ok\n")


async def receive(dut, text):
    """Decodes the serial line into text."""
    while True:
        await FallingEdge(dut.uart_tx_o)
        await Timer(BIT * CLOCK * 3 // 2, unit="ns")
        byte = 0
        for i in range(8):
            byte |= int(dut.uart_tx_o.value) << i
            await Timer(BIT * CLOCK, unit="ns")
        assert int(dut.uart_tx_o.value) == 1, "no stop bit"
        text.append(chr(byte))


async def send(dut, byte):
    for bit in [0] + [byte >> i & 1 for i in range(8)] + [1]:
        dut.uart_rx_i.value = bit
        await Timer(BIT * CLOCK, unit="ns")


async def reset(dut):
    await FallingEdge(dut.clk_i)
    dut.rst_i.value = 1
    dut.uart_rx_i.value = 1
    await Timer(3 * CLOCK, unit="ns")
    dut.rst_i.value = 0


@cocotb.test(skip=CUBE, timeout_time=10, timeout_unit="ms")
async def selftest(dut):
    r = random.Random(SEED)
    for s in ("mat_ready_i", "vtx_ready_i", "tri_ready_i", "swap_ack_i", "vblank_start_i", "buttons_i"):
        getattr(dut, s).value = 0
    dut.uart_rx_i.value = 1
    cocotb.start_soon(Clock(dut.clk_i, CLOCK, unit="ns").start())
    checks = 0
    cuts = []                                   # what a reset interrupted: words in the queue, characters to send, received, access waiting
    for run in range(11):
        await reset(dut)
        assert int(dut.trap_o.value) == 0
        dut.buttons_i.value = 0
        text = []
        listener = cocotb.start_soon(receive(dut, text))
        if run % 2:                             # cut this one short
            state = lambda: (int(dut.u_queue.wr_ptr.value) - int(dut.u_queue.rd_ptr.value) & 2047, int(dut.u_tx_fifo.count.value),
                             int(dut.u_rx_fifo.count.value), int(dut.mem_valid.value) & ~int(dut.mem_ready.value) & 1)
            if run in (1, 9):                   # at a random moment of the first checks
                await Timer(r.randrange(100, 14000) * CLOCK, unit="ns")
            else:                               # with a write waiting for a full queue
                while state() != (1024, 0, 0, 1):
                    await FallingEdge(dut.clk_i)
                await Timer(1000 * CLOCK, unit="ns")
                assert state() == (1024, 0, 0, 1), f"a full queue didn't hold the program: {state()}"
            if run == 5:                        # or for a full UART FIFO
                dut.tri_ready_i.value = 1
                while state() != (0, 64, 0, 1) or int(dut.mem_addr.value) != 0x4000_0000:
                    await FallingEdge(dut.clk_i)
            if run == 7:                        # and with a byte nobody has read; the next run must not see it
                await send(dut, 0x55)
                await Timer(2 * BIT * CLOCK, unit="ns")
                assert state() == (1024, 0, 1, 1), state()
            cuts.append(state())
            await reset(dut)
            assert state()[:3] == (0, 0, 0), f"not empty after a reset: {state()}"
            dut.tri_ready_i.value = 0
            listener.cancel()
            continue
        printed = lambda: "".join(text)
        while not printed().endswith("registers ok\n"):
            await Timer(10 * BIT * CLOCK, unit="ns")
            assert "FAILED" not in printed() and int(dut.trap_o.value) == 0, printed()
        await Timer(1300 * 30 * CLOCK, unit="ns")           # time to send them all, if nothing held them up
        assert printed().endswith("registers ok\n"), "the program got past a full queue"
        got = []
        while len(got) < 1300:
            await FallingEdge(dut.clk_i)
            ready = r.random() < 0.3
            dut.tri_ready_i.value = int(ready)
            await Timer(1, unit="ns")
            if ready and int(dut.tri_valid_o.value):
                got.append(int(dut.tri_last_o.value) << 29 | int(dut.tri_cull_o.value) << 28 | int(dut.tri_color_o.value) << 24
                           | int(dut.tri_num_o.value))
        await FallingEdge(dut.clk_i)
        dut.tri_ready_i.value = 0
        assert got == [n * 0x12345 & 0x3FFFFFFF for n in range(1300)], "triangles lost, repeated or out of order"
        checks += len(got)
        while not printed().endswith("0123456789" * 12):
            await Timer(10 * BIT * CLOCK, unit="ns")
        assert int(dut.tri_valid_o.value) == 0, "a triangle too many"
        key, key2, buttons, refreshes, pictures = r.randrange(256), r.randrange(256), r.randrange(256), r.randrange(5, 40), r.randrange(1, 5)
        dut.buttons_i.value = buttons
        await FallingEdge(dut.clk_i)
        for signal, times in ((dut.vblank_start_i, refreshes), (dut.swap_ack_i, pictures)):
            for _ in range(times):
                signal.value = 1
                for _ in range(1 if signal is dut.vblank_start_i else r.randrange(1, 5)):     # an acknowledge is held
                    await FallingEdge(dut.clk_i)
                signal.value = 0
                await FallingEdge(dut.clk_i)
        await send(dut, key)
        await send(dut, key2)
        while not int(dut.trap_o.value):
            await FallingEdge(dut.clk_i)
        await Timer(12 * 70 * BIT * CLOCK, unit="ns")       # the characters still waiting in the FIFO
        assert "".join(text) == EXPECTED.format(key=key, key2=key2, buttons=buttons, refreshes=refreshes, pictures=pictures), "".join(text)
        checks += len(text)
        listener.cancel()
    assert checks
    dut._log.info(f"PASS - {checks} checks performed (seed {SEED}, resets at (queue, to send, received, waiting) {cuts}, {''.join(text)!r})")


@cocotb.test(skip=CUBE)
async def receive_overflow(dut):
    """70 bytes while the program isn't reading: the first 64 are kept in order, the rest is lost."""
    dut.uart_rx_i.value = 1
    cocotb.start_soon(Clock(dut.clk_i, CLOCK, unit="ns").start())
    dut.rst_i.value = 1
    await Timer(3 * CLOCK, unit="ns")
    dut.rst_i.value = 0
    dut.u_core.resetn.value = cocotb.handle.Force(0)        # the core stands still
    for n in range(70):
        await send(dut, n + 1)
    fifo = dut.u_rx_fifo
    got = [int(fifo.mem[(int(fifo.rd_ptr.value) + i) % 64].value) for i in range(int(fifo.count.value))]
    assert got == [n + 1 for n in range(64)], got
    dut.u_core.resetn.value = cocotb.handle.Release()
    dut._log.info(f"PASS - {len(got)} checks performed")


@cocotb.test(skip=not CUBE, timeout_time=20, timeout_unit="ms")
async def cube(dut):
    r = random.Random(SEED)
    ready = [dut.mat_ready_i, dut.vtx_ready_i, dut.tri_ready_i]
    for s in (*ready, dut.swap_ack_i, dut.vblank_start_i, dut.buttons_i):
        s.value = 0
    dut.uart_rx_i.value = 1
    cocotb.start_soon(Clock(dut.clk_i, CLOCK, unit="ns").start())
    log, text = [], []
    await reset(dut)
    cocotb.start_soon(receive(dut, text))
    cocotb.start_soon(cube_model.watch(dut, dut, "o", "i", log))
    queue = dut.u_queue

    angle, checks, steps, faces, first = 0, 0, [], set(), None
    # From frame -> what holds the cube still. The two frames after a change may still go either way.
    changes = {260: "button down", 268: "button up", 276: "key", 284: "key"}
    still, settled = False, 0
    for f in range(FRAMES):
        if f in changes:
            if changes[f] == "key":
                await send(dut, ord("p"))
            else:
                dut.buttons_i.value = int(changes[f] == "button down")
            still, settled = not still, f + 3
        slow = f % 16 == 3
        while not (log and log[-1][0] == "tri" and log[-1][4]):         # until the end of the frame is taken
            for s in ready:
                s.value = int(not slow or r.random() < 0.05)
            await FallingEdge(dut.clk_i)
        for s in ready:                                                 # like the rasterizer during a swap
            s.value = 0
        frame = list(log)
        log.clear()
        if f % 16 == 5:                         # shown late: the program must finish one more frame and then wait
            await Timer(15000 * CLOCK, unit="ns")
            waiting = int(queue.wr_ptr.value) - int(queue.rd_ptr.value) & 2047
            assert waiting == WORDS, f"frame {f} is not shown yet and {waiting} words wait, not one frame of {WORDS}"
            checks += 1
        step = int(f > 0 and cube_model.split(frame)[1][0][0] != cube_model.matrix(angle)[0])
        angle += step
        checks += cube_model.check_frame(frame, angle % 256)
        first = first or cube_model.faces(frame)
        assert cube_model.faces(frame) == first, f"frame {f}: other triangles than in frame 0"
        checks += 1
        if f % 8 == 0:                          # and those are the right faces in the right colors
            exp = cube_model.matrix(angle)
            exp[2] = [0] * 4
            expected, visible = draw(exp)
            assert (cube_model.picture(frame) == expected).all(), f"frame {f}: wrong picture"
            faces |= visible
            checks += expected.size
        if f >= settled:
            assert step == int(f > 0 and not still), f"frame {f}: the cube {'moved' if step else 'stood still'}"
            checks += 1
        steps.append(step)
        dut.swap_ack_i.value = 1
        await FallingEdge(dut.clk_i)
        await FallingEdge(dut.clk_i)
        dut.swap_ack_i.value = 0
    await Timer(200 * 10 * BIT * CLOCK, unit="ns")
    assert len(faces) == 6, f"only saw the faces {faces}"
    lines = "".join(text).splitlines()
    assert lines[0] == "cube" and [int(s.split()[1][:-1]) for s in lines[1:]] == [0, 64, 128, 192, 256], lines
    assert not int(dut.trap_o.value) and not int(dut.u_regs.error.value)
    dut._log.info(f"PASS - {checks} checks performed (seed {SEED}, {FRAMES} frames, {sum(steps)} steps; {'; '.join(lines[1:])})")
