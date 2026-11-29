import threading

from lib import Case, call, rule, task, NOW


class Order(Case):
    @rule("R7.1")
    def test_earlier_ready_goes_first(self):
        self.submit("zz", [task("a")])
        self.clock("2026-03-02T09:10:00Z")
        self.submit("aa", [task("a")])
        self.assertEqual(self.picked(max=2), [("zz", "a"), ("aa", "a")])

    @rule("R7.1")
    def test_job_identifier_then_task_name_break_ties(self):
        self.submit("b", [task("y"), task("x")])
        self.submit("a", [task("y")])
        self.assertEqual(self.picked(max=3), [("a", "y"), ("b", "x"), ("b", "y")])

    @rule("R7.1")
    def test_priority_beats_ready_time_within_a_tenant(self):
        self.submit("j1", [task("a")])
        self.clock("2026-03-02T09:10:00Z")
        self.submit("j2", [task("a")], priority=6)
        self.assertEqual(self.picked(max=2), [("j2", "a"), ("j1", "a")])

    @rule("R7.1")
    def test_fairness_counts_leases_in_every_pool(self):
        self.submit("j1", [task("q1", pool="q"), task("a"), task("b")], tenant="acme")
        self.submit("j2", [task("a")], tenant="bolt")
        self.lease("w0", ["q"])
        self.assertEqual(self.picked(max=3), [("j2", "a"), ("j1", "a"), ("j1", "b")])

    @rule("R7.1")
    def test_fairness_beats_priority_across_tenants(self):
        self.submit("j1", [task("a", priority=9), task("b", priority=9)], tenant="acme")
        self.submit("j2", [task("a", priority=0)], tenant="bolt")
        self.lease()
        self.assertEqual(self.picked(), [("j2", "a")])

    @rule("R7.1")
    def test_tenant_name_breaks_fairness_ties(self):
        self.submit("j1", [task("a")], tenant="zeta")
        self.submit("j2", [task("a")], tenant="alpha")
        self.submit("j3", [task("a")], tenant="al-pha")
        self.assertEqual(self.picked(max=3), [("j3", "a"), ("j2", "a"), ("j1", "a")])

    @rule("R7.1")
    def test_fairness_alternates_inside_one_request(self):
        self.submit("j1", [task("a%d" % i) for i in range(4)], tenant="acme")
        self.submit("j2", [task("b%d" % i) for i in range(2)], tenant="bolt")
        self.assertEqual([x[1] for x in self.picked(max=6)], ["a0", "b0", "a1", "b1", "a2", "a3"])

    @rule("R7.1")
    def test_only_the_named_pools_are_served(self):
        self.submit("j1", [task("a", pool="gpu"), task("b", pool="cpu"), task("c", pool="io")])
        self.assertEqual(self.picked(pools=["cpu"], max=5), [("j1", "b")])
        self.assertEqual(sorted(self.picked(pools=["io", "gpu"], max=5)), [("j1", "a"), ("j1", "c")])

    @rule("R7.1")
    def test_max_defaults_to_one(self):
        self.submit("j1", [task("a"), task("b")])
        self.assertEqual(len(self.lease()), 1)

    @rule("R7.1")
    def test_blocked_and_waiting_tasks_are_not_leased(self):
        self.submit("j1", [task("a", backoffSeconds=60), task("b", "a")])
        self.lease()
        self.fail_task("j1", "a")
        self.assertEqual(self.lease(max=5), [])
        self.clock("2026-03-02T09:00:59Z")
        self.assertEqual(self.lease(max=5), [])
        self.clock("2026-03-02T09:01:00Z")
        got = self.lease(max=5)
        self.assertEqual([(x["task"], x["attempt"]) for x in got], [("a", 2)])


class Limits(Case):
    @rule("R11.2")
    def test_tenant_at_its_limit_is_skipped(self):
        self.ok(call("PUT", "/tenants/acme", {"maxLeased": 1}))
        self.submit("j1", [task("q1", pool="q"), task("a")], tenant="acme")
        self.submit("j2", [task("a"), task("b")], tenant="bolt")
        self.lease("w0", ["q"])
        self.assertEqual(self.picked(max=5), [("j2", "a"), ("j2", "b")])

    @rule("R11.2")
    def test_lowering_a_limit_releases_nothing(self):
        self.submit("j1", [task("a"), task("b"), task("c")])
        self.lease(max=2)
        self.assertEqual(self.ok(call("PUT", "/tenants/acme", {"maxLeased": 1})),
                         {"tenant": "acme", "maxLeased": 1, "leased": 2})
        self.assertEqual(self.lease(), [])
        self.complete("j1", "a")
        self.assertEqual(self.lease(), [])
        self.assertEqual(self.ok(call("PUT", "/tenants/acme", {"maxLeased": None})),
                         {"tenant": "acme", "maxLeased": None, "leased": 1})
        self.assertEqual(len(self.lease()), 1)

    @rule("R11.1")
    def test_tenant_endpoint_validation(self):
        self.assertEqual(self.ok(call("GET", "/tenants/nobody")), {"tenant": "nobody", "maxLeased": None, "leased": 0})
        self.error(call("GET", "/tenants/A"), 404, "NOT_FOUND", None)
        self.error(call("PUT", "/tenants/acme", {"maxLeased": 0}), 400, "FIELD_FORMAT", "maxLeased")
        self.error(call("PUT", "/tenants/acme", {"maxLeased": 10001}), 400, "FIELD_FORMAT", "maxLeased")
        self.error(call("PUT", "/tenants/acme", {"maxLeased": "1"}), 400, "FIELD_TYPE", "maxLeased")
        self.error(call("PUT", "/tenants/acme", raw=b"[]"), 400, "MALFORMED_JSON", None)

    @rule("R11.1")
    def test_leased_count_follows_completion_and_expiry(self):
        self.submit("j1", [task("a"), task("b")])
        self.lease(max=2, ttlSeconds=60)
        self.complete("j1", "a")
        self.assertEqual(self.ok(call("GET", "/tenants/acme"))["leased"], 1)
        self.clock("2026-03-02T09:01:00Z")
        self.assertEqual(self.ok(call("GET", "/tenants/acme"))["leased"], 0)


class Requests(Case):
    @rule("R7.2")
    def test_lease_defaults(self):
        self.submit()
        got = self.lease("w1")[0]
        self.assertEqual((got["attempt"], got["expiresAt"], got["payload"]), (1, "2026-03-02T09:05:00Z", None))

    @rule("R7.3")
    def test_lease_field_validation(self):
        self.error(self.lease_raw("W1"), 400, "FIELD_FORMAT", "worker")
        self.error(self.lease_raw("w1", []), 400, "FIELD_FORMAT", "pools")
        self.error(self.lease_raw("w1", ["p", "p"]), 400, "FIELD_FORMAT", "pools")
        self.error(self.lease_raw("w1", ["p%d" % i for i in range(11)]), 400, "FIELD_FORMAT", "pools")
        self.error(call("POST", "/leases", {"worker": "w1", "pools": "p"}), 400, "FIELD_TYPE", "pools")
        self.error(self.lease_raw(max=0), 400, "FIELD_FORMAT", "max")
        self.error(self.lease_raw(max=101), 400, "FIELD_FORMAT", "max")
        self.error(self.lease_raw(ttlSeconds=9), 400, "FIELD_FORMAT", "ttlSeconds")
        self.error(self.lease_raw(ttlSeconds=3601), 400, "FIELD_FORMAT", "ttlSeconds")
        self.error(call("POST", "/leases", {"pools": ["p"]}), 400, "FIELD_REQUIRED", "worker")

    @rule("R7.3")
    def test_effective_priority_and_tenant_in_the_lease(self):
        self.submit("j1", [task("a", pool="io")], tenant="bolt", priority=3)
        got = self.lease(pools=["io"])[0]
        self.assertEqual((got["tenant"], got["pool"], got["priority"]), ("bolt", "io", 3))


class Preview(Case):
    @rule("R7.5")
    def test_preview_honours_limit_and_tenant_limits(self):
        self.ok(call("PUT", "/tenants/acme", {"maxLeased": 2}))
        self.submit("j1", [task("a%d" % i) for i in range(5)])
        self.submit("j2", [task("b%d" % i) for i in range(5)], tenant="bolt")
        body = self.ok(call("GET", "/pools/p/ready?limit=5"))
        self.assertEqual(body["ready"], 10)
        self.assertEqual([x["task"] for x in body["items"]], ["a0", "b0", "a1", "b1", "b2"])
        self.assertEqual(self.ok(call("GET", "/pools/p/ready"))["ready"], 10)
        self.assertEqual(len(self.ok(call("GET", "/pools/p/ready"))["items"]), 7)

    @rule("R7.5")
    def test_preview_matches_what_a_lease_takes(self):
        self.submit("j1", [task("a"), task("b", priority=9), task("c")], tenant="acme")
        self.submit("j2", [task("a"), task("b")], tenant="bolt", priority=1)
        preview = [(x["job"], x["task"]) for x in self.ok(call("GET", "/pools/p/ready?limit=4"))["items"]]
        self.assertEqual(preview, self.picked(max=4))

    @rule("R7.5")
    def test_preview_query_validation(self):
        for bad in ["0", "501", "", "abc", "-1", "5.0"]:
            self.error(call("GET", "/pools/p/ready?limit=" + bad), 400, "INVALID_QUERY", "limit")
        self.ok(call("GET", "/pools/p/ready?limit=500&colour=red"))
        self.ok(call("GET", "/pools/p/ready?limit=2&limit=0"))

    @rule("R7.5")
    def test_preview_of_an_empty_pool(self):
        self.assertEqual(self.ok(call("GET", "/pools/nothing-here/ready")),
                         {"pool": "nothing-here", "ready": 0, "items": []})


class Concurrency(Case):
    @rule("R0.3")
    def test_concurrent_leases_never_share_a_task(self):
        self.submit("j1", [task("t%02d" % i) for i in range(40)])
        got, threads = [], []

        def worker(n):
            for _ in range(3):
                r = self.lease_raw("w%d" % n, max=2)
                got.extend((x["job"], x["task"]) for x in r.body["leases"])
        for n in range(10):
            threads.append(threading.Thread(target=worker, args=(n,)))
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(len(got), 40)
        self.assertEqual(len(set(got)), 40)
        self.assertEqual(self.job()["counts"]["LEASED"], 40)
        self.assertEqual(self.version(), 21)

    @rule("R0.3")
    def test_concurrent_completions_release_the_join_once(self):
        self.submit("j1", [task("t%02d" % i) for i in range(20)] + [task("join", *["t%02d" % i for i in range(20)])])
        self.lease(max=20)
        errors = []

        def finish(i):
            r = self.report("j1", "t%02d" % i, "complete")
            if r.status != 200:
                errors.append(r)
        threads = [threading.Thread(target=finish, args=(i,)) for i in range(20)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(errors, [])
        self.assertEqual(self.get("j1", "join")["state"], "READY")
        self.assertEqual(self.version(), 22)
        self.assertEqual(self.picked(max=5), [("j1", "join")])
