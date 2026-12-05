"""Build both programs and the two bootable CD images, and boot them in QEMU.

    uv run python -m analysis.images          # build only

Both guests boot the same way: QEMU firmware, then the Limine bootloader from a
CD image. Only what Limine loads differs.
"""

import os
import shutil
import subprocess
import tempfile
import threading
import time
from pathlib import Path

from analysis import monitor

ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS = ROOT / "artifacts"
MODEL = ARTIFACTS / "model.bin"
TESTSET = ARTIFACTS / "testset.bin"
LINUX_BUILD = ROOT / "linux" / ".crux" / "build" / "release"
BARE_BUILD = ROOT / "baremetal" / ".crux" / "build" / "release"
PROGRAM = LINUX_BUILD / "os-ml-linux"
KERNEL = BARE_BUILD / "os-ml-kernel"
OUTPUT = ROOT / "build"
GUEST_ISO = OUTPUT / "guest.iso"
BARE_ISO = OUTPUT / "bare.iso"

# Must equal SAMPLES and WARMUP in baremetal/src/main.c.
SAMPLES = 10000
WARMUP = 1000

# What runs first inside the Linux guest, as process 1.
INIT = f"""#!/bin/sh
echo OSML-READY
/bin/busybox mount -t proc proc /proc
/bin/busybox mount -t sysfs sys /sys
echo "OSML-INFO kernel $(/bin/busybox uname -r)"
echo "OSML-INFO clocksource $(/bin/busybox cat /sys/devices/system/clocksource/clocksource0/current_clocksource)"
/bin/busybox grep -E 'MemTotal|MemAvailable' /proc/meminfo
if /bench bench /model.bin /testset.bin /out.csv {SAMPLES} {WARMUP}; then
    echo OSML-BEGIN
    /bin/busybox cat /out.csv
    echo OSML-END
else
    echo "PANIC: benchmark failed"
fi
/bin/busybox reboot -f
"""

GUEST_CONFIG = """timeout: 0

/linux-guest
    protocol: linux
    path: boot():/boot/bzImage
    cmdline: console=ttyS0 quiet loglevel=1 panic=-1
    module_path: boot():/boot/initramfs.gz
"""

BARE_CONFIG = """timeout: 0

/bare-metal
    protocol: limine
    path: boot():/boot/kernel.elf
    module_path: boot():/boot/model.bin
    module_path: boot():/boot/testset.bin
"""


def require_project_shell() -> None:
    """Stop if the tools are not the ones pinned by flake.nix."""
    crux = shutil.which("crux")
    if crux is None or not Path(crux).resolve().is_relative_to("/nix/store"):
        raise SystemExit(
            f"crux is {crux}, not the pinned one. Run 'nix develop' first."
        )
    for name in ("LIMINE_DIR", "GUEST_KERNEL", "GUEST_BUSYBOX"):
        if name not in os.environ:
            raise SystemExit(f"{name} is not set. Run 'nix develop' again.")


def copy(source, target: Path, mode: int = 0o644) -> None:
    """Copy a file, making it writable even if it came from /nix/store."""
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)
    target.chmod(mode)


def build_initramfs(directory: Path, output: Path) -> None:
    """The guest's whole file system: busybox, the program and the data."""
    for name in ("bin", "proc", "sys", "dev"):
        (directory / name).mkdir(parents=True)
    copy(os.environ["GUEST_BUSYBOX"], directory / "bin" / "busybox", 0o755)
    (directory / "bin" / "sh").symlink_to("busybox")
    copy(PROGRAM, directory / "bench", 0o755)
    copy(MODEL, directory / "model.bin")
    copy(TESTSET, directory / "testset.bin")
    (directory / "init").write_text(INIT)
    (directory / "init").chmod(0o755)
    directory.chmod(0o755)

    with output.open("wb") as f:
        subprocess.run(
            "find . -print0 | cpio --quiet -0 -o -H newc -R 0:0 | gzip -9n",
            shell=True, cwd=directory, stdout=f, check=True,
        )


def build_iso(staging: Path, config: str, output: Path) -> None:
    limine = Path(os.environ["LIMINE_DIR"])
    (staging / "boot" / "limine").mkdir(parents=True, exist_ok=True)
    (staging / "boot" / "limine" / "limine.conf").write_text(config)
    for name in ("limine-bios.sys", "limine-bios-cd.bin"):
        copy(limine / name, staging / "boot" / "limine" / name)
    staging.chmod(0o755)
    subprocess.run(
        ["xorriso", "-as", "mkisofs", "-quiet", "-R", "-r", "-J",
         "-b", "boot/limine/limine-bios-cd.bin", "-no-emul-boot",
         "-boot-load-size", "4", "-boot-info-table", str(staging),
         "-o", str(output)],
        check=True,
    )


def build() -> None:
    require_project_shell()
    for project in ("linux", "baremetal"):
        subprocess.run(["crux", "build", "--release"], cwd=ROOT / project, check=True)

    OUTPUT.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        guest = tmp / "guest"
        (guest / "boot").mkdir(parents=True)
        copy(os.environ["GUEST_KERNEL"], guest / "boot" / "bzImage")
        build_initramfs(tmp / "initramfs", guest / "boot" / "initramfs.gz")
        shutil.copyfile(guest / "boot" / "initramfs.gz", OUTPUT / "initramfs.gz")
        build_iso(guest, GUEST_CONFIG, GUEST_ISO)

        bare = tmp / "bare"
        copy(KERNEL, bare / "boot" / "kernel.elf")
        copy(MODEL, bare / "boot" / "model.bin")
        copy(TESTSET, bare / "boot" / "testset.bin")
        build_iso(bare, BARE_CONFIG, BARE_ISO)


def qemu_command(iso: Path) -> list[str]:
    """The same virtual machine for both guests."""
    return [
        "qemu-system-x86_64",
        "-accel", "kvm",                       # hardware virtualisation only
        "-cpu", "host,migratable=no",          # includes the invariant TSC
        "-smp", "1", "-m", "256M",
        "-nodefaults", "-vga", "std", "-display", "none", "-monitor", "none",
        "-serial", "stdio", "-no-reboot",
        "-device", "isa-debug-exit,iobase=0xf4,iosize=0x4",
        "-cdrom", str(iso), "-boot", "d",
    ]


def pin_to(cpu):
    """For Popen: run the child, and all its threads, on one CPU."""
    return None if cpu is None else lambda: os.sched_setaffinity(0, {cpu})


def boot(iso: Path, timeout: float = 180.0, cpu=None, counters=None):
    """Boot an image. Returns (raw report, other serial lines, measurements).

    measurements: boot_ms, host time from starting QEMU to the OSML-READY line,
    plus what the host saw during the fixed workload (see monitor.window).
    """
    counters = counters or {}
    start = time.monotonic()
    process = subprocess.Popen(
        qemu_command(iso), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
        preexec_fn=pin_to(cpu),
    )
    begin = measured = None
    timer = threading.Timer(timeout, process.kill)
    timer.start()
    report, log, boot_ms, inside, finished = [], [], None, False, False
    try:
        for raw in process.stdout:
            line = raw.decode("utf-8", "replace").rstrip("\r\n")
            if line == "OSML-LOOP-BEGIN":
                begin = monitor.snapshot(process.pid, counters, cpu)
            elif line == "OSML-LOOP-END" and begin:
                end = monitor.snapshot(process.pid, counters, cpu)
                measured = monitor.window(counters, begin, end)
            if "OSML-READY" in line and boot_ms is None:
                boot_ms = (time.monotonic() - start) * 1000
            if line == "OSML-BEGIN":
                inside = True
            elif line == "OSML-END":
                inside, finished = False, True
            elif inside:
                report.append(line)
            else:
                log.append(line)
        process.wait()
    finally:
        timer.cancel()
        process.kill()

    text = "\n".join(log)
    if not finished or boot_ms is None or measured is None or "PANIC" in text:
        raise RuntimeError(
            f"{iso.name} failed (exit {process.returncode}). Serial output:\n"
            + text[-3000:]
        )
    measured["boot_ms"] = boot_ms
    return "\n".join(report) + "\n", text + "\n", measured


if __name__ == "__main__":
    build()
    print(f"built {GUEST_ISO} and {BARE_ISO}")
