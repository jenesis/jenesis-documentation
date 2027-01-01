import http.client
import threading
import urllib.parse

import lib
from lib import Case, call, rule, counts, frame, NOW


class Routes(Case):
    @rule("R1.3")
    def test_trailing_slash_wrong_method_and_case_do_not_match(self):
        self.error(call("GET", "/devices/1001/"), 404, "ROUTE_NOT_FOUND", None)
        self.error(call("PUT", "/devices/1001"), 404, "ROUTE_NOT_FOUND", None)
        self.error(call("GET", "/Devices/1001"), 404, "ROUTE_NOT_FOUND", None)
        self.error(call("GET", "/ingest"), 404, "ROUTE_NOT_FOUND", None)
        self.error(call("GET", "/devices/1001/metrics"), 404, "ROUTE_NOT_FOUND", None)

    @rule("R1.4")
    def test_array_and_empty_bodies_are_malformed(self):
        self.error(call("POST", "/devices", raw=b""), 400, "MALFORMED_JSON", None)
        self.error(call("PUT", "/admin/clock", "2026-03-01T00:00:00Z"), 400, "MALFORMED_JSON", None)
        self.error(call("PUT", "/admin/clock", raw=b"\xff\xfe"), 400, "MALFORMED_JSON", None)

    @rule("R1.2")
    def test_error_body_shape(self):
        r = call("GET", "/devices/31337")
        self.assertEqual(r.status, 404)
        self.assertEqual(set(r.body), {"error"})
        self.assertEqual(set(r.body["error"]), {"code", "field", "message"})
        self.assertIsNone(r.body["error"]["field"])


class Clock(Case):
    @rule("R2.2")
    def test_clock_field_rules(self):
        self.error(call("PUT", "/admin/clock", {}), 400, "FIELD_REQUIRED", "now")
        self.error(call("PUT", "/admin/clock", {"now": 1773921600}), 400, "FIELD_TYPE", "now")
        for bad in ["2026-02-29T00:00:00Z", "2026-03-19T24:00:00Z", "2026-03-19T12:00:00+00:00",
                    "2026-03-19T12:00:00.5Z", "2026-03-19T12:00Z", "2026-3-19T12:00:00Z"]:
            self.error(call("PUT", "/admin/clock", {"now": bad}), 400, "FIELD_FORMAT", "now")
        self.assertEqual(self.ok(call("GET", "/admin/clock"), 200), {"now": NOW})

    @rule("R2.2")
    def test_clock_may_move_backwards(self):
        self.clock("2025-12-31T23:59:59Z")
        self.assertEqual(self.ok(call("GET", "/admin/clock"), 200), {"now": "2025-12-31T23:59:59Z"})

    @rule("R2.5")
    def test_reset_ignores_its_body_and_restores_everything(self):
        self.send(1001, 1, [(0, "battery", 3000)])
        self.ok(call("POST", "/admin/reset", raw=b"not json"), 204)
        self.assertEqual(self.ok(call("GET", "/admin/stats"), 200), {
            "devices": 0, "aggregates": 0, "records": {"accepted": 0, **counts()},
            "frames": {"applied": 0, "refused": 0}})
        self.error(call("GET", "/fleets/north-1"), 404, "NOT_FOUND", None)


class Stats(Case):
    @rule("R10.1")
    def test_every_refused_ingest_counts(self):
        call("POST", "/ingest", raw=b"")
        call("POST", "/ingest", raw=frame(5, 1, [(0, "battery", 1)]))
        call("POST", "/ingest", raw=b"\x00" * 70000)
        self.ok(call("PATCH", "/devices/1001", {"status": "suspended"}), 200)
        call("POST", "/ingest", raw=frame(1001, 1, [(0, "battery", 1)]))
        self.assertEqual(self.ok(call("GET", "/admin/stats"), 200)["frames"], {"applied": 0, "refused": 4})

    @rule("R10.1")
    def test_records_by_outcome_across_devices(self):
        self.send(1001, 1, [(0, "battery", 3000), (0, "flow", 1), (999, "battery", 1)])
        self.send(2001, 1, [(0, "flow", 5), (0, "flow", "gap"), (-9999, "flow", 1)])
        stats = self.ok(call("GET", "/admin/stats"), 200)
        self.assertEqual(stats["records"], {"accepted": 3, **counts(unknownMetric=1, future=1, late=1)})
        self.assertEqual(stats["aggregates"], 2)


class Connections(Case):
    @rule("R0.3")
    def test_persistent_connection_serves_several_requests(self):
        parts = urllib.parse.urlsplit(lib.BASE)
        connection = http.client.HTTPConnection(parts.hostname, parts.port, timeout=30)
        for n in range(5):
            data = frame(1001, n + 1, [(0, "battery", 3000)])
            connection.request("POST", "/ingest", body=data, headers={"Content-Type": "application/octet-stream"})
            response = connection.getresponse()
            response.read()
            self.assertEqual(response.status, 200)
        connection.close()
        self.assertEqual(self.device(1001)["accepted"], 5)

    @rule("R0.3")
    def test_one_frame_posted_concurrently_is_accepted_once(self):
        data = frame(1001, 1, [(0, "battery", 3000)] * 20)
        results = []

        def post():
            results.append(call("POST", "/ingest", raw=data).body["accepted"])
        threads = [threading.Thread(target=post) for _ in range(8)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(sorted(results), [0] * 7 + [20])

    @rule("R0.3")
    def test_concurrent_frames_of_many_devices_all_land(self):
        for ident in range(1, 9):
            self.register(ident, fleet="east-3", metrics=["flow"], quota=100000)

        def post(ident):
            for n in range(10):
                call("POST", "/ingest", raw=frame(ident, n * 50, [(i % 60, "flow", ident) for i in range(50)]))
        threads = [threading.Thread(target=post, args=(ident,)) for ident in range(1, 9)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        agg = self.fleet("east-3", "flow")
        self.assertEqual((agg["devices"], agg["count"], agg["sum"]), (8, 4000, 500 * 36))
