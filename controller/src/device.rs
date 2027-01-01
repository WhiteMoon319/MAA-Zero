use crate::image::{Image, Size};
use std::io::Read;
use std::os::windows::process::CommandExt;
use std::process::{Command, Stdio};
use std::sync::Mutex;
use std::thread;
use std::time::{Duration, Instant};

const GAME: &str = "cn.yomio.zeroera/com.yomio.zeroera.CustomUnityPlayerActivity";
const START: &str = "cn.yomio.zeroera/.privacy.PrivacyConsentActivity";

#[derive(Clone, Copy, Debug, PartialEq)]
struct Screen {
    touch: u32,
    capture: u64,
}

fn foreground(windows: &str) -> Option<u32> {
    let mut current = None;
    let mut found = None;
    for line in windows.lines().map(str::trim) {
        if let Some(header) = line.strip_prefix("Display: mDisplayId=") {
            current = header.split_whitespace().next()?.parse().ok();
        }
        if line.starts_with("mCurrentFocus=Window{")
            && line.trim_end_matches('}').split_whitespace().last() == Some(GAME)
        {
            if found.is_some() {
                return None;
            }
            found = Some(current?);
        }
    }
    found
}

fn screen(id: u32, displays: &str) -> Option<Screen> {
    let mut selected = false;
    for line in displays.lines().map(str::trim) {
        if let Some(value) = line.strip_prefix("mDisplayId=") {
            selected = value.parse::<u32>().ok() == Some(id);
        } else if selected && line.starts_with("mPrimaryDisplayDevice=") {
            let (_, suffix) = line.rsplit_once("(local:")?;
            let capture = suffix.strip_suffix(')')?.parse().ok()?;
            return Some(Screen { touch: id, capture });
        }
    }
    None
}

impl Screen {
    fn guarded(self, action: &str, size: Option<Size>) -> String {
        // Recheck the live mapping before sending input. A display ID can be reused by MuMu.
        let (mapping, geometry) = match size {
            Some(s) => (
                format!(
                    "dumpsys display | awk '/^ *mDisplayId=/ {{d=($1==\"mDisplayId={}\")}} \
                     d && /^ *mPrimaryDisplayDevice=/ && /\\(local:{}\\)$/ {{ok=1}} END {{exit !ok}}' && ",
                    self.touch, self.capture
                ),
                format!("cur={}x{}", s.width, s.height),
            ),
            None => (String::new(), String::new()),
        };
        format!(
            "{mapping}dumpsys window displays | awk -v size='{geometry}' '\
             $1==\"Display:\" {{d=($2==\"mDisplayId={}\"); fits=(size==\"\")}} \
             d && size!=\"\" {{for(i=1;i<=NF;i++) if ($i==size) fits=1}} \
             /^ *mCurrentFocus=Window/ && $NF==\"{GAME}}}\" {{n++; ok=(d && fits)}} \
             END {{exit !(n==1 && ok)}}' && {action}",
            self.touch
        )
    }
}

struct Frame {
    screen: Screen,
    size: Size,
    captured: Instant,
}

impl Frame {
    fn accepts(&self, x: i32, y: i32, end_x: i32, end_y: i32, ms: i32) -> bool {
        self.captured.elapsed() < Duration::from_secs(10)
            && self.size.contains(x, y)
            && self.size.contains(end_x, end_y)
            && (1..=10000).contains(&ms)
    }
}

#[derive(Default)]
struct Session {
    connected: bool,
    screen: Option<Screen>,
    frame: Option<Frame>,
    png_only: bool,
}

pub struct Device {
    pub serial: String,
    adb_path: Option<std::path::PathBuf>,
    session: Mutex<Session>,
}

impl Device {
    pub fn new(serial: &str) -> Option<Self> {
        let port = serial.strip_prefix("127.0.0.1:")?.parse::<u16>().ok()?;
        if port == 0 || serial != format!("127.0.0.1:{port}") {
            return None;
        }
        Some(Self {
            serial: serial.into(),
            adb_path: crate::adb::resolve(),
            session: Mutex::default(),
        })
    }

    fn adb(&self, args: &[&str]) -> Option<Vec<u8>> {
        let mut child = Command::new(self.adb_path.as_ref()?)
            .args(["-s", &self.serial])
            .args(args)
            .creation_flags(0x08000000)
            .stdin(Stdio::null())
            .stdout(Stdio::piped())
            .stderr(Stdio::null())
            .spawn()
            .ok()?;
        let stdout = child.stdout.take()?;
        thread::scope(|scope| {
            let reader = scope.spawn(move || {
                let mut bytes = Vec::new();
                stdout.take(32 * 1024 * 1024).read_to_end(&mut bytes).ok()?;
                Some(bytes)
            });
            let deadline = Instant::now() + Duration::from_secs(15);
            loop {
                match child.try_wait() {
                    Ok(Some(status)) if status.success() => return reader.join().ok()?,
                    Ok(Some(_)) => return None,
                    Ok(None) if Instant::now() < deadline => {
                        thread::sleep(Duration::from_millis(10))
                    }
                    _ => {
                        let _ = child.kill();
                        let _ = child.wait();
                        return None;
                    }
                }
            }
        })
    }

    fn online(&self) -> bool {
        self.adb(&["get-state"])
            .is_some_and(|v| v.trim_ascii() == b"device")
    }

    pub fn connect(&self) -> bool {
        let Ok(mut session) = self.session.lock() else {
            return false;
        };
        *session = Session::default();
        session.connected =
            self.online() || (self.adb(&["connect", &self.serial]).is_some() && self.online());
        session.connected
    }

    pub fn connected(&self) -> bool {
        let Ok(mut session) = self.session.lock() else {
            return false;
        };
        if session.connected && !self.online() {
            *session = Session::default();
        }
        session.connected
    }

    fn find(&self) -> Option<Screen> {
        let focus = self.adb(&["shell", "dumpsys", "window", "displays"])?;
        let id = foreground(&String::from_utf8_lossy(&focus))?;
        let displays = self.adb(&["shell", "dumpsys", "display"])?;
        screen(id, &String::from_utf8_lossy(&displays))
    }

    pub fn start(&self, intent: &[u8]) -> bool {
        let Ok(mut session) = self.session.lock() else {
            return false;
        };
        session.frame = None;
        session.screen = None;
        if !session.connected || intent != START.as_bytes() {
            return false;
        }
        if self.find().is_some() {
            return true;
        }
        self.adb(&["shell", "am", "start", "-n", START])
            .is_some_and(|v| !String::from_utf8_lossy(&v).contains("Error:"))
    }

    fn grab(&self, target: Screen, png_only: &mut bool) -> Option<Image> {
        let read = |flags: &str| {
            let cmd = target.guarded(&format!("screencap {flags} -d {}", target.capture), None);
            self.adb(&["exec-out", &cmd])
        };
        if !*png_only && let Some(image) = read("").and_then(Image::raw) {
            return Some(image);
        }
        let image = Image::png(read("-p")?)?;
        *png_only = true;
        Some(image)
    }

    pub fn capture(&self, write: impl FnOnce(Image) -> bool) -> Option<bool> {
        let mut session = self.session.lock().ok()?;
        session.frame = None;
        if !session.connected {
            return None;
        }
        let cached = session.screen.take();
        let mut target = cached.or_else(|| self.find())?;
        let image = self.grab(target, &mut session.png_only).or_else(|| {
            cached?;
            target = self.find()?;
            self.grab(target, &mut session.png_only)
        })?;
        let size = image.size();
        if !write(image) {
            return None;
        }
        session.screen = Some(target);
        session.frame = Some(Frame {
            screen: target,
            size,
            captured: Instant::now(),
        });
        Some(true)
    }

    pub fn swipe(&self, x: i32, y: i32, end_x: i32, end_y: i32, ms: i32) -> Option<bool> {
        let mut session = self.session.lock().ok()?;
        // A screenshot authorizes at most one gesture, even on a failed command.
        let frame = session.frame.take()?;
        if !session.connected || !frame.accepts(x, y, end_x, end_y, ms) {
            return None;
        }
        let cmd = frame.screen.guarded(
            &format!(
                "input touchscreen -d {} swipe {x} {y} {end_x} {end_y} {ms}",
                frame.screen.touch
            ),
            Some(frame.size),
        );
        if self.adb(&["shell", &cmd]).is_none() {
            session.screen = None;
            return None;
        }
        Some(true)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn different_touch_and_capture_screens() {
        let w = format!(
            "Display: mDisplayId=0 (organized)\nmCurrentFocus=null\n Display: mDisplayId=5 (organized)\n mCurrentFocus=Window{{abc u0 {GAME}}}"
        );
        let d = "mDisplayId=0\nmPrimaryDisplayDevice=main(local:1)\nmDisplayId=5\n mPrimaryDisplayDevice=MuMu(local:4619826948029188612)";
        assert_eq!(
            screen(foreground(&w).unwrap(), d),
            Some(Screen {
                touch: 5,
                capture: 4619826948029188612
            })
        );
        assert_eq!(screen(6, d), None);
        assert_eq!(foreground(&w.replace(GAME, "com.other/.Game")), None);
        assert_eq!(foreground(&format!("{w}\n{w}")), None);
    }

    #[test]
    fn no_implicit_input_or_external_devices() {
        for serial in [
            "",
            "emulator-5554",
            "192.168.1.1:5555",
            "127.0.0.1:0",
            "127.0.0.1:99999",
        ] {
            assert!(Device::new(serial).is_none());
        }
        let d = Device::new("127.0.0.1:16384").unwrap();
        assert_eq!(d.swipe(1, 2, 3, 4, 120), None);
        assert!(!d.start(b"other/.Game"));
    }

    #[test]
    fn expired_or_invalid_gestures_consume_the_frame() {
        let d = Device::new("127.0.0.1:16384").unwrap();
        let mut frame = Frame {
            screen: Screen {
                touch: 5,
                capture: 123,
            },
            size: Size {
                width: 1920,
                height: 1080,
            },
            captured: Instant::now(),
        };
        assert!(frame.accepts(0, 0, 1919, 1079, 120));
        assert!(!frame.accepts(0, 0, 1920, 1080, 120));
        assert!(!frame.accepts(0, 0, 0, 0, 0));
        frame.captured -= Duration::from_secs(11);
        assert!(!frame.accepts(0, 0, 0, 0, 120));
        let mut state = d.session.lock().unwrap();
        state.connected = true;
        state.frame = Some(frame);
        drop(state);
        assert_eq!(d.swipe(1, 2, 3, 4, 120), None);
        assert!(d.session.lock().unwrap().frame.is_none());
    }

    #[test]
    #[ignore = "requires a running local MuMu instance, no game needed"]
    fn read_only_adb_connection() {
        let d = Device::new(&std::env::var("ZERO_TEST_SERIAL").unwrap()).unwrap();
        println!("ADB: {:?}", d.adb_path);
        assert!(d.connect());
        assert_eq!(
            d.adb(&["shell", "echo", "verified"]).unwrap().trim_ascii(),
            b"verified"
        );
    }

    #[test]
    #[ignore = "requires the game in foreground on an already connected local MuMu instance"]
    fn read_only_screen_guards() {
        let d = Device::new(&std::env::var("ZERO_TEST_SERIAL").unwrap()).unwrap();
        assert!(d.online());
        let screen = d.find().unwrap();
        let mut png = false;
        let image = d.grab(screen, &mut png).unwrap();
        let size = image.size();
        println!("{screen:?} {size:?} PNG={png}");
        let check = |target: Screen, size| {
            let cmd = target.guarded("echo verified", Some(size));
            d.adb(&["shell", &cmd])
                .is_some_and(|v| v.trim_ascii() == b"verified")
        };
        assert!(check(screen, size));
        assert!(!check(
            screen,
            Size {
                width: size.width + 1,
                ..size
            }
        ));
        assert!(!check(
            Screen {
                capture: screen.capture ^ 1,
                ..screen
            },
            size
        ));
        assert!(!check(
            Screen {
                touch: screen.touch ^ 1,
                ..screen
            },
            size
        ));
        assert!(matches!(d.grab(screen, &mut true), Some(Image::Png(s, _)) if s == size));
    }
}
