"""One kind of chart: a dot for the value, a line for its 95% interval."""
import matplotlib

matplotlib.use("Agg")  # draw to files, no window
import matplotlib.pyplot as plt  # noqa: E402

BLUE, INK, GREY, GRID = "#257de0", "#191919", "#666666", "#e3e3e3"


def dot_chart(table, title, note, path):
    """table: {row name: {metric: (value, low, high)}}"""
    panels = [("f1", "F1 (higher is better)"), ("safe flagged", "Safe texts flagged (lower is better)")]
    names = list(table)
    height = 1.6 + 0.42 * len(names)
    figure, axes = plt.subplots(1, 2, figsize=(10, height), sharey=True)
    figure.subplots_adjust(left=0.21, right=0.975, wspace=0.1, top=1 - 0.8 / height, bottom=0.65 / height)
    for axis, (metric, label) in zip(axes, panels):
        for y, name in enumerate(names):
            value, low, high = table[name][metric]
            axis.plot([low, high], [y, y], color=BLUE, alpha=0.35, linewidth=4, solid_capstyle="round")
            axis.plot(value, y, "o", color=BLUE, markersize=10, markeredgecolor="white", markeredgewidth=2)
            text = f"{value:.2f}" if metric == "f1" else f"{value:.0%}"
            axis.annotate(text, (value, y), (0, 8), textcoords="offset points", ha="center", color=INK, fontsize=9)
        axis.set_xlim(-0.03, 1.03)
        axis.set_xticks([0, 0.25, 0.5, 0.75, 1], ["0", "0.25", "0.5", "0.75", "1"] if metric == "f1"
                        else ["0%", "25%", "50%", "75%", "100%"])
        axis.set_xlabel(label, color=GREY)
        axis.grid(axis="x", color=GRID, linewidth=1)
        axis.set_axisbelow(True)
        axis.tick_params(length=0, colors=GREY)
        axis.spines[:].set_visible(False)
    axes[0].set_ylim(len(names) - 0.5, -0.7)
    axes[0].set_yticks(range(len(names)), names, color=INK, fontsize=10)
    figure.text(0.012, 1 - 0.15 / height, title, va="top", color=INK, fontsize=13, fontweight="bold")
    figure.text(0.012, 1 - 0.45 / height, note, va="top", color=GREY, fontsize=9)
    figure.savefig(path, dpi=160, facecolor="white", metadata={"Software": None})
    plt.close(figure)
