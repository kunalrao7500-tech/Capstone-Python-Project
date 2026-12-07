"""Productivity analysis with Pandas + Matplotlib charts and generated insights."""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")                      # headless: write PNGs without a display
import matplotlib.pyplot as plt
import pandas as pd

from .config import CATEGORIES, CHART_DIR, DEFAULT_CSV, PRIORITIES
from .exceptions import StorageError
from . import storage

# Palette (validated categorical order from the dataviz skill's reference palette)
BLUE, ORANGE, AQUA, MAGENTA = "#257de0", "#f47230", "#00b894", "#ee7fac"
INK, MUTED, GRID = "#191919", "#666666", "#e6e6e6"


def load_dataframe(path=DEFAULT_CSV):
    rows = storage.load_csv(path)
    if not rows:
        raise StorageError("No task records found - add tasks or run `python main.py demo` first.")
    df = pd.DataFrame(rows)
    for col in ["created_date", "due_date", "completed_date"]:
        df[col] = pd.to_datetime(df[col], errors="coerce")
    for col in ["est_minutes", "actual_minutes"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df["id"] = df["id"].astype(int)
    df["is_done"] = df["status"].eq("Completed")
    df["days_to_complete"] = (df["completed_date"] - df["created_date"]).dt.days
    df["on_time"] = df["is_done"] & (df["completed_date"] <= df["due_date"])
    return df


def compute_metrics(df, today=None):
    today = pd.Timestamp(today or pd.Timestamp.today().normalize())
    done = df[df["is_done"]]
    open_ = df[~df["is_done"]]
    both = done.dropna(subset=["est_minutes", "actual_minutes"])
    both = both[both["est_minutes"] > 0]
    return {
        "total_tasks": int(len(df)),
        "completed": int(len(done)),
        "in_progress": int((df["status"] == "In Progress").sum()),
        "pending": int((df["status"] == "Pending").sum()),
        "completion_rate_pct": round(100 * len(done) / len(df), 1),
        "on_time_rate_pct": round(100 * done["on_time"].mean(), 1) if len(done) else 0.0,
        "overdue_open": int((open_["due_date"] < today).sum()),
        "avg_days_to_complete": round(done["days_to_complete"].mean(), 1) if len(done) else 0.0,
        "total_hours_logged": round(done["actual_minutes"].sum() / 60, 1),
        "estimate_accuracy_pct": round(100 * (both["actual_minutes"] / both["est_minutes"]).mean(), 1)
        if len(both) else 0.0,
        "productivity_score": _score(df, today),
    }


def _score(df, today):
    """0-100 score = 50% completion rate + 30% on-time rate (of completed) - 20% overdue share."""
    done = df[df["is_done"]]
    comp = len(done) / len(df)
    ontime = done["on_time"].mean() if len(done) else 0
    overdue = ((~df["is_done"]) & (df["due_date"] < today)).sum() / len(df)
    return round(max(0, min(100, 100 * (0.5 * comp + 0.3 * ontime + 0.2 * (1 - overdue)))), 1)


def category_summary(df):
    g = df.groupby("category").agg(total=("id", "count"), completed=("is_done", "sum"),
                                   avg_days=("days_to_complete", "mean"))
    g["completion_rate_pct"] = (100 * g["completed"] / g["total"]).round(1)
    g["avg_days"] = g["avg_days"].round(1)
    return g.reindex([c for c in CATEGORIES if c in g.index]).reset_index()


def priority_summary(df):
    g = df.groupby("priority").agg(total=("id", "count"), completed=("is_done", "sum"),
                                   on_time=("on_time", "sum"))
    g["completion_rate_pct"] = (100 * g["completed"] / g["total"]).round(1)
    g["on_time_pct_of_done"] = (100 * g["on_time"] / g["completed"].replace(0, float("nan"))).astype(float).round(1)
    return g.reindex(PRIORITIES).reset_index()


def weekly_trend(df):
    created = df.set_index("created_date").resample("W-SUN").size().rename("created")
    comp = (df[df["is_done"]].set_index("completed_date").resample("W-SUN").size().rename("completed"))
    out = pd.concat([created, comp], axis=1).fillna(0).astype(int)
    out["completion_ratio_pct"] = (100 * out["completed"] / out["created"].replace(0, float("nan"))).astype(float).round(1)
    out.index.name = "week_ending"
    # drop trailing weeks that begin after the last recorded activity (they would show a false drop to 0)
    last_activity = max(df["created_date"].max(), df["completed_date"].max())
    out = out[out.index - pd.Timedelta(days=6) <= last_activity]
    return out.reset_index()


def weekday_pattern(df):
    d = df[df["is_done"]].copy()
    d["weekday"] = d["completed_date"].dt.day_name()
    order = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    return d["weekday"].value_counts().reindex(order, fill_value=0).rename_axis("weekday").reset_index(name="completed")


def generate_insights(df, metrics):
    cat, pri, wk = category_summary(df), priority_summary(df), weekday_pattern(df)
    best, worst = cat.loc[cat["completion_rate_pct"].idxmax()], cat.loc[cat["completion_rate_pct"].idxmin()]
    busiest = wk.loc[wk["completed"].idxmax()]
    lines = [
        f"Overall completion rate is {metrics['completion_rate_pct']}% ({metrics['completed']} of {metrics['total_tasks']} tasks); "
        f"{metrics['on_time_rate_pct']}% of completed tasks were finished on or before the due date.",
        f"Strongest category: {best['category']} ({best['completion_rate_pct']}% complete). "
        f"Weakest: {worst['category']} ({worst['completion_rate_pct']}%).",
        f"Most tasks are completed on {busiest['weekday']} ({int(busiest['completed'])} tasks); "
        f"weekend completions total {int(wk[wk['weekday'].isin(['Saturday','Sunday'])]['completed'].sum())}.",
    ]
    p = pri.dropna(subset=["completion_rate_pct"])
    if len(p):
        lo = p.loc[p["completion_rate_pct"].idxmin()]
        lines.append(f"Lowest completion by priority: {lo['priority']} ({lo['completion_rate_pct']}%).")
    acc = metrics["estimate_accuracy_pct"]
    if acc:
        lines.append(f"Tasks take {acc}% of their estimated time on average - "
                     + ("estimates are optimistic; add a buffer." if acc > 105 else
                        "estimates are conservative." if acc < 95 else "estimates are well calibrated."))
    if metrics["overdue_open"]:
        lines.append(f"{metrics['overdue_open']} open task(s) are overdue - review them first.")
    return lines


# ----------------------------- charts -----------------------------
def _style(ax, title, xlabel, ylabel):
    ax.set_title(title, loc="left", fontsize=13, fontweight="bold", color=INK, pad=12)
    ax.set_xlabel(xlabel, color=MUTED)
    ax.set_ylabel(ylabel, color=MUTED)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.tick_params(colors=MUTED, length=0)


def _save(fig, out_dir, name):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / name
    fig.tight_layout()
    fig.savefig(path, dpi=140, facecolor="white")
    plt.close(fig)
    return path


def make_charts(df, out_dir=CHART_DIR):
    paths = []
    # 1. Weekly created vs completed trend
    wk = weekly_trend(df)
    fig, ax = plt.subplots(figsize=(9, 4.6))
    ax.plot(wk["week_ending"], wk["created"], color=ORANGE, lw=2, marker="o", ms=5, mec="white", mew=1.5)
    ax.plot(wk["week_ending"], wk["completed"], color=BLUE, lw=2, marker="o", ms=5, mec="white", mew=1.5)
    ax.text(wk["week_ending"].iloc[-1], wk["created"].iloc[-1], "  Created", color=INK, va="center", fontsize=9)
    ax.text(wk["week_ending"].iloc[-1], wk["completed"].iloc[-1] - 0.25, "  Completed", color=INK, va="center", fontsize=9)
    ax.set_xlim(right=wk["week_ending"].iloc[-1] + pd.Timedelta(days=16))
    _style(ax, "Weekly task completion trend", "Week ending", "Tasks per week")
    fig.autofmt_xdate()
    paths.append(_save(fig, out_dir, "01_weekly_completion_trend.png"))

    # 2. Completion rate by category
    cat = category_summary(df)
    fig, ax = plt.subplots(figsize=(8, 4.6))
    bars = ax.bar(cat["category"], cat["completion_rate_pct"], color=BLUE, width=0.55)
    for b, (_, r) in zip(bars, cat.iterrows()):
        ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 1.5,
                f"{r['completion_rate_pct']:.0f}%\n({int(r['completed'])}/{int(r['total'])})",
                ha="center", fontsize=9, color=INK)
    ax.set_ylim(0, 115)
    _style(ax, "Completion rate by category", "Category", "% of tasks completed")
    paths.append(_save(fig, out_dir, "02_completion_by_category.png"))

    # 3. Status mix by priority (stacked)
    st = df.groupby(["priority", "status"]).size().unstack(fill_value=0).reindex(PRIORITIES).fillna(0)
    fig, ax = plt.subplots(figsize=(8, 4.6))
    bottom = pd.Series(0, index=st.index)
    for status, color in [("Completed", BLUE), ("In Progress", AQUA), ("Pending", ORANGE)]:
        vals = st.get(status, pd.Series(0, index=st.index))
        ax.bar(st.index, vals, bottom=bottom, color=color, width=0.55, label=status, edgecolor="white", linewidth=2)
        bottom = bottom + vals
    ax.set_ylim(0, bottom.max() * 1.18)
    ax.legend(frameon=False, ncols=3, loc="upper right", labelcolor=INK)
    _style(ax, "Task status by priority", "Priority", "Number of tasks")
    paths.append(_save(fig, out_dir, "03_status_by_priority.png"))

    # 4. Weekday pattern
    wd = weekday_pattern(df)
    fig, ax = plt.subplots(figsize=(8, 4.6))
    top = wd["completed"].max()
    colors = [BLUE if c == top else "#a9c9f0" for c in wd["completed"]]
    bars = ax.bar(wd["weekday"].str[:3], wd["completed"], color=colors, width=0.55)
    for b, c in zip(bars, wd["completed"]):
        ax.text(b.get_x() + b.get_width() / 2, c + 0.2, str(c), ha="center", fontsize=9, color=INK)
    _style(ax, "Tasks completed by weekday", "Weekday", "Tasks completed")
    paths.append(_save(fig, out_dir, "04_weekday_pattern.png"))

    # 5. Estimated vs actual minutes
    d = df[df["is_done"]].dropna(subset=["est_minutes", "actual_minutes"])
    fig, ax = plt.subplots(figsize=(6.4, 5.2))
    ax.scatter(d["est_minutes"], d["actual_minutes"], color=BLUE, s=42, edgecolor="white", linewidth=1.2, alpha=0.9)
    lim = max(d["est_minutes"].max(), d["actual_minutes"].max()) * 1.05 if len(d) else 100
    if not len(d):
        ax.text(lim / 2, lim / 2, "No completed tasks with time logged yet", ha="center", color=MUTED)
    ax.plot([0, lim], [0, lim], color=MUTED, lw=1.2, ls="--")
    ax.text(lim * 0.62, lim * 0.56, "actual = estimate", color=MUTED, fontsize=9, rotation=35)
    ax.set_xlim(0, lim); ax.set_ylim(0, lim)
    _style(ax, "Estimated vs actual time", "Estimated minutes", "Actual minutes")
    ax.grid(axis="x", color=GRID, linewidth=0.8)
    paths.append(_save(fig, out_dir, "05_estimate_vs_actual.png"))
    return paths


def full_report(path=DEFAULT_CSV, today=None, out_dir=CHART_DIR):
    """Run the whole analysis and return (metrics, insights, chart_paths, tables)."""
    df = load_dataframe(path)
    metrics = compute_metrics(df, today)
    tables = {"category": category_summary(df), "priority": priority_summary(df),
              "weekly": weekly_trend(df), "weekday": weekday_pattern(df)}
    return metrics, generate_insights(df, metrics), make_charts(df, out_dir), tables
