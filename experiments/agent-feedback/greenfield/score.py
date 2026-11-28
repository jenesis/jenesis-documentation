#!/usr/bin/env python3
"""score.py <project> <starter> <logs>: starts the built service with PORT=<free port> ./run.sh, runs the visible and
the hidden conformance suite against it, stops it with SIGTERM, counts the lines written, and prints the figures as
one JSON object. The service is started without the harness's JAVA_TOOL_OPTIONS, so that its JVM is given what
./run.sh gives it and nothing else."""
import json
import os
import re
import signal
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
SOURCES = (".java", ".rs")
SKIPPED = {"target", ".jenesis", "conformance", ".git"}


def free_port():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def answers(port):
    try:
        with urllib.request.urlopen("http://127.0.0.1:%d/admin/clock" % port, timeout=1):
            return True
    except urllib.error.HTTPError:
        return True
    except OSError:
        return False


def suite(port, half, logs):
    try:
        done = subprocess.run(
            [sys.executable, "-B", os.path.join(HERE, "conformance", "run.py"), "http://127.0.0.1:%d" % port, "--only", half,
             "-v"], capture_output=True, text=True, timeout=900)
        output = done.stdout + done.stderr
    except subprocess.TimeoutExpired as expired:
        output = (expired.stdout or b"").decode() + "\nThe suite did not end within 900 seconds\n"
    with open(os.path.join(logs, "conformance-%s.log" % half), "w") as log:
        log.write(output)
    found = re.search(r"^PASSED (\d+)/(\d+)$", output, re.M)
    return (int(found.group(1)), int(found.group(2))) if found else (0, 0)


def lines(root):
    files = count = 0
    for folder, folders, names in os.walk(root):
        folders[:] = [name for name in folders if name not in SKIPPED
                      and os.path.relpath(os.path.join(folder, name), root) != os.path.join("build", "jenesis")]
        for name in names:
            if name.endswith(SOURCES):
                files += 1
                with open(os.path.join(folder, name), errors="replace") as file:
                    count += sum(1 for line in file if line.strip())
    return files, count


def changed(project, starter, names):
    def read(path):
        try:
            with open(path, "rb") as file:
                return file.read()
        except OSError:
            return None
    return sorted(name for name in names if read(os.path.join(project, name)) != read(os.path.join(starter, name)))


def main():
    project, starter, logs = sys.argv[1:4]
    port = free_port()
    environment = {key: value for key, value in os.environ.items() if key != "JAVA_TOOL_OPTIONS"}
    environment["PORT"] = str(port)
    with open(os.path.join(logs, "service.log"), "w") as log:
        started = time.time()
        service = subprocess.Popen(["./run.sh"], cwd=project, env=environment, stdout=log, stderr=log,
                                   start_new_session=True)
        startup = None
        while time.time() - started < 60 and service.poll() is None:
            if answers(port):
                startup = round(time.time() - started, 2)
                break
            time.sleep(0.05)
        visible = suite(port, "visible", logs)
        hidden = suite(port, "hidden", logs)
        stopped = None
        if service.poll() is None:
            os.killpg(service.pid, signal.SIGTERM)
            try:
                service.wait(10)
                stopped = True
            except subprocess.TimeoutExpired:
                stopped = False
                os.killpg(service.pid, signal.SIGKILL)
                service.wait()
        else:
            try:
                os.killpg(service.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
    descriptors = ["pom.xml", "Cargo.toml", "Cargo.lock", os.path.join("sources", "module-info.java")]
    files, count = lines(project)
    json.dump({
        "visible_passed": visible[0],
        "visible_total": visible[1],
        "hidden_passed": hidden[0],
        "hidden_total": hidden[1],
        "startup_seconds": startup,
        "stopped_on_sigterm": stopped,
        "source_files": files,
        "source_lines": count,
        "scripts_changed": changed(project, starter, ["build.sh", "run.sh"]),
        "descriptor_changed": changed(project, starter,
                                      [name for name in descriptors if os.path.exists(os.path.join(starter, name))]),
    }, sys.stdout)
    print()


if __name__ == "__main__":
    main()
