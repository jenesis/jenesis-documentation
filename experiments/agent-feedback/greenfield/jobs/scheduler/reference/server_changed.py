import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import server  # noqa: E402
from server import ApiError, Task, TASK_RE, has_cycle, parse_task, string, string_list, topological  # noqa: E402


def extend(self, req, jid):
    job = self.job(jid)
    self.if_match(req, job, True)
    o = req.json_object()
    items = o.get("tasks") if o.get("tasks") is not None else []
    if not isinstance(items, list) or not all(isinstance(x, dict) for x in items):
        raise ApiError(400, "FIELD_TYPE", "tasks")
    if len(items) > 2000:
        raise ApiError(400, "FIELD_FORMAT", "tasks")
    specs = [parse_task(item, "tasks[%d]." % i) for i, item in enumerate(items)]
    raw = o.get("edges") if o.get("edges") is not None else []
    if not isinstance(raw, list) or not all(isinstance(x, dict) for x in raw):
        raise ApiError(400, "FIELD_TYPE", "edges")
    if len(raw) > 500:
        raise ApiError(400, "FIELD_FORMAT", "edges")
    edges = [(string(e, "task", "edges[%d].task" % i, TASK_RE),
              string_list(e, "dependsOn", "edges[%d].dependsOn" % i, TASK_RE, 1, 50)) for i, e in enumerate(raw)]
    if not specs and not edges:
        raise ApiError(400, "FIELD_FORMAT", "tasks")
    if job.state != "RUNNING":
        raise ApiError(409, "JOB_FINISHED")
    names = set(job.by_name)
    for i, s in enumerate(specs):
        if s["name"] in names:
            raise ApiError(422, "DUPLICATE_TASK", "tasks[%d].name" % i)
        names.add(s["name"])
    if len(names) > 2000:
        raise ApiError(422, "JOB_TOO_LARGE", "tasks")
    for i, s in enumerate(specs):
        if any(d not in names for d in s["dependsOn"]):
            raise ApiError(422, "UNKNOWN_DEPENDENCY", "tasks[%d].dependsOn" % i)
    for i, (name, deps) in enumerate(edges):
        if name not in names:
            raise ApiError(422, "UNKNOWN_TASK", "edges[%d].task" % i)
        if any(d not in names for d in deps):
            raise ApiError(422, "UNKNOWN_DEPENDENCY", "edges[%d].dependsOn" % i)
    for i, (name, _) in enumerate(edges):
        if name in job.by_name and job.by_name[name].state not in ("BLOCKED", "READY"):
            raise ApiError(409, "TASK_STARTED", "edges[%d].task" % i)
    graph = {t.name: list(t.deps) for t in job.tasks}
    graph.update({s["name"]: list(s["dependsOn"]) for s in specs})
    for name, deps in edges:
        graph[name] += [d for d in deps if d not in graph[name]]
    if has_cycle([{"name": n, "dependsOn": d} for n, d in graph.items()]):
        raise ApiError(422, "DEPENDENCY_CYCLE", "tasks")
    now, fresh, affected = self.clock, set(), set()
    for s in specs:
        task = Task(job, s, len(job.tasks))
        job.tasks.append(task)
        job.by_name[task.name] = task
        fresh.add(task.name)
        affected.add(task.name)
    for name, deps in edges:
        task = job.by_name[name]
        added = [d for d in deps if d not in task.deps]
        if added:
            task.deps = task.deps + added
            affected.add(name)
    for task in job.tasks:
        task.dependents = []
    for task in job.tasks:
        for d in task.deps:
            job.by_name[d].dependents.append(task.name)
    for task in topological(job):
        if task.name not in affected or task.state not in ("BLOCKED", "READY"):
            continue
        states = [job.by_name[d].state for d in task.deps]
        if any(s in ("FAILED", "UPSTREAM_FAILED") for s in states):
            self.set_state(task, "UPSTREAM_FAILED")
            task.finished_at = now
            for other in self.descendants(task):
                if other.state not in server.TERMINAL:
                    self.set_state(other, "UPSTREAM_FAILED")
                    other.finished_at = now
        elif all(s == "SUCCEEDED" for s in states):
            if task.name in fresh:
                task.ready_at = now
            self.set_state(task, "READY")
        else:
            self.set_state(task, "BLOCKED")
    self.settle(job, now)
    self.touch(job, now)
    return self.job_answer(job)


server.Service.extend = extend
server.ROUTES.insert(0, ("POST", r"/jobs/([^/]+)/tasks", server.Service.extend))

if __name__ == "__main__":
    server.serve(int(os.environ.get("PORT") or (sys.argv[1] if len(sys.argv) > 1 else 8080)))
