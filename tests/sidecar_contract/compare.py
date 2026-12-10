"""Compare two locally built sidecars with disposable loopback state."""
import argparse
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile
import time
from urllib.request import Request, urlopen


def request(base, path, body=None):
    data = None if body is None else json.dumps(body).encode()
    req = Request(base + path, data, {"Content-Type": "application/json"})
    with urlopen(req, timeout=5) as response:
        return json.load(response)


@contextmanager
def sidecar(executable, state):
    with tempfile.TemporaryFile() as log:
        command = [str(executable), "--port", "0", "--jobs-dir", str(state / "jobs"),
                   "--chats-dir", str(state / "chats"), "--jobs-provider", "template",
                   "--idle-exit", "3"]
        proc = subprocess.Popen(command, cwd=executable.parent, stdout=log,
                                stderr=subprocess.STDOUT)
        try:
            deadline = time.monotonic() + 20
            while time.monotonic() < deadline:
                log.seek(0)
                output = log.read().decode("utf-8", errors="replace")
                match = re.search(r"listening on (http://127\.0\.0\.1:\d+)", output)
                if match:
                    yield match[1]
                    if proc.wait(timeout=15):
                        raise RuntimeError("sidecar returned nonzero during idle exit")
                    return
                if proc.poll() is not None:
                    break
                time.sleep(0.1)
            raise RuntimeError("sidecar failed to start: " + output)
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=10)


def inspect(base):
    health = request(base, "/health")
    assert (health["ok"], health["protocol"], health["version"]) == (True, 1, "0.24.1")
    good = request(base, "/analyze", {"code": "set n 1\nprint n\nend", "links": [], "ipt": 2})
    bad = request(base, "/analyze", {"code": "jump 999 always 0 0\nend",
                                      "links": [], "ipt": 2})
    assert good["ok"] and good["errors"] == 0, good
    assert bad["errors"] > 0, bad
    return {
        "health_keys": sorted(health),
        "analyze_keys": sorted(good),
        "finding_ids": sorted(x["rid"] for x in bad["findings"]),
        "capability_keys": sorted(request(base, "/capabilities")),
    }


def job(base, threshold):
    response = request(base, "/jobs", {
        "desc": f"容器里铜够 {threshold} 就打印",
        "links": [{"name": "container1", "x": 1, "y": 2},
                  {"name": "message1", "x": 3, "y": 4}],
        "ipt": 2,
    })
    jid = response["id"]
    for _ in range(100):
        current = request(base, "/jobs?id=" + jid)["job"]
        if current["state"] in ("done", "failed", "rejected", "cancelled"):
            assert current["state"] == "done", current
            return jid, current["code"]
        time.sleep(0.1)
    raise RuntimeError("job did not finish")


def cli(executable):
    result = subprocess.run([str(executable), "--plan", "容器里铜够 100 就打印"],
                            cwd=executable.parent, capture_output=True, check=True, timeout=25)
    return json.loads(result.stdout.decode("utf-8-sig"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("baseline", "candidate", "baseline_rules", "candidate_rules"):
        parser.add_argument(name, type=lambda value: Path(value).resolve(strict=True))
    args = parser.parse_args()

    def digest(path):
        return hashlib.sha256(path.read_bytes()).hexdigest()

    with tempfile.TemporaryDirectory(prefix="mai-sidecar-contract-") as temp:
        state = Path(temp)
        chat_dir = state / "chats"
        chat_dir.mkdir()
        chat = {"id": "contractchat", "title": "Boundary fixture", "state": "idle",
                "messages": [{"role": "user", "content": "persisted fixture"}]}
        (chat_dir / "contractchat.json").write_text(json.dumps(chat), encoding="utf-8")
        with sidecar(args.baseline, state) as base:
            baseline = inspect(base)
            jid, old_code = job(base, 100)
            assert request(base, "/chat?id=contractchat")["chat"]["messages"] == chat["messages"]
        with sidecar(args.candidate, state) as base:
            candidate = inspect(base)
            assert request(base, "/jobs?id=" + jid)["job"]["code"] == old_code
            assert request(base, "/chat?id=contractchat")["chat"]["messages"] == chat["messages"]
            new_id, new_code = job(base, 200)
        with sidecar(args.baseline, state) as base:
            assert request(base, "/jobs?id=" + new_id)["job"]["code"] == new_code
            assert request(base, "/chat?id=contractchat")["chat"]["messages"] == chat["messages"]
        old_plan = cli(args.baseline)
        new_plan = cli(args.candidate)
        changed_cli_keys = sorted(key for key in old_plan.keys() | new_plan.keys()
                                  if key not in old_plan or key not in new_plan
                                  or old_plan[key] != new_plan[key])
        result = {
            "baseline": baseline, "candidate": candidate,
            "cli_equal": not changed_cli_keys,
            "cli_changed_keys": changed_cli_keys,
            "rules_baseline_sha256": digest(args.baseline_rules),
            "rules_candidate_sha256": digest(args.candidate_rules),
            "rules_equal_lf": (args.baseline_rules.read_text(encoding="utf-8") ==
                               args.candidate_rules.read_text(encoding="utf-8")),
            "persistence": "existing chat read and completed jobs survive upgrade and rollback",
        }
        print(json.dumps(result, indent=2))
        return int(baseline != candidate or not result["cli_equal"] or not result["rules_equal_lf"])


if __name__ == "__main__":
    raise SystemExit(main())
