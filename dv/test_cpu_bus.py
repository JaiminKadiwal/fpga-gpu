"""cpu_bus: every output on every clock against the register map and the clock table in docs/cpu.md."""
import random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import Timer

from cpu_model import READABLE, SEED, WRITABLE, edge, some_address, target


@cocotb.test()
async def random_accesses(dut):
    r = random.Random(SEED)
    cocotb.start_soon(Clock(dut.clk_i, 10, unit="ns").start())
    for s in ("mem_valid_i", "mem_addr_i", "mem_wstrb_i", "ram_rdata_i", "queue_ready_i", "regs_rdata_i", "tx_ready_i", "rx_valid_i", "rx_data_i"):
        getattr(dut, s).value = 0
    dut.rst_i.value = 1
    await edge(dut)
    await edge(dut)
    access, answer = None, None                 # what the core asks; what it must see in this clock: (data or None, from RAM)
    checks = resets = stalls = back_to_back = 0
    seen = {}
    answered = False                            # an answer came in the clock before

    for n in range(120000):
        rst = r.random() < 0.004
        if access is None and r.random() < 0.7:
            access = some_address(r), r.choice([0, 0, 15, 15, 15, 1, 2, 4, 8, 3, 12])
            back_to_back += answered
        ready = dict(queue=r.random() < 0.5, send=r.random() < 0.5)
        ram, regs, rx_valid, rx = r.getrandbits(32), r.getrandbits(32), r.random() < 0.5, r.getrandbits(8)
        dut.rst_i.value = int(rst)
        dut.mem_valid_i.value = int(access is not None)
        # Without an access the address and strobes are junk, and must do nothing.
        dut.mem_addr_i.value, dut.mem_wstrb_i.value = access or (some_address(r), r.choice([0, 15]))
        dut.queue_ready_i.value, dut.tx_ready_i.value = int(ready["queue"]), int(ready["send"])
        dut.ram_rdata_i.value, dut.regs_rdata_i.value, dut.rx_valid_i.value, dut.rx_data_i.value = ram, regs, int(rx_valid), rx
        await Timer(1, unit="ns")

        open_ = access is not None and answer is None and not rst
        what = target(*access) if open_ else None
        accept = open_ and ready.get(what, True)
        exp = dict(mem_ready_o=answer is not None, queue_valid_o=what == "queue", tx_valid_o=what == "send",
                   ram_en_o=what == "ram", pal_en_o=what == "palette", error_clear_o=what == "clear",
                   rx_ready_o=what == "receive", bad_o=what == "bad")
        for name, value in exp.items():
            assert int(getattr(dut, name).value) == int(value), f"clock {n}, access {access}, {what}: {name} is not {int(value)}"
        checks += len(exp)
        if answer is not None:
            data, from_ram = answer
            data = ram if from_ram else data
            if data is not None:
                assert int(dut.mem_rdata_o.value) == data, f"clock {n}, access {access}: read {dut.mem_rdata_o.value} exp {data:#x}"
                checks += 1

        await edge(dut)
        stalls += open_ and not accept
        answered = answer is not None and not rst
        if answer is not None or rst:
            access = None
        answer = None
        if rst:
            resets += 1
        elif accept:
            read = access[1] == 0
            key = what if what in ("ram", "bad") else access[0], read
            seen[key] = seen.get(key, 0) + 1
            answer = {"ram": (None, read), "receive": (rx if rx_valid else 0xFFFF_FFFF, False), "bad": (0 if read else None, False)}.get(
                what, (regs if read else None, False))
    missing = [a for a in READABLE if (a, True) not in seen] + [a for a in WRITABLE if (a, False) not in seen]
    assert not missing and seen["bad", True] and seen["bad", False] and seen["ram", True] and seen["ram", False], f"never tried: {missing}"
    assert resets and stalls and back_to_back, "vacuous pass"
    dut._log.info(f"PASS - {checks} checks performed (seed {SEED}, {sum(seen.values())} accesses, {stalls} clocks stalled, {back_to_back} back to back, "
                  f"{seen['bad', True] + seen['bad', False]} bad, {resets} resets)")
