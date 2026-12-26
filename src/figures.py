"""Draw the figures of the paper as vector PDF files, readable in greyscale."""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import FuncFormatter, PercentFormatter

DARK, LIGHT, INK, GREY = "#1c4f8f", "#f0b040", "#222222", "#767676"
WIDTH = 6.3

plt.rcParams.update({
    "font.family": "serif", "font.serif": ["Palatino Linotype", "Palatino", "DejaVu Serif"],
    "font.size": 9.5, "axes.spines.top": False, "axes.spines.right": False,
    "axes.edgecolor": GREY, "axes.labelcolor": INK, "text.color": INK,
    "xtick.color": INK, "ytick.color": INK, "axes.linewidth": 0.7,
    "grid.color": "#dddddd", "grid.linewidth": 0.6, "axes.axisbelow": True,
    "pdf.fonttype": 42, "legend.frameon": False,
})


def money(value, _=None):
    for limit, suffix in ((1e9, "bn"), (1e6, "m"), (1e3, "k")):
        if value >= limit:
            return f"${value / limit:g}{suffix}"
    return f"${value:g}"


def save(fig, path):
    fig.savefig(path, bbox_inches="tight", metadata={"CreationDate": None})
    plt.close(fig)


def shares(table, labels, path):
    table = table.sort_values("total_share")
    y = np.arange(len(table))
    fig, ax = plt.subplots(figsize=(WIDTH, 3.7))
    for offset, column, colour, name in ((0.2, "incident_share", LIGHT, "Share of incidents"),
                                         (-0.2, "total_share", DARK, "Share of value stolen")):
        ax.barh(y + offset, table[column], height=0.36, color=colour, label=name)
        for position, value in zip(y + offset, table[column]):
            ax.text(value + 0.008, position, f"{value:.1%}", va="center", fontsize=8.5)
    ax.set_yticks(y, table["category"].map(labels))
    ax.xaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    ax.set_xlim(0, 0.72)
    ax.grid(axis="x")
    ax.tick_params(axis="y", length=0)
    ax.legend(loc="lower right")
    save(fig, path)


def medians(table, labels, path):
    table = table.sort_values("median")
    y = np.arange(len(table))
    fig, ax = plt.subplots(figsize=(WIDTH, 2.6))
    ax.hlines(y, table["median_low"], table["median_high"], color=DARK, linewidth=2)
    ax.plot(table["median"], y, "o", color=DARK, markersize=7, markeredgecolor="white")
    for position, value, high in zip(y, table["median"], table["median_high"]):
        ax.text(high * 1.12, position, f"${value / 1e6:.2f}m", va="center", fontsize=8.5)
    ax.set_xscale("log")
    ax.set_xlim(1.8e4, 1.4e7)
    ax.xaxis.set_major_formatter(FuncFormatter(money))
    ax.set_yticks(y, [f"{labels[c]} (n = {n})" for c, n in zip(table["category"], table["with_amount"])])
    ax.set_xlabel("Median loss, log scale")
    ax.grid(axis="x")
    ax.tick_params(axis="y", length=0)
    save(fig, path)


def lorenz(amounts, amounts_without, path):
    fig, ax = plt.subplots(figsize=(4.6, 2.6))
    for values, style, colour, name in ((amounts, "-", DARK, "All incidents"),
                                        (amounts_without, "--", GREY, "Without LuBian")):
        ordered = np.sort(values)
        x = np.arange(len(ordered) + 1) / len(ordered)
        ax.plot(x, np.insert(np.cumsum(ordered), 0, 0) / ordered.sum(), style, color=colour,
                linewidth=1.8, label=name)
    ax.plot([0, 1], [0, 1], ":", color=INK, linewidth=1, label="Equal losses")
    ax.xaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    ax.set(xlabel="Incidents, from smallest to largest loss", ylabel="Share of value stolen",
           xlim=(0, 1.005), ylim=(0, 1.005))
    ax.grid()
    ax.legend(loc="upper left")
    save(fig, path)


def tail(known, table, path):
    fig, (left, right) = plt.subplots(1, 2, figsize=(WIDTH, 2.55), gridspec_kw={"width_ratios": [1.25, 1]})
    for weakness, style, colour, name in (("organisational", "-", DARK, "People, keys, decisions"),
                                          ("technical", "--", "#c77f00", "Code, data, bridges")):
        values = np.sort(known.loc[known["rule_weakness"] == weakness, "amount"].to_numpy())
        left.step(values, 1 - np.arange(len(values)) / len(values), style, where="pre", color=colour,
                  linewidth=1.6, label=name)
    left.set(xscale="log", yscale="log", xlim=(1e4, 6e9), xlabel="Loss, log scale",
             ylabel="Share at least this large")
    left.set_xticks([1e4, 1e6, 1e8])
    left.xaxis.set_major_formatter(FuncFormatter(money))
    left.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:.1%}" if v < 0.01 else f"{v:.0%}"))
    left.grid()
    left.legend(loc="lower left", fontsize=8)
    x = np.arange(len(table))
    right.vlines(x, table["shape_low"], table["shape_high"], color=DARK, linewidth=2)
    right.plot(x, table["shape"], "o", color=DARK, markersize=7, markeredgecolor="white")
    right.axhline(1, color=GREY, linestyle="--", linewidth=1)
    right.text(len(table) - 0.45, 1.55, "Dashed line: above it,\nthe mean is infinite", ha="right", va="center",
               fontsize=8, color=INK)
    right.set_xticks(x, [f"{money(round(t, -5))}\nn = {n}" for t, n in zip(table["threshold"], table["excesses"])],
                     fontsize=8)
    right.set(xlim=(-0.5, len(table) - 0.4), ylim=(0, 1.7), xlabel="Threshold and losses above it",
              ylabel="GPD shape parameter")
    right.grid(axis="y")
    fig.tight_layout(w_pad=1.5)
    save(fig, path)


def forest(table, path):
    table = table.iloc[::-1].reset_index(drop=True)
    fig, ax = plt.subplots(figsize=(WIDTH, 3.7))
    main = table["scenario"] == "Main result"
    for i, row in table.iterrows():
        colour = DARK if main[i] else GREY
        ax.hlines(i, row["low"], row["high"], color=colour, linewidth=2.4 if main[i] else 1.6)
        ax.plot(row["odds_ratio"], i, "D" if main[i] else "o", color=colour, markersize=7,
                markeredgecolor="white")
        ax.text(15.5, i, f"{row['odds_ratio']:.1f} [{row['low']:.1f}, {row['high']:.1f}]", va="center", fontsize=8.5)
    ax.axvline(1, color=INK, linestyle="--", linewidth=1)
    ax.set_xscale("log")
    ax.set_xlim(0.15, 14)
    ax.set_xticks([0.2, 0.5, 1, 2, 5, 10], ["0.2", "0.5", "1", "2", "5", "10"])
    ax.minorticks_off()
    ax.set_yticks(range(len(table)), table["scenario"])
    ax.set_xlabel("Odds ratio, log scale (above 1: more frequent among large losses)")
    ax.grid(axis="x")
    ax.tick_params(axis="y", length=0)
    save(fig, path)


def years(df, path):
    counts = df.groupby(["year", "rule_weakness"]).size().unstack(fill_value=0)
    counts = counts.reindex(range(counts.index.min(), counts.index.max() + 1), fill_value=0)
    fig, ax = plt.subplots(figsize=(WIDTH, 2.6))
    base = np.zeros(len(counts))
    for weakness, colour, hatch, name in (("organisational", DARK, None, "People, keys, decisions"),
                                          ("technical", LIGHT, None, "Code, data, bridges"),
                                          ("unclear", "white", "//////", "Unclear")):
        ax.bar(counts.index, counts[weakness], bottom=base, width=0.72, color=colour, label=name,
               edgecolor=GREY if hatch else "white", linewidth=0.6, hatch=hatch)
        base += counts[weakness].to_numpy()
    for year, total in zip(counts.index, base):
        ax.text(year, total + 4, f"{total:.0f}", ha="center", fontsize=8.5)
    ax.set_xticks(counts.index, [f"{y}*" if y == counts.index[-1] else str(y) for y in counts.index], fontsize=8)
    ax.set_ylabel("Incidents recorded")
    ax.grid(axis="y")
    ax.tick_params(axis="x", length=0)
    ax.legend(loc="upper left")
    save(fig, path)
