fn main() {
    assert_eq!(ledger::sum(&[1200, -200]), Some(1000));
    assert_eq!(ledger::sum(&[i64::MAX, 1, -1]), None);
    assert_eq!(ledger::sum(&[1200, -200]), Some(1000));
}
