"""Read-only terminal dashboard for independent analog workflow monitoring."""
from collections import Counter
from dataclasses import dataclass
from datetime import datetime
import json
import os
from pathlib import Path
import re
import shutil
import sys
import time

try:
    import psutil
except ImportError:
    psutil = None

RECORDS = {"progress.json", "iterations.json"}
TOOLS = {"docker", "magic", "klayout", "netgen", "ngspice", "xschem", "python3"}
HELP = [
    "↑ / ↓       Select previous / next run and pin it",
    "a           Follow the newest active run automatically",
    "o           Overview with milestones and recent events",
    "l           Recent log output",
    "m           Detailed metrics, verification, pending work",
    "c           Optimization checkpoints, newest first",
    "PgUp/PgDn   Scroll the current view",
    "End         Follow the newest log lines",
    "? / h       Help",
    "q           Quit the dashboard. Workflows keep running.",
    "",
    "An active record has a recent heartbeat. This is separate from PID checks.",
    "Stale progress leaves the process state unconfirmed.",
    "Completed and failed records remain available. No writes or signals are sent.",
]


def read_record(path):
    try:
        with path.open() as stream:
            value = json.load(stream)
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError):
        return {}


def epoch(record, name, default=0):
    value = record.get(name)
    if isinstance(value, (int, float)):
        return value
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp()
        except (ValueError, OverflowError):
            pass
    return default


def duration(seconds):
    if not isinstance(seconds, (float, int)) or not 0 <= seconds < 1e10:
        return "—"
    if seconds < 60:
        return f"{seconds:.1f}s"
    minutes, s = divmod(int(seconds), 60)
    hours, m = divmod(minutes, 60)
    return f"{hours}h {m:02d}m {s:02d}s" if hours else f"{m}m {s:02d}s"


def summary(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True) if isinstance(value, (dict, list)) else str(value)


def pid_namespace(pid="self"):
    try:
        return os.readlink(f"/proc/{pid}/ns/pid")
    except OSError:
        return None


@dataclass
class Run:
    path: Path
    record: dict

    @property
    def name(self):
        return str(self.record.get("run_id") or self.path.parent.name)

    @property
    def updated(self):
        return epoch(self.record, "updated_epoch", epoch(self.record, "updated_at"))

    @property
    def started(self):
        return epoch(self.record, "started_epoch", epoch(self.record, "started_at", self.updated))

    @property
    def iterative(self):
        return self.path.name == "iterations.json" or self.record.get("mode") == "iterations"

    def status(self, now, stale_after):
        value = self.record.get("status", "unknown")
        return "stale" if value == "running" and now-self.updated > stale_after else value


class Discovery:
    def __init__(self, project, selector=None, stale_after=45):
        self.project = project
        self.selector = selector
        self.stale_after = stale_after
        self.paths = set()
        self.explicit = None
        self.scan_due = 0
        if selector:
            requested = Path(selector).expanduser()
            target = requested if requested.is_absolute() else project / requested
            if target.exists() or requested.parent != Path(".") or target.name in RECORDS:
                self.explicit = target.resolve()
                self.selector = None

    def runs(self, now):
        if now >= self.scan_due:
            self.scan_due = now + 3
            if self.explicit:
                self.paths = ({self.explicit} if self.explicit.name in RECORDS else
                              {self.explicit / name for name in RECORDS})
            else:
                self.paths = {Path(folder) / file
                              for folder, _, files in os.walk(self.project / "work")
                              for file in RECORDS.intersection(files)}
        runs = [Run(path, state) for path in self.paths if (state := read_record(path))]
        if self.selector:
            runs = [r for r in runs if self.selector in (r.name, r.path.parent.name)]
        return sorted(runs, key=lambda r: (r.status(now, self.stale_after) != "running",
                                           -r.started, -r.updated, str(r.path)))


def log_path(project, run):
    raw = run.record.get("log")
    candidates = []
    if isinstance(raw, str) and raw:
        path = Path(raw)
        if path.is_absolute():
            candidates.append(path)
            parts = path.parts
            if len(parts) > 3 and parts[1:3] == ("foss", "designs") and project.name in parts[3:]:
                # Translate the IIC bind-mounted project path for Ubuntu.
                candidates.append(project.joinpath(*parts[parts.index(project.name, 3)+1:]))
        else:
            candidates.extend((project / path, run.path.parent / path))
    candidates.append(run.path.parent)
    for path in candidates:
        try:
            resolved = path.resolve()
            if not any(resolved.is_relative_to(root) for root in (project, run.path.parent)):
                continue
            if resolved.is_file():
                return resolved
            if resolved.is_dir():
                logs = [file for file in resolved.glob("*.log")
                        if file.is_file() and file.resolve().is_relative_to(resolved)]
                if logs:
                    return max(logs, key=lambda file: file.stat().st_mtime)
        except OSError:
            continue
    return None


def tail(path, limit=24000):
    if not path:
        return []
    try:
        with path.open("rb") as stream:
            start = max(0, os.fstat(stream.fileno()).st_size-limit)
            stream.seek(start)
            if start:
                stream.readline()
            return stream.read(limit).decode(errors="replace").splitlines()
    except OSError:
        return []


def events(record):
    finished = record.get("completed") or []
    for task in reversed(finished):
        if not isinstance(task, dict):
            yield str(task)
            continue
        result = task.get("status")
        if result is None and "exit_code" in task:
            result = f"exit {task['exit_code']}"
        yield " · ".join(filter(None, (str(task.get("activity", "?")), result,
                                        duration(task["duration_s"]) if "duration_s" in task else None)))
    if record.get("latest_status"):
        yield str(record["latest_status"])


def milestones(run):
    record = run.record
    if record.get("milestones"):
        return [summary(record["milestones"])]
    try:
        with (run.path.parent / "tasks.json").open() as stream:
            tasks = json.load(stream)
    except (OSError, ValueError):
        return [f"{record.get('stage', '—')} · no milestone manifest recorded"]
    if not isinstance(tasks, list):
        return []
    finished = Counter(re.sub(r" \(\d+\.log\)$", "", str(x.get("activity", "")))
                       for x in record.get("completed", []) if isinstance(x, dict))
    stages = {}
    for task in tasks:
        if not isinstance(task, dict):
            continue
        name, activity = task.get("stage", "Unspecified"), task.get("activity", "")
        stage = stages.setdefault(name, [0, 0])
        stage[1] += 1
        if finished[activity]:
            stage[0] += 1
            finished[activity] -= 1
    return [f"{name}: {done}/{total} recorded" for name, (done, total) in stages.items()]


def convergence(run):
    result = []
    for line in reversed(tail(run.path.parent / "convergence.jsonl")):
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if not isinstance(entry, dict):
            continue
        result.append(f"Iteration {entry.get('iteration', '—')} · {entry.get('activity', '')}")
        for key in ("objective", "current_objective", "best_objective", "current_metrics", "best_metrics",
                    "current_verification", "best_verification", "area_um2", "inputs", "improvement"):
            if key in entry:
                result.append(f"  {key}: {summary(entry[key])}")
    return result or ["No convergence checkpoints recorded."]


def resource_summary(project):
    free = shutil.disk_usage(project).free / 2**30
    inside = Path("/.dockerenv").exists() or Path("/run/.containerenv").exists()
    scope = "Linux OS totals visible from container" if inside else "Ubuntu/Linux OS totals"
    if not psutil:
        return f"{scope} · disk free {free:.1f} GiB · CPU/RAM/swap require optional psutil"
    ram, swap = psutil.virtual_memory(), psutil.swap_memory()
    return (f"{scope} · CPU {psutil.cpu_percent():.0f}% · RAM {ram.used/2**30:.1f}/{ram.total/2**30:.1f} GiB"
            f" · swap {swap.used/2**30:.1f}/{swap.total/2**30:.1f} GiB · disk free {free:.1f} GiB")


def process_lines(project, run):
    if not psutil:
        return ["Process resource sampling requires optional psutil."]
    state = run.record
    if state.get("status") != "running":
        return ["No running subprocess reported for this run."]
    namespace = pid_namespace()
    recorded = state.get("pid_namespace")
    candidates = set()
    # Do not interpret a container PID in the observer's namespace.
    if namespace and recorded == namespace:
        for key in ("runner_pid", "subprocess_pid"):
            pid = state.get(key)
            if isinstance(pid, int):
                try:
                    process = psutil.Process(pid)
                    if process.create_time() >= run.started-3:
                        candidates.add(pid)
                        candidates.update(p.pid for p in process.children(recursive=True))
                except psutil.Error:
                    continue
    markers = (str(project), f"/foss/designs/{project.name}")
    rows = []
    for proc in psutil.process_iter(("pid", "name", "cmdline")):
        try:
            info = proc.info
            name = info["name"] or ""
            related = info["pid"] in candidates
            if not related and name in TOOLS and proc.create_time() >= run.started-3:
                # Tool discovery is project-scoped because a Docker daemon
                # does not make container work a child of docker exec.
                cwd = proc.cwd()
                cmd = " ".join(info["cmdline"] or [])
                related = any(marker in cmd or cwd == marker or cwd.startswith(marker+"/")
                              for marker in markers)
            if related:
                rss = proc.memory_info().rss / 2**20
                cpu = proc.cpu_percent()
                peer = pid_namespace(proc.pid)
                scope = "same PID namespace" if peer and peer == namespace else (
                        "other PID namespace" if peer else "PID namespace unavailable")
                rows.append((cpu, f"{info['pid']:>7}  {name:<16}  CPU {cpu:>5.1f}%  RSS {rss:>6.1f} MiB  {scope}"))
        except (OSError, psutil.Error):
            continue
    return ["Project process samples (may include simultaneous runs)"] + (
           [line for _,line in sorted(rows, reverse=True)[:12]] or ["No attributable live process found."])


def render(project, run, view, stale_after, now):
    if view == "Help":
        return HELP
    if not run:
        return [f"Watching {project / 'work'}", "No matching records yet. New runs appear automatically."]
    r = run.record
    status = run.status(now, stale_after)
    counts = r.get("counts") or {}
    done = sum(counts.get(k, 0) for k in ("successful", "failed", "skipped"))
    total = r.get("total")
    pending = max(0, total-done) if isinstance(total,int) else len(r.get("pending") or [])
    age = max(0, now-run.updated) if run.updated else None
    heartbeat = r.get("updated_at", "—")
    lines = [f"{run.name} · {status.upper()} · {r.get('stage', '—')}",
             f"Heartbeat {heartbeat} · age {duration(age)}", f"Record {run.path}"]
    if status == "stale":
        lines.append("Heartbeat is stale. Process state is unconfirmed.")
    if view == "Logs":
        log = log_path(project, run)
        return lines + ["", f"Log {log or 'not recorded or readable'}", *tail(log)[-120:]]
    if view == "Convergence":
        return lines + ["", *convergence(run)]
    operation = f"Operation  {r.get('activity', '—')}"
    command = r.get("subprocess")
    command = " ".join(map(str, command)) if isinstance(command, list) else command or "—"
    lines += ["", operation, f"Subprocess  {command}"]
    if r.get("latest_status"):
        lines.append(f"Tool status  {r['latest_status']}")
    if run.iterative:
        lines.append(f"Iteration {r.get('iteration', '—')} · duration {duration(r.get('iteration_duration_s'))}")
    elif isinstance(total, int) and total > 0:
        fraction = min(1, max(0, done/total))
        bar = "=" * round(fraction*24)
        lines.append(f"[{bar:<24}] {done}/{total}  {fraction:.0%}")
        lines.append(f"Completed {done} · pending {pending} · successful {counts.get('successful',0)}"
                     f" · failed {counts.get('failed',0)} · skipped {counts.get('skipped',0)}")
    eta = r.get("remaining_s") if status == "running" and not run.iterative else None
    lines.append(f"Elapsed {duration(r.get('elapsed_s'))} · operation {duration(r.get('activity_elapsed_s'))}"
                 f" · average {duration(r.get('average_s'))} · ETA {duration(eta)}")
    checkpoint = read_record(run.path.parent / "iterations.json") if not run.iterative else {}
    for key in ("objective", "current_objective", "best_objective", "current_metrics", "best_metrics",
                "current_verification", "best_verification", "area_um2", "improvement"):
        value = r.get(key)
        if value is None or value == {}:
            value = checkpoint.get(key)
        if value is not None and value != {}:
            lines.append(f"{key.replace('_', ' ').capitalize()}  {summary(value)}")
    if view == "Metrics":
        lines += ["", *process_lines(project, run), "", "Pending operations"]
        lines += [f"  {summary(item)}" for item in (r.get("pending") or [])]
        for key in ("inputs", "artifacts"):
            if r.get(key):
                lines += ["", key.capitalize(), summary(r[key])]
        return lines
    lines += ["", "Milestones", *[f"  {x}" for x in milestones(run)],
              "", "Recent execution events", *[f"  {x}" for x in list(events(r))[:7]]]
    log = log_path(project,run)
    if log:
        last_tool = next((line for line in reversed(tail(log)) if line.startswith("EDA tool ")), None)
        if last_tool:
            lines.insert(6, last_tool)
    return lines


def project_root(argument):
    if argument:
        return Path(argument).expanduser().resolve(strict=True)
    here = Path.cwd()
    return next((root for root in (here, *here.parents) if (root/"work").is_dir() or
                 (root/"AGENTS.md").is_file()), Path(__file__).resolve().parents[2])


def dashboard(screen, discovery, refresh):
    import curses

    try:
        curses.curs_set(0)
    except curses.error:
        pass
    screen.keypad(True)
    colors = {}
    if curses.has_colors():
        curses.start_color()
        status_colors = {"running": curses.COLOR_CYAN, "completed": curses.COLOR_GREEN,
                         "failed": curses.COLOR_RED, "stale": curses.COLOR_YELLOW,
                         "interrupted": curses.COLOR_YELLOW}
        try:
            curses.use_default_colors()
            for index, (status, color) in enumerate(status_colors.items(), 1):
                curses.init_pair(index, color, -1)
                colors[status] = curses.color_pair(index)
        except curses.error:
            colors.clear()
    selected, auto, view, offset = None, True, "Overview", 0
    follow_log = True
    shortcuts = {"o":"Overview", "l":"Logs", "m":"Metrics", "c":"Convergence",
                 "?":"Help", "h":"Help"}
    while True:
        now = time.time()
        runs = discovery.runs(now)
        paths = [run.path for run in runs]
        if auto or selected not in paths:
            selected = paths[0] if paths else None
        index = paths.index(selected) if selected in paths else 0
        run = runs[index] if runs else None
        height, width = screen.getmaxyx()
        screen.erase()

        def put(row, col, text, attr=0):
            if 0 <= row < height and col < width-1:
                clean = "".join(ch if ch.isprintable() else " " for ch in str(text))
                try:
                    screen.addnstr(row, col, clean, width-col-1, attr)
                except curses.error:
                    pass

        active = sum(r.status(now, discovery.stale_after) == "running" for r in runs)
        put(0, 0, f"EDA Monitor · {discovery.project.name} · {active} active / {len(runs)} records"
                   f" · {'auto follow' if auto else 'pinned'}", curses.A_REVERSE)
        put(1, 0, resource_summary(discovery.project))
        put(2, 0, f"{view} · ↑↓ runs  a auto  o overview  l logs  m metrics  c convergence  ? help  q quit")
        # Show simultaneous workflows in a short list even while viewing logs.
        list_size = min(5, max(0, height//4-1), len(runs))
        start = min(max(0, index-list_size+1), max(0, len(runs)-list_size))
        for row, item in enumerate(runs[start:start+list_size], 4):
            kind = "iteration" if item.iterative else "batch"
            status = item.status(now, discovery.stale_after)
            put(row, 0, f"{'›' if item.path == selected else ' '} "
                        f"{status:<11} {item.name} · {kind} · {item.record.get('stage', '')}",
                colors.get(status, 0) | (curses.A_BOLD if item.path == selected else 0))
        first = 5+list_size
        visible = max(1, height-first)
        lines = render(discovery.project, run, view, discovery.stale_after, now)
        max_offset = max(0, len(lines)-visible)
        offset = max_offset if view == "Logs" and follow_log else min(offset, max_offset)
        for row, line in enumerate(lines[offset:offset+visible], first):
            put(row, 0, line)
        screen.refresh()
        screen.timeout(round(refresh*1000))
        key = screen.getch()
        if key in (ord("q"), 27):
            return
        if key == ord("a"):
            auto, offset = True, 0
        elif key in (curses.KEY_UP, curses.KEY_DOWN) and paths:
            selected = paths[(index+(-1 if key == curses.KEY_UP else 1)) % len(paths)]
            auto, offset = False, 0
        elif 0 <= key < 128 and chr(key) in shortcuts:
            view, offset, follow_log = shortcuts[chr(key)], 0, True
        elif key == curses.KEY_NPAGE:
            offset, follow_log = offset+visible, False
        elif key == curses.KEY_PPAGE:
            offset, follow_log = max(0, offset-visible), False
        elif key == curses.KEY_END:
            follow_log = True


def add_arguments(parser):
    parser.add_argument("--project", help="Project root (defaults to current project)")
    parser.add_argument("--run", help="Run identifier, directory or progress record")
    parser.add_argument("--refresh", type=float, default=1.0, help="Dashboard refresh interval in seconds")
    parser.add_argument("--stale-after", type=float, default=45.0, help="Heartbeat freshness threshold in seconds")
    parser.add_argument("--plain", action="store_true", help="Use plain text")
    parser.add_argument("--once", action="store_true", help="Print a plain-text snapshot and exit")


def launch(args):
    if not 0.1 <= args.refresh <= 60 or not 1 <= args.stale_after <= 3600:
        raise SystemExit("Set --refresh to 0.1–60 s and --stale-after to 1–3600 s.")
    project = project_root(args.project)
    if not project.is_dir():
        raise SystemExit(f"Project must be a directory: {project}")
    discovery = Discovery(project, args.run, args.stale_after)
    if not args.plain and not args.once and sys.stdin.isatty() and sys.stdout.isatty() and os.environ.get("TERM") not in (None, "dumb"):
        try:
            import curses
            return curses.wrapper(dashboard, discovery, args.refresh)
        except (ImportError, curses.error) as error:
            print(f"Dashboard terminal setup unavailable ({error}); using plain text.", file=sys.stderr)
    previous = None
    while True:
        now = time.time()
        runs = discovery.runs(now)
        header = [f"{project.name} · {r.name} · {r.status(now,args.stale_after)}"
                  f" · {r.record.get('stage', '—')} · {r.record.get('activity', '—')}"
                  for r in runs]
        changed = tuple((r.path, r.updated, r.status(now,args.stale_after)) for r in runs)
        if changed != previous:
            print("\n".join(header or [f"{project.name} · waiting for workflow records"]), flush=True)
            if runs:
                print("\n".join(render(project,runs[0],"Overview",args.stale_after,now)), flush=True)
            previous = changed
        if args.once:
            return
        time.sleep(max(args.refresh, 3))
