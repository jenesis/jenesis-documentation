use @@CRATE@@::@@name@@_codec;

/// Each row: a text and its encoding.
const VECTORS: &[[&str; 2]] = &[
@@VECTOR_ROWS@@
];

#[test]
fn encodes_the_known_vectors() {
    for vector in VECTORS {
        assert_eq!(vector[1], @@name@@_codec::encode(vector[0].as_bytes()));
    }
}

#[test]
fn decodes_the_known_vectors() {
    for vector in VECTORS {
        assert_eq!(vector[0], String::from_utf8(@@name@@_codec::decode(vector[1]).unwrap()).unwrap());
    }
}

#[test]
fn round_trips_every_length() {
    let mut state: u64 = @@SEED@@;
    for length in 0..600 {
        let mut bytes = vec![0_u8; length];
        for byte in bytes.iter_mut() {
            state = state.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
            *byte = (state >> 56) as u8;
        }
        let text = @@name@@_codec::encode(&bytes);
        assert_eq!(@@name@@_codec::encoded_length(length), text.len());
        assert_eq!(Ok(bytes), @@name@@_codec::decode(&text));
    }
}

#[test]
fn refuses_what_is_not_an_encoding() {
    let refused = @@name@@_codec::decode("@@BAD_TEXT@@").unwrap_err();
    assert_eq!(@@BAD_POSITION@@, refused.position());
    assert!(!@@name@@_codec::is_valid("@@TRUNCATED@@"));
    assert!(@@name@@_codec::is_valid(""));
    assert!(@@name@@_codec::is_valid(VECTORS[VECTORS.len() - 1][1]));
}
