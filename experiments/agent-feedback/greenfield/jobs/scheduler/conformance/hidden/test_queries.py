from lib import Case, call, rule, task


def lattice(weight=lambda layer, index: 1):
    tasks = []
    for layer in range(40):
        for index in range(50):
            deps = [] if layer == 0 else ["l%02d-%02d" % (layer - 1, index), "l%02d-%02d" % (layer - 1, (index + 1) % 50)]
            tasks.append(task("l%02d-%02d" % (layer, index), *deps, estimateSeconds=weight(layer, index)))
    return tasks


class CriticalPath(Case):
    def path(self, jid="j1"):
        return self.ok(call("GET", "/jobs/%s/critical-path" % jid))

    @rule("R13.1")
    def test_finished_tasks_leave_the_path(self):
        self.submit("j1", [task("a", estimateSeconds=60), task("b", "a", estimateSeconds=30),
                           task("c", "b", estimateSeconds=30)])
        self.run_task("j1", "a")
        self.assertEqual(self.path(), {"job": "j1", "totalSeconds": 60, "tasks": ["b", "c"]})

    @rule("R13.2")
    def test_no_open_task_gives_an_empty_path(self):
        self.submit()
        self.run_task("j1", "a")
        self.assertEqual(self.path(), {"job": "j1", "totalSeconds": 0, "tasks": []})

    @rule("R13.1")
    def test_equal_weights_go_to_the_smaller_sequence(self):
        self.submit("j1", [task("m", estimateSeconds=5), task("n", "m", estimateSeconds=5),
                           task("b", estimateSeconds=9), task("z", "b", estimateSeconds=1),
                           task("b-", estimateSeconds=10)])
        self.assertEqual(self.path()["tasks"], ["b", "z"])

    @rule("R13.1")
    def test_ties_compare_element_by_element(self):
        self.submit("j1", [task("a", estimateSeconds=1), task("q", "a", estimateSeconds=2),
                           task("c", "a", estimateSeconds=1), task("d", "c", estimateSeconds=1),
                           task("e", "q", "d", estimateSeconds=1)])
        self.assertEqual(self.path(), {"job": "j1", "totalSeconds": 4, "tasks": ["a", "c", "d", "e"]})

    @rule("R13.1")
    def test_weight_beats_length(self):
        self.submit("j1", [task("x", estimateSeconds=100), task("a", estimateSeconds=10),
                           task("b", "a", estimateSeconds=10), task("c", "b", estimateSeconds=10)])
        self.assertEqual(self.path(), {"job": "j1", "totalSeconds": 100, "tasks": ["x"]})

    @rule("R13.1")
    def test_leased_and_waiting_tasks_are_open(self):
        self.submit("j1", [task("a", backoffSeconds=60, estimateSeconds=7), task("b", estimateSeconds=5),
                           task("c", "a", "b", estimateSeconds=1)])
        self.lease(max=2)
        self.fail_task("j1", "a")
        self.assertEqual(self.path()["tasks"], ["a", "c"])

    @rule("R13.1")
    def test_large_lattice_heavy_lane(self):
        self.submit("j1", lattice(lambda layer, index: 2 if index == 7 else 1))
        self.assertEqual(self.path(), {"job": "j1", "totalSeconds": 80, "tasks": ["l%02d-07" % i for i in range(40)]})

    @rule("R13.1")
    def test_large_lattice_tie_break(self):
        self.submit("j1", lattice())
        self.assertEqual(self.path(), {"job": "j1", "totalSeconds": 40, "tasks": ["l%02d-00" % i for i in range(40)]})


class BlockedBy(Case):
    def blocked(self, name, jid="j1"):
        return self.ok(call("GET", "/jobs/%s/tasks/%s/blocked-by" % (jid, name)))

    @rule("R13.3")
    def test_failed_ancestor_is_on_the_frontier(self):
        self.chain()
        self.lease()
        self.fail_task("j1", "a", retryable=False)
        self.assertEqual(self.blocked("c"), {"job": "j1", "task": "c", "state": "UPSTREAM_FAILED",
                                             "waitingOn": ["a", "b"], "frontier": ["a"]})

    @rule("R13.3")
    def test_nothing_to_wait_for(self):
        self.chain()
        self.run_task("j1", "a")
        self.run_task("j1", "b")
        self.assertEqual(self.blocked("c"), {"job": "j1", "task": "c", "state": "READY", "waitingOn": [],
                                             "frontier": []})
        self.assertEqual(self.blocked("a")["waitingOn"], [])

    @rule("R13.3")
    def test_names_sort_by_character_code(self):
        self.submit("j1", [task("ab"), task("a_b"), task("a1"), task("a-b"), task("z", "ab", "a_b", "a1", "a-b")])
        body = self.blocked("z")
        self.assertEqual(body["waitingOn"], ["a-b", "a1", "a_b", "ab"])
        self.assertEqual(body["frontier"], ["a-b", "a1", "a_b", "ab"])

    @rule("R13.3")
    def test_transitive_ancestors_through_a_large_graph(self):
        self.submit("j1", lattice())
        body = self.blocked("l39-00")
        self.assertEqual(len(body["waitingOn"]), 819)
        self.assertEqual(body["frontier"], ["l00-%02d" % i for i in range(40)])

    @rule("R13.3")
    def test_leased_ancestor_with_succeeded_dependencies_is_on_the_frontier(self):
        self.submit("j1", [task("a"), task("b", "a"), task("c", "b"), task("d", "c")])
        self.run_task("j1", "a")
        self.lease()
        self.assertEqual(self.blocked("d"), {"job": "j1", "task": "d", "state": "BLOCKED", "waitingOn": ["b", "c"],
                                             "frontier": ["b"]})

    @rule("R13.3")
    def test_unknown_task_is_not_found(self):
        self.submit()
        self.error(call("GET", "/jobs/j1/tasks/zz/blocked-by"), 404, "NOT_FOUND", None)
