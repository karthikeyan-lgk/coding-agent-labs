"""Grade one finished run: copy the workspace, add the hidden tests, run both suites, count.

  python3 grade.py <workspace> <t1|t2|t3> [--run-id ID]   (appends to out/grades.jsonl)

The hidden tests never enter the agent's workspace; they are copied into a clean copy here.
"""
import argparse
import json
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

LAB = Path(__file__).resolve().parent
UV = shutil.which("uv") or str(Path.home() / ".local/bin/uv")


def pytest_counts(cwd: Path, target: str, extra_path: str = "") -> dict:
    xml = cwd / f"_{Path(target).name}.xml"
    env_path = f"{cwd}:{extra_path}" if extra_path else str(cwd)
    subprocess.run([UV, "run", "-q", "--no-project", "--with", "pytest", "python", "-m", "pytest", "-q",
                    "-p", "no:cacheprovider", target, f"--junitxml={xml}", "-o", "testpaths="],
                   cwd=cwd, env={"PYTHONPATH": env_path, "PATH": "/usr/bin:/bin", "HOME": str(Path.home())},
                   capture_output=True, text=True, timeout=600)
    if not xml.exists():
        return {"passed": 0, "total": 0, "error": "pytest did not run"}
    root = ET.parse(xml).getroot()
    suite = root if root.tag == "testsuite" else root.find("testsuite")
    total = int(suite.get("tests", 0))
    bad = int(suite.get("failures", 0)) + int(suite.get("errors", 0)) + int(suite.get("skipped", 0))
    failed = [f"{c.get('classname')}::{c.get('name')}" for c in suite.iter("testcase")
              if c.find("failure") is not None or c.find("error") is not None]
    return {"passed": total - bad, "total": total, "failed": failed}


def grade(workspace: Path, task: str) -> dict:
    with tempfile.TemporaryDirectory(prefix="avc_grade_", dir=Path.home() / ".cache") as tmp:
        clean = Path(tmp) / "repo"
        shutil.copytree(workspace, clean, ignore=shutil.ignore_patterns(".git", "__pycache__", ".pytest_cache",
                                                                       "hidden"))
        visible = pytest_counts(clean, "tests")
        hidden_dir = clean / "hidden"
        shutil.copytree(LAB / "hidden_tests" / task, hidden_dir, ignore=shutil.ignore_patterns("__pycache__"))
        hidden = pytest_counts(clean, "hidden", extra_path=str(hidden_dir))
    return {"task": task, "visible": visible, "hidden": hidden}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("workspace", type=Path)
    ap.add_argument("task", choices=["t1", "t2", "t3"])
    ap.add_argument("--run-id")
    a = ap.parse_args()
    result = grade(a.workspace.resolve(), a.task)
    if a.run_id:
        result["run_id"] = a.run_id
        with open(LAB / "out" / "grades.jsonl", "a") as f:
            f.write(json.dumps(result) + "\n")
    print(json.dumps({k: (v if k != "hidden" and k != "visible" else {x: v[x] for x in ("passed", "total")})
                      for k, v in result.items()}))
