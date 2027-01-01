from lib import (Case, call, rule, counts, frame, seal, header, record, uvarint, svarint, fnv1a, MAGIC, T0, START,
                 HOUR)


def at(*parts):
    return 4 + sum(len(p) for p in parts)


class Sizes(Case):
    @rule("R4.6")
    def test_empty_body_is_too_short(self):
        self.frame_error(b"", "FRAME_TOO_SHORT", 0)

    @rule("R4.6")
    def test_size_is_checked_before_the_magic(self):
        self.frame_error(b"XXXX\x00\x00\x00", "FRAME_TOO_SHORT", 0)

    @rule("R4.6")
    def test_eight_bytes_of_magic_and_checksum_are_truncated_at_the_device(self):
        self.frame_error(seal(b""), "TRUNCATED", 4)

    @rule("R4.6")
    def test_magic_is_checked_before_the_checksum(self):
        self.frame_error(b"TLMX" + b"\x01\x01\x01\x01\x00\x00\x00\x00\x00", "BAD_MAGIC", 0)

    @rule("R4.6")
    def test_checksum_is_checked_before_the_payload(self):
        data = seal(b"\xFF\xFF\xFF\xFF\xFF\xFF")
        self.frame_error(data[:-1] + bytes([data[-1] ^ 0x80]), "BAD_CHECKSUM", len(data) - 4)

    @rule("R4.4")
    def test_a_little_endian_checksum_does_not_match(self):
        body = MAGIC + header(1001, 1, T0, 1) + record(0, "battery", 3000)
        self.frame_error(body + fnv1a(body).to_bytes(4, "little"), "BAD_CHECKSUM", len(body))

    @rule("R4.6")
    def test_a_body_over_64_kib_is_too_large_without_offset(self):
        r = call("POST", "/ingest", raw=frame(1001, 1, [(0, "battery", 3000)]) + b"\x00" * 65536)
        self.error(r, 413, "BATCH_TOO_LARGE", None)
        self.assertNotIn("offset", r.body["error"])

    @rule("R4.6")
    def test_a_body_of_exactly_64_kib_is_parsed(self):
        payload = header(1001, 1, T0, 1) + record(0, "battery", 3000)
        filler = b"\x00" * (65536 - 8 - len(payload))
        data = seal(payload + filler)
        self.assertEqual(len(data), 65536)
        self.frame_error(data, "TRAILING_BYTES", at(payload))

    @rule("R4.10")
    def test_frame_error_body_shape(self):
        r = call("POST", "/ingest", raw=b"")
        self.assertEqual(set(r.body["error"]), {"code", "field", "offset", "message"})
        self.assertIsNone(r.body["error"]["field"])

    @rule("R4.9")
    def test_device_errors_carry_no_offset(self):
        r = call("POST", "/ingest", raw=frame(5, 1, [(0, "battery", 1)]))
        self.error(r, 422, "UNKNOWN_DEVICE", "device")
        self.assertNotIn("offset", r.body["error"])

    @rule("R1.1")
    def test_content_type_is_not_examined(self):
        r = call("POST", "/ingest", raw=frame(1001, 1, [(0, "battery", 3000)]), headers={"Content-Type":
                                                                                       "application/json"})
        self.assertEqual(self.ok(r, 200)["accepted"], 1)


class Varints(Case):
    @rule("R4.1")
    def test_five_byte_varint_with_continuation_overflows(self):
        self.frame_error(seal(b"\xFF\xFF\xFF\xFF\x8F\x01\x01\x01"), "VARINT_OVERFLOW", 4)

    @rule("R4.1")
    def test_five_byte_varint_above_32_bits_overflows(self):
        self.frame_error(seal(b"\xFF\xFF\xFF\xFF\x10" + uvarint(1) + uvarint(T0) + b"\x01"), "VARINT_OVERFLOW", 4)

    @rule("R4.1")
    def test_largest_32_bit_varint_is_well_formed(self):
        data = seal(b"\xFF\xFF\xFF\xFF\x0F" + uvarint(1) + uvarint(T0) + b"\x01" + record(0, "battery", 1))
        self.error(call("POST", "/ingest", raw=data), 422, "UNKNOWN_DEVICE", "device")

    @rule("R4.1")
    def test_single_zero_byte_is_canonical_zero(self):
        self.assertEqual(self.send(1001, 0, [(0, "battery", 3000)])["firstSeq"], 0)
        self.assertEqual(self.device(1001)["highestSeq"], 0)

    @rule("R4.1")
    def test_two_byte_form_of_a_small_value_is_noncanonical(self):
        head = uvarint(1001) + uvarint(1) + uvarint(T0) + uvarint(1)
        self.frame_error(seal(head + b"\x00" + b"\x81\x00" + b"\x01\x02"), "VARINT_NONCANONICAL", at(head, b"\x00"))

    @rule("R4.1")
    def test_trailing_zero_group_after_two_groups_is_noncanonical(self):
        self.frame_error(seal(b"\xE9\x87\x00" + uvarint(1)), "VARINT_NONCANONICAL", 4)

    @rule("R4.1")
    def test_varint_running_into_the_payload_end_is_truncated_at_its_start(self):
        head = header(1001, 1, T0, 1)
        self.frame_error(seal(head + b"\x00\x01\x01\xC4"), "TRUNCATED", at(head, b"\x00\x01\x01"))

    @rule("R4.1")
    def test_overflowing_metric_names_its_offset(self):
        head = header(1001, 1, T0, 1)
        self.frame_error(seal(head + b"\x00" + b"\x80\x80\x80\x80\x80\x01" + b"\x00"), "VARINT_OVERFLOW",
                         at(head, b"\x00"))

    @rule("R4.2")
    def test_negative_svarint_values(self):
        self.send(1001, 1, [(0, "temperature", -1234), (0, "temperature", -1), (0, "temperature", 2)])
        entry = self.series(1001, "temperature")["series"][0]
        self.assertEqual((entry["min"], entry["max"], entry["sum"]), (-1234, 2, -1233))

    @rule("R4.2")
    def test_negative_delta_moves_back_in_time(self):
        self.send(1001, 1, [(-60, "battery", 3000)])
        self.assertEqual([e["start"] for e in self.series(1001, "battery", "from=2026-03-19T11:00:00Z&to=%s" % HOUR)
                          ["series"]], ["2026-03-19T11:59:00Z"])


class Header(Case):
    @rule("R4.7")
    def test_device_zero_is_out_of_range(self):
        self.frame_error(seal(b"\x00\x01\x01\x01" + record(0, "battery", 1)), "FIELD_RANGE", 4)

    @rule("R4.7")
    def test_device_is_checked_before_the_next_element_is_read(self):
        self.frame_error(seal(b"\x00\x80"), "FIELD_RANGE", 4)

    @rule("R4.7")
    def test_count_zero_is_out_of_range(self):
        head = uvarint(1001) + uvarint(1) + uvarint(T0)
        self.frame_error(seal(head + b"\x00"), "FIELD_RANGE", at(head))

    @rule("R4.7")
    def test_count_over_one_thousand_is_out_of_range(self):
        head = uvarint(1001) + uvarint(1) + uvarint(T0)
        self.frame_error(seal(head + uvarint(1001) + record(0, "battery", 1)), "FIELD_RANGE", at(head))

    @rule("R4.7")
    def test_one_thousand_records_are_taken(self):
        r = self.send(1001, 1, [(i % 60, "battery", 3000 + i) for i in range(1000)])
        self.assertEqual((r["records"], r["accepted"]), (1000, 1000))

    @rule("R4.7")
    def test_sequence_overflow_names_first_seq(self):
        dev = uvarint(1001)
        self.frame_error(seal(dev + uvarint(4294967295) + uvarint(T0) + uvarint(2) + record(0, "battery", 1) * 2),
                         "FIELD_RANGE", at(dev))

    @rule("R4.7")
    def test_count_is_checked_before_sequence_overflow(self):
        head = uvarint(1001) + uvarint(4294967295) + uvarint(T0)
        self.frame_error(seal(head + b"\x00"), "FIELD_RANGE", at(head))

    @rule("R4.7")
    def test_last_sequence_number_is_usable(self):
        self.assertEqual(self.send(1001, 4294967295, [(0, "battery", 3000)])["accepted"], 1)
        self.assertEqual(self.device(1001)["highestSeq"], 4294967295)


class Records(Case):
    @rule("R4.7")
    def test_missing_record_is_truncated_at_the_payload_end(self):
        payload = header(1001, 1, T0, 2) + record(0, "battery", 3000)
        self.frame_error(seal(payload), "TRUNCATED", at(payload))

    @rule("R4.7")
    def test_missing_tag_is_truncated_at_the_payload_end(self):
        payload = header(1001, 1, T0, 1) + svarint(0) + uvarint(7)
        self.frame_error(seal(payload), "TRUNCATED", at(payload))

    @rule("R4.7")
    def test_short_int16_is_truncated_at_its_start(self):
        payload = header(1001, 1, T0, 1) + b"\x00\x07\x02"
        self.frame_error(seal(payload + b"\x0F"), "TRUNCATED", at(payload))

    @rule("R4.7")
    def test_short_int32_is_truncated_at_its_start(self):
        payload = header(1001, 1, T0, 1) + b"\x00\x07\x03"
        self.frame_error(seal(payload + b"\x00\x00\x0B"), "TRUNCATED", at(payload))

    @rule("R4.7")
    def test_tag_five_is_bad(self):
        head = header(1001, 1, T0, 1) + b"\x00\x07"
        self.frame_error(seal(head + b"\x05"), "BAD_TAG", at(head))

    @rule("R4.7")
    def test_repeat_without_an_earlier_value(self):
        head = header(1001, 1, T0, 2) + record(0, "battery", "gap") + b"\x00\x07"
        self.frame_error(seal(head + b"\x04"), "NO_PREVIOUS", at(head))

    @rule("R4.2")
    def test_repeat_takes_the_value_of_another_metric(self):
        self.send(1001, 1, [(0, "temperature", 1250), (0, "battery", "repeat")])
        self.assertEqual(self.series(1001, "battery")["series"][0]["sum"], 1250)

    @rule("R4.2")
    def test_repeat_skips_gaps_and_follows_repeats(self):
        self.send(1001, 1, [(0, "battery", ("i32", 3000)), (1, "battery", "gap"), (2, "battery", "repeat"),
                            (3, "battery", "repeat")])
        entry = self.series(1001, "battery")["series"][0]
        self.assertEqual((entry["count"], entry["gaps"], entry["sum"]), (3, 1, 9000))

    @rule("R4.2")
    def test_int16_and_int32_are_twos_complement_big_endian(self):
        self.send(2001, 1, [(0, "vibration", ("i16", -300)), (0, "latency", ("i32", 40000000)),
                            (0, "vibration", ("i16", 1000))])
        self.assertEqual(self.series(2001, "vibration")["series"][0]["min"], -300)
        self.assertEqual(self.series(2001, "latency")["series"][0]["max"], 40000000)

    @rule("R4.8")
    def test_several_trailing_bytes_name_the_first(self):
        payload = header(1001, 1, T0, 1) + record(0, "battery", 3000)
        self.frame_error(seal(payload + b"\x01\x02\x03"), "TRAILING_BYTES", at(payload))

    @rule("R4.3")
    def test_a_failing_frame_applies_nothing(self):
        payload = header(1001, 1, T0, 2) + record(0, "battery", 3000) + b"\x00\x07\x09"
        self.frame_error(seal(payload), "BAD_TAG", at(payload) - 1)
        device = self.device(1001)
        self.assertEqual((device["highestSeq"], device["accepted"], device["rejected"]), (None, 0, 0))
        self.assertEqual(self.series(1001, "battery")["series"], [])

    @rule("R4.5")
    def test_records_are_numbered_from_first_seq(self):
        self.send(1001, 500, [(0, "battery", 3000)] * 3)
        self.assertEqual(self.device(1001)["highestSeq"], 502)
        r = self.send(1001, 502, [(0, "battery", 3000), (0, "battery", 3000)])
        self.assertEqual(r["rejected"], counts(duplicate=1))
