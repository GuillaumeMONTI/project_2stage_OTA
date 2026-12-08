"""Standard-library workflow runner and independent terminal monitor."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time


def process_identity():
    try:
        namespace = os.readlink("/proc/self/ns/pid")
    except OSError:
        namespace = None
    return {"runner_pid": os.getpid(), "pid_namespace": namespace}


def stamp():
    return datetime.now(timezone.utc).isoformat()


def publish(path, state):
    state["updated_at"] = stamp()
    state["updated_epoch"] = time.time()
    scratch = path.with_suffix(".tmp")
    scratch.write_text(json.dumps(state, indent=2) + "\n")
    scratch.replace(path)


def describe(state):
    counts = state["counts"]
    done, total = sum(counts.values()), state["total"]
    progress = ""
    if total:
        fill = 20 * done // total
        progress = f"[{'='*fill}{'.'*(20-fill)}] {done}/{total} {100*done/total:.0f}% "
    eta = state.get("remaining_s")
    average = state.get("average_s")
    step = state.get("activity_elapsed_s", 0)
    return (f"{state['stage']} {progress}{state['activity']} ({step:.0f}s) "
            f"| {state['elapsed_s']:.0f}s total | "
            f"{counts['successful']} ok, {counts['failed']} failed, {counts['skipped']} skipped"
            + (f" | avg {average:.1f}s/task" if average is not None else "")
            + (f" | ETA ~{eta:.0f}s" if eta is not None else "")
            + (f" | {state['latest_status']}" if state.get("latest_status") else "")
            + (f" | {state['log']}" if state.get("log") else ""))


def last_tool_line(log):
    with log.open("rb") as stream:
        stream.seek(max(0, log.stat().st_size-4096))
        lines = stream.read().decode(errors="replace").splitlines()
    return next((line for line in reversed(lines) if line.startswith("EDA tool ")), None)


def iteration_record(directory, record):
    """Update an iterative run from measured checkpoints supplied by its caller."""
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / "iterations.json"
    previous = json.loads(path.read_text()) if path.exists() else {}
    epoch = time.time()
    state = dict(run_id=directory.name, started_at=previous.get("started_at", stamp()),
                 started_epoch=previous.get("started_epoch", epoch), mode="iterations")
    state.update(record)
    state["elapsed_s"] = epoch-state["started_epoch"]
    state.setdefault("status", "running")
    state.setdefault("remaining_s", None)
    state.setdefault("pending", [])
    with (directory / "convergence.jsonl").open("a") as stream:
        stream.write(json.dumps(dict(state, recorded_at=stamp())) + "\n")
    publish(path, state)
    print(iteration_description(state), flush=True)


def iteration_description(state):
    return (f"{state.get('stage', 'optimization')} iteration {state.get('iteration', '?')} "
            f"| {state.get('activity', '')} | {state['elapsed_s']:.0f}s total | "
            f"current {state.get('current_verification', {})} | "
            f"best {state.get('best_verification', {})}")



def run(directory, tasks):
    directory.mkdir(parents=True, exist_ok=True)
    status = directory / "progress.json"
    if status.exists():
        raise FileExistsError(f"Choose a new run directory: {status}")
    start = time.monotonic()
    durations = []
    state = dict(run_id=directory.name, started_at=stamp(), status="running",
                 stage="workflow", activity="starting", elapsed_s=0, total=len(tasks),
                 counts=dict(successful=0, failed=0, skipped=0), completed=[],
                 pending=[t["activity"] for t in tasks], iteration=None,
                 current_verification={}, best_verification={}, artifacts=[], **process_identity())
    child = None

    def stop(signum, frame):
        raise KeyboardInterrupt

    prior = signal.signal(signal.SIGTERM, stop)
    try:
        for index, task in enumerate(tasks):
            log = directory / f"{index+1:02d}.log"
            begin = time.monotonic()
            state.update(stage=task["stage"], activity=task["activity"], log=str(log),
                         subprocess=task["command"], latest_status="started")
            with log.open("wb") as stream:
                child = subprocess.Popen(task["command"], stdout=stream, stderr=subprocess.STDOUT,
                                         start_new_session=True)
                state["subprocess_pid"] = child.pid
                while True:
                    state["elapsed_s"] = time.monotonic() - start
                    state["activity_elapsed_s"] = time.monotonic() - begin
                    publish(status, state)
                    print(describe(state), flush=True)
                    try:
                        result = child.wait(timeout=15)
                        break
                    except subprocess.TimeoutExpired:
                        state["latest_status"] = last_tool_line(log) or f"subprocess still running; {log.stat().st_size} log bytes"
                child = None
            durations.append(time.monotonic() - begin)
            outcome = "successful" if result == 0 else "failed"
            state["counts"][outcome] += 1
            state["completed"].append(dict(activity=task["activity"], exit_code=result,
                                           duration_s=durations[-1], log=str(log)))
            state["pending"].pop(0)
            state["average_s"] = sum(durations) / len(durations)
            state["remaining_s"] = state["average_s"] * len(state["pending"])
            state["artifacts"].extend(path for path in task.get("artifacts", []) if Path(path).exists())
        state["status"] = "failed" if state["counts"]["failed"] else "completed"
    except KeyboardInterrupt:
        if child is not None and child.poll() is None:
            os.killpg(child.pid, signal.SIGTERM)
        state["status"] = "interrupted"
        raise
    except Exception:
        state["status"] = "failed"
        raise
    finally:
        state.update(elapsed_s=time.monotonic()-start, subprocess=None, subprocess_pid=None,
                     latest_status=state["status"], remaining_s=None)
        publish(status, state)
        signal.signal(signal.SIGTERM, prior)
        print(describe(state), flush=True)
    return bool(state["counts"]["failed"])


def observed_futures(futures, directory, stage, *, skipped=0, failed=lambda result: False):
    """Yield finished futures' values while recording a finite parallel batch."""
    from concurrent.futures import FIRST_COMPLETED, wait

    pending = set(futures)
    start = time.monotonic()
    counts = dict(successful=0, failed=0, skipped=skipped)
    state = dict(run_id=directory.name, started_at=stamp(), status="running",
                 stage=stage, counts=counts, total=len(pending)+skipped,
                 subprocess="ngspice workers" if stage in {"PVT", "Monte Carlo"} or "ngspice" in stage else None,
                 completed=[], pending=list(futures.values()), artifacts=[], log=str(directory), **process_identity())
    status = directory / "progress.json"
    last_print = -float("inf")
    try:
        while pending:
            state.update(activity="worker batch", elapsed_s=time.monotonic()-start)
            publish(status, state)
            if state["elapsed_s"]-last_print >= 15:
                print(describe(state), flush=True)
                last_print = state["elapsed_s"]
            done, pending = wait(pending, timeout=15, return_when=FIRST_COMPLETED)
            for future in done:
                label = futures[future]
                try:
                    value = future.result()
                except Exception:
                    counts["failed"] += 1
                    raise
                outcome = "failed" if failed(value) else "successful"
                counts[outcome] += 1
                state["completed"].append(dict(activity=label, status=outcome))
                state["pending"].remove(label)
                elapsed = time.monotonic()-start
                finished = counts["successful"]+counts["failed"]
                state["average_s"] = elapsed/finished
                state["remaining_s"] = state["average_s"]*len(state["pending"])
                yield label, value
        state["status"] = "failed" if counts["failed"] else "completed"
    except (KeyboardInterrupt, GeneratorExit):
        state["status"] = "interrupted"
        raise
    except Exception:
        state["status"] = "failed"
        raise
    finally:
        state.update(activity=state["status"], subprocess=None, remaining_s=None,
                     elapsed_s=time.monotonic()-start)
        publish(status, state)
        print(describe(state), flush=True)



def monitor(path, once):
    previous = None
    while True:
        if path.exists():
            state = json.loads(path.read_text())
            stale = (state["status"] == "running" and time.time()-state["updated_epoch"] > 45)
            summary = iteration_description(state) if state.get("mode") == "iterations" else describe(state)
            line = f"{'stale heartbeat, process unconfirmed' if stale else state['status']} | {summary}"
            if line != previous:
                print(line, flush=True)
                previous = line
            if state["status"] != "running":
                break
        elif previous is None:
            previous = f"Waiting for {path}"
            print(previous, flush=True)
        if once:
            break
        time.sleep(3)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    runner = sub.add_parser("run")
    runner.add_argument("directory", type=Path)
    runner.add_argument("manifest", type=Path)
    watch = sub.add_parser("monitor")
    watch.add_argument("status", type=Path)
    watch.add_argument("--once", action="store_true")
    record = sub.add_parser("record-iteration")
    record.add_argument("directory", type=Path)
    record.add_argument("measurement", type=Path)
    from workflow_dashboard import add_arguments, launch
    screen = sub.add_parser("dashboard", help="Independent interactive terminal dashboard")
    add_arguments(screen)
    args = parser.parse_args()
    if args.action == "dashboard":
        try:
            launch(args)
        except KeyboardInterrupt:
            pass
        sys.exit(0)
    if args.action == "run":
        sys.exit(run(args.directory, json.loads(args.manifest.read_text())))
    if args.action == "record-iteration":
        iteration_record(args.directory, json.loads(args.measurement.read_text()))
    else:
        monitor(args.status, args.once)
