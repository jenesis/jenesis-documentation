from lib import Case, call, rule, task, NOW


class Extend(Case):
    def extend(self, version, jid="j1", **body):
        return self.operate("POST", "/jobs/%s/tasks" % jid, version, body)

    def extended(self, version, jid="j1", **body):
        return self.ok(self.extend(version, jid, **body))

    @rule("C1.2")
    def test_new_tasks_join_after_the_existing_ones(self):
        self.submit("j1", [task("build"), task("docs")])
        self.run_task("j1", "build")
        self.clock("2026-03-02T09:10:00Z")
        r = self.extend(3, tasks=[task("deploy", "build"), task("verify", "deploy"), task("notify")])
        self.assertEqual((r.status, r.header("ETag")), (200, '"4"'))
        self.assertEqual(r.body["tasks"], [{"name": "build", "state": "SUCCEEDED", "attempt": 1},
                                           {"name": "docs", "state": "READY", "attempt": 0},
                                           {"name": "deploy", "state": "READY", "attempt": 0},
                                           {"name": "verify", "state": "BLOCKED", "attempt": 0},
                                           {"name": "notify", "state": "READY", "attempt": 0}])
        self.assertEqual((r.body["version"], r.body["updatedAt"]), (4, "2026-03-02T09:10:00Z"))
        self.assertEqual(self.get("j1", "deploy")["readyAt"], "2026-03-02T09:10:00Z")
        self.assertEqual(self.get("j1", "build")["dependents"], ["deploy"])

    @rule("C1.1")
    def test_if_match_is_required(self):
        self.submit()
        self.error(call("POST", "/jobs/j1/tasks", {"tasks": [task("b")]}), 428, "VERSION_REQUIRED", "If-Match")
        self.error(self.extend(2, tasks=[task("b")]), 412, "VERSION_MISMATCH", "If-Match")
        self.error(self.extend("2", tasks=[task("b")]), 400, "INVALID_HEADER", "If-Match")
        self.error(call("POST", "/jobs/zz/tasks", {"tasks": [task("b")]}), 404, "NOT_FOUND", None)

    @rule("C1.1")
    def test_field_checks(self):
        self.submit()
        self.error(self.extend(1), 400, "FIELD_FORMAT", "tasks")
        self.error(self.extend(1, tasks=[], edges=[]), 400, "FIELD_FORMAT", "tasks")
        self.error(self.extend(1, tasks={"name": "b"}), 400, "FIELD_TYPE", "tasks")
        self.error(self.extend(1, tasks=[task("b"), task("c", pool="P")]), 400, "FIELD_FORMAT", "tasks[1].pool")
        self.error(self.extend(1, edges=[{"task": "a"}]), 400, "FIELD_REQUIRED", "edges[0].dependsOn")
        self.error(self.extend(1, edges=[{"task": "a", "dependsOn": []}]), 400, "FIELD_FORMAT", "edges[0].dependsOn")
        self.error(self.extend(1, edges=[{"task": "a", "dependsOn": "b"}]), 400, "FIELD_TYPE", "edges[0].dependsOn")
        self.error(self.extend(1, edges="a"), 400, "FIELD_TYPE", "edges")
        self.assertEqual(self.version(), 1)

    @rule("C1.1")
    def test_finished_job_cannot_be_extended(self):
        self.submit()
        self.run_task("j1", "a")
        self.error(self.extend(3, tasks=[task("b")]), 409, "JOB_FINISHED", None)

    @rule("C1.1")
    def test_semantic_checks_in_order(self):
        self.submit("j1", [task("a"), task("b", "a")])
        self.error(self.extend(1, tasks=[task("c"), task("a", "zz")]), 422, "DUPLICATE_TASK", "tasks[1].name")
        self.error(self.extend(1, tasks=[task("c"), task("c")]), 422, "DUPLICATE_TASK", "tasks[1].name")
        self.error(self.extend(1, tasks=[task("c"), task("d", "zz")], edges=[{"task": "qq", "dependsOn": ["a"]}]),
                   422, "UNKNOWN_DEPENDENCY", "tasks[1].dependsOn")
        self.error(self.extend(1, tasks=[task("c")], edges=[{"task": "b", "dependsOn": ["c"]},
                                                             {"task": "qq", "dependsOn": ["a"]}]),
                   422, "UNKNOWN_TASK", "edges[1].task")
        self.error(self.extend(1, edges=[{"task": "b", "dependsOn": ["a", "zz"]}]), 422, "UNKNOWN_DEPENDENCY",
                   "edges[0].dependsOn")

    @rule("C1.1")
    def test_job_may_not_exceed_two_thousand_tasks(self):
        self.submit("j1", [task("t%04d" % i) for i in range(1990)])
        self.error(self.extend(1, tasks=[task("n%02d" % i) for i in range(11)]), 422, "JOB_TOO_LARGE", "tasks")
        self.assertEqual(len(self.extended(1, tasks=[task("n%02d" % i) for i in range(10)])["tasks"]), 2000)

    @rule("C1.1")
    def test_started_tasks_gain_no_dependencies(self):
        self.submit("j1", [task("a"), task("b"), task("c", backoffSeconds=60)])
        self.lease(max=3, ttlSeconds=3600)
        self.complete("j1", "b")
        self.fail_task("j1", "c")
        for name in ["a", "b", "c"]:
            self.error(self.extend(self.version(), tasks=[task("x")], edges=[{"task": "x", "dependsOn": ["a"]},
                                                                              {"task": name, "dependsOn": ["x"]}]),
                       409, "TASK_STARTED", "edges[1].task")

    @rule("C1.1")
    def test_a_cycle_through_existing_tasks_is_refused(self):
        self.submit("j1", [task("a"), task("b", "a")])
        self.error(self.extend(1, tasks=[task("x", "b")], edges=[{"task": "a", "dependsOn": ["x"]}]), 422,
                   "DEPENDENCY_CYCLE", "tasks")
        self.error(self.extend(1, edges=[{"task": "a", "dependsOn": ["b"]}]), 422, "DEPENDENCY_CYCLE", "tasks")
        self.assertEqual(self.get("j1", "a")["dependsOn"], [])

    @rule("C1.3")
    def test_ready_task_gaining_a_dependency_waits_and_keeps_its_ready_time(self):
        self.submit("j1", [task("deploy")])
        self.clock("2026-03-02T09:05:00Z")
        body = self.extended(1, tasks=[task("check")], edges=[{"task": "deploy", "dependsOn": ["check"]}])
        self.assertEqual([t["state"] for t in body["tasks"]], ["BLOCKED", "READY"])
        t = self.get("j1", "deploy")
        self.assertEqual((t["dependsOn"], t["readyAt"]), (["check"], NOW))
        self.assertEqual(self.picked(max=5), [("j1", "check")])
        self.clock("2026-03-02T09:06:00Z")
        self.complete("j1", "check")
        self.assertEqual(self.get("j1", "deploy")["readyAt"], "2026-03-02T09:06:00Z")

    @rule("C1.2")
    def test_edges_append_new_names_only(self):
        self.submit("j1", [task("a"), task("b"), task("c"), task("d", "b")])
        self.extended(1, edges=[{"task": "d", "dependsOn": ["c", "b", "a"]}])
        self.assertEqual(self.get("j1", "d")["dependsOn"], ["b", "c", "a"])
        self.assertEqual(self.get("j1", "a")["dependents"], ["d"])

    @rule("C1.2")
    def test_an_edge_may_target_a_new_task(self):
        self.submit("j1", [task("a"), task("b")])
        self.extended(1, tasks=[task("z", "a")], edges=[{"task": "z", "dependsOn": ["b", "a"]}])
        self.assertEqual(self.get("j1", "z")["dependsOn"], ["a", "b"])

    @rule("C1.3")
    def test_dependency_on_a_failed_task_cascades_at_once(self):
        self.submit("j1", [task("a"), task("b")])
        self.lease(max=1)
        self.clock("2026-03-02T09:01:00Z")
        self.fail_task("j1", "a", retryable=False)
        self.clock("2026-03-02T09:02:00Z")
        body = self.extended(3, tasks=[task("x", "a"), task("y", "x"), task("z")])
        self.assertEqual([t["state"] for t in body["tasks"]], ["FAILED", "READY", "UPSTREAM_FAILED",
                                                             "UPSTREAM_FAILED", "READY"])
        self.assertEqual(self.get("j1", "y")["finishedAt"], "2026-03-02T09:02:00Z")
        self.assertEqual(body["state"], "RUNNING")

    @rule("C1.3")
    def test_dependency_on_an_upstream_failed_task_cascades(self):
        self.submit("j1", [task("a"), task("b"), task("c", "a")])
        self.lease(max=1)
        self.fail_task("j1", "a", retryable=False)
        self.extended(3, tasks=[task("u", "c")])
        self.assertEqual(self.get("j1", "u")["state"], "UPSTREAM_FAILED")

    @rule("C1.4")
    def test_last_open_task_failing_upstream_finishes_the_job(self):
        self.submit("j1", [task("a"), task("b")])
        self.lease(max=1)
        self.fail_task("j1", "a", retryable=False)
        body = self.extended(3, edges=[{"task": "b", "dependsOn": ["a"]}])
        self.assertEqual((body["state"], body["finishedAt"], body["version"]), ("FAILED", NOW, 4))
        self.assertEqual(self.states(), {"a": "FAILED", "b": "UPSTREAM_FAILED"})

    @rule("C1.4")
    def test_an_extension_that_changes_no_state_is_still_a_change(self):
        self.submit("j1", [task("a"), task("b", "a")])
        body = self.extended(1, edges=[{"task": "b", "dependsOn": ["a"]}])
        self.assertEqual(body["version"], 2)

    @rule("C1.5")
    def test_new_tasks_are_queried_retried_and_leased_as_others(self):
        self.submit("j1", [task("a", estimateSeconds=10)])
        self.extended(1, tasks=[task("b", "a", estimateSeconds=50), task("c", "b", estimateSeconds=5)])
        self.assertEqual(self.ok(call("GET", "/jobs/j1/critical-path")),
                         {"job": "j1", "totalSeconds": 65, "tasks": ["a", "b", "c"]})
        self.assertEqual(self.ok(call("GET", "/jobs/j1/tasks/c/blocked-by"))["frontier"], ["a"])
        self.run_task("j1", "a")
        self.lease()
        self.fail_task("j1", "b", retryable=False)
        self.assertEqual(self.states(), {"a": "SUCCEEDED", "b": "FAILED", "c": "UPSTREAM_FAILED"})
        self.ok(self.operate("POST", "/jobs/j1/tasks/b/retry", self.version()))
        self.assertEqual(self.states(), {"a": "SUCCEEDED", "b": "READY", "c": "BLOCKED"})
