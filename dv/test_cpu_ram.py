"""cpu_ram: random byte, halfword and word accesses against a Python list of bytes, and the starting contents."""
import random
from pathlib import Path

import cocotb
from cocotb.clock import Clock

from cpu_model import RAM_BYTES, SEED, edge

HEX = Path(__file__).resolve().parent.parent / "fw" / "selftest" / "selftest.hex"


@cocotb.test()
async def random_accesses(dut):
    r = random.Random(SEED)
    cocotb.start_soon(Clock(dut.clk_i, 10, unit="ns").start())
    memory = {i: int(line, 16) for i, line in enumerate(HEX.read_text().splitlines()[1:])}
    words = RAM_BYTES // 4
    checks = 0
    dut.en_i.value = 0
    await edge(dut)
    for word, value in memory.items():
        dut.en_i.value, dut.wstrb_i.value, dut.addr_i.value = 1, 0, word
        await edge(dut)
        assert int(dut.rdata_o.value) == value, f"word {word} does not start with the hex file's value"
        checks += 1
    held = value
    for n in range(40000):
        en, strobes, data = r.random() < 0.8, r.choice([0, 0, 0, 1, 2, 4, 8, 3, 12, 15, 15]), r.getrandbits(32)
        word = r.choice([0, words - 1, r.randrange(words), r.randrange(8), words // 2])
        if word not in memory:
            strobes = 15                        # unknown until written once
        dut.en_i.value, dut.wstrb_i.value, dut.addr_i.value, dut.wdata_i.value = int(en), strobes, word, data
        await edge(dut)
        if en and strobes:
            mask = sum(0xFF << 8 * b for b in range(4) if strobes >> b & 1)
            memory[word] = memory.get(word, 0) & ~mask | data & mask
            held = None
        elif en:
            held = memory[word]
        if held is not None:
            assert int(dut.rdata_o.value) == held, f"access {n}, word {word}: got {dut.rdata_o.value}, exp {held:#x}"
            checks += 1
    dut._log.info(f"PASS - {checks} checks performed (seed {SEED})")
