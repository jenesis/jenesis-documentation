from lib import Case, call, rule, task, NOW


class General(Case):
    @rule("R1.3")
    def test_unknown_route_is_route_not_found(self):
        self.error(call("GET", "/workflows"), 404, "ROUTE_NOT_FOUND", None)

    @rule("R1.4")
    def test_malformed_json_is_rejected(self):
        self.error(call("POST", "/jobs", raw=b'{"id": "j1",'), 400, "MALFORMED_JSON", None)

    @rule("R2.2")
    def test_clock_is_set_and_read_back(self):
        self.assertEqual(self.clock("2026-03-02T10:30:00Z"), {"now": "2026-03-02T10:30:00Z"})
        self.assertEqual(self.ok(call("GET", "/admin/clock")), {"now": "2026-03-02T10:30:00Z"})

    @rule("R2.2")
    def test_clock_may_not_go_backwards(self):
        self.error(call("PUT", "/admin/clock", {"now": "2026-03-02T08:59:59Z"}), 422, "CLOCK_BACKWARDS", "now")

    @rule("R2.5")
    def test_reset_discards_jobs(self):
        self.submit()
        self.ok(call("POST", "/admin/reset", {}), 204)
        self.error(call("GET", "/jobs/j1"), 404, "NOT_FOUND", None)
        self.assertEqual(self.ok(call("GET", "/admin/clock")), {"now": "2026-01-01T00:00:00Z"})


class Submit(Case):
    @rule("R6.1")
    def test_submitted_job_is_returned_whole(self):
        r = self.submit_raw("nightly-42", [task("fetch", pool="linux"), task("compile", "fetch", pool="linux")])
        self.assertEqual(r.status, 201)
        self.assertEqual(r.header("ETag"), '"1"')
        self.assertEqual(r.body, {
            "id": "nightly-42", "tenant": "acme", "priority": 5, "state": "RUNNING", "version": 1,
            "createdAt": NOW, "updatedAt": NOW, "finishedAt": None,
            "counts": {"BLOCKED": 1, "READY": 1, "LEASED": 0, "RETRY_WAIT": 0, "SUCCEEDED": 0, "FAILED": 0,
                       "UPSTREAM_FAILED": 0, "CANCELLED": 0},
            "tasks": [{"name": "fetch", "state": "READY", "attempt": 0},
                      {"name": "compile", "state": "BLOCKED", "attempt": 0}]})
        self.assertEqual(self.job("nightly-42"), r.body)

    @rule("R6.2")
    def test_task_view_carries_defaults_and_back_references(self):
        self.submit("j1", [task("a", payload={"x": 1}), task("b", "a"), task("c", "a")])
        self.assertEqual(self.get("j1", "a"), {
            "job": "j1", "name": "a", "pool": "p", "priority": 5, "state": "READY", "dependsOn": [],
            "dependents": ["b", "c"], "maxAttempts": 3, "attemptsLeft": 3, "backoffSeconds": 30,
            "estimateSeconds": 60, "attempt": 0, "readyAt": NOW, "notBefore": None, "lease": None,
            "finishedAt": None, "payload": {"x": 1}, "result": None, "attempts": []})

    @rule("R1.5")
    def test_nested_field_is_named_with_its_index(self):
        self.error(self.submit_raw(tasks=[task("a"), task("B")]), 400, "FIELD_FORMAT", "tasks[1].name")

    @rule("R4.1")
    def test_unknown_dependency_is_refused(self):
        self.error(self.submit_raw(tasks=[task("a"), task("b", "zz")]), 422, "UNKNOWN_DEPENDENCY",
                   "tasks[1].dependsOn")

    @rule("R4.1")
    def test_cycle_is_refused(self):
        self.error(self.submit_raw(tasks=[task("a", "c"), task("b", "a"), task("c", "b")]), 422,
                   "DEPENDENCY_CYCLE", "tasks")

    @rule("R4.1")
    def test_duplicate_job_is_refused(self):
        self.submit()
        self.error(self.submit_raw(), 409, "DUPLICATE_JOB", "id")


class Leasing(Case):
    @rule("R7.3")
    def test_lease_answers_the_task_and_its_payload(self):
        self.submit("j1", [task("a", payload={"k": "v"})])
        self.assertEqual(self.lease("w1", ["p"], ttlSeconds=60), [
            {"job": "j1", "task": "a", "tenant": "acme", "pool": "p", "priority": 5, "attempt": 1,
             "expiresAt": "2026-03-02T09:01:00Z", "payload": {"k": "v"}}])
        self.assertEqual(self.lease("w2", ["p"]), [])

    @rule("R5.2")
    def test_completion_releases_dependents(self):
        self.chain()
        self.run_task("j1", "a")
        self.assertEqual(self.states(), {"a": "SUCCEEDED", "b": "READY", "c": "BLOCKED"})

    @rule("R7.1")
    def test_higher_priority_is_leased_first(self):
        self.submit("j1", [task("a"), task("b", priority=8)])
        self.assertEqual(self.picked(max=2), [("j1", "b"), ("j1", "a")])

    @rule("R7.1")
    def test_tenant_with_fewest_leases_goes_first(self):
        self.submit("j1", [task("a"), task("b")], tenant="acme")
        self.submit("j2", [task("a")], tenant="bolt")
        self.assertEqual(self.picked(max=3), [("j1", "a"), ("j2", "a"), ("j1", "b")])

    @rule("R11.2")
    def test_tenant_limit_caps_leases(self):
        self.ok(call("PUT", "/tenants/acme", {"maxLeased": 1}))
        self.submit("j1", [task("a"), task("b")])
        self.assertEqual(len(self.lease(max=5)), 1)
        self.assertEqual(self.ok(call("GET", "/tenants/acme")), {"tenant": "acme", "maxLeased": 1, "leased": 1})

    @rule("R7.5")
    def test_ready_preview_leases_nothing(self):
        self.submit("j1", [task("a"), task("b", priority=9)])
        self.assertEqual(self.ok(call("GET", "/pools/p/ready")), {"pool": "p", "ready": 2, "items": [
            {"job": "j1", "task": "b", "tenant": "acme", "priority": 9, "readyAt": NOW},
            {"job": "j1", "task": "a", "tenant": "acme", "priority": 5, "readyAt": NOW}]})
        self.assertEqual(self.job()["counts"]["LEASED"], 0)


class Reports(Case):
    @rule("R8.1")
    def test_stale_attempt_is_refused(self):
        self.submit()
        self.lease()
        self.error(self.report("j1", "a", "complete", attempt=2), 409, "STALE_ATTEMPT", "attempt")

    @rule("R8.1")
    def test_other_worker_is_refused(self):
        self.submit()
        self.lease("w1")
        self.error(self.report("j1", "a", "complete", worker="w2"), 409, "LEASE_NOT_HELD", "worker")

    @rule("R8.1")
    def test_report_on_unleased_task_is_refused(self):
        self.submit()
        self.error(self.report("j1", "a", "heartbeat"), 409, "NOT_LEASED", None)

    @rule("R5.3")
    def test_failure_waits_with_backoff(self):
        self.submit("j1", [task("a", backoffSeconds=20)])
        self.lease()
        t = self.fail_task("j1", "a", error="disk full")
        self.assertEqual((t["state"], t["notBefore"], t["attemptsLeft"]), ("RETRY_WAIT", "2026-03-02T09:00:20Z", 2))
        self.assertEqual(t["attempts"][0]["outcome"], "FAILED")
        self.assertEqual(t["attempts"][0]["error"], "disk full")

    @rule("R5.4")
    def test_final_failure_cascades(self):
        self.chain()
        self.lease()
        self.fail_task("j1", "a", retryable=False)
        self.assertEqual(self.states(), {"a": "FAILED", "b": "UPSTREAM_FAILED", "c": "UPSTREAM_FAILED"})
        self.assertEqual(self.job()["state"], "FAILED")

    @rule("R9.1")
    def test_worked_example_of_expiry_and_wake(self):
        self.submit("wx", [task("a", maxAttempts=2, backoffSeconds=60)])
        self.lease(ttlSeconds=30)
        self.clock("2026-03-02T09:05:00Z")
        job = self.job("wx")
        self.assertEqual((job["version"], job["updatedAt"]), (4, "2026-03-02T09:01:30Z"))
        t = self.get("wx", "a")
        self.assertEqual((t["state"], t["readyAt"], t["attempts"][0]["outcome"]),
                         ("READY", "2026-03-02T09:01:30Z", "EXPIRED"))


class Operations(Case):
    @rule("R10.1")
    def test_patch_requires_if_match(self):
        self.submit()
        self.error(self.operate("PATCH", "/jobs/j1", body={"priority": 7}), 428, "VERSION_REQUIRED", "If-Match")
        self.error(self.operate("PATCH", "/jobs/j1", 9, {"priority": 7}), 412, "VERSION_MISMATCH", "If-Match")
        r = self.operate("PATCH", "/jobs/j1", 1, {"priority": 7})
        self.assertEqual((r.status, r.header("ETag"), r.body["priority"]), (200, '"2"', 7))

    @rule("R10.2")
    def test_cancel_cancels_open_tasks(self):
        self.chain()
        self.run_task("j1", "a")
        body = self.ok(self.operate("POST", "/jobs/j1/cancel"))
        self.assertEqual(body["state"], "CANCELLED")
        self.assertEqual(self.states(), {"a": "SUCCEEDED", "b": "CANCELLED", "c": "CANCELLED"})

    @rule("R10.4")
    def test_retry_revives_the_cascade(self):
        self.chain()
        self.lease()
        self.fail_task("j1", "a", retryable=False)
        body = self.ok(self.operate("POST", "/jobs/j1/tasks/a/retry", self.version()))
        self.assertEqual(body["state"], "RUNNING")
        self.assertEqual(self.states(), {"a": "READY", "b": "BLOCKED", "c": "BLOCKED"})

    @rule("R10.5")
    def test_running_job_cannot_be_deleted(self):
        self.submit()
        self.error(self.operate("DELETE", "/jobs/j1"), 409, "JOB_RUNNING", None)
        self.ok(self.operate("POST", "/jobs/j1/cancel"))
        self.ok(self.operate("DELETE", "/jobs/j1"), 204)
        self.error(call("GET", "/jobs/j1"), 404, "NOT_FOUND", None)


class Idempotency(Case):
    @rule("R12.3")
    def test_lease_replay_returns_the_same_leases(self):
        self.submit("j1", [task("a"), task("b")])
        first = self.lease_raw(headers={"Idempotency-Key": "lease-0001"})
        again = self.lease_raw(headers={"Idempotency-Key": "lease-0001"})
        self.assertEqual(again.status, 200)
        self.assertEqual(again.body, first.body)
        self.assertEqual(again.header("Idempotent-Replay"), "true")
        self.assertEqual(self.job()["counts"]["LEASED"], 1)


class Queries(Case):
    @rule("R13.1")
    def test_critical_path_example(self):
        self.submit("j1", [task("a", estimateSeconds=60), task("b", "a", estimateSeconds=30),
                           task("c", "a", estimateSeconds=30), task("d", "b", "c", estimateSeconds=10)])
        self.assertEqual(self.ok(call("GET", "/jobs/j1/critical-path")),
                         {"job": "j1", "totalSeconds": 100, "tasks": ["a", "b", "d"]})

    @rule("R13.3")
    def test_blocked_by_names_waiting_and_frontier(self):
        self.submit("j1", [task("fetch"), task("compile", "fetch"), task("test", "compile"),
                           task("package", "compile", "test")])
        self.run_task("j1", "fetch")
        self.assertEqual(self.ok(call("GET", "/jobs/j1/tasks/package/blocked-by")), {
            "job": "j1", "task": "package", "state": "BLOCKED", "waitingOn": ["compile", "test"],
            "frontier": ["compile"]})
