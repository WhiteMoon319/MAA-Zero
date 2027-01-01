use std::env;
use std::path::{Path, PathBuf};
use windows_registry::LOCAL_MACHINE;

// Only inspect known locations. In particular, don't run an adb.exe from the
// working directory of a GUI that may have been launched as administrator.
fn first_file(paths: impl IntoIterator<Item = PathBuf>) -> Option<PathBuf> {
    paths.into_iter().find(|p| p.is_absolute() && p.is_file())
}

fn mumu_paths(root: PathBuf) -> impl Iterator<Item = PathBuf> {
    ["nx_main/adb.exe", "shell/adb.exe", "vmonitor/bin/adb.exe"]
        .map(move |suffix| root.join(suffix))
        .into_iter()
}

pub fn resolve() -> Option<PathBuf> {
    if let Some(path) = env::var_os("MAA_ZERO_ADB").filter(|p| !p.is_empty()) {
        return first_file([path.into()]);
    }
    let local = env::current_exe().ok().and_then(|exe| {
        let dir = exe.parent()?;
        first_file([
            dir.join("adb/platform-tools/adb.exe"),
            dir.join("platform-tools/adb.exe"),
        ])
    });
    local
        .or_else(|| {
            first_file(env::split_paths(&env::var_os("PATH")?).map(|dir| dir.join("adb.exe")))
        })
        .or_else(|| {
            let roots = ["SOFTWARE", r"SOFTWARE\WOW6432Node"]
                .into_iter()
                .flat_map(|base| {
                    ["MuMuPlayer", "MuMuPlayer-12.0"]
                        .into_iter()
                        .filter_map(move |name| {
                            let key = format!(
                                r"{base}\Microsoft\Windows\CurrentVersion\Uninstall\{name}"
                            );
                            LOCAL_MACHINE
                                .open(key)
                                .ok()?
                                .get_string("InstallLocation")
                                .ok()
                                .map(PathBuf::from)
                        })
                });
            first_file(roots.flat_map(mumu_paths))
        })
        .or_else(|| {
            let sdk = ["ANDROID_HOME", "ANDROID_SDK_ROOT"]
                .into_iter()
                .filter_map(env::var_os)
                .map(PathBuf::from)
                .chain(env::var_os("LOCALAPPDATA").map(|p| Path::new(&p).join("Android/Sdk")));
            first_file(sdk.map(|dir| dir.join("platform-tools/adb.exe")))
        })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn skip_missing_or_relative_and_preserve_priority() {
        let exe = env::current_exe().unwrap();
        assert_eq!(
            first_file([PathBuf::from("Cargo.toml"), exe.with_extension("absent")]),
            None
        );
        assert_eq!(
            first_file([
                exe.clone(),
                PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("Cargo.toml")
            ]),
            Some(exe)
        );
    }
}
