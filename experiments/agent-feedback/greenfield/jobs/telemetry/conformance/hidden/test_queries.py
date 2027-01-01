from lib import Case, call, rule, START, HOUR

RANGE = "from=%s&to=%s" % (START, HOUR)


class DeviceSeries(Case):
    def query(self, ident, metric, query):
        return call("GET", "/devices/%s/metrics/%s?%s" % (ident, metric, query))

    @rule("R8.1")
    def test_device_is_looked_up_before_the_metric(self):
        self.error(self.query(9, "wind", RANGE), 404, "NOT_FOUND", None)
        self.error(self.query(1001, "wind", RANGE), 404, "UNKNOWN_METRIC", "metric")
        self.error(self.query(1001, "wind", "from=bad"), 404, "UNKNOWN_METRIC", "metric")

    @rule("R8.1")
    def test_a_metric_the_device_lacks_has_an_empty_series(self):
        self.assertEqual(self.series(1001, "flow"), {"device": 1001, "metric": "flow", "from": START, "to": HOUR,
                                                     "step": 60, "series": []})

    @rule("R8.2")
    def test_from_and_to_are_required(self):
        self.error(self.query(1001, "battery", "to=" + HOUR), 400, "INVALID_QUERY", "from")
        self.error(self.query(1001, "battery", "from=" + START), 400, "INVALID_QUERY", "to")
        self.error(self.query(1001, "battery", "from=&to=" + HOUR), 400, "INVALID_QUERY", "from")

    @rule("R8.2")
    def test_bad_timestamps(self):
        for bad in ["2026-03-19T12:00:00", "2026-02-30T12:00:00Z", "2026-03-19%2012:00:00Z", "1773921600"]:
            self.error(self.query(1001, "battery", "from=%s&to=%s" % (bad, HOUR)), 400, "INVALID_QUERY", "from")
        self.error(self.query(1001, "battery", "from=%s&to=2026-03-19T13:00:01Z" % START), 400, "INVALID_QUERY",
                   "to")

    @rule("R8.2")
    def test_to_must_be_later_than_from(self):
        self.error(self.query(1001, "battery", "from=%s&to=%s" % (START, START)), 400, "INVALID_QUERY", "to")
        self.error(self.query(1001, "battery", "from=%s&to=%s" % (HOUR, START)), 400, "INVALID_QUERY", "to")

    @rule("R8.2")
    def test_step_values(self):
        for bad in ["120", "060", "", "60s", "-60"]:
            self.error(self.query(1001, "battery", RANGE + "&step=" + bad), 400, "INVALID_QUERY", "step")
        for good in ["60", "300", "900", "3600"]:
            self.assertEqual(self.ok(self.query(1001, "battery", RANGE + "&step=" + good), 200)["step"], int(good))

    @rule("R8.2")
    def test_percentile_lists(self):
        for bad in ["0", "101", "050", "", "50,50", "1,2,3,4,5,6", "50,", "5%200", "-5"]:
            self.error(self.query(1001, "battery", RANGE + "&percentiles=" + bad), 400, "INVALID_QUERY",
                       "percentiles")

    @rule("R8.2")
    def test_parameters_are_checked_in_order(self):
        self.error(self.query(1001, "battery", "from=x&to=y&step=7&percentiles=0"), 400, "INVALID_QUERY", "from")
        self.error(self.query(1001, "battery", RANGE + "&step=7&percentiles=0"), 400, "INVALID_QUERY", "step")
        self.error(self.query(1001, "battery", "from=%s&to=2026-03-19T12:10:00Z&step=900&percentiles=0" % START),
                   400, "INVALID_QUERY", "percentiles")

    @rule("R8.2")
    def test_range_must_be_whole_steps(self):
        self.error(self.query(1001, "battery", "from=%s&to=2026-03-19T12:10:00Z&step=900" % START), 400,
                   "INVALID_QUERY", "to")

    @rule("R8.2")
    def test_at_most_1440_steps(self):
        self.ok(self.query(1001, "battery", "from=2026-03-18T12:00:00Z&to=2026-03-19T12:00:00Z"), 200)
        self.error(self.query(1001, "battery", "from=2026-03-18T12:00:00Z&to=2026-03-19T12:01:00Z"), 400,
                   "INVALID_QUERY", "to")
        self.ok(self.query(1001, "battery", "from=2026-01-01T00:00:00Z&to=2026-03-01T00:00:00Z&step=3600"), 200)

    @rule("R8.2")
    def test_first_occurrence_wins_and_unknown_parameters_are_ignored(self):
        r = self.ok(self.query(1001, "battery", RANGE + "&step=300&step=7&colour=red&percentiles=10&percentiles=0"),
                    200)
        self.assertEqual(r["step"], 300)

    @rule("R8.3")
    def test_steps_merge_windows(self):
        self.send(1001, 1, [(0, "battery", 3000), (120, "battery", 3400), (299, "battery", 4500),
                            (300, "battery", 3200)])
        series = self.series(1001, "battery", RANGE + "&step=300&percentiles=50")["series"]
        self.assertEqual(series, [
            {"start": START, "count": 3, "gaps": 0, "sum": 10900, "min": 3000, "max": 4500,
             "percentiles": {"p50": 3500}, "histogram": [1, 0, 1, 0, 0, 0, 0, 1]},
            {"start": "2026-03-19T12:05:00Z", "count": 1, "gaps": 0, "sum": 3200, "min": 3200, "max": 3200,
             "percentiles": {"p50": 3200}, "histogram": [0, 1, 0, 0, 0, 0, 0, 0]}])

    @rule("R8.3")
    def test_steps_start_at_from_not_at_the_epoch(self):
        self.send(1001, 1, [(0, "battery", 3000), (60, "battery", 3000), (180, "battery", 3000)])
        starts = [e["start"] for e in self.series(1001, "battery", "from=2026-03-19T11:59:00Z&to=%s&step=900" % (
            "2026-03-19T12:59:00Z"))["series"]]
        self.assertEqual(starts, ["2026-03-19T11:59:00Z"])

    @rule("R8.3")
    def test_from_is_inclusive_and_to_exclusive(self):
        self.send(1001, 1, [(-60, "battery", 3000), (0, "battery", 3000), (60, "battery", 3000), (120, "battery",
                                                                                                    3000)])
        starts = [e["start"] for e in self.series(1001, "battery", "from=%s&to=2026-03-19T12:02:00Z" % START)
                  ["series"]]
        self.assertEqual(starts, [START, "2026-03-19T12:01:00Z"])

    @rule("R8.3")
    def test_empty_steps_are_left_out_and_entries_are_in_time_order(self):
        self.send(1001, 1, [(240, "battery", 3000), (0, "battery", 3000)])
        self.assertEqual([e["start"] for e in self.series(1001, "battery")["series"]],
                         [START, "2026-03-19T12:04:00Z"])

    @rule("R8.3")
    def test_series_ignores_other_devices_and_metrics(self):
        self.send(1001, 1, [(0, "battery", 3000), (0, "temperature", 2000)])
        self.send(1002, 1, [(0, "battery", 4000)])
        entry = self.series(1001, "battery")["series"][0]
        self.assertEqual((entry["count"], entry["sum"]), (1, 3000))

    @rule("R8.3")
    def test_a_range_outside_retention_is_empty(self):
        self.send(1001, 1, [(0, "battery", 3000)])
        self.assertEqual(self.series(1001, "battery", "from=2026-03-18T12:00:00Z&to=2026-03-18T13:00:00Z")["series"],
                         [])


class Percentiles(Case):
    def entry(self, ident, metric, values, pcts):
        self.send(ident, 1, [(0, metric, v) for v in values])
        return self.series(ident, metric, "%s&percentiles=%s" % (RANGE, pcts))["series"][0]

    @rule("R7.1")
    def test_rank_is_rounded_up(self):
        entry = self.entry(1002, "humidity", [50, 150, 250], "50,34,33,1")
        self.assertEqual(entry["percentiles"], {"p50": 200, "p34": 200, "p33": 100, "p1": 100})

    @rule("R7.1")
    def test_bound_above_max_reports_max(self):
        entry = self.entry(1002, "humidity", [120, 130], "50,100")
        self.assertEqual(entry["percentiles"], {"p50": 130, "p100": 130})

    @rule("R7.1")
    def test_overflow_bucket_reports_max(self):
        entry = self.entry(2001, "latency", [100, 6000000, 9000000], "50,67,99")
        self.assertEqual(entry["percentiles"], {"p50": 9000000, "p67": 9000000, "p99": 9000000})

    @rule("R7.1")
    def test_negative_bounds(self):
        entry = self.entry(2001, "vibration", [-9000, -5000, -300, -250, 0, 300], "17,34,50,67,84")
        self.assertEqual(entry["percentiles"], {"p17": -4000, "p34": -250, "p50": -250, "p67": 0, "p84": 300})

    @rule("R3.2")
    def test_bucket_boundaries(self):
        entry = self.entry(1002, "humidity", [100, 101, 900, 901, 1000, 0], "50")
        self.assertEqual(entry["histogram"], [2, 1, 0, 0, 0, 0, 0, 0, 1, 2])

    @rule("R3.2")
    def test_buckets_of_flow_start_at_zero(self):
        entry = self.entry(2001, "flow", [0, 1, 10, 2000000], "50")
        self.assertEqual(entry["histogram"], [1, 2, 0, 0, 0, 0, 0, 1])


class Fleets(Case):
    def query(self, fleet, metric, query):
        return call("GET", "/fleets/%s/metrics/%s?%s" % (fleet, metric, query))

    @rule("R9.1")
    def test_unknown_fleet(self):
        self.error(call("GET", "/fleets/west-1"), 404, "NOT_FOUND", None)
        self.error(self.query("west-1", "wind", RANGE), 404, "NOT_FOUND", None)

    @rule("R9.1")
    def test_fleet_devices_ascend(self):
        for ident in [900, 5, 70000]:
            self.register(ident, fleet="north-1")
        self.assertEqual(self.ok(call("GET", "/fleets/north-1"), 200)["devices"], [5, 900, 1001, 1002, 70000])

    @rule("R9.2")
    def test_fleet_metric_checks(self):
        self.error(self.query("north-1", "wind", RANGE), 404, "UNKNOWN_METRIC", "metric")
        self.error(self.query("north-1", "battery", "from=%s&to=2026-03-20T12:01:00Z" % START), 400,
                   "INVALID_QUERY", "to")
        self.ok(self.query("north-1", "battery", "from=%s&to=2026-03-20T12:00:00Z" % START), 200)
        self.ok(self.query("north-1", "battery", RANGE + "&step=7"), 200)
        self.error(self.query("north-1", "battery", RANGE + "&percentiles=0"), 400, "INVALID_QUERY", "percentiles")

    @rule("R9.3")
    def test_nothing_merged(self):
        self.assertEqual(self.fleet("south-2", "flow"), {
            "fleet": "south-2", "metric": "flow", "from": START, "to": HOUR, "devices": 0, "count": 0, "gaps": 0,
            "sum": 0, "min": None, "max": None, "percentiles": {"p50": None, "p90": None, "p99": None},
            "histogram": [0] * 8, "top": []})

    @rule("R9.3")
    def test_top_orders_by_count_then_id_and_keeps_five(self):
        for ident in [11, 12, 13, 14, 15, 16]:
            self.register(ident, fleet="east-3", metrics=["flow"])
        for ident, n in [(11, 2), (12, 3), (13, 2), (14, 1), (15, 2), (16, 1)]:
            self.send(ident, 1, [(0, "flow", 7 * ident)] * n)
        top = self.fleet("east-3", "flow")["top"]
        self.assertEqual(top, [{"device": 12, "count": 3, "max": 84}, {"device": 11, "count": 2, "max": 77},
                               {"device": 13, "count": 2, "max": 91}, {"device": 15, "count": 2, "max": 105},
                               {"device": 14, "count": 1, "max": 98}])

    @rule("R9.3")
    def test_a_device_with_gaps_only_counts_but_is_not_in_top(self):
        self.send(1001, 1, [(0, "battery", "gap")])
        self.send(1002, 1, [(0, "battery", 3000)])
        agg = self.fleet("north-1", "battery")
        self.assertEqual((agg["devices"], agg["gaps"], [t["device"] for t in agg["top"]]), (2, 1, [1002]))

    @rule("R9.2")
    def test_fleet_merges_only_its_own_devices_and_range(self):
        self.register(30, fleet="south-2", metrics=["battery"])
        self.send(30, 1, [(0, "battery", 4999)])
        self.send(1001, 1, [(0, "battery", 3000), (-120, "battery", 3100)])
        agg = self.fleet("north-1", "battery", "from=%s&to=2026-03-19T12:01:00Z" % START)
        self.assertEqual((agg["count"], agg["sum"], agg["max"]), (1, 3000, 3000))

    @rule("R9.3")
    def test_fleet_percentiles_come_from_the_merged_histogram(self):
        self.send(1001, 1, [(0, "battery", 3100), (60, "battery", 3150)])
        self.send(1002, 1, [(120, "battery", 4200), (180, "battery", 4250)])
        agg = self.fleet("north-1", "battery", RANGE + "&percentiles=25,50,75,100")
        self.assertEqual(agg["percentiles"], {"p25": 3300, "p50": 3300, "p75": 4250, "p100": 4250})
