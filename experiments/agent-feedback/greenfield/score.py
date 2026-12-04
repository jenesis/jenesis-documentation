#!/usr/bin/env python3
"""score.py <project> <starter> <logs>: starts the built service with PORT=<free port> ./run.sh, runs the visible and
the hidden conformance suite against it, stops it with SIGTERM, counts the lines written, and prints the figures as
one JSON object. The service is started without the harness's JAVA_TOOL_OPTIONS, so that its JVM is given what
./run.sh gives it and nothing else.

The lines of the tests are counted apart from those of the service. A test source is a file under src/test/ (Maven),
a file of a module whose module-info.java declares @jenesis.test (Jenesis), or a file under the tests/ folder beside a
Cargo.toml; in a Rust file, the lines of an item marked #[cfg(test)], #[test] or #[<crate>::test] are test lines, and
so is the file of a module such an item declares without a body. A module-info.java is counted on neither side: it is
the build descriptor of the Jenesis arm, as pom.xml and Cargo.toml are of the others, and its pins would inflate it.

GREENFIELD_JOB names the folder of the job whose suites are run (default: this folder, the navigation job's); a job's
conformance/run.py takes the same command line as this folder's.

With GREENFIELD_PHASE=2 the service is the one CHANGE.md was applied to: the visible and hidden suites run without the
checks conformance/change/AMENDED.md names, where the job has that file, and the change suite runs as well, reported
as change_passed/change_total."""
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


JOB = os.environ.get("GREENFIELD_JOB") or HERE
PHASE_TWO = os.environ.get("GREENFIELD_PHASE") == "2"
LISTING = os.path.join(JOB, "conformance", "change", "AMENDED.md")
AMENDED = ["--skip", LISTING] if PHASE_TWO and os.path.exists(LISTING) else []


def suite(port, half, logs):
    try:
        done = subprocess.run(
            [sys.executable, "-B", os.path.join(JOB, "conformance", "run.py"), "http://127.0.0.1:%d" % port, "--only", half,
             "-v"] + AMENDED, capture_output=True, text=True, timeout=900)
        output = done.stdout + done.stderr
    except subprocess.TimeoutExpired as expired:
        output = (expired.stdout or b"").decode() + "\nThe suite did not end within 900 seconds\n"
    with open(os.path.join(logs, "conformance-%s.log" % half), "w") as log:
        log.write(output)
    found = re.search(r"^PASSED (\d+)/(\d+)$", output, re.M)
    return (int(found.group(1)), int(found.group(2))) if found else (0, 0)


def counted(path):
    with open(path, errors="replace") as file:
        return [line for line in file if line.strip()]


def rust_tests(path, content):
    """The indices of the lines of Rust test items in a file, and the files of the test modules it declares bodiless."""
    marked, modules, item, depth, opened = set(), [], False, 0, False
    for index, line in enumerate(content):
        code = re.sub(r'"(\\.|[^"\\])*"|\'(\\.|[^\'\\])\'|//.*', "", line)
        if not item and re.match(r"\s*#\[(cfg\(test\)|(\w+::)*test(\(.*\))?)\]", code):
            item, depth, opened = True, 0, False
        if not item:
            continue
        marked.add(index)
        depth += code.count("{") - code.count("}")
        opened = opened or "{" in code
        bodiless = re.match(r"\s*(pub(\([^)]*\))?\s+)?mod\s+(\w+)\s*;", code)
        if bodiless and not opened:
            stem = os.path.splitext(os.path.basename(path))[0]
            folder = os.path.dirname(path) if stem in ("main", "lib", "mod") else os.path.join(os.path.dirname(path), stem)
            modules += [os.path.join(folder, bodiless.group(3) + ".rs"), os.path.join(folder, bodiless.group(3), "mod.rs")]
            item = False
        elif opened and depth <= 0 or not opened and code.rstrip().endswith(";"):
            item = False
    return marked, modules


def lines(root):
    found, tests = {}, set()
    for folder, folders, names in os.walk(root):
        folders[:] = [name for name in folders if name not in SKIPPED
                      and os.path.relpath(os.path.join(folder, name), root) != os.path.join("build", "jenesis")]
        if "module-info.java" in names:
            with open(os.path.join(folder, "module-info.java"), errors="replace") as descriptor:
                if "@jenesis.test" in descriptor.read():
                    tests.add(folder + os.sep)
        if "Cargo.toml" in names:
            tests.add(os.path.join(folder, "tests") + os.sep)
        for name in names:
            if name.endswith(SOURCES) and name != "module-info.java":
                found[os.path.join(folder, name)] = counted(os.path.join(folder, name))
    source_files = source_lines = test_files = test_lines = 0
    marked, modules = {}, set()
    for path, content in found.items():
        if path.endswith(".rs"):
            marked[path], declared = rust_tests(path, content)
            modules.update(declared)
    for path, content in found.items():
        relative = os.path.relpath(path, root).split(os.sep)
        whole = path in modules or any(path.startswith(folder) for folder in tests) \
            or any(relative[index:index + 2] == ["src", "test"] for index in range(len(relative) - 1))
        test = len(content) if whole else len(marked.get(path, ()))
        source_lines += len(content) - test
        test_lines += test
        source_files += 1 if test < len(content) else 0
        test_files += 1 if test else 0
    return source_files, source_lines, test_files, test_lines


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
        change = suite(port, "change", logs) if PHASE_TWO else None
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
    descriptors = ["pom.xml", "Cargo.toml", "Cargo.lock", os.path.join("sources", "module-info.java"),
                   os.path.join("tests", "module-info.java")]
    files, count, test_files, test_count = lines(project)
    figures = {
        "visible_passed": visible[0],
        "visible_total": visible[1],
        "hidden_passed": hidden[0],
        "hidden_total": hidden[1],
        "startup_seconds": startup,
        "stopped_on_sigterm": stopped,
        "source_files": files,
        "source_lines": count,
        "test_files": test_files,
        "test_lines": test_count,
        "scripts_changed": changed(project, starter, ["build.sh", "run.sh"]),
        "descriptor_changed": changed(project, starter,
                                      [name for name in descriptors if os.path.exists(os.path.join(starter, name))]),
    }
    if change is not None:
        figures["change_passed"], figures["change_total"] = change
    json.dump(figures, sys.stdout)
    print()


if __name__ == "__main__":
    main()
