"""Turns a program into the hex file the RAM starts with, one 32-bit word per line. The first line holds a checksum of the C code
it was made from and the compiler flags, so `make firmware-check` can tell without a compiler whether the hex file is up to date."""
import hashlib
import sys
from pathlib import Path

FW = Path(__file__).resolve().parent


def sources(name, flags):
    digest = hashlib.sha256(flags.encode() + b"\0")
    for path in sorted([*(FW / "lib").iterdir(), *(FW / name).glob("*.[chS]")]):
        digest.update(path.name.encode() + b"\0" + path.read_bytes().replace(b"\r\n", b"\n") + b"\0")
    return digest.hexdigest()


if __name__ == "__main__":
    if sys.argv[1] == "--check":
        hex_file = FW / sys.argv[2] / f"{sys.argv[2]}.hex"
        if sources(sys.argv[2], sys.argv[3]) not in hex_file.read_text().splitlines()[0]:
            sys.exit(f"{hex_file} does not match its C code and compiler flags: run `make firmware`")
        print(f"{hex_file.name} matches its C code")
    else:
        binary, name, out, flags, compiler = Path(sys.argv[1]).read_bytes(), sys.argv[2], Path(sys.argv[3]), sys.argv[4], sys.argv[5]
        binary += b"\0" * (-len(binary) % 4)
        words = [f"{int.from_bytes(binary[i:i + 4], 'little'):08x}" for i in range(0, len(binary), 4)]
        out.write_text(f"// fw/{name}, GCC {compiler}, sources {sources(name, flags)}\n" + "\n".join(words) + "\n", newline="\n")
        print(f"{out}: {len(binary)} bytes")
