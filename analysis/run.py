"""Run the experiment: native, Linux guest and bare metal, interleaved.

    uv run python -m analysis.run results/NAME [--runs 30] [--cpu 2]

Each run is a new process (native) or a new boot (guests). Writes meta.json,
runs.csv (host measurements), conditions.csv and one raw file per run. An existing directory is never overwritten.
"""

import argparse
import datetime
import hashlib
import json
import os
import platform
import random
import shutil
import subprocess
import tarfile
from pathlib import Path

from analysis import images, monitor

ENVIRONMENTS = ("native", "guest", "bare")
COLUMNS = ("boot_ms", "wall_s", "cpu_s", "package_j", "core_j", "cpu_mhz")
IDLE_SECONDS = 5.0


def output_of(*command) -> str:
    return subprocess.run(
        command, check=True, capture_output=True, text=True, cwd=images.ROOT
    ).stdout.strip()


def read_text(path):
    """Contents of a system file, or None if this machine does not have it."""
    try:
        return Path(path).read_text().strip()
    except OSError:
        return None


def compiler() -> str:
    """The compiler that CMake, underneath Crux, actually used."""
    for line in (images.LINUX_BUILD / "CMakeCache.txt").read_text().splitlines():
        if line.startswith("CMAKE_C_COMPILER:"):
            return line.split("=", 1)[1]
    raise RuntimeError("no C compiler recorded in CMakeCache.txt")


def on_mains_power():
    """True or False, or None if this machine does not say."""
    for supply in Path("/sys/class/power_supply").glob("*"):
        if read_text(supply / "type") == "Mains":
            return read_text(supply / "online") == "1"
    return None


def metadata(args) -> dict:
    cpu_dir = f"/sys/devices/system/cpu/cpu{args.cpu}"
    cpu_model = next(
        line.split(":", 1)[1].strip()
        for line in Path("/proc/cpuinfo").read_text().splitlines()
        if line.startswith("model name")
    )
    files = {
        "program": images.PROGRAM, "kernel": images.KERNEL,
        "model": images.MODEL, "testset": images.TESTSET,
        "guest_iso": images.GUEST_ISO, "bare_iso": images.BARE_ISO,
        "initramfs": images.OUTPUT / "initramfs.gz",
        "guest_kernel": Path(os.environ["GUEST_KERNEL"]),
    }
    return {
        "date": datetime.datetime.now().astimezone().isoformat(),
        "runs": args.runs,
        "order_seed": args.seed,
        "samples": images.SAMPLES,
        "warmup": images.WARMUP,
        "cpu": args.cpu,
        "idle_seconds": IDLE_SECONDS,
        "cpu_model": cpu_model,
        "cpu_siblings": read_text(f"{cpu_dir}/topology/thread_siblings_list"),
        "governor": read_text(f"{cpu_dir}/cpufreq/scaling_governor"),
        "no_turbo": read_text("/sys/devices/system/cpu/intel_pstate/no_turbo"),
        "on_mains_power": on_mains_power(),
        "kernel": platform.release(),
        "load_average": os.getloadavg(),
        "crux": output_of("crux", "--version"),
        "compiler": output_of(compiler(), "--version").splitlines()[0],
        "qemu": output_of("qemu-system-x86_64", "--version").splitlines()[0],
        "qemu_command": images.qemu_command(Path("IMAGE.iso")),
        "limine": os.environ["LIMINE_DIR"],
        "guest_kernel": os.environ["GUEST_KERNEL"],
        "git_commit": output_of("git", "rev-parse", "HEAD"),
        # Non-empty means the commit alone does not describe the code that ran.
        "git_changes": output_of("git", "status", "--short", "."),
        # Memory the kernel needs, by section (text, data, bss).
        "kernel_sections": output_of("size", str(images.KERNEL)),
        "sizes_bytes": {name: path.stat().st_size for name, path in files.items()},
        "sha256": {
            name: hashlib.sha256(path.read_bytes()).hexdigest()
            for name, path in files.items()
        },
    }


def run_native(output: Path, cpu: int, counters: dict) -> dict:
    """One process on this machine, measured the same way as a guest."""
    process = subprocess.Popen(
        [images.PROGRAM, "bench", images.MODEL, images.TESTSET, output.resolve(),
         str(images.SAMPLES), str(images.WARMUP)],
        stdout=subprocess.PIPE, preexec_fn=images.pin_to(cpu),
    )
    begin = measured = None
    for raw in process.stdout:
        if raw.strip() == b"OSML-LOOP-BEGIN":
            begin = monitor.snapshot(process.pid, counters, cpu)
        elif raw.strip() == b"OSML-LOOP-END" and begin:
            end = monitor.snapshot(process.pid, counters, cpu)
            measured = monitor.window(counters, begin, end)
    if process.wait() != 0 or measured is None:
        raise RuntimeError(f"native run failed (exit {process.returncode})")
    return measured


def save_source(directory: Path) -> str:
    """Archive the exact source files used, so no commit is needed to trace them.

    Takes every file Git tracks or would track, except results. Returns the
    archive's sha256.
    """
    names = output_of("git", "ls-files", "--cached", "--others", "--exclude-standard")
    archive = directory / "source.tar.gz"
    with tarfile.open(archive, "w:gz") as tar:
        for name in sorted(names.splitlines()):
            if not name.startswith("results/") and (images.ROOT / name).is_file():
                tar.add(images.ROOT / name, arcname=name)
    return hashlib.sha256(archive.read_bytes()).hexdigest()


def move_away_from(cpu: int) -> None:
    """Keep this script off the measured CPU and its hyper-thread sibling."""
    text = read_text(f"/sys/devices/system/cpu/cpu{cpu}/topology/thread_siblings_list")
    siblings = {int(x) for x in text.replace("-", ",").split(",")} if text else {cpu}
    others = os.sched_getaffinity(0) - siblings - {cpu}
    if others:
        os.sched_setaffinity(0, others)


def battery_percent():
    return read_text("/sys/class/power_supply/BAT0/capacity")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--runs", type=int, default=30)
    parser.add_argument("--cpu", type=int, default=2)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument(
        "--no-energy", action="store_true", help="run without energy readings"
    )
    args = parser.parse_args()

    counters = {} if args.no_energy else monitor.rapl_counters()
    if not args.no_energy and not monitor.read_energy(counters):
        paths = " ".join(str(d / "energy_uj") for d in counters.values())
        raise SystemExit(
            "Cannot read the energy counters. Either run\n\n"
            f"    sudo chmod a+r {paths}\n\n"
            "(undone by a reboot), or pass --no-energy."
        )

    images.build()

    args.directory.mkdir(parents=True)
    meta = metadata(args)
    meta["energy_domains"] = {name: str(d) for name, d in counters.items()}
    meta["source_sha256"] = save_source(args.directory)
    (args.directory / "meta.json").write_text(json.dumps(meta, indent=2) + "\n")
    # Keeps the exact compiler commands with the data.
    shutil.copy(images.LINUX_BUILD / "build.ninja", args.directory / "linux.ninja")
    shutil.copy(images.BARE_BUILD / "build.ninja", args.directory / "bare.ninja")

    if meta["on_mains_power"] is False:
        print("WARNING: running on battery. Plug in for real measurements.")
    if os.getloadavg()[0] > 1.5:
        print(f"WARNING: load average {os.getloadavg()[0]:.1f}. Close other programs.")

    # The measured programs are pinned to one CPU; this script stays elsewhere.
    move_away_from(args.cpu)

    order = random.Random(args.seed)
    runs = ["environment,round," + ",".join(COLUMNS)]
    conditions = ["round,load_1min,on_mains_power,battery_percent,idle_package_w,idle_core_w"]
    for run in range(args.runs):
        load = os.getloadavg()[0]
        idle = monitor.idle_power(counters, IDLE_SECONDS)
        conditions.append(
            f"{run},{load:.2f},{on_mains_power()},{battery_percent()},"
            f"{idle.get('package-0', '')},{idle.get('core', '')}"
        )
        (args.directory / "conditions.csv").write_text("\n".join(conditions) + "\n")

        # A new random order every round, so drift does not favour anyone.
        for name in order.sample(ENVIRONMENTS, len(ENVIRONMENTS)):
            output = args.directory / f"{name}_{run:03d}.csv"
            if name == "native":
                measured = run_native(output, args.cpu, counters)
            else:
                iso = images.GUEST_ISO if name == "guest" else images.BARE_ISO
                report, log, measured = images.boot(
                    iso, cpu=args.cpu, counters=counters
                )
                output.write_text(report)
                (args.directory / f"{name}_{run:03d}.log").write_text(log)
            values = ",".join(str(measured.get(key, "")) for key in COLUMNS)
            runs.append(f"{name},{run},{values}")
            (args.directory / "runs.csv").write_text("\n".join(runs) + "\n")
        print(f"round {run + 1}/{args.runs} done", flush=True)
    print(f"results in {args.directory}")


if __name__ == "__main__":
    main()
