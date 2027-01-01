from lib import Case, call, rule, counts, frame, T0, START, HOUR


class Sequence(Case):
    @rule("R5.2")
    def test_out_of_order_records_inside_the_window_are_accepted_once(self):
        self.send(1001, 10, [(0, "battery", 3000)])
        self.assertEqual(self.send(1001, 5, [(0, "battery", 3000)])["accepted"], 1)
        self.assertEqual(self.send(1001, 5, [(0, "battery", 3000)])["rejected"], counts(duplicate=1))
        self.assertEqual(self.device(1001)["highestSeq"], 10)

    @rule("R5.2")
    def test_sixty_three_behind_is_still_tracked(self):
        self.send(1001, 100, [(0, "battery", 3000)])
        self.assertEqual(self.send(1001, 37, [(0, "battery", 3000)])["accepted"], 1)
        self.assertEqual(self.send(1001, 37, [(0, "battery", 3000)])["rejected"], counts(duplicate=1))

    @rule("R5.2")
    def test_a_jump_forgets_what_falls_out_of_the_window(self):
        self.send(1001, 1, [(0, "battery", 3000)])
        self.send(1001, 1000, [(0, "battery", 3000)])
        r = self.send(1001, 1, [(0, "battery", 3000)])
        self.assertEqual(r["rejected"], counts(stale=1))
        self.assertEqual(self.send(1001, 950, [(0, "battery", 3000)])["accepted"], 1)

    @rule("R5.2")
    def test_a_jump_of_exactly_64_clears_the_window(self):
        self.send(1001, 10, [(0, "battery", 3000)])
        self.send(1001, 74, [(0, "battery", 3000)])
        self.assertEqual(self.send(1001, 11, [(0, "battery", 3000)])["accepted"], 1)
        self.assertEqual(self.send(1001, 10, [(0, "battery", 3000)])["rejected"], counts(stale=1))

    @rule("R5.2")
    def test_a_small_jump_keeps_what_was_seen(self):
        self.send(1001, 10, [(0, "battery", 3000)] * 3)
        self.send(1001, 40, [(0, "battery", 3000)])
        r = self.send(1001, 9, [(0, "battery", 3000)] * 5)
        self.assertEqual((r["accepted"], r["rejected"]), (2, counts(duplicate=3)))

    @rule("R5.2")
    def test_a_record_rejected_later_still_marks_its_sequence(self):
        self.assertEqual(self.send(1001, 1, [(0, "humidity", 500)])["rejected"], counts(unknownMetric=1))
        self.assertEqual(self.send(1001, 1, [(0, "battery", 3000)])["rejected"], counts(duplicate=1))

    @rule("R5.2")
    def test_highest_seq_moves_even_for_a_rejected_record(self):
        self.send(1001, 7, [(900, "battery", 3000)])
        self.assertEqual(self.device(1001)["highestSeq"], 7)

    @rule("R5.2")
    def test_sequences_are_per_device(self):
        self.send(1001, 1, [(0, "battery", 3000)])
        self.assertEqual(self.send(1002, 1, [(0, "battery", 3000)])["accepted"], 1)

    @rule("R5.2")
    def test_stale_precedes_duplicate(self):
        self.send(1001, 1, [(0, "battery", 3000)])
        self.send(1001, 65, [(0, "battery", 3000)])
        self.assertEqual(self.send(1001, 1, [(0, "battery", 3000)])["rejected"], counts(stale=1))

    @rule("R4.9")
    def test_a_refused_frame_leaves_the_sequence_alone(self):
        self.ok(call("PATCH", "/devices/1001", {"status": "suspended"}), 200)
        self.error(call("POST", "/ingest", raw=frame(1001, 9, [(0, "battery", 3000)])), 403, "DEVICE_SUSPENDED",
                   "device")
        self.ok(call("PATCH", "/devices/1001", {"status": "active"}), 200)
        self.assertIsNone(self.device(1001)["highestSeq"])
        self.assertEqual(self.send(1001, 9, [(0, "battery", 3000)])["accepted"], 1)


class Order(Case):
    @rule("R5.1")
    def test_duplicate_precedes_unknown_metric(self):
        self.send(1001, 1, [(0, "flow", 5)])
        self.assertEqual(self.send(1001, 1, [(0, "flow", 5)])["rejected"], counts(duplicate=1))

    @rule("R5.1")
    def test_unknown_metric_precedes_out_of_range(self):
        self.assertEqual(self.send(1001, 1, [(0, "humidity", 5000)])["rejected"], counts(unknownMetric=1))

    @rule("R5.1")
    def test_out_of_range_precedes_future(self):
        self.assertEqual(self.send(1001, 1, [(3600, "battery", 9999)])["rejected"], counts(outOfRange=1))

    @rule("R5.1")
    def test_out_of_range_precedes_late(self):
        self.assertEqual(self.send(1001, 1, [(-7200, "battery", -5)])["rejected"], counts(outOfRange=1))

    @rule("R5.1")
    def test_late_precedes_quota(self):
        self.ok(call("PATCH", "/devices/1001", {"quota": 1}), 200)
        r = self.send(1001, 1, [(-7200, "battery", 3000), (0, "battery", 3000), (1, "battery", 3000)])
        self.assertEqual(r["rejected"], counts(late=1, quota=1))

    @rule("R5.1")
    def test_a_gap_passes_the_range_check(self):
        r = self.send(1002, 1, [(0, "humidity", "gap")])
        self.assertEqual((r["accepted"], r["gaps"], r["rejected"]), (1, 1, counts()))

    @rule("R5.1")
    def test_a_gap_of_an_unknown_metric_is_rejected(self):
        self.assertEqual(self.send(1002, 1, [(0, "flow", "gap")])["rejected"], counts(unknownMetric=1))

    @rule("R5.1")
    def test_range_bounds_are_inclusive(self):
        r = self.send(1001, 1, [(0, "temperature", -5000), (0, "temperature", 15000), (0, "temperature", -5001),
                                (0, "temperature", 15001)])
        self.assertEqual((r["accepted"], r["rejected"]), (2, counts(outOfRange=2)))

    @rule("R5.1")
    def test_an_int16_below_the_range(self):
        self.assertEqual(self.send(1001, 1, [(0, "battery", ("i16", -5))])["rejected"], counts(outOfRange=1))

    @rule("R5.1")
    def test_an_id_outside_the_catalogue_is_unknown(self):
        self.assertEqual(self.send(1001, 1, [(0, 0, 1), (0, 9, 1), (0, 300, 1)])["rejected"],
                         counts(unknownMetric=3))

    @rule("R5.4")
    def test_mixed_frame_answer(self):
        self.send(1001, 3, [(0, "battery", 3000)])
        r = self.send(1001, 1, [(0, "battery", 3100), (0, "battery", 3100), (0, "battery", 3100),
                                (0, "battery", "gap"), (0, "flow", 1), (0, "battery", 6000), (400, "battery", 1),
                                (-4000, "battery", 1)])
        self.assertEqual(r, {"device": 1001, "firstSeq": 1, "records": 8, "accepted": 3, "gaps": 1,
                             "rejected": counts(duplicate=1, unknownMetric=1, outOfRange=1, future=1, late=1)})

    @rule("R5.5")
    def test_device_counters_add_up_over_frames(self):
        self.send(1001, 1, [(0, "battery", 3000), (0, "flow", 1)])
        self.send(1001, 1, [(0, "battery", 3000), (0, "battery", 3000), (0, "battery", 3000)])
        device = self.device(1001)
        self.assertEqual((device["accepted"], device["rejected"]), (2, 3))


class Windows(Case):
    @rule("R6.3")
    def test_late_boundary_follows_the_current_window_not_the_clock(self):
        self.clock("2026-03-19T12:00:59Z")
        r = self.send(1001, 1, [(-3540, "battery", 3000), (-3541, "battery", 3000)])
        self.assertEqual(r["rejected"], counts(late=1))

    @rule("R6.3")
    def test_a_future_window_is_retained_and_queried(self):
        self.send(1001, 1, [(330, "battery", 3000)])
        self.assertEqual([e["start"] for e in self.series(1001, "battery")["series"]], ["2026-03-19T12:05:00Z"])

    @rule("R5.1")
    def test_future_is_judged_against_the_clock_of_the_request(self):
        self.assertEqual(self.send(1001, 1, [(600, "battery", 3000)])["rejected"], counts(future=1))
        self.clock("2026-03-19T12:05:00Z")
        self.assertEqual(self.send(1001, 2, [(600, "battery", 3000)])["accepted"], 1)

    @rule("R6.4")
    def test_advancing_the_clock_evicts_old_windows(self):
        self.send(1001, 1, [(0, "battery", 3000), (60, "battery", 3000), (60, "temperature", 0)])
        self.clock("2026-03-19T12:59:59Z")
        self.assertEqual(self.ok(call("GET", "/admin/stats"), 200)["aggregates"], 3)
        self.clock("2026-03-19T13:00:00Z")
        self.assertEqual(self.ok(call("GET", "/admin/stats"), 200)["aggregates"], 2)
        self.assertEqual([e["start"] for e in self.series(1001, "battery")["series"]], ["2026-03-19T12:01:00Z"])

    @rule("R6.4")
    def test_moving_back_brings_nothing_back(self):
        self.send(1001, 1, [(0, "battery", 3000)])
        self.clock("2026-03-19T15:00:00Z")
        self.clock("2026-03-19T12:00:30Z")
        self.assertEqual(self.series(1001, "battery")["series"], [])
        self.assertEqual(self.send(1001, 2, [(0, "battery", 3200)])["accepted"], 1)
        entry = self.series(1001, "battery")["series"][0]
        self.assertEqual((entry["count"], entry["sum"]), (1, 3200))

    @rule("R6.5")
    def test_quota_count_is_discarded_with_its_window(self):
        self.ok(call("PATCH", "/devices/1001", {"quota": 1}), 200)
        self.send(1001, 1, [(0, "battery", 3000)])
        self.clock("2026-03-19T14:00:00Z")
        self.clock(NOW_AGAIN)
        self.assertEqual(self.send(1001, 2, [(0, "battery", 3000)])["accepted"], 1)

    @rule("R6.5")
    def test_gaps_use_up_the_quota(self):
        self.ok(call("PATCH", "/devices/1002", {"quota": 2}), 200)
        r = self.send(1002, 1, [(0, "humidity", "gap"), (1, "battery", "gap"), (2, "battery", 3000)])
        self.assertEqual((r["accepted"], r["gaps"], r["rejected"]), (2, 2, counts(quota=1)))

    @rule("R6.5")
    def test_quota_is_per_device(self):
        self.ok(call("PATCH", "/devices/1001", {"quota": 1}), 200)
        self.send(1001, 1, [(0, "battery", 3000)])
        self.assertEqual(self.send(1002, 1, [(0, "battery", 3000)])["accepted"], 1)

    @rule("R3.7")
    def test_lowering_the_quota_keeps_what_was_accepted(self):
        self.send(1001, 1, [(0, "battery", 3000)] * 3)
        self.ok(call("PATCH", "/devices/1001", {"quota": 2}), 200)
        self.assertEqual(self.send(1001, 4, [(0, "battery", 3000)])["rejected"], counts(quota=1))
        self.assertEqual(self.series(1001, "battery")["series"][0]["count"], 3)

    @rule("R6.2")
    def test_gaps_alone_make_an_entry_without_extremes(self):
        self.send(1001, 1, [(0, "battery", "gap"), (1, "battery", "gap")])
        self.assertEqual(self.series(1001, "battery")["series"], [
            {"start": START, "count": 0, "gaps": 2, "sum": 0, "min": None, "max": None,
             "percentiles": {"p50": None, "p90": None, "p99": None}, "histogram": [0] * 8}])


NOW_AGAIN = "2026-03-19T12:00:30Z"


class Retirement(Case):
    @rule("R3.8")
    def test_a_device_registered_again_starts_empty(self):
        data = frame(1001, 1, [(0, "battery", 3000)])
        self.ingest(data)
        self.ok(call("DELETE", "/devices/1001"), 204)
        self.ok(call("POST", "/devices", {"id": 1001, "fleet": "north-1", "metrics": ["battery"]}), 201)
        self.assertEqual(self.series(1001, "battery")["series"], [])
        self.assertEqual(self.ingest(data)["accepted"], 1)

    @rule("R3.8")
    def test_service_counters_keep_a_retired_device(self):
        self.send(1001, 1, [(0, "battery", 3000), (0, "battery", 3000)])
        self.ok(call("DELETE", "/devices/1001"), 204)
        stats = self.ok(call("GET", "/admin/stats"), 200)
        self.assertEqual((stats["devices"], stats["aggregates"], stats["records"]["accepted"],
                          stats["frames"]["applied"]), (2, 0, 2, 1))

    @rule("R3.8")
    def test_a_retired_device_frames_are_unknown(self):
        self.ok(call("DELETE", "/devices/1001"), 204)
        self.error(call("POST", "/ingest", raw=frame(1001, 1, [(0, "battery", 3000)])), 422, "UNKNOWN_DEVICE",
                   "device")
