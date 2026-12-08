"""Run nominal OTA task manifests concurrently with independent status."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"layout/scripts"))
from workflow_progress import observed_futures


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory",type=Path)
    parser.add_argument("--jobs",type=int,default=4)
    args = parser.parse_args()
    directory = args.directory
    if (directory/"progress.json").exists():
        raise FileExistsError("Use a new status directory for a new attempt")
    tasks = json.loads((directory/"tasks.json").read_text())

    def execute(index, task):
        with (directory/f"{index+1:02d}.log").open("w") as log:
            return subprocess.run(task["command"],stdout=log,stderr=subprocess.STDOUT).returncode

    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        futures = {pool.submit(execute,i,task):f"{task['activity']} ({i+1:02d}.log)"
                   for i,task in enumerate(tasks)}
        stages = {task["stage"] for task in tasks}
        stage = next(iter(stages)) if len(stages)==1 else "ngspice workflow"
        cached = directory/"reused_checkpoints.json"
        skipped = len(json.loads(cached.read_text())) if cached.is_file() else 0
        results = list(observed_futures(futures,directory,stage,skipped=skipped,failed=lambda code:code!=0))
    return any(code for _,code in results)


if __name__ == "__main__":
    raise SystemExit(main())
