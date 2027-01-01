mod adb;
mod device;
mod image;

use device::Device;
use image::Image;
use libloading::os::windows::Library;
use std::ffi::{CStr, c_char, c_void};
use std::panic::{AssertUnwindSafe, catch_unwind};

type Arg = *mut c_void;
type WriteBuffer = unsafe extern "C" fn(Arg, *const u8, u64) -> u8;
type WriteRaw = unsafe extern "C" fn(Arg, *const u8, i32, i32, i32) -> u8;
type App = extern "C" fn(*const c_char, Arg) -> u8;

#[repr(C)]
struct Callbacks {
    connect: extern "C" fn(Arg) -> u8,
    connected: extern "C" fn(Arg) -> u8,
    request_uuid: extern "C" fn(Arg, Arg) -> u8,
    features: extern "C" fn(Arg) -> u64,
    start_app: App,
    stop_app: Option<App>,
    screencap: extern "C" fn(Arg, Arg) -> u8,
    click: extern "C" fn(i32, i32, Arg) -> u8,
    swipe: extern "C" fn(i32, i32, i32, i32, i32, Arg) -> u8,
    unused: [Option<extern "C" fn()>; 12],
}

#[repr(C)]
pub struct Instance {
    callbacks: *const Callbacks,
    size: u64,
    arg: Arg,
}

struct Controller {
    device: Device,
    write_string: WriteBuffer,
    write_image: WriteBuffer,
    write_raw: WriteRaw,
    _framework: Library,
}

fn with_device(arg: Arg, f: impl FnOnce(&Controller) -> bool) -> u8 {
    catch_unwind(AssertUnwindSafe(|| {
        unsafe { arg.cast::<Controller>().as_ref() }.is_some_and(f)
    }))
    .unwrap_or(false) as u8
}

extern "C" fn connect(arg: Arg) -> u8 {
    with_device(arg, |c| c.device.connect())
}

extern "C" fn connected(arg: Arg) -> u8 {
    with_device(arg, |c| c.device.connected())
}

extern "C" fn uuid(arg: Arg, buf: Arg) -> u8 {
    with_device(arg, |c| {
        let s = c.device.serial.as_bytes();
        !buf.is_null() && unsafe { (c.write_string)(buf, s.as_ptr(), s.len() as u64) != 0 }
    })
}

extern "C" fn features(_: Arg) -> u64 {
    0
}

extern "C" fn start(intent: *const c_char, arg: Arg) -> u8 {
    with_device(arg, |c| {
        !intent.is_null() && c.device.start(unsafe { CStr::from_ptr(intent) }.to_bytes())
    })
}

extern "C" fn capture(arg: Arg, buf: Arg) -> u8 {
    with_device(arg, |c| {
        !buf.is_null()
            && c.device
                .capture(|image| unsafe {
                    match image {
                        Image::Png(_, png) => {
                            (c.write_image)(buf, png.as_ptr(), png.len() as u64) != 0
                        }
                        Image::Bgr(size, bgr) => {
                            (c.write_raw)(
                                buf,
                                bgr.as_ptr(),
                                size.width as i32,
                                size.height as i32,
                                16, // CV_8UC3
                            ) != 0
                        }
                    }
                })
                .unwrap_or(false)
    })
}

extern "C" fn click(x: i32, y: i32, arg: Arg) -> u8 {
    swipe(x, y, x, y, 120, arg)
}

extern "C" fn swipe(x: i32, y: i32, x2: i32, y2: i32, ms: i32, arg: Arg) -> u8 {
    with_device(arg, |c| c.device.swipe(x, y, x2, y2, ms).unwrap_or(false))
}

static TABLE: Callbacks = Callbacks {
    connect,
    connected,
    request_uuid: uuid,
    features,
    start_app: start,
    stop_app: None,
    screencap: capture,
    click,
    swipe,
    unused: [None; 12],
};

#[unsafe(no_mangle)]
extern "C" fn GetApiVersion() -> u32 {
    1
}

fn create(json: &[u8]) -> Option<Instance> {
    let config: serde_json::Value = serde_json::from_slice(json).ok()?;
    let device = Device::new(config.get("serial")?.as_str()?)?;
    let lib = Library::open_already_loaded("MaaFramework.dll").ok()?;
    let controller = Controller {
        device,
        write_string: unsafe { *lib.get::<WriteBuffer>(b"MaaStringBufferSetEx\0").ok()? },
        write_image: unsafe { *lib.get::<WriteBuffer>(b"MaaImageBufferSetEncoded\0").ok()? },
        write_raw: unsafe { *lib.get::<WriteRaw>(b"MaaImageBufferSetRawData\0").ok()? },
        _framework: lib,
    };
    Some(Instance {
        callbacks: &TABLE,
        size: size_of::<Callbacks>() as u64,
        arg: Box::into_raw(Box::new(controller)).cast(),
    })
}

#[unsafe(no_mangle)]
unsafe extern "C" fn CreateCustomController(config: *const c_char, output: *mut Instance) -> u8 {
    if config.is_null() || output.is_null() {
        return 0;
    }
    catch_unwind(|| {
        let json = unsafe { CStr::from_ptr(config) }.to_bytes();
        if let Some(instance) = create(json) {
            unsafe { output.write(instance) };
            1
        } else {
            0
        }
    })
    .unwrap_or(0)
}

#[unsafe(no_mangle)]
unsafe extern "C" fn ReleaseCustomController(arg: Arg) {
    if !arg.is_null() {
        let _ = catch_unwind(|| drop(unsafe { Box::from_raw(arg.cast::<Controller>()) }));
    }
}
