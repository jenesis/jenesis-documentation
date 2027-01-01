from lib import Case, call, rule, counts, T0, START, HOUR

BLOCKS = "from=%s&to=%s&step=600" % (START, HOUR)


def at(hms):
    h, m, s = (int(x) for x in hms.split(":"))
    return (h - 12) * 3600 + m * 60 + s


def ts(hms, day=19):
    return "2026-03-%02dT%s:00Z" % (day, hms) if hms.count(":") == 1 else "2026-03-%02dT%sZ" % (day, hms)


class Later(Case):
    def setUp(self):
        super().setUp()
        self.clock("2026-03-19T12:59:30Z")


class Folding(Later):
    @rule("R14.2")
    def test_worked_example_three(self):
        self.send(1001, 1, [(at("12:03:10"), "battery", 3100), (at("12:08:00"), "battery", 3500),
                            (at("12:10:30"), "battery", 4200)])
        self.clock("2026-03-19T13:10:30Z")
        series = self.series(1001, "battery", BLOCKS + "&percentiles=50")["series"]
        self.assertEqual(series, [
            {"start": START, "count": 2, "gaps": 0, "sum": 6600, "min": 3100, "max": 3500,
             "percentiles": {"p50": 3300}, "histogram": [0, 1, 1, 0, 0, 0, 0, 0]},
            {"start": ts("12:10"), "count": 1, "gaps": 0, "sum": 4200, "min": 4200, "max": 4200,
             "percentiles": {"p50": 4200}, "histogram": [0, 0, 0, 0, 0, 0, 1, 0]}])
        self.assertEqual(self.series(1001, "battery")["series"], [])

    @rule("R14.2")
    def test_gaps_fold_with_the_values(self):
        self.send(1001, 1, [(0, "battery", "gap"), (61, "battery", 3000), (122, "battery", "gap")])
        self.clock("2026-03-19T14:00:00Z")
        entry = self.series(1001, "battery", BLOCKS)["series"][0]
        self.assertEqual((entry["count"], entry["gaps"], entry["sum"]), (1, 2, 3000))

    @rule("R14.2")
    def test_one_minute_at_a_time_folds_into_one_rollup(self):
        self.send(1001, 1, [(m * 60, "battery", 3000 + m) for m in range(10)])
        for minute in range(10):
            self.clock("2026-03-19T13:%02d:00Z" % (minute + 1))
        self.assertEqual(self.ok(call("GET", "/admin/retention"), 200)["rollups"], 1)
        entry = self.series(1001, "battery", BLOCKS)["series"][0]
        self.assertEqual((entry["count"], entry["sum"], entry["min"], entry["max"]), (10, 30045, 3000, 3009))

    @rule("R14.2")
    def test_rollups_are_per_device_and_metric(self):
        self.send(1001, 1, [(0, "battery", 3000), (0, "temperature", 100)])
        self.send(1002, 1, [(0, "battery", 4000)])
        self.clock("2026-03-19T14:00:00Z")
        self.assertEqual(self.ok(call("GET", "/admin/retention"), 200)["rollups"], 3)
        self.assertEqual(self.series(1001, "battery", BLOCKS)["series"][0]["sum"], 3000)

    @rule("R14.7")
    def test_stats_count_windows_only(self):
        self.send(1001, 1, [(0, "battery", 3000), (0, "temperature", 100)])
        self.clock("2026-03-19T14:00:00Z")
        self.assertEqual(self.ok(call("GET", "/admin/stats"), 200)["aggregates"], 0)


class Retention(Later):
    @rule("R15.1")
    def test_retention_report(self):
        self.send(1001, 1, [(0, "battery", 3000), (650, "battery", 3000), (0, "temperature", 5)])
        self.clock("2026-03-19T13:10:30Z")
        self.assertEqual(self.ok(call("GET", "/admin/retention"), 200), {
            "aggregates": 0, "rollups": 3, "oldestWindow": "2026-03-19T12:11:00Z",
            "oldestRollup": "2026-03-18T13:20:00Z"})

    @rule("R15.1")
    def test_retention_report_after_reset(self):
        self.ok(call("POST", "/admin/reset", {}), 204)
        self.assertEqual(self.ok(call("GET", "/admin/retention"), 200), {
            "aggregates": 0, "rollups": 0, "oldestWindow": "2025-12-31T23:01:00Z",
            "oldestRollup": "2025-12-31T00:10:00Z"})

    @rule("R14.3")
    def test_a_rollup_lasts_a_day(self):
        self.send(1001, 1, [(0, "battery", 3000)])
        self.clock("2026-03-20T11:50:00Z")
        self.assertEqual(self.ok(call("GET", "/admin/retention"), 200)["rollups"], 1)
        self.clock("2026-03-20T11:59:59Z")
        self.assertEqual(self.ok(call("GET", "/admin/retention"), 200)["rollups"], 1)
        self.clock("2026-03-20T12:00:00Z")
        self.assertEqual(self.ok(call("GET", "/admin/retention"), 200)["rollups"], 0)

    @rule("R14.3")
    def test_a_window_too_old_for_any_rollup_is_discarded(self):
        self.send(1001, 1, [(0, "battery", 3000)])
        self.clock("2026-03-21T12:00:00Z")
        self.assertEqual(self.ok(call("GET", "/admin/retention"), 200)["rollups"], 0)
        self.clock("2026-03-19T12:30:00Z")
        self.assertEqual(self.series(1001, "battery", BLOCKS)["series"], [])

    @rule("R14.4")
    def test_moving_back_and_forward_adds_to_the_held_rollup(self):
        self.send(1001, 1, [(0, "battery", 3000)])
        self.clock("2026-03-19T13:30:00Z")
        self.clock("2026-03-19T12:05:00Z")
        self.send(1001, 2, [(60, "battery", 3400)])
        self.clock("2026-03-19T13:30:00Z")
        entry = self.series(1001, "battery", BLOCKS)["series"][0]
        self.assertEqual((entry["count"], entry["sum"]), (2, 6400))

    @rule("R14.5")
    def test_records_for_a_rolled_up_minute_are_late(self):
        self.send(1001, 1, [(0, "battery", 3000)])
        self.clock("2026-03-19T13:30:00Z")
        self.assertEqual(self.send(1001, 2, [(0, "battery", 3000)])["rejected"], counts(late=1))

    @rule("R14.6")
    def test_retiring_removes_rollups(self):
        self.send(1001, 1, [(0, "battery", 3000)])
        self.send(1002, 1, [(0, "battery", 3000)])
        self.clock("2026-03-19T13:30:00Z")
        self.ok(call("DELETE", "/devices/1001"), 204)
        self.assertEqual(self.ok(call("GET", "/admin/retention"), 200)["rollups"], 1)
        self.ok(call("POST", "/devices", {"id": 1001, "fleet": "north-1", "metrics": ["battery"]}), 201)
        self.assertEqual(self.series(1001, "battery", BLOCKS)["series"], [])

    @rule("R14.6")
    def test_reset_discards_rollups(self):
        self.send(1001, 1, [(0, "battery", 3000)])
        self.clock("2026-03-19T13:30:00Z")
        self.ok(call("POST", "/admin/reset", {}), 204)
        self.assertEqual(self.ok(call("GET", "/admin/retention"), 200)["rollups"], 0)


class Queries(Later):
    @rule("R8.2")
    def test_new_steps(self):
        for step in ["600", "1800"]:
            self.assertEqual(self.series(1001, "battery", "from=%s&to=%s&step=%s" % (START, HOUR, step))["step"],
                             int(step))
        self.error(call("GET", "/devices/1001/metrics/battery?from=%s&to=%s&step=1200" % (START, HOUR)), 400,
                   "INVALID_QUERY", "step")

    @rule("R8.3")
    def test_steps_shorter_than_a_block_read_no_rollup(self):
        self.send(1001, 1, [(0, "battery", 3000)])
        self.clock("2026-03-19T13:30:00Z")
        self.assertEqual(self.series(1001, "battery", "from=%s&to=%s&step=300" % (START, HOUR))["series"], [])

    @rule("R8.3")
    def test_a_rollup_straddling_two_entries_is_left_out(self):
        self.send(1001, 1, [(at("12:10:00"), "battery", 3000), (at("12:20:00"), "battery", 3100)])
        self.clock("2026-03-19T13:30:00Z")
        series = self.series(1001, "battery", "from=%s&to=%s&step=900" % (START, HOUR))["series"]
        self.assertEqual([(e["start"], e["sum"]) for e in series], [(ts("12:15"), 3100)])

    @rule("R8.3")
    def test_a_partly_folded_block_merges_rollup_and_windows(self):
        self.send(1001, 1, [(at("12:05:00"), "battery", 3000), (at("12:10:00"), "battery", 3100),
                            (at("12:13:00"), "battery", 3200), (at("12:14:00"), "battery", "gap")])
        self.clock("2026-03-19T13:10:30Z")
        series = self.series(1001, "battery", BLOCKS)["series"]
        self.assertEqual([(e["start"], e["count"], e["gaps"], e["sum"]) for e in series],
                         [(START, 1, 0, 3000), (ts("12:10"), 2, 1, 6300)])

    @rule("R8.3")
    def test_an_hour_step_reads_six_rollups(self):
        self.send(1001, 1, [(m * 60, "battery", 3000) for m in range(0, 60, 7)])
        self.clock("2026-03-19T15:00:00Z")
        entry = self.series(1001, "battery", "from=%s&to=%s&step=3600" % (START, HOUR))["series"][0]
        self.assertEqual((entry["start"], entry["count"]), (START, 9))

    @rule("R9.2")
    def test_fleet_reads_rollups_wholly_inside_its_range(self):
        self.send(1001, 1, [(at("12:02:00"), "battery", 3000), (at("12:12:00"), "battery", 3100)])
        self.send(1002, 1, [(at("12:13:00"), "battery", 4400)])
        self.clock("2026-03-19T13:30:00Z")
        agg = self.fleet("north-1", "battery", "from=2026-03-19T12:05:00Z&to=%s" % HOUR)
        self.assertEqual((agg["devices"], agg["count"], agg["sum"], agg["max"]), (2, 2, 7500, 4400))
        self.assertEqual(agg["top"], [{"device": 1001, "count": 1, "max": 3100},
                                      {"device": 1002, "count": 1, "max": 4400}])

    @rule("R9.3")
    def test_fleet_mixes_windows_and_rollups(self):
        self.send(1001, 1, [(0, "battery", 3000)])
        self.clock("2026-03-19T13:05:00Z")
        self.send(1002, 1, [(at("13:01:00"), "battery", 3600)])
        agg = self.fleet("north-1", "battery", "from=%s&to=2026-03-19T14:00:00Z" % START)
        self.assertEqual((agg["devices"], agg["count"], agg["sum"]), (2, 2, 6600))
