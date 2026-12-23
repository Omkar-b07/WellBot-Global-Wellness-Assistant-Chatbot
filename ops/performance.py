"""Run only in a disposable local Compose project with the verified V3 file.

Standard library only. Launches a random project, creates synthetic users, measures
strict chat and removes only the project and volumes created by this invocation.
"""
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from http.client import HTTPConnection
from http.cookies import SimpleCookie
import json
import math
import os
from pathlib import Path
import secrets
import statistics
import subprocess
import sys
import threading
import time

PORT = 18088
PROJECT = "wellbotbench" + secrets.token_hex(6)
COMPOSE = ["docker", "compose", "-p", PROJECT, "-f", "docker-compose.yml"]
ENV = dict(os.environ, WELLBOT_PORT=str(PORT), WELLBOT_MEASURE_STARTUP="1", WELLBOT_SEMANTIC="0")
SERVICES = ("gateway", "flask_app", "rasa", "action_server")
MESSAGES = ["hello", "फ्लू के लक्षण", "Meri sleep quality kaise improve karu?",
            "What are the symptoms of flu?", "नींद के लिए सुझाव"]
CLOCK = time.perf_counter


def run(*args):
    return subprocess.check_output(args, env=ENV, text=True).strip()


def compose(*args):
    return run(*COMPOSE, *args)


class Visitor:
    def __init__(self):
        self.cookies = {}
        self.jwt_csrf = None

    def request(self, path, data=None, token=None):
        headers = {"Accept": "application/json", "Cookie": "; ".join(
            f"{k}={v}" for k, v in self.cookies.items())}
        if token:
            headers["X-CSRF-TOKEN"] = token
        if data is not None:
            headers["Content-Type"] = "application/json"
        conn = HTTPConnection("127.0.0.1", PORT, timeout=18)
        try:
            conn.request("GET" if data is None else "POST", path,
                         None if data is None else json.dumps(data), headers)
            response = conn.getresponse()
            for name, value in response.getheaders():
                if name.lower() == "set-cookie":
                    self.cookies.update({k: v.value for k, v in SimpleCookie(value).items()})
            raw = response.read()
            return response.status, json.loads(raw) if "json" in response.getheader("Content-Type", "") else {}
        finally:
            conn.close()

    def sign_in(self):
        account = dict(email=secrets.token_hex(12)+"@example.invalid", password=secrets.token_urlsafe(24))
        for path, expected in [("/register", 201), ("/login", 200)]:
            token = self.request("/api/csrf")[1]["csrf_token"]
            code, _ = self.request(path, account, token)
            if code != expected:
                raise RuntimeError(f"{path} returned {code}")
        self.jwt_csrf = self.cookies["csrf_access_token"]
        assert self.request("/api/history")[1] == {"conversations": [], "days": 0}

    def chat(self, message):
        status, result = self.request("/chat", {"message": message, "save": False}, self.jwt_csrf)
        if status != 200:
            return str(status)
        if not result.get("messages") or result.get("preview") is not False or result.get("knowledge"):
            return "contract"
        return result["outcome"]


def wait_for(path, expected, timeout):
    start = CLOCK()
    while CLOCK()-start < timeout:
        try:
            status, _ = Visitor().request(path)
            if status == expected:
                return
        except (OSError, ValueError):
            pass
        time.sleep(.5)
    raise RuntimeError("Timed out awaiting " + path)


# One persistent shell per service avoids spawning a Docker client per sample.
READ = """while read tick; do
read ignored cpu < /sys/fs/cgroup/cpu.stat
read mem < /sys/fs/cgroup/memory.current
read uptime rest < /proc/uptime
echo "$cpu $mem $uptime"
done"""


def snapshot(samplers):
    for proc in samplers.values():
        proc.stdin.write("tick\n")
        proc.stdin.flush()
    result = {}
    for name, proc in samplers.items():
        cpu, memory, uptime = proc.stdout.readline().split()
        result[name] = (int(cpu), int(memory), float(uptime))
    return result


def workload(visitors, samplers):
    count = len(visitors)
    rounds = max(10, 100 // count)
    barrier = threading.Barrier(count + 1, timeout=30)

    def stream(i):
        results = []
        barrier.wait()
        for j in range(rounds):
            start = CLOCK()
            try:
                result = visitors[i].chat(MESSAGES[(i+j) % len(MESSAGES)])
            except Exception:
                result = "transport"
            results.append(((CLOCK()-start)*1000, result))
        return results, CLOCK()

    samples = []
    with ThreadPoolExecutor(max_workers=count) as executor:
        clients = [executor.submit(stream, i) for i in range(count)]
        samples.append(snapshot(samplers))
        start = CLOCK()
        barrier.wait()
        while any(not c.done() for c in clients):
            samples.append(snapshot(samplers))
            time.sleep(.25)
        rows = [item for c in clients for item in c.result()[0]]
        elapsed = max(c.result()[1] for c in clients) - start
        wall = CLOCK()-start
        samples.append(snapshot(samplers))
    times = sorted(ms for ms, _ in rows)
    counts = {key: sum(k == key for _, k in rows) for key in sorted(set(k for _, k in rows))}
    errors = sum(n for k, n in counts.items() if k not in {"answered", "unsupported", "clarification"})
    metrics = {}
    for name in samplers:
        first, last = samples[0][name], samples[-1][name]
        cpu = (last[0]-first[0]) / (last[2]-first[2]) / 10000
        metrics[name] = dict(cpu_pct=round(cpu, 2),
                             peak_mib=round(max(s[name][1] for s in samples)/(1024*1024), 1))
    numbers = dict(users=count, requests=len(rows), mean_ms=round(statistics.mean(times), 2),
                   median_ms=round(statistics.median(times), 2), p95_ms=round(times[math.ceil(.95*len(rows))-1], 2),
                   seconds=round(elapsed, 3), rps=round(len(rows)/elapsed, 2), errors=errors,
                   error_percent=round(100*errors/len(rows), 2), outcomes=counts,
                   sample_seconds=round(wall, 3), samples=len(samples), services=metrics)
    print(json.dumps(numbers), flush=True)
    return numbers


def main(output):
    if not __debug__ or not Path("backend/rasa_bot/models/wellbot-v3.tar.gz").is_file():
        raise RuntimeError("Run with checks enabled in the prepared source root")
    if compose("ps", "-aq") or run("docker", "volume", "ls", "-q", "--filter",
                                   "label=com.docker.compose.project="+PROJECT):
        raise RuntimeError("Project name collision")
    report = {"runs": []}
    try:
        compose("build")
        start = CLOCK()
        compose("up", "--no-build", "-d")
        wait_for("/health", 200, 90)
        report["http_seconds"] = round(CLOCK()-start, 2)
        wait_for("/ready", 200, 240)
        report["ready_seconds"] = round(CLOCK()-start, 2)
        report["model_seconds"] = round(float(compose("exec", "-T", "rasa", "cat", "/tmp/model-seconds")), 2)
        report["image_bytes"] = {}
        print("startup", report, flush=True)
        with ExitStack() as stack:
            samplers = {}
            for service in SERVICES:
                container = compose("ps", "-q", service)
                image = run("docker", "inspect", "-f", "{{.Image}}", container)
                report["image_bytes"][service] = int(run("docker", "image", "inspect", "-f", "{{.Size}}", image))
                proc = stack.enter_context(subprocess.Popen(
                    ["docker", "exec", "-i", container, "sh", "-c", READ],
                    text=True, stdin=subprocess.PIPE, stdout=subprocess.PIPE))
                samplers[service] = proc
            visitors = [Visitor() for _ in range(20)]
            for visitor in visitors:
                visitor.sign_in()
            for v in visitors:
                assert v.chat("hello") == "answered"
            for n in (1, 5, 10, 20):
                report["runs"].append(workload(visitors[:n], samplers))
                output.write_text(json.dumps(report, indent=2)+"\n", encoding="utf8")
            for proc in samplers.values():
                proc.stdin.close()
        compose("stop", "action_server")
        wait_for("/ready", 503, 25)
        assert Visitor().request("/health")[0] == 200
        compose("start", "action_server")
        wait_for("/ready", 200, 90)
        compose("restart", "flask_app")
        wait_for("/ready", 200, 60)
        assert visitors[0].request("/profile")[0] == 200
        assert visitors[0].request("/api/history")[1]["conversations"] == []
        report["restart_and_outage"] = "passed"
        output.write_text(json.dumps(report, indent=2)+"\n", encoding="utf8")
        print("Outage, restart and persistence passed")
    finally:
        compose("down", "--volumes", "--timeout", "15")


if __name__ == "__main__":
    main(Path(sys.argv[1] if len(sys.argv) > 1 else "docs/performance.json"))
