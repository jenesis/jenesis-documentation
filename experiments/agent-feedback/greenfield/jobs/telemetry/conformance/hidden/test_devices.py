from lib import Case, call, rule, NOW, MISSING


def body(**overrides):
    b = {"id": 42, "fleet": "east-3", "metrics": ["flow"], "quota": 10}
    for k, v in overrides.items():
        if v is MISSING:
            b.pop(k, None)
        else:
            b[k] = v
    return b


class Registration(Case):
    def post(self, **overrides):
        return call("POST", "/devices", body(**overrides))

    @rule("R1.5")
    def test_id_must_be_an_integer(self):
        for bad in ["42", 42.0, True, 4.2e1, [42]]:
            self.error(self.post(id=bad), 400, "FIELD_TYPE", "id")

    @rule("R1.5")
    def test_id_range(self):
        for bad in [0, -1, 4294967296]:
            self.error(self.post(id=bad), 400, "FIELD_FORMAT", "id")
        self.assertEqual(self.ok(self.post(id=4294967295), 201)["id"], 4294967295)

    @rule("R1.5")
    def test_absent_and_null_are_required(self):
        self.error(self.post(id=MISSING), 400, "FIELD_REQUIRED", "id")
        self.error(self.post(fleet=None), 400, "FIELD_REQUIRED", "fleet")
        self.error(self.post(metrics=MISSING), 400, "FIELD_REQUIRED", "metrics")

    @rule("R1.5")
    def test_fields_are_checked_in_table_order(self):
        self.error(self.post(fleet="X", metrics="flow", quota=0), 400, "FIELD_FORMAT", "fleet")
        self.error(self.post(metrics=[], quota="9"), 400, "FIELD_FORMAT", "metrics")

    @rule("R1.5")
    def test_fleet_pattern(self):
        for ident, good in [(50, "a1"), (51, "abcdefghijklmnop"), (52, "n-2-x")]:
            self.ok(self.post(id=ident, fleet=good), 201)
        for bad in ["a", "abcdefghijklmnopq", "1abc", "ab_c", "Ab", "ab c"]:
            self.error(self.post(fleet=bad), 400, "FIELD_FORMAT", "fleet")
        self.error(self.post(fleet=7), 400, "FIELD_TYPE", "fleet")

    @rule("R1.5")
    def test_metrics_types(self):
        self.error(self.post(metrics="flow"), 400, "FIELD_TYPE", "metrics")
        self.error(self.post(metrics=["flow", 4]), 400, "FIELD_TYPE", "metrics")

    @rule("R1.5")
    def test_metrics_values(self):
        for bad in [[], ["wind"], ["flow", "flow"], ["Flow"], ["flow", "power", "latency", "battery", "vibration",
                                                              "humidity", "pressure", "temperature", "flow"]]:
            self.error(self.post(metrics=bad), 400, "FIELD_FORMAT", "metrics")
        all_eight = ["vibration", "battery", "latency", "power", "flow", "pressure", "humidity", "temperature"]
        self.assertEqual(self.ok(self.post(metrics=all_eight), 201)["metrics"], list(reversed(all_eight)))

    @rule("R1.5")
    def test_quota_rules(self):
        self.error(self.post(quota=0), 400, "FIELD_FORMAT", "quota")
        self.error(self.post(quota=100001), 400, "FIELD_FORMAT", "quota")
        self.error(self.post(quota="5"), 400, "FIELD_TYPE", "quota")
        self.assertEqual(self.ok(self.post(quota=None), 201)["quota"], 1000)
        self.assertEqual(self.ok(self.post(id=43, quota=100000), 201)["quota"], 100000)

    @rule("R1.6")
    def test_unknown_fields_are_ignored(self):
        device = self.ok(self.post(colour="green", Quota=5), 201)
        self.assertNotIn("colour", device)
        self.assertEqual(device["quota"], 10)

    @rule("R1.7")
    def test_field_errors_precede_the_duplicate_check(self):
        self.error(self.post(id=1001, fleet="Bad"), 400, "FIELD_FORMAT", "fleet")

    @rule("R3.4")
    def test_registered_at_is_the_clock_of_registration(self):
        self.clock("2026-03-19T12:30:00Z")
        self.assertEqual(self.ok(self.post(), 201)["registeredAt"], "2026-03-19T12:30:00Z")
        self.assertEqual(self.device(1001)["registeredAt"], NOW)

    @rule("R1.4")
    def test_array_body_is_malformed(self):
        self.error(call("POST", "/devices", [body()]), 400, "MALFORMED_JSON", None)


class Lookup(Case):
    @rule("R3.5")
    def test_only_the_canonical_decimal_id_is_found(self):
        for path in ["01001", "+1001", "1001.0", "abc", "0", "99999999999"]:
            self.error(call("GET", "/devices/" + path), 404, "NOT_FOUND", None)

    @rule("R3.4")
    def test_device_after_ingest_shows_every_field(self):
        self.send(1002, 50, [(0, "battery", 3000), (0, "flow", 1)])
        self.assertEqual(self.device(1002), {"id": 1002, "fleet": "north-1", "metrics": ["humidity", "battery"],
                                             "quota": 1000, "status": "active", "registeredAt": NOW,
                                             "highestSeq": 51, "accepted": 1, "rejected": 1})


class Patch(Case):
    @rule("R3.6")
    def test_an_empty_patch_is_refused(self):
        self.error(call("PATCH", "/devices/1001", {}), 400, "EMPTY_PATCH", None)
        self.error(call("PATCH", "/devices/1001", {"quota": None, "status": None}), 400, "EMPTY_PATCH", None)

    @rule("R3.7")
    def test_an_unknown_device_is_looked_up_before_the_body(self):
        self.error(call("PATCH", "/devices/9", raw=b"{"), 404, "NOT_FOUND", None)

    @rule("R1.4")
    def test_a_malformed_patch_body(self):
        self.error(call("PATCH", "/devices/1001", raw=b"[1]"), 400, "MALFORMED_JSON", None)

    @rule("R1.5")
    def test_patch_fields(self):
        self.error(call("PATCH", "/devices/1001", {"quota": 5.5}), 400, "FIELD_TYPE", "quota")
        self.error(call("PATCH", "/devices/1001", {"status": "retired"}), 400, "FIELD_FORMAT", "status")
        self.error(call("PATCH", "/devices/1001", {"quota": 0, "status": "x"}), 400, "FIELD_FORMAT", "quota")

    @rule("R3.7")
    def test_both_fields_are_applied(self):
        self.assertEqual(self.ok(call("PATCH", "/devices/1001", {"quota": 3, "status": "suspended"}), 200),
                         {"id": 1001, "fleet": "north-1", "metrics": ["temperature", "battery"], "quota": 3,
                          "status": "suspended", "registeredAt": NOW, "highestSeq": None, "accepted": 0,
                          "rejected": 0})

    @rule("R3.7")
    def test_a_failed_patch_changes_nothing(self):
        self.error(call("PATCH", "/devices/1001", {"status": "suspended", "quota": -2}), 400, "FIELD_FORMAT",
                   "quota")
        self.assertEqual(self.device(1001)["status"], "active")


class Delete(Case):
    @rule("R3.8")
    def test_deleting_an_unknown_device(self):
        self.error(call("DELETE", "/devices/9"), 404, "NOT_FOUND", None)

    @rule("R3.8")
    def test_a_retired_device_leaves_its_fleet(self):
        self.ok(call("DELETE", "/devices/2001"), 204)
        self.error(call("GET", "/fleets/south-2"), 404, "NOT_FOUND", None)
        self.ok(call("DELETE", "/devices/1001"), 204)
        self.assertEqual(self.ok(call("GET", "/fleets/north-1"), 200)["devices"], [1002])

    @rule("R3.8")
    def test_a_retired_id_may_be_registered_again(self):
        self.send(1001, 1, [(0, "battery", 3000)])
        self.ok(call("DELETE", "/devices/1001"), 204)
        device = self.ok(call("POST", "/devices", {"id": 1001, "fleet": "west-1", "metrics": ["flow"]}), 201)
        self.assertEqual((device["fleet"], device["highestSeq"], device["accepted"]), ("west-1", None, 0))

    @rule("R3.8")
    def test_a_retired_device_is_gone_from_fleet_aggregates(self):
        self.send(1001, 1, [(0, "battery", 3000)])
        self.send(1002, 1, [(0, "battery", 3500)])
        self.ok(call("DELETE", "/devices/1001"), 204)
        agg = self.fleet("north-1", "battery")
        self.assertEqual((agg["devices"], agg["count"], agg["sum"]), (1, 1, 3500))
