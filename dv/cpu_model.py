"""Reference model of the CPU system's registers, written from the map in docs/cpu.md, and helpers its tests share."""
import os

from cocotb.triggers import RisingEdge, Timer

SEED = int(os.environ.get("SEED", "1"))         # of every random test of the CPU system; `SEED=2 make cocotb` tries others
print(f"SEED={SEED}")

RAM_BYTES = 32768
MATRIX = [0x1000_0000 + 4 * i for i in range(16)]
VERTEX_XY, VERTEX_Z, TRIANGLE = 0x1000_0040, 0x1000_0044, 0x1000_0048
PALETTE = [0x2000_0000 + 4 * i for i in range(16)]
SWAPS, REFRESHES, BUTTONS, ERROR = (0x3000_0000 + 4 * i for i in range(4))
UART = 0x4000_0000

READABLE = {SWAPS: "swaps", REFRESHES: "refreshes", BUTTONS: "buttons", ERROR: "error", UART: "receive"}
WRITABLE = {**{a: "queue" for a in [*MATRIX, VERTEX_XY, VERTEX_Z, TRIANGLE]}, **{a: "palette" for a in PALETTE},
            ERROR: "clear", UART: "send"}


def target(address, strobes):
    """What an access does: a name from the tables above, "ram" or "bad"."""
    if address < RAM_BYTES:
        return "ram"
    if strobes == 0:
        return READABLE.get(address, "bad")
    return WRITABLE.get(address, "bad") if strobes == 15 else "bad"


def queued(address, data):
    """What the geometry unit gets for a write to the queue: (port, fields), or None for the first half of a vertex."""
    bits = lambda low, n: data >> low & (1 << n) - 1
    if address in MATRIX:
        i = MATRIX.index(address)
        return "mat", (i // 4, i % 4, bits(0, 16))
    if address == VERTEX_XY:
        return None
    if address == VERTEX_Z:
        return "vtx", (bits(16, 8), bits(0, 16))
    return "tri", (bits(0, 8), bits(8, 8), bits(16, 8), bits(24, 4), bits(28, 1), bits(29, 1))


async def edge(dut):
    await RisingEdge(dut.clk_i)
    await Timer(1, unit="ns")


def some_address(r):
    """Every register often, plus the edges of each range, near misses and anything."""
    kind = r.random()
    if kind < 0.25:
        return r.choice([0, 4, RAM_BYTES - 4, 4 * r.randrange(RAM_BYTES // 4)])
    if kind < 0.8:
        return r.choice([r.choice(MATRIX), VERTEX_XY, VERTEX_Z, TRIANGLE, r.choice(PALETTE), SWAPS, REFRESHES, BUTTONS, ERROR, UART, UART])
    if kind < 0.95:
        return r.choice([RAM_BYTES, 0x0FFF_FFFC, TRIANGLE + 4, 0x1000_0080, 0x1FFF_FFFC, PALETTE[-1] + 4, 0x2FFF_FFFC, ERROR + 4,
                         0x3FFF_FFFC, UART + 4, 0x4000_0040, 0x8000_0000, 0x9000_0000, 0xFFFF_FFFC,
                         1 << r.randrange(15, 32), r.choice([SWAPS, UART, TRIANGLE]) ^ 1 << r.randrange(2, 32)])
    return r.getrandbits(30) * 4
