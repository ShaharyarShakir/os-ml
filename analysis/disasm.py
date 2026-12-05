"""Check that the measured code is the same machine code in both builds.

    uv run python -m analysis.disasm [output directory]

Disassembles each function from the Linux program and the kernel and compares
the instructions. Addresses and padding are removed first, since the two files
are laid out differently.
"""

import re
import subprocess
import sys
from pathlib import Path

from analysis import images

FUNCTIONS = ("linear", "relu", "argmax", "mlp_forward", "bench_forward",
             "bench_empty", "bench_loop", "timer_start", "timer_stop")


def instructions(binary: Path, function: str) -> list[str]:
    text = subprocess.run(
        ["objdump", "-d", "--no-show-raw-insn", f"--disassemble={function}", str(binary)],
        check=True, capture_output=True, text=True,
    ).stdout
    result = []
    for line in text.splitlines():
        match = re.match(r"\s*[0-9a-f]+:\s+(.*)", line)  # kernel addresses fill the column
        if not match:
            continue
        code = match.group(1).split("#")[0]            # drop address comments
        code = re.sub(r"\b[0-9a-f]+ <", "<", code)     # jump and call targets
        code = re.sub(r"-?0x[0-9a-f]+\(%rip\)", "(%rip)", code)
        code = " ".join(code.split())
        if code and not re.match(r"(cs |data16 )*nop|xchg %ax,%ax", code):
            result.append(code)
    return result


def compare() -> dict:
    """{function: (linux instructions, bare instructions)}"""
    return {
        name: (instructions(images.PROGRAM, name), instructions(images.KERNEL, name))
        for name in FUNCTIONS
    }


def main() -> None:
    directory = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    different = False
    for name, (linux, bare) in compare().items():
        if not linux and not bare:
            print(f"{name}: not present in either (inlined)")
            continue
        same = linux == bare
        different |= not same
        print(f"{name}: {len(linux)} / {len(bare)} instructions, "
              f"{'identical' if same else 'DIFFERENT'}")
        if directory:
            directory.mkdir(parents=True, exist_ok=True)
            (directory / f"{name}.linux.s").write_text("\n".join(linux) + "\n")
            (directory / f"{name}.bare.s").write_text("\n".join(bare) + "\n")
    raise SystemExit(1 if different else 0)


if __name__ == "__main__":
    main()
