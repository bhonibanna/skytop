// Exact RGB row comparison for read-only Watch. No global state or pixel retention.
fn changed(a: &[u8], b: &[u8], stride: usize) -> i64 {
    let mut rows = a.chunks_exact(stride).zip(b.chunks_exact(stride)).enumerate();
    match rows.find(|(_, (x, y))| x != y) {
        None => 0,
        Some((first, _)) => {
            let last = rows.rfind(|(_, (x, y))| x != y).map_or(first, |(i, _)| i);
            ((first as i64) << 32) | (last as i64 + 1)
        }
    }
}

/// # Safety
/// Both pointers must reference len readable immutable bytes for this call.
#[no_mangle]
pub unsafe extern "C" fn skytop_rows(a: *const u8, b: *const u8, len: usize, stride: usize) -> i64 {
    if a.is_null() || b.is_null() || len == 0 || len > 60_000_000 ||
        stride == 0 || stride % 3 != 0 || len % stride != 0 {
        return -1;
    }
    changed(std::slice::from_raw_parts(a, len), std::slice::from_raw_parts(b, len), stride)
}

#[test]
fn edges() {
    let a = [0u8; 12];
    let mut b = a;
    assert_eq!(changed(&a, &b, 3), 0);
    b[11] = 1;
    assert_eq!(changed(&a, &b, 3), (3 << 32) | 4);
    b[0] = 1;
    assert_eq!(changed(&a, &b, 3), 4);
    assert_eq!(unsafe { skytop_rows(a.as_ptr(), b.as_ptr(), 12, 0) }, -1);
}
