from lib import (Case, call, rule, counts, frame, seal, header, record, uvarint, NOW, T0, START, HOUR)

WORKED = bytes.fromhex("544C4D31 E907 64 C0CAEFCD06 04 0001 01C413 0A0104 1407020FA0 1E0700 A8649724".replace(" ", ""))
WORKED_RECORDS = [(0, "temperature", 1250), (5, "temperature", "repeat"), (10, "battery", ("i16", 4000)),
                  (15, "battery", "gap")]


class General(Case):
    @rule("R1.3")
    def test_unknown_route_is_route_not_found(self):
        self.error(call("GET", "/sensors"), 404, "ROUTE_NOT_FOUND", None)

    @rule("R1.4")
    def test_malformed_json_is_rejected(self):
        self.error(call("POST", "/devices", raw=b'{"id": 5,'), 400, "MALFORMED_JSON", None)

    @rule("R2.2")
    def test_clock_is_set_and_read_back(self):
        self.assertEqual(self.ok(call("PUT", "/admin/clock", {"now": "2026-04-01T08:30:00Z"}), 200),
                         {"now": "2026-04-01T08:30:00Z"})
        self.assertEqual(self.ok(call("GET", "/admin/clock"), 200), {"now": "2026-04-01T08:30:00Z"})

    @rule("R2.5")
    def test_reset_clears_devices(self):
        self.ok(call("POST", "/admin/reset", {}), 204)
        self.error(call("GET", "/devices/1001"), 404, "NOT_FOUND", None)
        self.assertEqual(self.ok(call("GET", "/admin/clock"), 200), {"now": "2026-01-01T00:00:00Z"})


class Devices(Case):
    @rule("R3.4")
    def test_device_is_registered_with_metrics_in_catalogue_order(self):
        body = self.ok(call("POST", "/devices", {"id": 77, "fleet": "west-9", "metrics": ["battery", "flow",
                                                                                         "humidity"]}), 201)
        self.assertEqual(body, {"id": 77, "fleet": "west-9", "metrics": ["humidity", "flow", "battery"],
                                "quota": 1000, "status": "active", "registeredAt": NOW, "highestSeq": None,
                                "accepted": 0, "rejected": 0})
        self.assertEqual(self.device(77), body)

    @rule("R3.3")
    def test_duplicate_device_is_refused(self):
        self.error(call("POST", "/devices", {"id": 1001, "fleet": "x-1", "metrics": ["flow"]}),
                   409, "DUPLICATE_DEVICE", "id")

    @rule("R1.5")
    def test_fleet_must_match_its_pattern(self):
        self.error(call("POST", "/devices", {"id": 5, "fleet": "North", "metrics": ["flow"]}),
                   400, "FIELD_FORMAT", "fleet")

    @rule("R3.7")
    def test_patch_changes_the_quota(self):
        body = self.ok(call("PATCH", "/devices/1001", {"quota": 5}), 200)
        self.assertEqual(body["quota"], 5)
        self.assertEqual(body["status"], "active")

    @rule("R3.8")
    def test_a_retired_device_is_gone(self):
        self.ok(call("DELETE", "/devices/1002"), 204)
        self.error(call("GET", "/devices/1002"), 404, "NOT_FOUND", None)


class Frames(Case):
    @rule("R4.2")
    def test_worked_example_one_is_the_encoders_frame(self):
        self.assertEqual(frame(1001, 100, WORKED_RECORDS), WORKED)

    @rule("R5.4")
    def test_worked_example_two(self):
        self.assertEqual(self.ingest(WORKED), {"device": 1001, "firstSeq": 100, "records": 4, "accepted": 4,
                                               "gaps": 1, "rejected": counts()})
        self.assertEqual(self.ingest(WORKED), {"device": 1001, "firstSeq": 100, "records": 4, "accepted": 0,
                                               "gaps": 0, "rejected": counts(duplicate=4)})
        device = self.device(1001)
        self.assertEqual((device["highestSeq"], device["accepted"], device["rejected"]), (103, 4, 4))

    @rule("R4.6")
    def test_bad_magic(self):
        self.frame_error(seal(header(1001, 1, T0, 1) + record(0, "temperature", 1), magic=b"TLM2"), "BAD_MAGIC", 0)

    @rule("R4.6")
    def test_bad_checksum_names_the_checksum_offset(self):
        data = bytearray(WORKED)
        data[-1] ^= 0x01
        self.frame_error(bytes(data), "BAD_CHECKSUM", len(data) - 4)

    @rule("R4.6")
    def test_a_frame_of_seven_bytes_is_too_short(self):
        self.frame_error(b"TLM1\x00\x00\x00", "FRAME_TOO_SHORT", 0)

    @rule("R4.7")
    def test_payload_ending_inside_the_base_time_is_truncated(self):
        self.frame_error(seal(uvarint(1001) + uvarint(100) + b"\xC0\xCA"), "TRUNCATED", 7)

    @rule("R4.1")
    def test_needless_trailing_zero_group_is_noncanonical(self):
        self.frame_error(seal(b"\xE9\x07" + b"\x80\x00" + uvarint(T0) + b"\x01" + record(0, "temperature", 1)),
                         "VARINT_NONCANONICAL", 6)

    @rule("R4.7")
    def test_unknown_tag(self):
        payload = header(1001, 1, T0, 1) + record(0, "temperature", ("tag", 9, b""))
        self.frame_error(seal(payload), "BAD_TAG", 4 + len(payload) - 1)

    @rule("R4.8")
    def test_bytes_after_the_last_record(self):
        payload = header(1001, 1, T0, 1) + record(0, "temperature", 1)
        self.frame_error(seal(payload + b"\x00"), "TRAILING_BYTES", 4 + len(payload))

    @rule("R4.9")
    def test_unknown_device(self):
        self.error(call("POST", "/ingest", raw=frame(9, 1, [(0, "temperature", 1)])), 422, "UNKNOWN_DEVICE",
                   "device")

    @rule("R4.9")
    def test_suspended_device_is_refused(self):
        self.ok(call("PATCH", "/devices/1001", {"status": "suspended"}), 200)
        self.error(call("POST", "/ingest", raw=WORKED), 403, "DEVICE_SUSPENDED", "device")


class Records(Case):
    @rule("R5.2")
    def test_a_sequence_number_64_behind_is_stale(self):
        self.send(1001, 200, [(0, "temperature", 1)])
        r = self.send(1001, 136, [(0, "temperature", 1), (0, "temperature", 1)])
        self.assertEqual(r["rejected"], counts(stale=1))
        self.assertEqual(r["accepted"], 1)

    @rule("R5.1")
    def test_metric_not_configured_is_unknown(self):
        r = self.send(1001, 1, [(0, "humidity", 500), (0, 99, 1)])
        self.assertEqual(r["rejected"], counts(unknownMetric=2))

    @rule("R5.1")
    def test_value_outside_the_metric_range(self):
        r = self.send(1001, 1, [(0, "battery", 5001), (0, "battery", 5000), (0, "battery", -1)])
        self.assertEqual((r["accepted"], r["rejected"]), (1, counts(outOfRange=2)))

    @rule("R5.1")
    def test_future_boundary_is_three_hundred_seconds(self):
        r = self.send(1001, 1, [(330, "battery", 3000), (331, "battery", 3000)])
        self.assertEqual((r["accepted"], r["rejected"]), (1, counts(future=1)))

    @rule("R5.1")
    def test_window_older_than_retention_is_late(self):
        r = self.send(1001, 1, [(-3540, "battery", 3000), (-3541, "battery", 3000)])
        self.assertEqual((r["accepted"], r["rejected"]), (1, counts(late=1)))

    @rule("R6.5")
    def test_quota_counts_per_window(self):
        self.ok(call("PATCH", "/devices/1001", {"quota": 2}), 200)
        r = self.send(1001, 1, [(0, "battery", 3000), (1, "temperature", 0), (2, "battery", "gap"),
                                (60, "battery", 3000)])
        self.assertEqual((r["accepted"], r["rejected"]), (3, counts(quota=1)))


class Queries(Case):
    @rule("R8.4")
    def test_device_series_of_the_worked_example(self):
        self.ingest(WORKED)
        self.assertEqual(self.series(1001, "temperature"), {
            "device": 1001, "metric": "temperature", "from": START, "to": HOUR, "step": 60, "series": [
                {"start": START, "count": 2, "gaps": 0, "sum": 2500, "min": 1250, "max": 1250,
                 "percentiles": {"p50": 1250, "p90": 1250, "p99": 1250},
                 "histogram": [0, 0, 0, 2, 0, 0, 0, 0, 0, 0, 0]}]})

    @rule("R9.3")
    def test_fleet_aggregate_of_the_example(self):
        self.ingest(WORKED)
        self.send(1001, 104, [(20, "battery", 3600)])
        self.send(1002, 1, [(0, "battery", 3100), (1, "battery", 3200), (2, "battery", 4400)])
        self.assertEqual(self.fleet("north-1", "battery"), {
            "fleet": "north-1", "metric": "battery", "from": START, "to": HOUR, "devices": 2, "count": 5, "gaps": 1,
            "sum": 18300, "min": 3100, "max": 4400, "percentiles": {"p50": 3700, "p90": 4400, "p99": 4400},
            "histogram": [0, 2, 0, 1, 0, 1, 0, 1],
            "top": [{"device": 1002, "count": 3, "max": 4400}, {"device": 1001, "count": 2, "max": 4000}]})

    @rule("R7.2")
    def test_percentiles_of_the_example(self):
        self.send(1002, 1, [(0, "battery", v) for v in [3100, 3200, 3600, 4000, 4400]])
        entry = self.series(1002, "battery", "from=%s&to=%s&percentiles=20,50,90,100" % (START, HOUR))["series"][0]
        self.assertEqual(entry["percentiles"], {"p20": 3300, "p50": 3700, "p90": 4400, "p100": 4400})

    @rule("R8.2")
    def test_from_must_be_a_whole_minute(self):
        self.error(call("GET", "/devices/1001/metrics/battery?from=2026-03-19T12:00:05Z&to=%s" % HOUR),
                   400, "INVALID_QUERY", "from")

    @rule("R9.1")
    def test_fleet_lists_its_devices(self):
        self.assertEqual(self.ok(call("GET", "/fleets/north-1"), 200), {"fleet": "north-1", "devices": [1001, 1002]})

    @rule("R10.1")
    def test_stats_count_records_and_frames(self):
        self.ingest(WORKED)
        self.ingest(WORKED)
        call("POST", "/ingest", raw=b"nope")
        self.assertEqual(self.ok(call("GET", "/admin/stats"), 200), {
            "devices": 3, "aggregates": 2,
            "records": {"accepted": 4, "duplicate": 4, "stale": 0, "unknownMetric": 0, "outOfRange": 0, "future": 0,
                        "late": 0, "quota": 0},
            "frames": {"applied": 2, "refused": 1}})
