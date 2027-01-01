import json

from lib import Case, call, rule, MISSING, NOW

SUMMER = {"code": "SUMMER-26", "effectiveFrom": "2026-04-01T00:00:00Z", "lockFactor": "1.15", "minimum": "9.00",
          "rebateCap": "0.25"}
BASE = {"code": "BASE", "effectiveFrom": None, "lockFactor": "1.00", "minimum": "7.50", "rebateCap": "0.40",
        "publishedAt": None}
APRIL = "2026-04-07T10:00:00Z"
LATER = "2026-04-10T12:00:00Z"
EMPTY_CLAIMS = {"LODGED": 0, "ASSESSED": 0, "APPROVED": 0, "SETTLED": 0, "REJECTED": 0, "WITHDRAWN": 0}


class Scheduled(Case):
    def publish(self, **overrides):
        body = dict(SUMMER)
        for k, v in overrides.items():
            if v is MISSING:
                body.pop(k, None)
            else:
                body[k] = v
        return call("POST", "/tariff/schedules", body)

    def published(self, **overrides):
        return self.ok(self.publish(**overrides), 201)

    def toll(self, tier="ordinary", **kw):
        r = self.quote(self.spec(tier=tier, **kw))["results"][0]
        self.assertIn("toll", r, "item should be priced: %r" % r)
        return r["toll"]

    def schedules(self):
        return [s["code"] for s in self.ok(call("GET", "/tariff/schedules"), 200)["items"]]

    def statement(self, month="2026-04", operator="KV-209"):
        return self.ok(call("GET", "/reports/operator-statement?operator=%s&month=%s" % (operator, month)), 200)

    def ids(self, query):
        return [p["id"] for p in self.ok(call("GET", "/passages" + query), 200)["items"]]


class Publishing(Scheduled):
    @rule("R17.1")
    def test_base_schedule_always_exists(self):
        self.assertEqual(self.ok(call("GET", "/tariff/schedules"), 200), {"items": [BASE]})
        self.assertEqual(self.ok(call("GET", "/tariff/schedules/BASE"), 200), BASE)

    @rule("R17.3")
    def test_published_schedule_representation(self):
        s = self.published()
        self.assertEqual(s, dict(SUMMER, publishedAt=NOW))
        self.assertEqual(self.ok(call("GET", "/tariff/schedules/SUMMER-26"), 200), s)

    @rule("R17.3")
    def test_values_are_returned_as_given(self):
        s = self.published(code="LOW", lockFactor="0.50", minimum="0.00", rebateCap="1.00")
        self.assertEqual((s["lockFactor"], s["minimum"], s["rebateCap"]), ("0.50", "0.00", "1.00"))
        s = self.published(code="HIGH", effectiveFrom="2026-05-01T00:00:00Z", lockFactor="2.00", minimum="99.99",
                           rebateCap="0.00")
        self.assertEqual((s["lockFactor"], s["minimum"], s["rebateCap"]), ("2.00", "99.99", "0.00"))

    @rule("R17.4")
    def test_listing_is_base_then_effective_order(self):
        self.published(code="AUTUMN-26", effectiveFrom="2026-09-01T00:00:00Z")
        self.published(code="ZED", effectiveFrom="2026-04-01T00:00:00Z")
        self.published(code="MID", effectiveFrom="2026-06-15T06:00:00Z")
        self.assertEqual(self.schedules(), ["BASE", "ZED", "MID", "AUTUMN-26"])

    @rule("R17.4")
    def test_unknown_schedule(self):
        self.error(call("GET", "/tariff/schedules/SUMMER-26"), 404, "NOT_FOUND", None)
        self.error(call("GET", "/tariff/schedules/"), 404, "ROUTE_NOT_FOUND", None)

    @rule("R17.1")
    def test_field_rules(self):
        cases = [(dict(code=MISSING), "FIELD_REQUIRED", "code"),
                 (dict(code=7), "FIELD_TYPE", "code"),
                 (dict(code="summer"), "FIELD_FORMAT", "code"),
                 (dict(code="S1"), "FIELD_FORMAT", "code"),
                 (dict(code="A" * 17), "FIELD_FORMAT", "code"),
                 (dict(code="1ST"), "FIELD_FORMAT", "code"),
                 (dict(effectiveFrom="2026-04-01"), "FIELD_FORMAT", "effectiveFrom"),
                 (dict(effectiveFrom=None), "FIELD_REQUIRED", "effectiveFrom"),
                 (dict(lockFactor=1.15), "FIELD_TYPE", "lockFactor"),
                 (dict(lockFactor="1.1"), "FIELD_FORMAT", "lockFactor"),
                 (dict(lockFactor="0.49"), "FIELD_FORMAT", "lockFactor"),
                 (dict(lockFactor="2.01"), "FIELD_FORMAT", "lockFactor"),
                 (dict(minimum="9"), "FIELD_FORMAT", "minimum"),
                 (dict(minimum="100.00"), "FIELD_FORMAT", "minimum"),
                 (dict(rebateCap="1.01"), "FIELD_FORMAT", "rebateCap"),
                 (dict(rebateCap=".25"), "FIELD_FORMAT", "rebateCap"),
                 (dict(rebateCap=MISSING), "FIELD_REQUIRED", "rebateCap"),
                 (dict(code="x", lockFactor="9"), "FIELD_FORMAT", "code")]
        for kw, code, field in cases:
            self.error(self.publish(**kw), 400, code, field)
        self.error(call("POST", "/tariff/schedules", raw=b"[]"), 400, "MALFORMED_JSON", None)
        self.assertEqual(self.schedules(), ["BASE"])

    @rule("R17.2")
    def test_effective_date_must_be_after_the_clock(self):
        self.error(self.publish(effectiveFrom=NOW), 422, "EFFECTIVE_DATE_PASSED", "effectiveFrom")
        self.error(self.publish(effectiveFrom="2026-01-01T00:00:00Z"), 422, "EFFECTIVE_DATE_PASSED", "effectiveFrom")
        self.published(effectiveFrom="2026-03-20T12:00:01Z")

    @rule("R17.2")
    def test_duplicates_and_clashes(self):
        self.published()
        self.error(self.publish(effectiveFrom="2026-05-01T00:00:00Z"), 409, "DUPLICATE_SCHEDULE", "code")
        self.error(self.publish(code="BASE", effectiveFrom="2026-05-01T00:00:00Z"), 409, "DUPLICATE_SCHEDULE", "code")
        self.error(self.publish(code="OTHER"), 409, "SCHEDULE_CLASH", "effectiveFrom")
        self.published(code="OTHER", effectiveFrom="2026-04-01T00:00:01Z")

    @rule("R17.2")
    def test_semantic_rules_in_order(self):
        self.error(self.publish(code="BASE", effectiveFrom=NOW), 409, "DUPLICATE_SCHEDULE", "code")
        self.error(self.publish(code="BASE", lockFactor="3.00"), 400, "FIELD_FORMAT", "lockFactor")
        self.published()
        self.clock("2026-04-02T00:00:00Z")
        self.error(self.publish(code="OTHER"), 422, "EFFECTIVE_DATE_PASSED", "effectiveFrom")

    @rule("R2.5")
    def test_reset_discards_schedules(self):
        self.published()
        self.ok(call("POST", "/admin/reset", {}), 204)
        self.assertEqual(self.schedules(), ["BASE"])
        self.error(call("GET", "/tariff/schedules/SUMMER-26"), 404, "NOT_FOUND", None)


class Pricing(Scheduled):
    @rule("R4.10")
    def test_base_toll_names_its_schedule(self):
        p = self.passage()
        self.assertEqual(p["toll"], {
            "lockFees": [{"lock": "K1", "fee": "8.0650"}, {"lock": "K2", "fee": "8.5600"},
                         {"lock": "K3", "fee": "7.2550"}],
            "lockFeeTotal": "23.8800", "weightCharge": "0.0000", "cargoSurcharge": "0.5970",
            "bandSurcharge": "0.0000", "tierDiscount": "0.0000", "total": "24.48", "minimumApplied": False,
            "schedule": "BASE"})

    @rule("R4.3")
    def test_worked_example_four(self):
        self.published()
        self.assertEqual(self.toll(enteredAt=APRIL), {
            "lockFees": [{"lock": "K1", "fee": "9.2748"}, {"lock": "K2", "fee": "9.8440"},
                         {"lock": "K3", "fee": "8.3432"}],
            "lockFeeTotal": "27.4620", "weightCharge": "0.0000", "cargoSurcharge": "0.6866",
            "bandSurcharge": "0.0000", "tierDiscount": "0.0000", "total": "28.15", "minimumApplied": False,
            "schedule": "SUMMER-26"})

    @rule("R4.3")
    def test_lock_factor_is_inside_the_single_rounding(self):
        self.published()
        t = self.toll(enteredAt=APRIL, lengthDm=250, locks=["K5"], cargo="NONE", ladenTonnes="0")
        self.assertEqual((self.fees(t), t["total"]), (["10.9040"], "10.90"))
        t = self.toll(enteredAt=APRIL, lengthDm=250, locks=["K5", "K4", "K5"], cargo="NONE", ladenTonnes="0")
        self.assertEqual(self.fees(t), ["10.9040", "12.1538", "5.4520"])

    @rule("R4.3")
    def test_lock_factor_leaves_the_weight_charge(self):
        self.published()
        t = self.toll(enteredAt=APRIL, ladenTonnes="31", locks=["K1", "K2"])
        self.assertEqual([t[k] for k in ["lockFeeTotal", "weightCharge", "cargoSurcharge", "total"]],
                         ["19.1188", "0.1450", "0.4816", "19.75"])

    @rule("R17.5")
    def test_schedule_is_in_force_from_its_instant(self):
        self.published()
        before = self.toll(enteredAt="2026-03-31T23:59:59Z")
        at = self.toll(enteredAt="2026-04-01T00:00:00Z")
        self.assertEqual((before["schedule"], before["lockFeeTotal"]), ("BASE", "23.8800"))
        self.assertEqual((at["schedule"], at["lockFeeTotal"]), ("SUMMER-26", "27.4620"))
        self.assertEqual(at["bandSurcharge"], "5.0667")

    @rule("R17.5")
    def test_the_latest_schedule_in_force_wins(self):
        self.published(code="AUTUMN-26", effectiveFrom="2026-09-01T00:00:00Z", lockFactor="0.80", minimum="5.00")
        self.published()
        r = self.quote(*[self.spec(enteredAt=t, locks=["K1"], cargo="NONE", ladenTonnes="0") for t in
                         ["2025-12-31T23:59:59Z", "2026-08-31T23:59:59Z", "2026-09-01T00:00:00Z",
                          "2031-07-05T12:00:00Z"]])
        self.assertEqual([(x["toll"]["schedule"], x["toll"]["total"]) for x in r["results"]],
                         [("BASE", "9.52"), ("SUMMER-26", "10.94"), ("AUTUMN-26", "7.61"), ("AUTUMN-26", "6.84")])
        self.assertEqual(r["grandTotal"], "34.91")

    @rule("R4.9")
    def test_minimum_comes_from_the_schedule(self):
        self.published()
        t = self.toll(enteredAt=APRIL, lengthDm=220, ladenTonnes="0", cargo="NONE", locks=["W1"])
        self.assertEqual((self.fees(t), t["total"], t["minimumApplied"]), (["7.4523"], "9.00", True))
        t = self.toll(enteredAt=APRIL, cargo="NONE", ladenTonnes="0", locks=["K1"])
        self.assertEqual((t["total"], t["minimumApplied"]), ("9.27", False))

    @rule("R4.9")
    def test_a_zero_minimum_is_never_applied(self):
        self.published(lockFactor="0.50", minimum="0.00")
        t = self.toll(enteredAt=APRIL, cargo="NONE", ladenTonnes="0", locks=["K1"])
        self.assertEqual((self.fees(t), t["total"], t["minimumApplied"]), (["4.0325"], "4.03", False))

    @rule("R4.8")
    def test_tier_discount_applies_to_the_scheduled_toll(self):
        self.published()
        t = self.toll("contract", enteredAt=APRIL)
        self.assertEqual((t["tierDiscount"], t["total"]), ("2.5334", "25.62"))
        t = self.toll("heritage", enteredAt=APRIL)
        self.assertEqual((t["tierDiscount"], t["total"]), ("11.2594", "16.89"))

    @rule("R5.2")
    def test_quotes_use_schedules_not_yet_in_force(self):
        self.published(code="WINTER-27", effectiveFrom="2027-01-01T00:00:00Z", lockFactor="1.50")
        t = self.toll(enteredAt="2027-02-02T10:00:00Z", locks=["K1"])
        self.assertEqual((t["schedule"], self.fees(t)), ("WINTER-27", ["12.0975"]))


class Recording(Scheduled):
    @rule("R6.2")
    def test_passages_are_priced_by_entry_not_by_declaration(self):
        self.published()
        self.clock(LATER)
        march = self.passage(enteredAt="2026-03-31T23:59:59Z")
        april = self.passage(enteredAt="2026-04-01T00:00:00Z")
        self.assertEqual((march["toll"]["schedule"], march["toll"]["total"]), ("BASE", "28.88"))
        self.assertEqual((april["toll"]["schedule"], april["toll"]["total"]), ("SUMMER-26", "33.22"))
        self.assertEqual(self.ok(call("GET", "/passages/" + april["id"]), 200), april)

    @rule("R6.2")
    def test_import_prices_each_line_by_its_entry(self):
        self.published()
        self.clock(LATER)
        lines = [json.dumps(self.body(enteredAt="2026-03-30T10:00:00Z")), json.dumps(self.body(enteredAt=APRIL)),
                 json.dumps(self.body(enteredAt=APRIL, operator="MX-445"))]
        r = self.ok(call("POST", "/passages/import?atomic=true", raw="\n".join(lines).encode()), 200)
        got = [self.ok(call("GET", "/passages/" + x["id"]), 200)["toll"] for x in r["results"]]
        self.assertEqual([(t["schedule"], t["total"]) for t in got],
                         [("BASE", "24.48"), ("SUMMER-26", "28.15"), ("SUMMER-26", "16.89")])

    @rule("R17.6")
    def test_a_later_schedule_changes_no_recorded_passage(self):
        self.clock(LATER)
        p = self.passage(enteredAt=APRIL)
        self.clock("2026-03-01T00:00:00Z")
        self.published()
        self.clock(LATER)
        self.assertEqual(self.ok(call("GET", "/passages/" + p["id"]), 200), p)
        self.assertEqual(p["toll"]["schedule"], "BASE")
        self.assertEqual(self.ids("?schedule=BASE"), [p["id"]])
        self.assertEqual(self.ids("?schedule=SUMMER-26"), [])
        self.assertEqual(self.statement()["bySchedule"], [{"schedule": "BASE", "passages": 1, "tollTotal": "24.48"}])
        q = self.passage(enteredAt=APRIL)
        self.assertEqual(q["toll"]["schedule"], "SUMMER-26")
        self.assertEqual(self.claim(p["id"], minutes=400)["eligibleRebate"], "8.91")


class Listing(Scheduled):
    def seed(self):
        self.published()
        self.clock(LATER)
        return [self.passage(enteredAt="2026-03-31T08:00:00Z")["id"],
                self.passage(enteredAt="2026-04-02T08:00:00Z")["id"],
                self.passage(enteredAt="2026-04-03T08:00:00Z", operator="AB-102")["id"],
                self.passage(enteredAt="2026-03-30T08:00:00Z", operator="AB-102")["id"]]

    @rule("R8.1")
    def test_schedule_filter(self):
        a, b, c, d = self.seed()
        self.assertEqual(self.ids("?schedule=SUMMER-26"), [c, b])
        self.assertEqual(self.ids("?schedule=BASE"), [a, d])
        self.assertEqual(self.ids("?schedule=SUMMER-26&operator=AB-102"), [c])
        self.assertEqual(self.ids("?schedule=summer-26"), [])
        self.assertEqual(self.ids("?schedule=NOPE&limit=1"), [])

    @rule("R8.1")
    def test_schedule_parameter_is_checked_in_table_order(self):
        self.error(call("GET", "/passages?schedule="), 400, "INVALID_QUERY", "schedule")
        self.error(call("GET", "/passages?schedule=&minTotal=x"), 400, "INVALID_QUERY", "minTotal")
        self.error(call("GET", "/passages?offset=x&schedule="), 400, "INVALID_QUERY", "schedule")
        self.error(call("GET", "/passages?limit=0&schedule=BASE&cargo=x"), 400, "INVALID_QUERY", "cargo")


class Rebates(Scheduled):
    def april(self, **kw):
        self.published(**kw)
        self.clock(LATER)
        return self.passage(enteredAt=APRIL)

    @rule("R10.3")
    def test_cap_comes_from_the_schedule(self):
        p = self.april()
        got = []
        for minutes in [90, 200, 400, 1440]:
            c = self.claim(p["id"], minutes=minutes)
            got.append(c["eligibleRebate"])
            self.moved(c["id"], 1, "withdraw")
        self.assertEqual(got, ["2.46", "5.91", "7.04", "7.04"])

    @rule("R10.3")
    def test_cap_applies_to_the_scheduled_minimum(self):
        self.published()
        self.clock(LATER)
        p = self.passage(enteredAt=APRIL, lengthDm=220, ladenTonnes="0", cargo="NONE", locks=["W1"])
        self.assertEqual(p["toll"]["total"], "9.00")
        self.assertEqual(self.claim(p["id"], lock="W1", minutes=360)["eligibleRebate"], "2.25")

    @rule("R10.3")
    def test_a_passage_keeps_its_schedules_cap_after_a_revision(self):
        self.clock("2026-03-31T12:00:00Z")
        self.published(rebateCap="0.10", effectiveFrom="2026-04-01T00:00:00Z")
        p = self.passage(enteredAt="2026-03-31T10:00:00Z")
        self.clock("2026-04-05T12:00:00Z")
        self.assertEqual(self.claim(p["id"], minutes=400)["eligibleRebate"], "8.91")
        q = self.passage(enteredAt="2026-04-05T10:00:00Z")
        self.assertEqual(self.claim(q["id"], minutes=400)["eligibleRebate"], "2.98")

    @rule("R11.3")
    def test_assessment_uses_the_schedules_cap(self):
        p = self.april()
        c = self.claim(p["id"], minutes=600)
        a = self.moved(c["id"], 1, "assess", assessedMinutes=500)
        self.assertEqual((a["eligibleRebate"], a["assessedRebate"]), ("7.04", "7.04"))
        ok = self.moved(c["id"], 2, "approve", "clerk.bob")
        self.assertEqual(ok["approvedAmount"], "7.04")
        self.error(self.move(c["id"], 3, "settle", reference="STL-00000001"), 422, "SETTLEMENT_TOO_EARLY", None)

    @rule("R11.4")
    def test_a_zero_cap_leaves_nothing_to_approve(self):
        p = self.april(rebateCap="0.00")
        c = self.claim(p["id"], minutes=1440)
        self.assertEqual(c["eligibleRebate"], "0.00")
        a = self.moved(c["id"], 1, "assess", assessedMinutes=1440)
        self.assertEqual(a["assessedRebate"], "0.00")
        self.error(self.move(c["id"], 2, "approve", "clerk.bob"), 422, "NOTHING_TO_APPROVE", None)

    @rule("R10.3")
    def test_a_full_cap_lets_the_rebate_reach_the_toll(self):
        p = self.april(rebateCap="1.00", lockFactor="1.00", minimum="7.50")
        self.assertEqual(self.claim(p["id"], minutes=1440)["eligibleRebate"], "21.16")


class Statement(Scheduled):
    @rule("R13.3")
    def test_statement_groups_by_schedule(self):
        self.published(code="ZZZ", effectiveFrom="2026-04-05T00:00:00Z", lockFactor="1.00", minimum="7.50")
        self.published(code="AAA", effectiveFrom="2026-04-08T00:00:00Z", lockFactor="2.00")
        self.clock(LATER)
        self.passage(enteredAt="2026-04-09T10:00:00Z")
        self.passage(enteredAt="2026-04-02T10:00:00Z")
        self.passage(enteredAt="2026-04-06T10:00:00Z", locks=["K1"])
        self.passage(enteredAt="2026-04-06T11:00:00Z")
        self.passage(enteredAt="2026-04-07T10:00:00Z", operator="AB-102")
        r = self.statement()
        self.assertEqual(r["bySchedule"], [{"schedule": "BASE", "passages": 1, "tollTotal": "24.48"},
                                           {"schedule": "ZZZ", "passages": 2, "tollTotal": "32.75"},
                                           {"schedule": "AAA", "passages": 1, "tollTotal": "48.95"}])
        self.assertEqual((r["passages"], r["tollTotal"], r["net"]), (4, "106.18", "106.18"))

    @rule("R13.3")
    def test_statement_shape(self):
        self.passage()
        self.passage(enteredAt="2026-03-15T12:00:00Z")
        self.passage(enteredAt="2026-02-27T12:00:00Z")
        r = self.statement("2026-03")
        self.assertEqual(r, {"operator": "KV-209", "month": "2026-03", "passages": 2, "tollTotal": "50.43",
                             "byCargo": [{"cargo": "GEN", "passages": 2, "tollTotal": "50.43"}],
                             "bySchedule": [{"schedule": "BASE", "passages": 2, "tollTotal": "50.43"}],
                             "busiestLock": {"lock": "K1", "passages": 2}, "claims": EMPTY_CLAIMS,
                             "rebatesApproved": "0.00", "rebatesSettled": "0.00", "net": "50.43"})

    @rule("R13.4")
    def test_empty_month(self):
        self.passage()
        r = self.statement("2025-11")
        self.assertEqual(r, {"operator": "KV-209", "month": "2025-11", "passages": 0, "tollTotal": "0.00",
                             "byCargo": [], "bySchedule": [], "busiestLock": None, "claims": EMPTY_CLAIMS,
                             "rebatesApproved": "0.00", "rebatesSettled": "0.00", "net": "0.00"})

    @rule("R13.3")
    def test_settled_rebates_under_a_schedule(self):
        self.published()
        self.clock(LATER)
        p = self.passage(enteredAt=APRIL)
        c = self.claim(p["id"], minutes=400)
        self.moved(c["id"], 1, "assess", assessedMinutes=400)
        self.moved(c["id"], 2, "approve", "clerk.bob")
        self.clock("2026-04-12T12:00:00Z")
        self.moved(c["id"], 3, "settle", reference="STL-00000042")
        r = self.statement()
        self.assertEqual((r["tollTotal"], r["rebatesSettled"], r["net"], r["bySchedule"]),
                         ("28.15", "7.04", "21.11", [{"schedule": "SUMMER-26", "passages": 1,
                                                      "tollTotal": "28.15"}]))
