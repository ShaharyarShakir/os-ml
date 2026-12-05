"""The figures can be drawn from a small made-up experiment."""

from analysis import plots


def test_figures_are_written(tmp_path):
    report = (
        "# tsc_hz: 2000000000\n# samples: 3\n# loop_passes: 100\n"
        "# loop_ticks: 4000\nkind,index,ticks\n"
        "empty,0,2\nempty,1,2\nempty,2,3\n"
        "forward,0,20\nforward,1,22\nforward,2,30\n"
    )
    runs = "environment,round,boot_ms,wall_s,cpu_s,package_j,core_j\n"
    for name in ("native", "guest", "bare"):
        (tmp_path / f"{name}_000.csv").write_text(report)
        boot = "" if name == "native" else "500"
        runs += f"{name},0,{boot},2.0,1.9,10.0,6.0\n"
    (tmp_path / "runs.csv").write_text(runs)

    output = plots.plot(tmp_path)

    names = {p.name for p in output.iterdir()}
    assert names == {"latency.png", "latency_distribution.png", "boot_time.png",
                     "cpu.png", "energy.png"}
