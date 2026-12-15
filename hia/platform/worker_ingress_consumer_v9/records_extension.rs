// Appended inside the generated copy of the unchanged v8 records module.
impl<'a> RecordsView<'a> {
    /// The returned bytes borrow the same live factory-owned immutable image.
    /// No constructor or caller-provided pointer is added to the owner API.
    pub fn as_wire(&self) -> &'a [u8] {
        self.bytes
    }
}
