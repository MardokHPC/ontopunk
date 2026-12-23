//! Tauri shell: exactly two commands, onto_call and onto_ping, over the allowlisted CLI bridge.
//!
//! Settings persisted in the OS app config directory are only the last repository path and the
//! onto_bin CLI path; nothing is ever written into the repository by the app itself.

pub mod onto;

use std::fs;
use std::path::{Path, PathBuf};

use serde::{Deserialize, Serialize};
use serde_json::{Map, Value};
use tauri::Manager;

use onto::{CallResult, CliSpec};

pub const SETTINGS_FILE: &str = "settings.json";
pub const MAX_BIN_LENGTH: usize = 1000;

#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
pub struct Settings {
    pub repo: Option<String>,
    pub onto_bin: Option<String>,
}

#[derive(Clone, Debug, Default, Deserialize)]
pub struct SettingsUpdate {
    pub repo: Option<String>,
    pub onto_bin: Option<String>,
}

#[derive(Clone, Debug, Serialize)]
pub struct PingResult {
    pub ok: bool,
    pub version: Option<String>,
    pub onto_bin: Option<String>,
    pub repo: Option<String>,
    pub source: Option<String>,
    pub resolved: Option<String>,
    pub stderr: String,
}

// Apply a partial settings update validating only the repo and onto_bin fields.
pub fn apply_update(current: &Settings, update: &SettingsUpdate) -> Result<Settings, String> {
    let mut next = current.clone();
    if let Some(repo) = &update.repo {
        let trimmed = repo.trim();
        if trimmed.is_empty() {
            next.repo = None;
        } else {
            onto::validate_repo_dir(trimmed).map_err(|error| format!("invalid repository: {error}"))?;
            next.repo = Some(trimmed.to_string());
        }
    }
    if let Some(bin) = &update.onto_bin {
        let trimmed = bin.trim();
        if trimmed.is_empty() {
            next.onto_bin = None;
        } else {
            if trimmed.chars().count() > MAX_BIN_LENGTH {
                return Err(format!("CLI path must be at most {MAX_BIN_LENGTH} characters"));
            }
            if trimmed.chars().any(|c| (c as u32) < 32 || c == '\u{7f}') {
                return Err("CLI path must not contain control characters".to_string());
            }
            next.onto_bin = Some(trimmed.to_string());
        }
    }
    Ok(next)
}

// Read the optional --repo <path> (or --repo=<path>) startup argument; other args are ignored.
pub fn parse_startup_repo(args: &[String]) -> Result<Option<String>, String> {
    let mut repo: Option<String> = None;
    let mut index = 1; // skip the executable name
    while index < args.len() {
        let arg = &args[index];
        if arg == "--repo" {
            let Some(value) = args.get(index + 1) else {
                return Err("--repo requires a path".to_string());
            };
            let trimmed = value.trim();
            if trimmed.is_empty() {
                return Err("--repo requires a non-empty path".to_string());
            }
            repo = Some(trimmed.to_string());
            index += 2;
        } else if let Some(value) = arg.strip_prefix("--repo=") {
            let trimmed = value.trim();
            if trimmed.is_empty() {
                return Err("--repo requires a non-empty path".to_string());
            }
            repo = Some(trimmed.to_string());
            index += 1;
        } else {
            index += 1;
        }
    }
    Ok(repo)
}

// Apply the startup --repo: absent leaves settings, valid persists it like a Save.
pub fn apply_startup_args(current: &Settings, args: &[String]) -> Result<Settings, String> {
    match parse_startup_repo(args)? {
        None => Ok(current.clone()),
        Some(repo) => apply_update(
            current,
            &SettingsUpdate {
                repo: Some(repo),
                onto_bin: None,
            },
        ),
    }
}

pub fn load_settings_from(path: &Path) -> Settings {
    match fs::read_to_string(path) {
        Ok(text) => serde_json::from_str::<Settings>(&text).unwrap_or_default(),
        Err(_) => Settings::default(),
    }
}

pub fn save_settings_to(path: &Path, settings: &Settings) -> Result<(), String> {
    let parent = path
        .parent()
        .ok_or_else(|| "config directory is unavailable".to_string())?;
    fs::create_dir_all(parent).map_err(|error| format!("cannot create config directory: {error}"))?;
    let text = serde_json::to_string_pretty(settings).map_err(|error| error.to_string())?;
    let body = format!("{text}\n");
    let temp = path.with_extension("json.tmp");
    fs::write(&temp, &body).map_err(|error| format!("cannot write settings: {error}"))?;
    if fs::rename(&temp, path).is_err() {
        let _ = fs::remove_file(&temp);
        fs::write(path, &body).map_err(|error| format!("cannot write settings: {error}"))?;
    }
    Ok(())
}

fn config_file(app: &tauri::AppHandle) -> Option<PathBuf> {
    app.path().app_config_dir().ok().map(|dir| dir.join(SETTINGS_FILE))
}

// The saved repository counts only while its directory still exists.
pub fn saved_repo(settings: &Settings) -> Option<String> {
    let repo = settings.repo.as_deref()?;
    let trimmed = repo.trim();
    if trimmed.is_empty() {
        return None;
    }
    if onto::validate_repo_dir(trimmed).is_err() {
        return None;
    }
    Some(trimmed.to_string())
}

fn probe_installed(settings: &Settings) -> PingResult {
    let candidates: Vec<CliSpec> = onto::resolve_candidates(settings.onto_bin.as_deref());
    let repo = saved_repo(settings);
    let cwd = repo
        .as_deref()
        .and_then(|path| onto::validate_repo_dir(path).ok());
    let mut diagnostics: Vec<String> = Vec::new();
    for candidate in &candidates {
        match onto::probe_candidate(candidate, cwd.as_deref(), onto::PROBE_TIMEOUT) {
            Ok(version) => {
                return PingResult {
                    ok: true,
                    version: Some(version),
                    onto_bin: settings.onto_bin.clone(),
                    repo: repo.clone(),
                    source: Some(candidate.source.as_str().to_string()),
                    resolved: Some(candidate.label()),
                    stderr: String::new(),
                };
            }
            Err(detail) => diagnostics.push(detail),
        }
    }
    let mut stderr = String::from("no onto CLI candidate answered --version");
    for detail in diagnostics {
        stderr.push_str("\n  tried: ");
        stderr.push_str(&detail);
    }
    PingResult {
        ok: false,
        version: None,
        onto_bin: settings.onto_bin.clone(),
        repo: repo.clone(),
        source: None,
        resolved: None,
        stderr,
    }
}

// Command 1: run one allowlisted method against the given repository.
#[tauri::command]
fn onto_call(
    method: String,
    params: Option<Value>,
    repo: String,
    app: tauri::AppHandle,
) -> CallResult {
    let path = config_file(&app);
    let settings = match &path {
        Some(file) => load_settings_from(file),
        None => Settings::default(),
    };
    let params_value = params.unwrap_or_else(|| Value::Object(Map::new()));
    let result = onto::call_cli(&method, &params_value, &repo, settings.onto_bin.as_deref());
    let trimmed = repo.trim();
    if onto::validate_repo_dir(trimmed).is_ok() && settings.repo.as_deref() != Some(trimmed) {
        if let Some(file) = &path {
            let mut updated = settings;
            updated.repo = Some(trimmed.to_string());
            let _ = save_settings_to(file, &updated);
        }
    }
    result
}

// Command 2: save (optional) repo/onto_bin and probe CLI candidates with --version.
#[tauri::command]
fn onto_ping(options: Option<SettingsUpdate>, app: tauri::AppHandle) -> PingResult {
    let path = config_file(&app);
    let mut settings = match &path {
        Some(file) => load_settings_from(file),
        None => Settings::default(),
    };
    if let Some(update) = options {
        match apply_update(&settings, &update) {
            Ok(next) => {
                settings = next;
                if let Some(file) = &path {
                    if let Err(error) = save_settings_to(file, &settings) {
                        return PingResult {
                            ok: false,
                            version: None,
                            onto_bin: settings.onto_bin,
                            repo: settings.repo,
                            source: None,
                            resolved: None,
                            stderr: format!("cannot save settings: {error}"),
                        };
                    }
                }
            }
            Err(error) => {
                return PingResult {
                    ok: false,
                    version: None,
                    onto_bin: settings.onto_bin.clone(),
                    repo: settings.repo.clone(),
                    source: None,
                    resolved: None,
                    stderr: error,
                };
            }
        }
    } else {
        // Boot: the --repo <path> argument behaves like a Save from Setup.
        let args: Vec<String> = std::env::args().collect();
        match parse_startup_repo(&args) {
            Ok(Some(repo)) => match apply_startup_args(&settings, &args) {
                Ok(next) => {
                    settings = next;
                    if let Some(file) = &path {
                        if let Err(error) = save_settings_to(file, &settings) {
                            return PingResult {
                                ok: false,
                                version: None,
                                onto_bin: settings.onto_bin,
                                repo: settings.repo,
                                source: None,
                                resolved: None,
                                stderr: format!("cannot save settings: {error}"),
                            };
                        }
                    }
                }
                Err(error) => {
                    return PingResult {
                        ok: false,
                        version: None,
                        onto_bin: settings.onto_bin.clone(),
                        repo: Some(repo),
                        source: None,
                        resolved: None,
                        stderr: error,
                    };
                }
            },
            Ok(None) => {}
            Err(error) => {
                return PingResult {
                    ok: false,
                    version: None,
                    onto_bin: settings.onto_bin.clone(),
                    repo: settings.repo.clone(),
                    source: None,
                    resolved: None,
                    stderr: error,
                };
            }
        }
    }
    probe_installed(&settings)
}

pub fn run() {
    tauri::Builder::default()
        .invoke_handler(tauri::generate_handler![onto_call, onto_ping])
        .run(tauri::generate_context!())
        .expect("error while running the ontopunk desktop app");
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::sync::atomic::{AtomicUsize, Ordering};

    static TEMP_COUNTER: AtomicUsize = AtomicUsize::new(0);

    fn temp_root(name: &str) -> PathBuf {
        let serial = TEMP_COUNTER.fetch_add(1, Ordering::SeqCst);
        let dir = std::env::temp_dir().join(format!(
            "ontopunk-lib-{}-{}-{}",
            name,
            std::process::id(),
            serial
        ));
        let _ = fs::remove_dir_all(&dir);
        fs::create_dir_all(&dir).expect("create temp root");
        dir
    }

    #[test]
    fn update_accepts_existing_directory_and_trims() {
        let root = temp_root("repo-ok");
        let repo = root.to_string_lossy().into_owned();
        let current = Settings::default();
        let update = SettingsUpdate {
            repo: Some(format!("  {repo}  ")),
            onto_bin: Some("  /opt/onto  ".to_string()),
        };
        let next = apply_update(&current, &update).expect("valid update");
        assert_eq!(next.repo.as_deref(), Some(repo.as_str()));
        assert_eq!(next.onto_bin.as_deref(), Some("/opt/onto"));
        let _ = fs::remove_dir_all(&root);
    }

    #[test]
    fn update_rejects_missing_or_file_repo() {
        let root = temp_root("repo-bad");
        let file = root.join("file.txt");
        fs::write(&file, "x").expect("write file");
        let current = Settings::default();
        let missing = SettingsUpdate {
            repo: Some(root.join("missing").to_string_lossy().into_owned()),
            onto_bin: None,
        };
        assert!(apply_update(&current, &missing).is_err());
        let not_dir = SettingsUpdate {
            repo: Some(file.to_string_lossy().into_owned()),
            onto_bin: None,
        };
        assert!(apply_update(&current, &not_dir).is_err());
        let _ = fs::remove_dir_all(&root);
    }

    #[test]
    fn update_clears_empty_values_and_rejects_control_chars() {
        let current = Settings {
            repo: Some("somewhere".to_string()),
            onto_bin: Some("onto".to_string()),
        };
        let cleared = apply_update(
            &current,
            &SettingsUpdate {
                repo: Some("   ".to_string()),
                onto_bin: Some(String::new()),
            },
        )
        .expect("clear values");
        assert_eq!(cleared, Settings::default());
        let bad_bin = apply_update(
            &current,
            &SettingsUpdate {
                repo: None,
                onto_bin: Some("onto\n--evil".to_string()),
            },
        );
        assert!(bad_bin.is_err());
    }

    #[test]
    fn saved_repo_accepts_existing_dir_only() {
        let root = temp_root("saved-repo");
        let valid = root.to_string_lossy().into_owned();
        let saved = Settings {
            repo: Some(format!("  {valid}  ")),
            onto_bin: None,
        };
        assert_eq!(saved_repo(&saved).as_deref(), Some(valid.as_str()));
        assert_eq!(saved_repo(&Settings::default()), None);
        assert_eq!(
            saved_repo(&Settings {
                repo: Some("   ".to_string()),
                onto_bin: None,
            }),
            None
        );
        let missing = root.join("missing").to_string_lossy().into_owned();
        assert_eq!(
            saved_repo(&Settings {
                repo: Some(missing),
                onto_bin: None,
            }),
            None
        );
        let file = root.join("file.txt");
        fs::write(&file, "x").expect("write file");
        assert_eq!(
            saved_repo(&Settings {
                repo: Some(file.to_string_lossy().into_owned()),
                onto_bin: None,
            }),
            None
        );
        let _ = fs::remove_dir_all(&root);
    }

    #[test]
    fn settings_round_trip_only_repo_and_onto_bin() {
        let root = temp_root("settings");
        let path = root.join("settings.json");
        let settings = Settings {
            repo: Some("repo-path".to_string()),
            onto_bin: Some("onto-path".to_string()),
        };
        save_settings_to(&path, &settings).expect("save settings");
        let text = fs::read_to_string(&path).expect("read settings");
        let parsed: Value = serde_json::from_str(&text).expect("json settings");
        let mut keys: Vec<&str> = parsed
            .as_object()
            .expect("object")
            .keys()
            .map(String::as_str)
            .collect();
        keys.sort_unstable();
        assert_eq!(keys, vec!["onto_bin", "repo"]);
        assert_eq!(load_settings_from(&path), settings);
        fs::write(&path, "not json").expect("corrupt settings");
        assert_eq!(load_settings_from(&path), Settings::default());
        let _ = fs::remove_dir_all(&root);
    }

    fn args(items: &[&str]) -> Vec<String> {
        items.iter().map(|item| item.to_string()).collect()
    }

    #[test]
    fn startup_repo_parses_both_forms() {
        assert_eq!(parse_startup_repo(&args(&[])), Ok(None));
        assert_eq!(parse_startup_repo(&args(&["ontopunk-desktop.exe"])), Ok(None));
        assert_eq!(
            parse_startup_repo(&args(&["app.exe", "--repo", "/srv/repo"])),
            Ok(Some("/srv/repo".to_string()))
        );
        assert_eq!(
            parse_startup_repo(&args(&["app.exe", "--repo=/srv/repo"])),
            Ok(Some("/srv/repo".to_string()))
        );
        assert_eq!(
            parse_startup_repo(&args(&["app.exe", "--repo", "  /srv/repo  "])),
            Ok(Some("/srv/repo".to_string()))
        );
        assert_eq!(
            parse_startup_repo(&args(&["app.exe", "--other", "x", "--repo", "/a", "--repo=/b"])),
            Ok(Some("/b".to_string()))
        );
    }

    #[test]
    fn startup_repo_rejects_missing_or_empty_path() {
        assert!(parse_startup_repo(&args(&["app.exe", "--repo"]))
            .unwrap_err()
            .contains("--repo requires a path"));
        assert!(parse_startup_repo(&args(&["app.exe", "--repo", "   "]))
            .unwrap_err()
            .contains("non-empty path"));
        assert!(parse_startup_repo(&args(&["app.exe", "--repo="]))
            .unwrap_err()
            .contains("non-empty path"));
    }

    #[test]
    fn startup_repo_valid_persists_like_a_save() {
        let root = temp_root("startup-ok");
        let repo = root.to_string_lossy().into_owned();
        let current = Settings {
            repo: Some("previous-repo".to_string()),
            onto_bin: Some("onto".to_string()),
        };
        let applied = apply_startup_args(&current, &args(&["app.exe", "--repo", &repo]))
            .expect("valid startup repo");
        assert_eq!(applied.repo.as_deref(), Some(repo.as_str()));
        assert_eq!(applied.onto_bin.as_deref(), Some("onto"));
        assert_eq!(
            apply_startup_args(&current, &args(&["app.exe"])).expect("no repo arg"),
            current
        );
        let _ = fs::remove_dir_all(&root);
    }

    #[test]
    fn startup_repo_invalid_reports_error_and_keeps_settings() {
        let root = temp_root("startup-bad");
        let missing = root.join("missing").to_string_lossy().into_owned();
        let current = Settings {
            repo: Some("previous-repo".to_string()),
            onto_bin: Some("onto".to_string()),
        };
        let error = apply_startup_args(&current, &args(&["app.exe", "--repo", &missing]))
            .expect_err("missing directory must be rejected");
        assert!(error.contains("invalid repository"), "error: {error}");
        assert!(error.contains("does not exist"), "error: {error}");
        let parse_error = apply_startup_args(&current, &args(&["app.exe", "--repo"]))
            .expect_err("missing value must be rejected");
        assert!(parse_error.contains("--repo requires a path"));
        let _ = fs::remove_dir_all(&root);
    }
}
