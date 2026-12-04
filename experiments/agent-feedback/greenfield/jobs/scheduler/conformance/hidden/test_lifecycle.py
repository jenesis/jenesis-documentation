from lib import Case, call, rule, task, NOW


class ReportChecks(Case):
    @rule("R8.1")
    def test_not_leased_precedes_stale_attempt(self):
        self.submit()
        self.error(self.report("j1", "a", "complete", worker="zz", attempt=5), 409, "NOT_LEASED", None)

    @rule("R8.1")
    def test_stale_attempt_precedes_lease_not_held(self):
        self.submit()
        self.lease()
        self.error(self.report("j1", "a", "fail", worker="w2", attempt=2, error="x"), 409, "STALE_ATTEMPT", "attempt")

    @rule("R8.1")
    def test_report_fields(self):
        self.submit()
        self.lease()
        self.error(call("POST", "/jobs/j1/tasks/a/complete", {"attempt": 1}), 400, "FIELD_REQUIRED", "worker")
        self.error(self.report("j1", "a", "complete", attempt=0), 400, "FIELD_FORMAT", "attempt")
        self.error(self.report("j1", "a", "complete", attempt="1"), 400, "FIELD_TYPE", "attempt")
        self.error(self.report("j1", "a", "complete", result=[1]), 400, "FIELD_TYPE", "result")
        self.error(self.report("j1", "a", "fail"), 400, "FIELD_REQUIRED", "error")
        self.error(self.report("j1", "a", "fail", error=""), 400, "FIELD_FORMAT", "error")
        self.error(self.report("j1", "a", "fail", error="e" * 201), 400, "FIELD_FORMAT", "error")
        self.error(self.report("j1", "a", "fail", error="x", retryable="no"), 400, "FIELD_TYPE", "retryable")
        self.error(self.report("j1", "a", "heartbeat", ttlSeconds=9), 400, "FIELD_FORMAT", "ttlSeconds")
        self.error(call("POST", "/jobs/j1/tasks/a/heartbeat", raw=b"{,}"), 400, "MALFORMED_JSON", None)
        self.assertEqual(self.get("j1", "a")["state"], "LEASED")

    @rule("R8.1")
    def test_fields_precede_the_lease_checks(self):
        self.submit()
        self.error(self.report("j1", "a", "complete", worker="Nope"), 400, "FIELD_FORMAT", "worker")

    @rule("R8.2")
    def test_error_of_200_characters_is_kept(self):
        self.submit()
        self.lease()
        t = self.fail_task("j1", "a", error="e" * 200)
        self.assertEqual(t["attempts"][0]["error"], "e" * 200)


class Heartbeats(Case):
    @rule("R8.2")
    def test_heartbeat_extends_by_the_granted_ttl(self):
        self.submit()
        self.lease(ttlSeconds=60)
        self.clock("2026-03-02T09:00:30Z")
        self.assertEqual(self.ok(self.report("j1", "a", "heartbeat"))["lease"]["expiresAt"], "2026-03-02T09:01:30Z")
        self.assertEqual(self.ok(self.report("j1", "a", "heartbeat", ttlSeconds=120))["lease"]["expiresAt"],
                         "2026-03-02T09:02:30Z")
        self.clock("2026-03-02T09:02:00Z")
        self.assertEqual(self.ok(self.report("j1", "a", "heartbeat"))["lease"]["expiresAt"], "2026-03-02T09:03:00Z")
        self.clock("2026-03-02T09:02:59Z")
        self.assertEqual(self.get("j1", "a")["state"], "LEASED")

    @rule("R9.5")
    def test_lease_is_valid_until_its_expiry(self):
        self.submit()
        self.lease(ttlSeconds=60)
        self.clock("2026-03-02T09:00:59Z")
        self.assertEqual(self.complete("j1", "a")["state"], "SUCCEEDED")

    @rule("R9.5")
    def test_lease_has_expired_at_its_expiry(self):
        self.submit()
        self.lease(ttlSeconds=60)
        self.clock("2026-03-02T09:01:00Z")
        self.error(self.report("j1", "a", "complete"), 409, "NOT_LEASED", None)
        t = self.get("j1", "a")
        self.assertEqual((t["state"], t["notBefore"], t["lease"]), ("RETRY_WAIT", "2026-03-02T09:01:30Z", None))
        self.assertEqual(t["attempts"][0]["endedAt"], "2026-03-02T09:01:00Z")


class Retries(Case):
    @rule("R5.3")
    def test_backoff_doubles_per_attempt(self):
        self.submit("j1", [task("a", backoffSeconds=10, maxAttempts=5)])
        waits = []
        for attempt, now in [(1, None), (2, "2026-03-02T09:00:10Z"), (3, "2026-03-02T09:00:30Z")]:
            if now:
                self.clock(now)
            self.assertEqual(self.lease()[0]["attempt"], attempt)
            waits.append(self.fail_task("j1", "a", attempt=attempt)["notBefore"])
        self.assertEqual(waits, ["2026-03-02T09:00:10Z", "2026-03-02T09:00:30Z", "2026-03-02T09:01:10Z"])
        self.assertEqual(self.get("j1", "a")["attemptsLeft"], 2)

    @rule("R5.3")
    def test_backoff_is_capped_at_an_hour(self):
        self.submit("j1", [task("a", backoffSeconds=3000)])
        self.lease()
        self.assertEqual(self.fail_task("j1", "a")["notBefore"], "2026-03-02T09:50:00Z")
        self.clock("2026-03-02T09:50:00Z")
        self.lease()
        self.assertEqual(self.fail_task("j1", "a", attempt=2)["notBefore"], "2026-03-02T10:50:00Z")

    @rule("R5.3")
    def test_zero_backoff_is_ready_at_once(self):
        self.submit("j1", [task("a", backoffSeconds=0)])
        self.lease()
        self.clock("2026-03-02T09:00:05Z")
        t = self.fail_task("j1", "a")
        self.assertEqual((t["state"], t["readyAt"], t["notBefore"]), ("READY", "2026-03-02T09:00:05Z", None))
        self.assertEqual(self.lease()[0]["attempt"], 2)

    @rule("R5.3")
    def test_last_attempt_fails_for_good(self):
        self.submit("j1", [task("a", maxAttempts=1), task("b", "a")])
        self.lease()
        t = self.fail_task("j1", "a")
        self.assertEqual((t["state"], t["attemptsLeft"], t["finishedAt"]), ("FAILED", 0, NOW))
        self.assertEqual(self.states(), {"a": "FAILED", "b": "UPSTREAM_FAILED"})

    @rule("R5.3")
    def test_non_retryable_failure_ignores_attempts_left(self):
        self.submit("j1", [task("a", maxAttempts=10)])
        self.lease()
        t = self.fail_task("j1", "a", retryable=False)
        self.assertEqual((t["state"], t["attemptsLeft"]), ("FAILED", 9))

    @rule("R5.1")
    def test_attempts_left_counts_down(self):
        self.submit("j1", [task("a", maxAttempts=3, backoffSeconds=0)])
        left = []
        for attempt in [1, 2, 3]:
            self.lease()
            left.append(self.get("j1", "a")["attemptsLeft"])
            self.fail_task("j1", "a", attempt=attempt)
        self.assertEqual(left, [2, 1, 0])
        self.assertEqual(self.get("j1", "a")["state"], "FAILED")
        self.assertEqual([a["outcome"] for a in self.get("j1", "a")["attempts"]], ["FAILED"] * 3)


class Cascades(Case):
    @rule("R5.4")
    def test_cascade_spares_terminal_tasks_and_other_branches(self):
        self.submit("j1", [task("a"), task("b", "a"), task("c", "a"), task("d", "b"), task("e")])
        self.lease(max=1)
        self.complete("j1", "a")
        self.lease(max=3)
        self.complete("j1", "c")
        self.fail_task("j1", "b", retryable=False)
        self.assertEqual(self.states(), {"a": "SUCCEEDED", "b": "FAILED", "c": "SUCCEEDED", "d": "UPSTREAM_FAILED",
                                         "e": "LEASED"})
        self.assertEqual(self.job()["state"], "RUNNING")

    @rule("R5.5")
    def test_job_fails_once_the_last_open_task_ends(self):
        self.submit("j1", [task("a"), task("b")])
        self.lease(max=2, ttlSeconds=3600)
        self.fail_task("j1", "a", retryable=False)
        self.assertEqual((self.job()["state"], self.job()["finishedAt"]), ("RUNNING", None))
        self.clock("2026-03-02T09:20:00Z")
        self.complete("j1", "b")
        job = self.job()
        self.assertEqual((job["state"], job["finishedAt"]), ("FAILED", "2026-03-02T09:20:00Z"))

    @rule("R5.4")
    def test_deep_cascade_stamps_every_descendant(self):
        names = ["s%02d" % i for i in range(50)]
        self.submit("j1", [task(n, *([names[i - 1]] if i else [])) for i, n in enumerate(names)] +
                    [task("side", "s10", "s20")])
        self.lease(ttlSeconds=3600)
        self.clock("2026-03-02T09:07:00Z")
        self.fail_task("j1", "s00", retryable=False)
        job = self.job()
        self.assertEqual(job["counts"]["UPSTREAM_FAILED"], 50)
        self.assertEqual(self.get("j1", "side")["finishedAt"], "2026-03-02T09:07:00Z")
        self.assertEqual(self.get("j1", "s49")["state"], "UPSTREAM_FAILED")
        self.assertEqual(job["state"], "FAILED")


class Events(Case):
    @rule("R9.2")
    def test_expiry_without_attempts_fails_at_the_expiry_time(self):
        self.submit("j1", [task("a", maxAttempts=1), task("b", "a")])
        self.lease(ttlSeconds=45)
        self.clock("2026-03-02T12:00:00Z")
        job = self.job()
        self.assertEqual((job["state"], job["finishedAt"], job["updatedAt"], job["version"]),
                         ("FAILED", "2026-03-02T09:00:45Z", "2026-03-02T09:00:45Z", 3))
        self.assertEqual(self.get("j1", "b")["finishedAt"], "2026-03-02T09:00:45Z")
        self.assertEqual(self.get("j1", "a")["attempts"][0]["outcome"], "EXPIRED")

    @rule("R9.4")
    def test_every_event_is_one_change(self):
        self.submit("j1", [task("a", backoffSeconds=10), task("b", backoffSeconds=20)])
        self.lease(max=2, ttlSeconds=30)
        self.clock("2026-03-02T09:10:00Z")
        job = self.job()
        self.assertEqual((job["version"], job["updatedAt"]), (6, "2026-03-02T09:00:50Z"))

    @rule("R9.1")
    def test_wake_after_the_new_clock_waits(self):
        self.submit("j1", [task("a", backoffSeconds=600)])
        self.lease(ttlSeconds=60)
        self.clock("2026-03-02T09:05:00Z")
        t = self.get("j1", "a")
        self.assertEqual((t["state"], t["notBefore"]), ("RETRY_WAIT", "2026-03-02T09:11:00Z"))
        self.assertEqual(self.version(), 3)
        self.clock("2026-03-02T09:30:00Z")
        t = self.get("j1", "a")
        self.assertEqual((t["state"], t["readyAt"], t["notBefore"]), ("READY", "2026-03-02T09:11:00Z", None))

    @rule("R9.1")
    def test_events_of_several_jobs_keep_their_own_times(self):
        self.submit("ja", [task("a", maxAttempts=1)])
        self.submit("jb", [task("a", maxAttempts=1)])
        self.lease("w1", max=1, ttlSeconds=30)
        self.lease("w2", max=1, ttlSeconds=20)
        self.clock("2026-03-02T10:00:00Z")
        self.assertEqual((self.job("ja")["finishedAt"], self.job("jb")["finishedAt"]),
                         ("2026-03-02T09:00:30Z", "2026-03-02T09:00:20Z"))

    @rule("R9.1")
    def test_a_pass_runs_retries_through_to_the_end(self):
        self.submit("j1", [task("a", maxAttempts=2, backoffSeconds=0), task("b", "a")])
        self.lease(ttlSeconds=10)
        self.clock("2026-03-02T09:00:10Z")
        self.lease(ttlSeconds=10)
        self.clock("2026-03-02T09:01:00Z")
        self.assertEqual(self.states(), {"a": "FAILED", "b": "UPSTREAM_FAILED"})
        self.assertEqual(self.job()["finishedAt"], "2026-03-02T09:00:20Z")

    @rule("R9.2")
    def test_heartbeat_moves_the_expiry(self):
        self.submit("j1", [task("a", maxAttempts=1)])
        self.lease(ttlSeconds=30)
        self.clock("2026-03-02T09:00:20Z")
        self.ok(self.report("j1", "a", "heartbeat"))
        self.clock("2026-03-02T09:00:40Z")
        self.assertEqual(self.get("j1", "a")["state"], "LEASED")
        self.clock("2026-03-02T09:00:50Z")
        self.assertEqual(self.get("j1", "a")["state"], "FAILED")
        self.assertEqual(self.get("j1", "a")["finishedAt"], "2026-03-02T09:00:50Z")


class Operations(Case):
    @rule("R10.1")
    def test_patch_checks_in_order(self):
        self.submit()
        self.error(self.operate("PATCH", "/jobs/j1", "3", {"priority": 1}), 400, "INVALID_HEADER", "If-Match")
        self.error(self.operate("PATCH", "/jobs/j1", 'W/"1"', {"priority": 1}), 400, "INVALID_HEADER", "If-Match")
        self.error(self.operate("PATCH", "/jobs/j1", 2, {"priority": "x"}), 412, "VERSION_MISMATCH", "If-Match")
        self.error(self.operate("PATCH", "/jobs/j1", 1, {"priority": 10}), 400, "FIELD_FORMAT", "priority")
        self.error(self.operate("PATCH", "/jobs/j1", 1, {}), 400, "FIELD_REQUIRED", "priority")
        self.ok(self.operate("POST", "/jobs/j1/cancel"))
        self.error(self.operate("PATCH", "/jobs/j1", 2, {"priority": 1}), 409, "JOB_FINISHED", None)

    @rule("R10.1")
    def test_priority_change_reorders_leasing(self):
        self.submit("j1", [task("a")])
        self.submit("j2", [task("a")])
        self.ok(self.operate("PATCH", "/jobs/j2", 1, {"priority": 9}))
        self.assertEqual(self.picked(max=2), [("j2", "a"), ("j1", "a")])

    @rule("R10.2")
    def test_cancel_ends_a_running_attempt(self):
        self.submit("j1", [task("a"), task("b", backoffSeconds=60), task("c", "a")])
        self.lease(max=2)
        self.fail_task("j1", "b")
        self.clock("2026-03-02T09:00:30Z")
        r = self.operate("POST", "/jobs/j1/cancel", 3)
        self.assertEqual((r.status, r.header("ETag"), r.body["finishedAt"]), (200, '"4"', "2026-03-02T09:00:30Z"))
        a = self.get("j1", "a")
        self.assertEqual((a["state"], a["lease"], a["finishedAt"]), ("CANCELLED", None, "2026-03-02T09:00:30Z"))
        self.assertEqual(a["attempts"][0]["outcome"], "CANCELLED")
        self.assertEqual(self.ok(call("GET", "/tenants/acme"))["leased"], 0)
        self.error(self.report("j1", "a", "complete"), 409, "NOT_LEASED", None)
        self.clock("2026-03-02T09:05:00Z")
        self.assertEqual((self.get("j1", "b")["state"], self.version()), ("CANCELLED", 4))

    @rule("R10.2")
    def test_cancel_checks(self):
        self.submit()
        self.error(self.operate("POST", "/jobs/j1/cancel", 7), 412, "VERSION_MISMATCH", "If-Match")
        self.error(self.operate("POST", "/jobs/j1/cancel", "one"), 400, "INVALID_HEADER", "If-Match")
        self.ok(self.operate("POST", "/jobs/j1/cancel"))
        self.error(self.operate("POST", "/jobs/j1/cancel"), 409, "JOB_FINISHED", None)

    @rule("R10.3")
    def test_retry_checks(self):
        self.submit("j1", [task("a"), task("b")])
        self.lease()
        self.fail_task("j1", "a", retryable=False)
        self.error(self.operate("POST", "/jobs/j1/tasks/a/retry"), 428, "VERSION_REQUIRED", "If-Match")
        self.error(self.operate("POST", "/jobs/j1/tasks/a/retry", 1), 412, "VERSION_MISMATCH", "If-Match")
        self.error(self.operate("POST", "/jobs/j1/tasks/b/retry", 3), 409, "NOT_RETRYABLE", None)
        self.ok(self.operate("POST", "/jobs/j1/cancel"))
        self.error(self.operate("POST", "/jobs/j1/tasks/a/retry", 4), 409, "JOB_CANCELLED", None)

    @rule("R10.4")
    def test_retry_restores_the_budget_and_keeps_history(self):
        self.submit("j1", [task("a", maxAttempts=2, backoffSeconds=0)])
        for attempt in [1, 2]:
            self.lease()
            self.fail_task("j1", "a", attempt=attempt)
        self.clock("2026-03-02T09:30:00Z")
        r = self.operate("POST", "/jobs/j1/tasks/a/retry", self.version())
        self.assertEqual((r.status, r.body["state"], r.body["finishedAt"]), (200, "RUNNING", None))
        t = self.get("j1", "a")
        self.assertEqual((t["state"], t["attemptsLeft"], t["readyAt"], t["finishedAt"], len(t["attempts"])),
                         ("READY", 2, "2026-03-02T09:30:00Z", None, 2))
        self.assertEqual(self.lease()[0]["attempt"], 3)

    @rule("R10.4")
    def test_retry_spares_descendants_of_another_failure(self):
        self.submit("j1", [task("a"), task("b"), task("d", "a", "b"), task("e", "d")])
        self.lease(max=2)
        self.fail_task("j1", "a", retryable=False)
        self.fail_task("j1", "b", retryable=False)
        self.ok(self.operate("POST", "/jobs/j1/tasks/a/retry", self.version()))
        self.assertEqual(self.states(), {"a": "READY", "b": "FAILED", "d": "UPSTREAM_FAILED", "e": "UPSTREAM_FAILED"})
        self.ok(self.operate("POST", "/jobs/j1/tasks/b/retry", self.version()))
        self.assertEqual(self.states(), {"a": "READY", "b": "READY", "d": "BLOCKED", "e": "BLOCKED"})
        self.assertIsNone(self.get("j1", "e")["finishedAt"])

    @rule("R10.4")
    def test_retried_task_runs_through_to_success(self):
        self.chain()
        self.lease()
        self.fail_task("j1", "a", retryable=False)
        self.ok(self.operate("POST", "/jobs/j1/tasks/a/retry", 3))
        for name in ["a", "b", "c"]:
            self.run_task("j1", name)
        self.assertEqual(self.job()["state"], "SUCCEEDED")
        self.assertIsNone(self.get("j1", "a")["result"])

    @rule("R10.5")
    def test_delete_checks(self):
        self.submit("j1", [task("a")])
        self.submit("j2", [task("a")])
        self.run_task("j1", "a")
        self.error(self.operate("DELETE", "/jobs/j1", 1), 412, "VERSION_MISMATCH", "If-Match")
        self.error(self.operate("DELETE", "/jobs/j1", "x"), 400, "INVALID_HEADER", "If-Match")
        r = self.operate("DELETE", "/jobs/j1", 3)
        self.assertEqual((r.status, r.text), (204, ""))
        self.error(call("GET", "/jobs/j1/tasks/a"), 404, "NOT_FOUND", None)
        self.assertEqual(self.job("j2")["state"], "RUNNING")
