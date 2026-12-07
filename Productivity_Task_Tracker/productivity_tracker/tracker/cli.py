"""Command-line interface: interactive menu + non-interactive sub-commands. All errors are handled here."""
import argparse
import sys

from . import analytics
from .config import CATEGORIES, DEFAULT_CSV, PRIORITIES, STATUSES
from .exceptions import TrackerError
from .manager import TaskManager
from .validators import validate_task_id

BANNER = "=" * 78


def format_table(tasks):
    if not tasks:
        return "  (no tasks)"
    head = f"{'ID':>3}  {'Title':<30} {'Category':<9} {'Priority':<8} {'Status':<11} {'Due':<10}"
    lines = [head, "-" * len(head)]
    for t in tasks:
        title = t["title"] if len(t["title"]) <= 30 else t["title"][:27] + "..."
        lines.append(f"{int(t['id']):>3}  {title:<30} {t['category']:<9} {t['priority']:<8} "
                     f"{t['status']:<11} {t['due_date']:<10}")
    return "\n".join(lines)


def print_report(metrics, insights, charts, tables):
    print(BANNER + "\n PRODUCTIVITY REPORT\n" + BANNER)
    for k, val in metrics.items():
        print(f"  {k.replace('_', ' ').title():<28} {val}")
    print("\nBy category:\n" + tables["category"].to_string(index=False))
    print("\nBy priority:\n" + tables["priority"].to_string(index=False))
    print("\nInsights:")
    for line in insights:
        print("  -", line)
    print("\nCharts saved:")
    for p in charts:
        print("  ", p)


def _ask(prompt, default=None):
    text = input(f"{prompt}" + (f" [{default}]" if default else "") + ": ").strip()
    return text or (default or "")


def _ask_choice(prompt, choices, default=None):
    return _ask(f"{prompt} ({'/'.join(choices)})", default)


def interactive(mgr):
    menu = ("\n1) Add task      2) Update task    3) Complete task  4) Delete task\n"
            "5) Search        6) List all       7) Next up (urgency ranking)\n"
            "8) Analytics & charts              9) Export JSON    0) Exit")
    while True:
        print(BANNER + "\n PRODUCTIVITY & TASK TRACKER" + menu)
        try:
            choice = input("Select: ").strip()
            if choice == "1":
                t = mgr.add(_ask("Title"), _ask_choice("Category", CATEGORIES),
                            _ask_choice("Priority", PRIORITIES, "Medium"), _ask("Due date YYYY-MM-DD"),
                            _ask("Description", ""), _ask("Estimated minutes (optional)", ""))
                print(f"Added task #{t['id']}.")
            elif choice == "2":
                tid = validate_task_id(_ask("Task id"))
                field = _ask("Field (title/description/category/priority/status/due_date/est_minutes/actual_minutes)")
                mgr.update(tid, **{field: _ask("New value")})
                print("Updated.")
            elif choice == "3":
                tid = validate_task_id(_ask("Task id"))
                mgr.complete(tid, _ask("Actual minutes spent (optional)", ""))
                print("Marked completed.")
            elif choice == "4":
                tid = validate_task_id(_ask("Task id"))
                if _ask(f"Delete task {tid}? (y/n)", "n").lower() == "y":
                    mgr.delete(tid); print("Deleted.")
            elif choice == "5":
                print(format_table(mgr.search(_ask("Keyword", ""), _ask("Category (blank=any)", "") or None,
                                              _ask("Priority (blank=any)", "") or None,
                                              _ask("Status (blank=any)", "") or None)))
            elif choice == "6":
                print(format_table(mgr.list_sorted(_ask("Sort by id/due/priority/category", "id"))))
            elif choice == "7":
                for t, s in mgr.next_up():
                    print(f"  score {s:>3} | #{t['id']} {t['title']} ({t['priority']}, due {t['due_date']})")
            elif choice == "8":
                print_report(*analytics.full_report(mgr.path))
            elif choice == "9":
                from . import storage
                storage.export_json(mgr.path.with_suffix(".json") if hasattr(mgr.path, "with_suffix")
                                    else str(mgr.path) + ".json", mgr.tasks)
                print("Exported JSON next to the CSV.")
            elif choice == "0":
                print("Goodbye."); return
            else:
                print("Invalid menu choice - enter a number from 0 to 9.")
        except TrackerError as exc:           # expected, user-correctable problems
            print(f"[ERROR] {exc}")
        except (EOFError, KeyboardInterrupt):
            print("\nInput closed - exiting safely."); return


def build_parser():
    p = argparse.ArgumentParser(prog="main.py", description="Productivity & Task Tracker")
    p.add_argument("--file", default=str(DEFAULT_CSV), help="CSV data file")
    sub = p.add_subparsers(dest="command")
    sub.add_parser("menu", help="interactive menu (default)")
    sub.add_parser("demo", help="load sample data and run analysis")
    a = sub.add_parser("add"); a.add_argument("title"); a.add_argument("--category", required=True)
    a.add_argument("--priority", default="Medium"); a.add_argument("--due", required=True)
    a.add_argument("--desc", default=""); a.add_argument("--est", default="")
    u = sub.add_parser("update"); u.add_argument("id"); u.add_argument("field"); u.add_argument("value")
    c = sub.add_parser("complete"); c.add_argument("id"); c.add_argument("--actual", default="")
    d = sub.add_parser("delete"); d.add_argument("id")
    s = sub.add_parser("search"); s.add_argument("keyword", nargs="?", default="")
    s.add_argument("--category"); s.add_argument("--priority"); s.add_argument("--status", choices=STATUSES)
    l = sub.add_parser("list"); l.add_argument("--sort", default="id")
    sub.add_parser("next", help="show most urgent open tasks")
    sub.add_parser("analyze", help="metrics, insights and charts")
    return p


def run(argv=None):
    args = build_parser().parse_args(argv)
    try:
        if args.command == "demo":
            from .sample_data import generate
            generate(args.file)
            print(f"Sample data written to {args.file}")
            print_report(*analytics.full_report(args.file))
            return 0
        mgr = TaskManager(args.file)
        cmd = args.command or "menu"
        if cmd == "menu":
            interactive(mgr)
        elif cmd == "add":
            t = mgr.add(args.title, args.category, args.priority, args.due, args.desc, args.est)
            print(f"Added task #{t['id']}: {t['title']}")
        elif cmd == "update":
            mgr.update(args.id, **{args.field: args.value}); print(f"Task {args.id} updated.")
        elif cmd == "complete":
            mgr.complete(args.id, args.actual); print(f"Task {args.id} completed.")
        elif cmd == "delete":
            mgr.delete(args.id); print(f"Task {args.id} deleted.")
        elif cmd == "search":
            print(format_table(mgr.search(args.keyword, args.category, args.priority, args.status)))
        elif cmd == "list":
            print(format_table(mgr.list_sorted(args.sort)))
        elif cmd == "next":
            for t, sc in mgr.next_up():
                print(f"  score {sc:>3} | #{t['id']} {t['title']} ({t['priority']}, due {t['due_date']})")
        elif cmd == "analyze":
            print_report(*analytics.full_report(args.file))
        return 0
    except TrackerError as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1
