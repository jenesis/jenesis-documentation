from lib import Case, call, rule, task, MISSING, NOW


class General(Case):
    @rule("R1.3")
    def test_trailing_slash_wrong_method_and_case_do_not_match(self):
        self.submit()
        self.error(call("GET", "/jobs/j1/"), 404, "ROUTE_NOT_FOUND", None)
        self.error(call("DELETE", "/leases"), 404, "ROUTE_NOT_FOUND", None)
        self.error(call("GET", "/Jobs/j1"), 404, "ROUTE_NOT_FOUND", None)
        self.error(call("GET", "/jobs/j1/tasks"), 404, "ROUTE_NOT_FOUND", None)

    @rule("R1.4")
    def test_array_empty_and_scalar_bodies_are_malformed(self):
        self.error(call("POST", "/jobs", [{"id": "j1"}]), 400, "MALFORMED_JSON", None)
        self.error(call("POST", "/leases", raw=b""), 400, "MALFORMED_JSON", None)
        self.error(call("PUT", "/admin/clock", "2026-03-02T10:00:00Z"), 400, "MALFORMED_JSON", None)

    @rule("R1.4")
    def test_endpoints_without_body_ignore_one(self):
        self.submit()
        self.ok(call("POST", "/jobs/j1/cancel", raw=b"not json at all"))

    @rule("R1.2")
    def test_error_body_shape(self):
        r = call("GET", "/jobs/nope")
        self.assertEqual(r.status, 404)
        self.assertEqual(set(r.body.keys()), {"error"})
        self.assertEqual(set(r.body["error"].keys()), {"code", "field", "message"})
        self.assertIsNone(r.body["error"]["field"])

    @rule("R1.5")
    def test_integer_field_types(self):
        for bad in ["5", 5.5, True, [5]]:
            self.error(self.submit_raw(priority=bad), 400, "FIELD_TYPE", "priority")
        raw = b'{"id": "j1", "tenant": "acme", "priority": 1e0, "tasks": [{"name": "a", "pool": "p"}]}'
        self.error(call("POST", "/jobs", raw=raw), 400, "FIELD_TYPE", "priority")

    @rule("R1.5")
    def test_absent_and_null_are_required(self):
        self.error(self.submit_raw(tenant=MISSING), 400, "FIELD_REQUIRED", "tenant")
        self.error(self.submit_raw(tenant=None), 400, "FIELD_REQUIRED", "tenant")
        self.error(self.submit_raw(tasks=[{"name": "a"}]), 400, "FIELD_REQUIRED", "tasks[0].pool")

    @rule("R1.5")
    def test_optional_null_means_default(self):
        body = self.submit("j1", [task("a", priority=None, maxAttempts=None, payload=None)], priority=None)
        self.assertEqual(body["priority"], 5)
        t = self.get("j1", "a")
        self.assertEqual((t["priority"], t["maxAttempts"], t["payload"]), (5, 3, None))

    @rule("R1.5")
    def test_job_fields_are_checked_in_order_before_task_fields(self):
        self.error(self.submit_raw("Bad", tenant="X"), 400, "FIELD_FORMAT", "id")
        self.error(self.submit_raw(tenant="X", priority=10), 400, "FIELD_FORMAT", "tenant")
        self.error(self.submit_raw(priority=10, tasks=[task("BAD")]), 400, "FIELD_FORMAT", "priority")

    @rule("R1.5")
    def test_tasks_must_be_an_array_of_objects_of_bounded_length(self):
        self.error(self.submit_raw(tasks="a"), 400, "FIELD_TYPE", "tasks")
        self.error(self.submit_raw(tasks=[task("a"), 1]), 400, "FIELD_TYPE", "tasks")
        self.error(self.submit_raw(tasks=[]), 400, "FIELD_FORMAT", "tasks")
        self.error(self.submit_raw(tasks=[task("t%d" % i) for i in range(2001)]), 400, "FIELD_FORMAT", "tasks")

    @rule("R1.5")
    def test_elements_are_checked_in_order_and_field_by_field(self):
        self.error(self.submit_raw(tasks=[task("a", pool="P"), task("B")]), 400, "FIELD_FORMAT", "tasks[0].pool")
        self.error(self.submit_raw(tasks=[task("a", dependsOn="b", priority=99)]), 400, "FIELD_TYPE",
                   "tasks[0].dependsOn")
        self.error(self.submit_raw(tasks=[task("a"), task("b", payload=[1])]), 400, "FIELD_TYPE",
                   "tasks[1].payload")

    @rule("R1.5")
    def test_depends_on_format(self):
        for bad in [["a", "a"], ["Bad"], ["x%d" % i for i in range(51)]]:
            self.error(self.submit_raw(tasks=[task("a", dependsOn=bad)]), 400, "FIELD_FORMAT",
                       "tasks[0].dependsOn")
        self.error(self.submit_raw(tasks=[task("a", dependsOn=["b", 3])]), 400, "FIELD_TYPE", "tasks[0].dependsOn")

    @rule("R1.5")
    def test_task_integer_ranges(self):
        for name, bad in [("maxAttempts", 0), ("maxAttempts", 11), ("backoffSeconds", -1), ("backoffSeconds", 3601),
                          ("estimateSeconds", 0), ("estimateSeconds", 86401), ("priority", -1), ("priority", 10)]:
            self.error(self.submit_raw(tasks=[task("a", **{name: bad})]), 400, "FIELD_FORMAT", "tasks[0]." + name)
        self.submit("j1", [task("a", maxAttempts=10, backoffSeconds=3600, estimateSeconds=86400, priority=0)])

    @rule("R1.6")
    def test_unknown_and_wrongly_cased_fields_are_ignored(self):
        body = self.submit("j1", [task("a", Priority=9, colour="red")], Priority=9, labels={"x": "y"})
        self.assertEqual(body["priority"], 5)
        self.assertNotIn("labels", body)
        self.assertEqual(self.get("j1", "a")["priority"], 5)

    @rule("R1.7")
    def test_field_errors_precede_semantic_errors(self):
        self.submit()
        self.error(self.submit_raw(tasks=[task("a"), task("a"), task("c", maxAttempts=0)]), 400, "FIELD_FORMAT",
                   "tasks[2].maxAttempts")

    @rule("R1.8")
    def test_timestamps_must_be_exact_utc(self):
        for bad in ["2026-02-30T10:00:00Z", "2026-03-02T24:00:00Z", "2026-03-02T10:00:00+00:00",
                    "2026-03-02T10:00:00.000Z", "2026-03-02 10:00:00Z", "2026-03-02T10:00Z"]:
            self.error(call("PUT", "/admin/clock", {"now": bad}), 400, "FIELD_FORMAT", "now")

    @rule("R2.2")
    def test_clock_fields_and_same_time(self):
        self.error(call("PUT", "/admin/clock", {}), 400, "FIELD_REQUIRED", "now")
        self.error(call("PUT", "/admin/clock", {"now": 5}), 400, "FIELD_TYPE", "now")
        self.assertEqual(self.clock(NOW), {"now": NOW})

    @rule("R2.5")
    def test_reset_clears_tenant_limits_and_keys(self):
        self.ok(call("PUT", "/tenants/acme", {"maxLeased": 2}))
        self.ok(self.submit_raw("j1", headers={"Idempotency-Key": "key-00001"}), 201)
        self.ok(call("POST", "/admin/reset", {}), 204)
        self.clock(NOW)
        self.assertEqual(self.ok(call("GET", "/tenants/acme")), {"tenant": "acme", "maxLeased": None, "leased": 0})
        r = self.submit_raw("j2", headers={"Idempotency-Key": "key-00001"})
        self.assertEqual(r.status, 201)
        self.assertIsNone(r.header("Idempotent-Replay"))

    @rule("R3.1")
    def test_name_patterns(self):
        self.error(self.submit_raw("j" * 49), 400, "FIELD_FORMAT", "id")
        self.error(self.submit_raw("-j"), 400, "FIELD_FORMAT", "id")
        self.error(self.submit_raw(tenant="a"), 400, "FIELD_FORMAT", "tenant")
        self.error(self.submit_raw(tenant="t" * 25), 400, "FIELD_FORMAT", "tenant")
        self.error(self.submit_raw(tasks=[task("_a")]), 400, "FIELD_FORMAT", "tasks[0].name")
        self.submit("j" * 48, [task("a_b-1"), task("x" * 40, pool="p" * 24)], tenant="t" * 24)

    @rule("R3.2")
    def test_unknown_job_or_task_is_not_found_before_anything_else(self):
        self.submit()
        self.error(call("GET", "/jobs/zz"), 404, "NOT_FOUND", None)
        self.error(call("GET", "/jobs/j1/tasks/zz"), 404, "NOT_FOUND", None)
        self.error(call("POST", "/jobs/j1/tasks/zz/complete", raw=b"x"), 404, "NOT_FOUND", None)
        self.error(call("PATCH", "/jobs/zz", {"priority": 1}), 404, "NOT_FOUND", None)
        self.error(call("POST", "/jobs/zz/tasks/a/retry"), 404, "NOT_FOUND", None)
        self.error(call("GET", "/jobs/zz/critical-path"), 404, "NOT_FOUND", None)
        self.error(call("DELETE", "/jobs/zz"), 404, "NOT_FOUND", None)
