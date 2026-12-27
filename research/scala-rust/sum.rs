pub fn sum(values: &[i64]) -> Option<i64> {
    values.iter().copied().try_fold(0_i64, i64::checked_add)
}

/// # Safety
/// The caller lends a nonempty, initialized, immutable slice for this call
/// and a disjoint writable output. No pointer is retained.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn sum_batch(data: *const i64, len: usize, out: *mut i64) -> i32 {
    // SAFETY: the JNI bridge validates the length and owns the input copy.
    let values = unsafe { std::slice::from_raw_parts(data, len) };
    match sum(values) {
        Some(total) => {
            // SAFETY: out points to a separate local in the bridge.
            unsafe { out.write(total) };
            0
        }
        None => 1,
    }
}
