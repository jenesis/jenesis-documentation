from lib import Case, call, rule, task, NOW


class Semantics(Case):
    @rule("R4.1")
    def test_first_duplicate_task_is_reported(self):
        self.error(self.submit_raw(tasks=[task("a"), task("b"), task("a"), task("b")]), 422, "DUPLICATE_TASK",
                   "tasks[2].name")

    @rule("R4.1")
    def test_duplicate_task_precedes_unknown_dependency(self):
        self.error(self.submit_raw(tasks=[task("a", "zz"), task("a")]), 422, "DUPLICATE_TASK", "tasks[1].name")

    @rule("R4.1")
    def test_first_unknown_dependency_is_reported(self):
        self.error(self.submit_raw(tasks=[task("a"), task("b", "a", "x"), task("c", "y")]), 422,
                   "UNKNOWN_DEPENDENCY", "tasks[1].dependsOn")

    @rule("R4.1")
    def test_self_dependency_is_a_cycle(self):
        self.error(self.submit_raw(tasks=[task("a"), task("b", "a", "b")]), 422, "DEPENDENCY_CYCLE", "tasks")

    @rule("R4.1")
    def test_unknown_dependency_precedes_cycle(self):
        self.error(self.submit_raw(tasks=[task("a", "b"), task("b", "a"), task("c", "q")]), 422,
                   "UNKNOWN_DEPENDENCY", "tasks[2].dependsOn")

    @rule("R4.1")
    def test_cycle_precedes_duplicate_job(self):
        self.submit()
        self.error(self.submit_raw(tasks=[task("a", "b"), task("b", "a")]), 422, "DEPENDENCY_CYCLE", "tasks")

    @rule("R4.1")
    def test_long_cycle_among_a_large_graph_is_found(self):
        tasks = [task("t%04d" % i, "t%04d" % (i - 1)) if i else task("t0000", "t1999") for i in range(2000)]
        self.error(self.submit_raw(tasks=tasks), 422, "DEPENDENCY_CYCLE", "tasks")
        tasks[0] = task("t0000")
        self.assertEqual(self.submit("j1", tasks)["counts"]["BLOCKED"], 1999)

    @rule("R4.1")
    def test_diamonds_are_not_cycles(self):
        self.submit("j1", [task("a"), task("b", "a"), task("c", "a"), task("d", "b", "c"), task("e", "a", "d")])
        self.assertEqual(self.states(), {"a": "READY", "b": "BLOCKED", "c": "BLOCKED", "d": "BLOCKED",
                                         "e": "BLOCKED"})

    @rule("R4.3")
    def test_dependencies_may_name_later_tasks(self):
        body = self.submit("j1", [task("b", "a"), task("a")])
        self.assertEqual(body["tasks"], [{"name": "b", "state": "BLOCKED", "attempt": 0},
                                         {"name": "a", "state": "READY", "attempt": 0}])
        self.assertEqual(self.get("j1", "b")["readyAt"], None)

    @rule("R10.5")
    def test_deleted_job_frees_its_identifier(self):
        self.submit()
        self.ok(self.operate("POST", "/jobs/j1/cancel"))
        self.ok(self.operate("DELETE", "/jobs/j1"), 204)
        r = self.submit_raw("j1", [task("x")])
        self.assertEqual((r.status, r.body["version"], r.header("ETag")), (201, 1, '"1"'))


class Views(Case):
    @rule("R6.2")
    def test_dependents_follow_submission_order(self):
        self.submit("j1", [task("root"), task("z", "root"), task("m", "root"), task("a", "root")])
        self.assertEqual(self.get("j1", "root")["dependents"], ["z", "m", "a"])
        self.assertEqual(self.get("j1", "a")["dependsOn"], ["root"])

    @rule("R6.2")
    def test_task_after_completion(self):
        self.clock("2026-03-02T09:00:00Z")
        self.submit("j1", [task("a"), task("b", "a")])
        self.lease(ttlSeconds=600)
        self.clock("2026-03-02T09:02:00Z")
        t = self.complete("j1", "a", result={"artefact": "x.tar"})
        self.assertEqual(t, {
            "job": "j1", "name": "a", "pool": "p", "priority": 5, "state": "SUCCEEDED", "dependsOn": [],
            "dependents": ["b"], "maxAttempts": 3, "attemptsLeft": 2, "backoffSeconds": 30, "estimateSeconds": 60,
            "attempt": 1, "readyAt": NOW, "notBefore": None, "lease": None, "finishedAt": "2026-03-02T09:02:00Z",
            "payload": None, "result": {"artefact": "x.tar"},
            "attempts": [{"attempt": 1, "worker": "w1", "leasedAt": NOW, "endedAt": "2026-03-02T09:02:00Z",
                          "outcome": "SUCCEEDED", "error": None}]})
        self.assertEqual(self.get("j1", "b")["readyAt"], "2026-03-02T09:02:00Z")

    @rule("R6.2")
    def test_leased_task_shows_its_lease(self):
        self.submit()
        self.lease("w-9")
        t = self.get("j1", "a")
        self.assertEqual((t["state"], t["lease"], t["attempt"], t["attemptsLeft"]),
                         ("LEASED", {"worker": "w-9", "expiresAt": "2026-03-02T09:05:00Z"}, 1, 2))
        self.assertEqual(t["attempts"], [{"attempt": 1, "worker": "w-9", "leasedAt": NOW, "endedAt": None,
                                          "outcome": None, "error": None}])

    @rule("R6.1")
    def test_counts_follow_the_states(self):
        self.submit("j1", [task("a"), task("b"), task("c", "a"), task("d", "c")])
        self.lease(max=2)
        self.complete("j1", "a")
        self.assertEqual(self.job()["counts"], {"BLOCKED": 1, "READY": 1, "LEASED": 1, "RETRY_WAIT": 0,
                                                "SUCCEEDED": 1, "FAILED": 0, "UPSTREAM_FAILED": 0, "CANCELLED": 0})

    @rule("R5.5")
    def test_job_succeeds_when_every_task_succeeds(self):
        self.chain()
        self.run_task("j1", "a")
        self.run_task("j1", "b")
        self.clock("2026-03-02T09:30:00Z")
        self.run_task("j1", "c")
        job = self.job()
        self.assertEqual((job["state"], job["finishedAt"], job["updatedAt"]),
                         ("SUCCEEDED", "2026-03-02T09:30:00Z", "2026-03-02T09:30:00Z"))

    @rule("R4.4")
    def test_effective_priority_follows_the_job(self):
        self.submit("j1", [task("a"), task("b", priority=7)], priority=2)
        self.assertEqual((self.get("j1", "a")["priority"], self.get("j1", "b")["priority"]), (2, 7))
        self.ok(self.operate("PATCH", "/jobs/j1", 1, {"priority": 9}))
        self.assertEqual((self.get("j1", "a")["priority"], self.get("j1", "b")["priority"]), (9, 7))
        self.assertEqual([x["priority"] for x in self.lease(max=2)], [9, 7])


class Versions(Case):
    @rule("R5.6")
    def test_one_lease_request_is_one_change_per_job(self):
        self.submit("j1", [task("a"), task("b")])
        self.submit("j2", [task("a")], tenant="bolt")
        self.lease(max=3)
        self.assertEqual((self.version("j1"), self.version("j2")), (2, 2))

    @rule("R5.6")
    def test_heartbeats_and_refused_requests_change_nothing(self):
        self.submit()
        self.lease()
        self.clock("2026-03-02T09:01:00Z")
        self.ok(self.report("j1", "a", "heartbeat"))
        self.error(self.report("j1", "a", "complete", attempt=3), 409, "STALE_ATTEMPT", "attempt")
        self.error(self.operate("PATCH", "/jobs/j1", 1, {"priority": 6}), 412, "VERSION_MISMATCH", "If-Match")
        job = self.job()
        self.assertEqual((job["version"], job["updatedAt"]), (2, NOW))

    @rule("R5.6")
    def test_each_report_is_one_change(self):
        self.submit("j1", [task("a"), task("b", "a"), task("c", "a")])
        self.lease()
        self.clock("2026-03-02T09:00:10Z")
        self.complete("j1", "a")
        job = self.job()
        self.assertEqual((job["version"], job["updatedAt"]), (3, "2026-03-02T09:00:10Z"))
        self.lease(max=2)
        self.fail_task("j1", "b")
        self.assertEqual(self.version(), 5)

    @rule("R10.1")
    def test_same_priority_is_no_change(self):
        self.submit()
        r = self.operate("PATCH", "/jobs/j1", 1, {"priority": 5})
        self.assertEqual((r.status, r.header("ETag"), r.body["version"]), (200, '"1"', 1))


class Idempotency(Case):
    @rule("R12.3")
    def test_job_replay_returns_the_stored_response(self):
        h = {"Idempotency-Key": "submit-0001"}
        first = self.submit_raw("j1", [task("a"), task("b")], headers=h)
        self.lease()
        again = call("POST", "/jobs", {"tasks": [task("a"), task("b")], "tenant": "acme", "id": "j1"}, h)
        self.assertEqual((again.status, again.header("ETag"), again.header("Idempotent-Replay")), (201, '"1"', "true"))
        self.assertEqual(again.body, first.body)
        self.assertEqual(self.version(), 2)

    @rule("R12.3")
    def test_different_body_is_a_conflict(self):
        h = {"Idempotency-Key": "submit-0001"}
        self.ok(self.submit_raw("j1", headers=h), 201)
        self.error(self.submit_raw("j2", headers=h), 409, "IDEMPOTENCY_CONFLICT", "Idempotency-Key")
        self.error(call("GET", "/jobs/j2"), 404, "NOT_FOUND")

    @rule("R12.4")
    def test_failed_request_stores_nothing(self):
        h = {"Idempotency-Key": "submit-0001"}
        self.error(self.submit_raw("j1", [task("a", "zz")], headers=h), 422, "UNKNOWN_DEPENDENCY")
        r = self.submit_raw("j1", headers=h)
        self.assertEqual(r.status, 201)
        self.assertIsNone(r.header("Idempotent-Replay"))

    @rule("R12.5")
    def test_keys_expire_after_a_day(self):
        h = {"Idempotency-Key": "submit-0001"}
        self.ok(self.submit_raw("j1", headers=h), 201)
        self.clock("2026-03-03T08:59:59Z")
        self.error(self.submit_raw("j2", headers=h), 409, "IDEMPOTENCY_CONFLICT", "Idempotency-Key")
        self.clock("2026-03-03T09:00:00Z")
        self.ok(self.submit_raw("j2", headers=h), 201)

    @rule("R12.1")
    def test_key_format_is_checked_before_the_body(self):
        for bad in ["short", "has space-1", "x" * 65, "ünïcode-key"]:
            self.error(call("POST", "/jobs", raw=b"{", headers={"Idempotency-Key": bad}), 400, "FIELD_FORMAT",
                       "Idempotency-Key")

    @rule("R12.2")
    def test_keys_are_scoped_by_endpoint(self):
        h = {"Idempotency-Key": "shared-key-1"}
        self.ok(self.submit_raw("j1", headers=h), 201)
        r = self.lease_raw(headers=h)
        self.assertEqual((r.status, len(r.body["leases"])), (200, 1))
        self.assertIsNone(r.header("Idempotent-Replay"))

    @rule("R12.3")
    def test_lease_replay_after_later_leases_returns_the_stored_body(self):
        self.submit("j1", [task("a"), task("b")])
        h = {"Idempotency-Key": "lease-0001"}
        first = self.lease_raw(headers=h).body
        self.lease("w2")
        self.complete("j1", "a")
        again = self.lease_raw(headers=h)
        self.assertEqual(again.body, first)
        self.error(self.lease_raw("w2", headers=h), 409, "IDEMPOTENCY_CONFLICT", "Idempotency-Key")
