"""Publication figures, drawn by matplotlib, and the data behind them."""

import csv

import numpy as np

from vacube.data import log_files, plot_sampling

NAMES = {"temp": "Temperature", "pressure": "Pressure"}
WIDTHS = {"single": (3.4, 2.55), "double": (7.0, 3.6)}  # inches
STYLE = {
    "font.family": "sans-serif",
    "font.sans-serif": ["Arial", "Helvetica", "DejaVu Sans"],
    "font.size": 8,
    "axes.labelsize": 9,
    "legend.fontsize": 7,
    "axes.linewidth": 0.8,
    "axes.unicode_minus": True,
    "mathtext.default": "regular",
    "xtick.direction": "in",
    "ytick.direction": "in",
    "xtick.top": True,
    "ytick.right": True,
    "xtick.minor.visible": True,
    "ytick.minor.visible": True,
    "xtick.major.size": 4,
    "ytick.major.size": 4,
    "xtick.minor.size": 2,
    "ytick.minor.size": 2,
    "pdf.fonttype": 42,
    "svg.fonttype": "none",  # keep text editable
}


def save_figure(path, lines, kind, unit, x, y, log_y, size="double"):
    """lines: [(name, colour, dashed, times, values)]. The file type follows the
    extension: pdf, svg or png."""
    import matplotlib
    import matplotlib.backends.backend_agg  # named so the packaged app has them
    import matplotlib.backends.backend_pdf  # noqa: F401
    import matplotlib.backends.backend_svg  # noqa: F401
    from matplotlib import dates
    from matplotlib.figure import Figure
    from matplotlib.ticker import LogLocator, NullFormatter

    with matplotlib.rc_context(STYLE):
        fig = Figure(figsize=WIDTHS[size], layout="constrained")
        matplotlib.backends.backend_agg.FigureCanvasAgg(fig)
        ax = fig.add_subplot()
        for name, color, dashed, t, v in lines:
            # Keeps every minimum and maximum, at finer detail than print shows.
            alone = plot_sampling.isolated_readings(t, v)
            t, v = plot_sampling.reduce_plot_points(t, v, 4000)
            ax.plot(t / 86400, v, color=color, lw=1, ls="--" if dashed else "-", label=name)
            ax.plot(alone[0] / 86400, alone[1], ".", color=color, ms=2.5)
        if log_y:
            ax.set_yscale("log")
            if y[1] / y[0] > 1e7:  # too tall for 2-9 ticks: mark each decade
                ax.yaxis.set_minor_locator(LogLocator(numticks=99))
                ax.yaxis.set_minor_formatter(NullFormatter())
        ax.set_xlim(x[0] / 86400, x[1] / 86400)
        ax.set_ylim(*y)
        where = dates.AutoDateLocator(minticks=3, maxticks=6 if size == "single" else 9)
        ax.xaxis.set_major_locator(where)
        ax.xaxis.set_major_formatter(dates.ConciseDateFormatter(where))
        ax.grid(which="major", color="#e4e4e4", lw=0.5)
        ax.set_axisbelow(True)
        ax.set_xlabel("Local time")
        ax.set_ylabel(f"{NAMES[kind]} ({unit})")
        if len(lines) > 1:
            ax.legend(frameon=False, ncols=1 if len(lines) < 6 else 2, handlelength=1.6)
        fig.savefig(path, dpi=600)


def save_csv(path, lines, unit, x):
    """Every reading in view, one column per channel. Nothing is thinned."""
    cut = []
    for name, _, _, t, v in lines:
        keep = (t >= x[0]) & (t <= x[1])
        t, v = t[keep], v[keep]
        # Two readings can share a second, so number the repeats to keep both.
        nth = np.arange(len(t)) - np.searchsorted(t, t)
        cut.append((name, dict(zip(zip(t, nth), v))))
    times = sorted(set().union(*(d for _, d in cut)))
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        out = csv.writer(f)
        out.writerow(["Local time"] + [f"{name} ({unit})" for name, _ in cut])
        for t in times:
            values = [d.get(t, np.nan) for _, d in cut]
            out.writerow(
                [f"{log_files.seconds_to_time(t[0]):%Y-%m-%d %H:%M:%S}"]
                + ["" if np.isnan(v) else repr(float(v)) for v in values]
            )


def self_test(folder):
    """Checks that every export format works in the packaged app."""
    t = np.arange(0.0, 86400, 60) + 1.7e9
    lines = [("a", "#257de0", False, t, 300 - t % 290), ("b", "#f47230", True, t, t % 7 + 4)]
    for kind in ("pdf", "svg", "png"):
        save_figure(folder / f"check.{kind}", lines, "temp", "K", (t[0], t[-1]), (1, 310), False)
    save_csv(folder / "check.csv", lines, "K", (t[0], t[-1]))
