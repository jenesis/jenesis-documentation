// Licensed to the Apache Software Foundation (ASF) under one
// or more contributor license agreements.  See the NOTICE file
// distributed with this work for additional information
// regarding copyright ownership.  The ASF licenses this file
// to you under the Apache License, Version 2.0 (the
// "License"); you may not use this file except in compliance
// with the License.  You may obtain a copy of the License at
//
//   http://www.apache.org/licenses/LICENSE-2.0
//
// Unless required by applicable law or agreed to in writing,
// software distributed under the License is distributed on an
// "AS IS" BASIS, WITHOUT WARRANTIES OR CONDITIONS OF ANY
// KIND, either express or implied.  See the License for the
// specific language governing permissions and limitations
// under the License.

//! The regression test of apache/avro-rs#639, `avro_rs_639_test_nested_collections_share_one_allocation_budget`
//! in `avro/src/decode.rs`, run against the public API: the same schema, payload and assertions, decoded with
//! `GenericDatumReader` instead of the crate-internal `decode`, and the block encoded here instead of by the
//! crate-internal `zig_i64`.

use apache_avro::{
    Schema,
    error::Details,
    reader::datum::GenericDatumReader,
    types::Value,
    util::{DEFAULT_MAX_ALLOCATION_BYTES, max_allocation_bytes},
};
use apache_avro_test_helper::TestResult;

/// Appends the zig-zag variable-length encoding of a long, as the Avro specification defines it.
fn zig_i64(n: i64, out: &mut Vec<u8>) {
    let mut z = ((n << 1) ^ (n >> 63)) as u64;
    while z & !0x7F != 0 {
        out.push(((z & 0x7F) | 0x80) as u8);
        z >>= 7;
    }
    out.push(z as u8);
}

/// One block of `n` items of type null followed by the terminating empty block.
fn create_block(n: i64) -> Vec<u8> {
    let mut out = Vec::new();
    zig_i64(n, &mut out);
    out.push(0x00);
    out
}

#[test]
fn avro_rs_639_test_nested_collections_share_one_allocation_budget() -> TestResult {
    // Each inner array<null> block passes the per-collection check on its
    // own, but the shared per-datum budget must reject the cumulative
    // total: elements of type null cost zero wire bytes, so without a
    // cumulative budget a handful of ~10-byte inner arrays would pin an
    // unbounded multiple of the allocation limit in memory at once.
    let budget = max_allocation_bytes(DEFAULT_MAX_ALLOCATION_BYTES);
    let inner_count = (budget / 2) / size_of::<Value>() + 1;

    let inner_arrays_count = 2;
    let mut payload = Vec::new();
    // Outer array: a single block declaring two inner arrays.
    zig_i64(inner_arrays_count, &mut payload);
    for _ in 0..inner_arrays_count {
        payload.extend(create_block(inner_count as i64));
    }
    // Outer array terminator.
    payload.push(0x00);

    let schema = Schema::array(Schema::array(Schema::Null).build()).build();
    let result = GenericDatumReader::builder(&schema)
        .build()?
        .read_value(&mut payload.as_slice());

    assert!(
        result.is_err(),
        "nested collections must share one allocation budget, got {result:?}"
    );
    let details = result.unwrap_err().into_details();
    assert!(
        matches!(details, Details::MemoryAllocation { .. }),
        "Expected memory allocation error, got: {details:?}"
    );

    Ok(())
}
