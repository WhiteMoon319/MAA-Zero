#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct Size {
    pub width: u32,
    pub height: u32,
}

impl Size {
    fn landscape(width: u32, height: u32) -> Option<Self> {
        (height > 0 && u64::from(width) * 9 == u64::from(height) * 16)
            .then_some(Self { width, height })
    }

    pub fn contains(self, x: i32, y: i32) -> bool {
        (x as u32) < self.width && (y as u32) < self.height
    }
}

pub enum Image {
    Bgr(Size, Vec<u8>),
    Png(Size, Vec<u8>),
}

impl Image {
    pub fn size(&self) -> Size {
        match self {
            Self::Bgr(size, _) | Self::Png(size, _) => *size,
        }
    }

    pub fn png(bytes: Vec<u8>) -> Option<Self> {
        let header = bytes.strip_prefix(b"\x89PNG\r\n\x1a\n\0\0\0\rIHDR")?;
        let width = u32::from_be_bytes(header.get(..4)?.try_into().ok()?);
        let height = u32::from_be_bytes(header.get(4..8)?.try_into().ok()?);
        let size = Size::landscape(width, height)?;
        Some(Self::Png(size, bytes))
    }

    // Android screencap has a 12-byte header, plus a color space word on newer devices.
    pub fn raw(bytes: Vec<u8>) -> Option<Self> {
        let mut header = bytes.chunks_exact(4);
        let mut word = || Some(u32::from_le_bytes(header.next()?.try_into().ok()?));
        let size = Size::landscape(word()?, word()?)?;
        let format = word()?;
        if !matches!(format, 1 | 2) {
            // RGBA_8888 / RGBX_8888
            return None;
        }
        let len = (size.width as usize)
            .checked_mul(size.height as usize)?
            .checked_mul(4)?;
        let offset = bytes.len().checked_sub(len)?;
        if !matches!(offset, 12 | 16) {
            return None;
        }
        let mut bgr = Vec::with_capacity(len / 4 * 3);
        for px in bytes[offset..].chunks_exact(4) {
            bgr.extend_from_slice(&[px[2], px[1], px[0]]);
        }
        Some(Self::Bgr(size, bgr))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn raw_header_and_channel_order() {
        for header in [vec![16_u32, 9, 1], vec![16, 9, 2, 1]] {
            let mut data: Vec<_> = header.into_iter().flat_map(u32::to_le_bytes).collect();
            data.extend([10, 20, 30, 255].repeat(16 * 9));
            let Some(Image::Bgr(size, bgr)) = Image::raw(data) else {
                panic!()
            };
            assert_eq!(bgr, [30, 20, 10].repeat(16 * 9));
            assert!(size.contains(15, 8));
            assert!(!size.contains(-1, 0));
            assert!(!size.contains(16, 8));
            assert!(!size.contains(15, 9));
        }
    }

    #[test]
    fn bad_frames_never_authorize_input() {
        for header in [
            [9_u32, 16, 1],
            [16, 9, 3],
            [16, 9, 0],
            [32, 18, 1],
            [0, 0, 1],
        ] {
            let mut data: Vec<_> = header.into_iter().flat_map(u32::to_le_bytes).collect();
            data.extend([0; 16 * 9 * 4]);
            assert!(Image::raw(data).is_none());
        }
        assert!(Image::raw(vec![0; 3]).is_none());
        assert!(Image::png(vec![0; 48]).is_none());
    }
}
