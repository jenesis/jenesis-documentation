use kestrel_convert::converters;

/// Each row: the name of a converter and a text it reads.
const SAMPLES: &[[&str; 2]] = &[
@@CONVERTER_SAMPLES@@
];

#[test]
fn every_contributed_converter_is_registered() {
    let registry = converters::standard();
    assert_eq!(SAMPLES.len() + 4, registry.names().len());
    for sample in SAMPLES {
        assert!(registry.supports(sample[0]), "{}", sample[0]);
    }
}

#[test]
fn every_contributed_converter_reads_its_sample() {
    let registry = converters::standard();
    for _round in 0..200 {
        for sample in SAMPLES {
            assert!(registry.convert(sample[0], sample[1]).is_ok(), "{}", sample[0]);
        }
    }
}
