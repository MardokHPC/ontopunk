//! Allowlisted bridge to the installed onto CLI: fixed argv templates, validated fields, no shell.
//!
//! Every method maps to a fixed argument list; scalar fields are validated before spawning.
//! stdout must be one JSON object whose schema matches the expected envelope. The child runs
//! with cwd = repository root and is killed after the timeout by polling try_wait (std only).

use std::env;
use std::io::{Read, Write};
use std::path::{Path, PathBuf};
use std::process::{Command, Stdio};
use std::sync::mpsc;
use std::thread;
use std::time::{Duration, Instant};

use serde::Serialize;
use serde_json::{Map, Value};

pub const CALL_TIMEOUT: Duration = Duration::from_secs(60);
pub const PROBE_TIMEOUT: Duration = Duration::from_secs(10);
pub const ERROR_SCHEMA: &str = "ontopunk.error/1";
pub const MAX_ANCHOR_LENGTH: usize = 300;
pub const MAX_OWNER_LENGTH: usize = 80;
pub const MAX_TITLE_LENGTH: usize = 200;
pub const MAX_TASK_LENGTH: usize = 2000;
pub const MAX_QUERY_LENGTH: usize = 500;
pub const MAX_REVISE_TEXT_LENGTH: usize = 1000;
pub const MAX_CHARS_LIMIT: u64 = 1_000_000;
pub const SEARCH_LIMIT_MAX: u64 = 200;

// Result returned to the webview: {ok, exit_code, schema, payload, stderr}.
#[derive(Clone, Debug, PartialEq, Serialize)]
pub struct CallResult {
    pub ok: bool,
    pub exit_code: Option<i32>,
    pub schema: Option<String>,
    pub payload: Option<Value>,
    pub stderr: String,
}

impl CallResult {
    pub fn failure(message: impl Into<String>) -> CallResult {
        CallResult {
            ok: false,
            exit_code: None,
            schema: None,
            payload: None,
            stderr: message.into(),
        }
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Method {
    Review,
    Inbox,
    Page,
    Candidates,
    Graph,
    Domains,
    Domain,
    BriefPreview,
    Search,
    Check,
    CertifyCandidate,
    CertifyPage,
    DemotePage,
    Revise,
    Discard,
    Feedback,
    BriefMarkUsed,
    Init,
    Learn,
    Repos,
    KnowledgeState,
    KnowledgeInbox,
    KnowledgeGraph,
    KnowledgeKeys,
    KnowledgeDoubt,
    KnowledgeResolve,
}

impl Method {
    pub fn parse(name: &str) -> Result<Method, String> {
        match name {
            "review" => Ok(Method::Review),
            "inbox" => Ok(Method::Inbox),
            "page" => Ok(Method::Page),
            "candidates" => Ok(Method::Candidates),
            "graph" => Ok(Method::Graph),
            "domains" => Ok(Method::Domains),
            "domain" => Ok(Method::Domain),
            "brief_preview" => Ok(Method::BriefPreview),
            "search" => Ok(Method::Search),
            "check" => Ok(Method::Check),
            "certify_candidate" => Ok(Method::CertifyCandidate),
            "certify_page" => Ok(Method::CertifyPage),
            "demote_page" => Ok(Method::DemotePage),
            "revise" => Ok(Method::Revise),
            "discard" => Ok(Method::Discard),
            "feedback" => Ok(Method::Feedback),
            "brief_mark_used" => Ok(Method::BriefMarkUsed),
            "init" => Ok(Method::Init),
            "learn" => Ok(Method::Learn),
            "repos" => Ok(Method::Repos),
            "knowledge_state" => Ok(Method::KnowledgeState),
            "knowledge_inbox" => Ok(Method::KnowledgeInbox),
            "knowledge_graph" => Ok(Method::KnowledgeGraph),
            "knowledge_keys" => Ok(Method::KnowledgeKeys),
            "knowledge_doubt" => Ok(Method::KnowledgeDoubt),
            "knowledge_resolve" => Ok(Method::KnowledgeResolve),
            other => Err(format!("unknown method: {other}")),
        }
    }

    pub fn name(self) -> &'static str {
        match self {
            Method::Review => "review",
            Method::Inbox => "inbox",
            Method::Page => "page",
            Method::Candidates => "candidates",
            Method::Graph => "graph",
            Method::Domains => "domains",
            Method::Domain => "domain",
            Method::BriefPreview => "brief_preview",
            Method::Search => "search",
            Method::Check => "check",
            Method::CertifyCandidate => "certify_candidate",
            Method::CertifyPage => "certify_page",
            Method::DemotePage => "demote_page",
            Method::Revise => "revise",
            Method::Discard => "discard",
            Method::Feedback => "feedback",
            Method::BriefMarkUsed => "brief_mark_used",
            Method::Init => "init",
            Method::Learn => "learn",
            Method::Repos => "repos",
            Method::KnowledgeState => "knowledge_state",
            Method::KnowledgeInbox => "knowledge_inbox",
            Method::KnowledgeGraph => "knowledge_graph",
            Method::KnowledgeKeys => "knowledge_keys",
            Method::KnowledgeDoubt => "knowledge_doubt",
            Method::KnowledgeResolve => "knowledge_resolve",
        }
    }

    pub fn expected_schema(self) -> &'static str {
        match self {
            Method::Review => "ontopunk.review/1",
            Method::Inbox => "ontopunk.inbox/1",
            Method::Page => "ontopunk.page/1",
            Method::Candidates => "ontopunk.candidates/1",
            Method::Graph => "ontopunk.graph/1",
            Method::Domains => "ontopunk.domains/1",
            Method::Domain => "ontopunk.domain/1",
            Method::BriefPreview | Method::BriefMarkUsed => "ontopunk.brief/1",
            Method::Search => "ontopunk.search/1",
            Method::Check => "ontopunk.check/2",
            Method::CertifyCandidate | Method::CertifyPage | Method::DemotePage => "ontopunk.certify/1",
            Method::Revise => "ontopunk.revise/1",
            Method::Discard => "ontopunk.discard/1",
            Method::Feedback => "ontopunk.feedback/1",
            Method::Init => "ontopunk.init/1",
            Method::Learn => "ontopunk.learn/1",
            Method::Repos => "ontopunk.repos/1",
            Method::KnowledgeState => "ontopunk.knowledge_state/1",
            Method::KnowledgeInbox => "ontopunk.knowledge_inbox/1",
            Method::KnowledgeGraph => "ontopunk.knowledge_graph/1",
            Method::KnowledgeKeys => "ontopunk.knowledge_keys/1",
            Method::KnowledgeDoubt | Method::KnowledgeResolve => "ontopunk.knowledge_event/1",
        }
    }

    pub fn is_write(self) -> bool {
        matches!(
            self,
            Method::CertifyCandidate
                | Method::CertifyPage
                | Method::DemotePage
                | Method::Revise
                | Method::Discard
                | Method::Feedback
                | Method::BriefMarkUsed
                | Method::Init
                | Method::Learn
                | Method::KnowledgeDoubt
                | Method::KnowledgeResolve
        )
    }

    pub fn needs_repo(self) -> bool {
        !matches!(self, Method::Repos | Method::KnowledgeKeys)
    }
}

// ---- Field validation ----

fn has_control(value: &str) -> bool {
    value.chars().any(|c| (c as u32) < 32 || c == '\u{7f}')
}

fn is_valid_name(value: &str) -> bool {
    let mut chars = value.chars();
    match chars.next() {
        Some(first) if first.is_ascii_lowercase() || first.is_ascii_digit() => {}
        _ => return false,
    }
    chars.all(|c| c.is_ascii_lowercase() || c.is_ascii_digit() || c == '-')
}

fn require_name(value: &str, field: &str) -> Result<String, String> {
    let trimmed = value.trim();
    if !is_valid_name(trimmed) {
        return Err(format!("invalid {field}: {value}"));
    }
    Ok(trimmed.to_string())
}

fn require_page_id(value: &str, field: &str) -> Result<String, String> {
    let trimmed = value.trim();
    let parts: Vec<&str> = trimmed.split('/').collect();
    if parts.len() != 2 || !is_valid_name(parts[0]) || !is_valid_name(parts[1]) {
        return Err(format!("invalid {field}: {value}"));
    }
    Ok(trimmed.to_string())
}

fn require_target(value: &str, field: &str) -> Result<String, String> {
    let trimmed = value.trim();
    if is_valid_name(trimmed) {
        return Ok(trimmed.to_string());
    }
    require_page_id(trimmed, field)
}

fn require_owner(value: &str) -> Result<String, String> {
    let trimmed = value.trim();
    if trimmed.is_empty() || trimmed.chars().count() > MAX_OWNER_LENGTH {
        return Err(format!("owner must be 1..{MAX_OWNER_LENGTH} characters"));
    }
    let mut chars = trimmed.chars();
    match chars.next() {
        Some(first) if first.is_ascii_alphanumeric() => {}
        _ => return Err("owner must be a safe role token".to_string()),
    }
    for c in chars {
        if !(c.is_ascii_alphanumeric() || matches!(c, ' ' | '.' | '_' | '@' | '+' | '/' | '-')) {
            return Err("owner must be a safe role token".to_string());
        }
    }
    Ok(trimmed.to_string())
}

fn require_title(value: &str) -> Result<String, String> {
    let trimmed = value.trim();
    if trimmed.is_empty() || trimmed.chars().count() > MAX_TITLE_LENGTH || has_control(trimmed) {
        return Err(format!("title must be 1..{MAX_TITLE_LENGTH} single-line characters"));
    }
    if trimmed.starts_with('-') {
        return Err("title must not start with '-'".to_string());
    }
    Ok(trimmed.to_string())
}

fn require_text(value: &str, field: &str, max: usize) -> Result<String, String> {
    let trimmed = value.trim();
    if trimmed.is_empty() {
        return Err(format!("{field} must not be empty"));
    }
    if trimmed.chars().count() > max {
        return Err(format!("{field} must be at most {max} characters"));
    }
    if has_control(trimmed) {
        return Err(format!("{field} must not contain control characters"));
    }
    if trimmed.starts_with('-') {
        return Err(format!("{field} must not start with '-'"));
    }
    Ok(trimmed.to_string())
}

fn is_identifier_part(part: &str) -> bool {
    let mut chars = part.chars();
    match chars.next() {
        Some(first) if first.is_ascii_alphabetic() || first == '_' => {}
        _ => return false,
    }
    chars.all(|c| c.is_ascii_alphanumeric() || c == '_')
}

fn is_kp_segment(value: &str) -> bool {
    let mut chars = value.chars();
    match chars.next() {
        Some(first) if first.is_ascii_lowercase() => {}
        _ => return false,
    }
    chars.all(|c| c.is_ascii_lowercase() || c.is_ascii_digit() || c == '-')
}

fn require_kp_id(value: &str, field: &str) -> Result<String, String> {
    let trimmed = value.trim();
    let parts: Vec<&str> = trimmed.split(':').collect();
    if parts.len() != 4
        || parts[0] != "kp"
        || !parts[1..].iter().all(|part| is_kp_segment(part))
    {
        return Err(format!("invalid {field}: {value}"));
    }
    Ok(trimmed.to_string())
}

fn require_handle(value: &str, field: &str) -> Result<String, String> {
    let trimmed = value.trim();
    let rest = match trimmed.strip_prefix("sha256:") {
        Some(rest) => rest,
        None => return Err(format!("invalid {field}: {value}")),
    };
    if rest.len() != 64
        || !rest
            .chars()
            .all(|c| c.is_ascii_hexdigit() && !c.is_ascii_uppercase())
    {
        return Err(format!("invalid {field}: {value}"));
    }
    Ok(trimmed.to_string())
}

fn require_body(value: &str) -> Result<String, String> {
    if value.trim().is_empty() {
        return Err("body must not be empty".to_string());
    }
    if value.contains('\u{0}') {
        return Err("body must not contain control characters".to_string());
    }
    Ok(value.to_string())
}

fn require_anchor(value: &str) -> Result<String, String> {
    let trimmed = value.trim();
    if trimmed.is_empty() || trimmed.chars().count() > MAX_ANCHOR_LENGTH {
        return Err(format!("invalid anchor: {value}"));
    }
    if trimmed.contains(',') || has_control(trimmed) {
        return Err(format!("invalid anchor: {value}"));
    }
    let parts: Vec<&str> = trimmed.split('#').collect();
    if parts.len() > 2 {
        return Err(format!("invalid anchor: {value}"));
    }
    let path = parts[0];
    if path.is_empty() || path.starts_with('/') || path.contains('\\') || path.contains(':') {
        return Err(format!("invalid anchor: {value}"));
    }
    for segment in path.split('/') {
        if segment.is_empty() || segment == "." || segment == ".." {
            return Err(format!("invalid anchor: {value}"));
        }
        let mut chars = segment.chars();
        match chars.next() {
            Some(first) if first.is_ascii_alphanumeric() || matches!(first, '.' | '_' | '+' | '@') => {}
            _ => return Err(format!("invalid anchor: {value}")),
        }
        if !chars.all(|c| {
            c.is_ascii_alphanumeric() || matches!(c, '.' | '_' | '+' | '@' | '-')
        }) {
            return Err(format!("invalid anchor: {value}"));
        }
    }
    if parts.len() == 2 {
        let symbol = parts[1];
        if symbol.is_empty() {
            return Err(format!("invalid anchor: {value}"));
        }
        let names: Vec<&str> = symbol.split('.').collect();
        if names.len() > 2 || !names.iter().all(|part| is_identifier_part(part)) {
            return Err(format!("invalid anchor: {value}"));
        }
    }
    Ok(trimmed.to_string())
}

fn expect_keys(params: &Map<String, Value>, allowed: &[&str]) -> Result<(), String> {
    for key in params.keys() {
        if !allowed.contains(&key.as_str()) {
            return Err(format!("unknown parameter: {key}"));
        }
    }
    Ok(())
}

fn opt_string(params: &Map<String, Value>, key: &str) -> Result<Option<String>, String> {
    match params.get(key) {
        None | Some(Value::Null) => Ok(None),
        Some(Value::String(text)) => Ok(Some(text.clone())),
        Some(_) => Err(format!("parameter {key} must be a string")),
    }
}

fn req_string(params: &Map<String, Value>, key: &str) -> Result<String, String> {
    match opt_string(params, key)? {
        Some(text) => Ok(text),
        None => Err(format!("missing parameter: {key}")),
    }
}

fn opt_bool(params: &Map<String, Value>, key: &str) -> Result<Option<bool>, String> {
    match params.get(key) {
        None | Some(Value::Null) => Ok(None),
        Some(Value::Bool(value)) => Ok(Some(*value)),
        Some(_) => Err(format!("parameter {key} must be a boolean")),
    }
}

fn opt_int(params: &Map<String, Value>, key: &str) -> Result<Option<i64>, String> {
    match params.get(key) {
        None | Some(Value::Null) => Ok(None),
        Some(Value::Number(number)) => match number.as_i64() {
            Some(value) => Ok(Some(value)),
            None => Err(format!("parameter {key} must be an integer")),
        },
        Some(_) => Err(format!("parameter {key} must be an integer")),
    }
}

fn opt_name(params: &Map<String, Value>, key: &str) -> Result<Option<String>, String> {
    match opt_string(params, key)? {
        Some(text) => Ok(Some(require_name(&text, key)?)),
        None => Ok(None),
    }
}

fn opt_string_list(params: &Map<String, Value>, key: &str) -> Result<Option<Vec<String>>, String> {
    match params.get(key) {
        None | Some(Value::Null) => Ok(None),
        Some(Value::Array(items)) => {
            let mut result = Vec::with_capacity(items.len());
            for item in items {
                match item {
                    Value::String(text) => result.push(text.clone()),
                    _ => return Err(format!("parameter {key} must be a list of strings")),
                }
            }
            Ok(Some(result))
        }
        Some(_) => Err(format!("parameter {key} must be a list of strings")),
    }
}

// ---- Allowlist: method -> fixed argv ----

pub fn build_argv(method: Method, params: &Map<String, Value>) -> Result<Vec<String>, String> {
    let mut argv: Vec<String> = Vec::new();
    match method {
        Method::Review => {
            expect_keys(params, &[])?;
            argv.extend(["review", "--json"].map(String::from));
        }
        Method::Inbox => {
            expect_keys(params, &[])?;
            argv.extend(["inbox", "--json"].map(String::from));
        }
        Method::Init => {
            expect_keys(params, &["domain"])?;
            let domain = opt_name(params, "domain")?;
            argv.push("init".to_string());
            if let Some(name) = domain {
                argv.extend(["--domain".to_string(), name]);
            }
            argv.push("--json".to_string());
        }
        Method::Learn => {
            expect_keys(params, &["history"])?;
            let history = match opt_int(params, "history")? {
                Some(value) => {
                    if value < 1 {
                        return Err("history must be a positive integer".to_string());
                    }
                    Some(value)
                }
                None => None,
            };
            argv.push("learn".to_string());
            if let Some(value) = history {
                argv.extend(["--history".to_string(), value.to_string()]);
            }
            argv.push("--json".to_string());
        }
        Method::Page => {
            expect_keys(params, &["page_id"])?;
            let page_id = require_page_id(&req_string(params, "page_id")?, "page_id")?;
            argv.extend(["page".to_string(), page_id, "--json".to_string()]);
        }
        Method::Candidates => {
            expect_keys(params, &["status"])?;
            let status = opt_string(params, "status")?;
            if let Some(value) = &status {
                if !matches!(value.as_str(), "pending" | "promoted" | "dismissed") {
                    return Err(format!("invalid candidate status: {value}"));
                }
            }
            argv.push("candidates".to_string());
            if let Some(value) = status {
                argv.extend(["--status".to_string(), value]);
            }
            argv.push("--json".to_string());
        }
        Method::Graph => {
            expect_keys(params, &["domain"])?;
            let domain = opt_name(params, "domain")?;
            argv.push("graph".to_string());
            if let Some(name) = domain {
                argv.extend(["--domain".to_string(), name]);
            }
            argv.push("--json".to_string());
        }
        Method::Domains => {
            expect_keys(params, &[])?;
            argv.extend(["domain", "--json"].map(String::from));
        }
        Method::Domain => {
            expect_keys(params, &["name"])?;
            let name = require_name(&req_string(params, "name")?, "name")?;
            argv.extend(["domain".to_string(), "show".to_string(), name, "--json".to_string()]);
        }
        Method::BriefPreview | Method::BriefMarkUsed => {
            expect_keys(params, &["task", "domain", "max_chars"])?;
            let task = match opt_string(params, "task")? {
                Some(text) if !text.trim().is_empty() => {
                    Some(require_text(&text, "task", MAX_TASK_LENGTH)?)
                }
                _ => None,
            };
            let domain = opt_name(params, "domain")?;
            let max_chars = match opt_int(params, "max_chars")? {
                Some(value) => {
                    if !(1..=(MAX_CHARS_LIMIT as i64)).contains(&value) {
                        return Err("max_chars must be a positive integer".to_string());
                    }
                    Some(value)
                }
                None => None,
            };
            argv.push("brief".to_string());
            if let Some(text) = task {
                argv.extend(["--task".to_string(), text]);
            }
            if let Some(name) = domain {
                argv.extend(["--domain".to_string(), name]);
            }
            if let Some(value) = max_chars {
                argv.extend(["--max-chars".to_string(), value.to_string()]);
            }
            if method == Method::BriefPreview {
                argv.push("--no-usage".to_string());
            }
            argv.push("--json".to_string());
        }
        Method::Search => {
            expect_keys(params, &["query", "domain", "status", "kind", "limit"])?;
            let query = require_text(&req_string(params, "query")?, "query", MAX_QUERY_LENGTH)?;
            let domain = opt_name(params, "domain")?;
            let status = opt_string(params, "status")?;
            if let Some(value) = &status {
                if !matches!(value.as_str(), "certified" | "draft" | "pending") {
                    return Err(format!("invalid status filter: {value}"));
                }
            }
            let kind = opt_string(params, "kind")?;
            if let Some(value) = &kind {
                if !matches!(value.as_str(), "page" | "candidate") {
                    return Err(format!("invalid kind filter: {value}"));
                }
            }
            let limit = match opt_int(params, "limit")? {
                Some(value) => {
                    if !(1..=(SEARCH_LIMIT_MAX as i64)).contains(&value) {
                        return Err("limit must be a positive integer".to_string());
                    }
                    Some(value)
                }
                None => None,
            };
            argv.extend(["search".to_string(), query]);
            if let Some(name) = domain {
                argv.extend(["--domain".to_string(), name]);
            }
            if let Some(value) = status {
                argv.extend(["--status".to_string(), value]);
            }
            if let Some(value) = kind {
                argv.extend(["--kind".to_string(), value]);
            }
            if let Some(value) = limit {
                argv.extend(["--limit".to_string(), value.to_string()]);
            }
            argv.push("--json".to_string());
        }
        Method::Check => {
            expect_keys(params, &[])?;
            argv.extend(["check", "--json"].map(String::from));
        }
        Method::Repos => {
            expect_keys(params, &[])?;
            argv.extend(["repos", "--json"].map(String::from));
        }
        Method::KnowledgeState => {
            expect_keys(params, &[])?;
            argv.extend(
                ["knowledge", "state", "--json"].map(String::from),
            );
        }
        Method::KnowledgeInbox => {
            expect_keys(params, &[])?;
            argv.extend(
                ["knowledge", "inbox", "--json"].map(String::from),
            );
        }
        Method::KnowledgeGraph => {
            expect_keys(params, &[])?;
            argv.extend(
                ["knowledge", "graph", "--json"].map(String::from),
            );
        }
        Method::KnowledgeKeys => {
            expect_keys(params, &[])?;
            argv.extend(
                ["knowledge", "keys", "--json"].map(String::from),
            );
        }
        Method::KnowledgeDoubt => {
            expect_keys(params, &["target", "actor", "reason", "proof"])?;
            let target = require_kp_id(&req_string(params, "target")?, "target")?;
            let actor = require_handle(&req_string(params, "actor")?, "actor")?;
            let reason = match opt_string(params, "reason")? {
                Some(text) => Some(require_text(&text, "reason", MAX_TASK_LENGTH)?),
                None => None,
            };
            let proof = match opt_string(params, "proof")? {
                Some(handle) => Some(require_handle(&handle, "proof")?),
                None => None,
            };
            argv.extend(["knowledge".to_string(), "doubt".to_string(), target]);
            argv.extend(["--actor".to_string(), actor]);
            if let Some(text) = reason {
                argv.extend(["--reason".to_string(), text]);
            }
            if let Some(handle) = proof {
                argv.extend(["--proof".to_string(), handle]);
            }
            argv.push("--json".to_string());
        }
        Method::KnowledgeResolve => {
            expect_keys(
                params,
                &["doubt_id", "actor", "outcome", "basis", "evidence", "note"],
            )?;
            let doubt_id = require_handle(&req_string(params, "doubt_id")?, "doubt_id")?;
            let actor = require_handle(&req_string(params, "actor")?, "actor")?;
            let outcome = req_string(params, "outcome")?;
            if !matches!(outcome.as_str(), "withdrawn" | "cleared" | "refuted") {
                return Err(format!("invalid resolution outcome: {outcome}"));
            }
            let basis = req_string(params, "basis")?;
            if !matches!(basis.as_str(), "withdrawal" | "decision" | "evidence") {
                return Err(format!("invalid resolution basis: {basis}"));
            }
            let evidence = match opt_string(params, "evidence")? {
                Some(handle) => Some(require_handle(&handle, "evidence")?),
                None => None,
            };
            let note = match opt_string(params, "note")? {
                Some(text) => Some(require_text(&text, "note", MAX_TASK_LENGTH)?),
                None => None,
            };
            argv.extend(["knowledge".to_string(), "resolve".to_string(), doubt_id]);
            argv.extend(["--actor".to_string(), actor]);
            argv.extend(["--outcome".to_string(), outcome]);
            argv.extend(["--basis".to_string(), basis]);
            if let Some(handle) = evidence {
                argv.extend(["--evidence".to_string(), handle]);
            }
            if let Some(text) = note {
                argv.extend(["--note".to_string(), text]);
            }
            argv.push("--json".to_string());
        }
        Method::Revise => {
            expect_keys(
                params,
                &[
                    "target", "owner", "domain", "page", "title", "anchors", "text", "body", "draft",
                ],
            )?;
            let target = require_target(&req_string(params, "target")?, "target")?;
            let owner = match opt_string(params, "owner")? {
                Some(text) => Some(require_owner(&text)?),
                None => None,
            };
            let domain = opt_name(params, "domain")?;
            let page = match opt_string(params, "page")? {
                Some(slug) => Some(require_name(&slug, "page")?),
                None => None,
            };
            let title = match opt_string(params, "title")? {
                Some(text) => Some(require_title(&text)?),
                None => None,
            };
            let anchors = match opt_string_list(params, "anchors")? {
                Some(items) => {
                    let mut validated = Vec::with_capacity(items.len());
                    for item in items {
                        validated.push(require_anchor(&item)?);
                    }
                    if validated.is_empty() {
                        None
                    } else {
                        Some(validated.join(","))
                    }
                }
                None => None,
            };
            let text = match opt_string(params, "text")? {
                Some(value) => Some(require_text(&value, "text", MAX_REVISE_TEXT_LENGTH)?),
                None => None,
            };
            let body = match opt_string(params, "body")? {
                Some(value) => Some(require_body(&value)?),
                None => None,
            };
            if text.is_some() && body.is_some() {
                return Err("text and body are mutually exclusive".to_string());
            }
            let draft = opt_bool(params, "draft")?.unwrap_or(false);
            argv.extend(["revise".to_string(), target]);
            if let Some(role) = owner {
                argv.extend(["--owner".to_string(), role]);
            }
            if let Some(name) = domain {
                argv.extend(["--domain".to_string(), name]);
            }
            if let Some(slug) = page {
                argv.extend(["--page".to_string(), slug]);
            }
            if let Some(value) = title {
                argv.extend(["--title".to_string(), value]);
            }
            if let Some(list) = anchors {
                argv.extend(["--anchors".to_string(), list]);
            }
            if let Some(value) = text {
                argv.extend(["--text".to_string(), value]);
            }
            if body.is_some() {
                argv.extend(["--body-file".to_string(), "-".to_string()]);
            }
            if draft {
                argv.push("--draft".to_string());
            }
            argv.push("--json".to_string());
        }
        Method::CertifyCandidate => {
            expect_keys(
                params,
                &["candidate_id", "owner", "domain", "page", "title", "anchors", "draft"],
            )?;
            let candidate_id = require_name(&req_string(params, "candidate_id")?, "candidate_id")?;
            let owner = require_owner(&req_string(params, "owner")?)?;
            let domain = opt_name(params, "domain")?;
            let page = match opt_string(params, "page")? {
                Some(slug) => Some(require_name(&slug, "page")?),
                None => None,
            };
            let title = match opt_string(params, "title")? {
                Some(text) => Some(require_title(&text)?),
                None => None,
            };
            let anchors = match opt_string_list(params, "anchors")? {
                Some(items) => {
                    let mut validated = Vec::with_capacity(items.len());
                    for item in items {
                        validated.push(require_anchor(&item)?);
                    }
                    if validated.is_empty() {
                        None
                    } else {
                        Some(validated.join(","))
                    }
                }
                None => None,
            };
            let draft = opt_bool(params, "draft")?.unwrap_or(false);
            argv.extend(["certify".to_string(), candidate_id, "--owner".to_string(), owner]);
            if let Some(name) = domain {
                argv.extend(["--domain".to_string(), name]);
            }
            if let Some(slug) = page {
                argv.extend(["--page".to_string(), slug]);
            }
            if let Some(text) = title {
                argv.extend(["--title".to_string(), text]);
            }
            if let Some(list) = anchors {
                argv.extend(["--anchors".to_string(), list]);
            }
            if draft {
                argv.push("--draft".to_string());
            }
            argv.push("--json".to_string());
        }
        Method::CertifyPage => {
            expect_keys(params, &["page_id", "owner"])?;
            let page_id = require_page_id(&req_string(params, "page_id")?, "page_id")?;
            let owner = match opt_string(params, "owner")? {
                Some(text) => Some(require_owner(&text)?),
                None => None,
            };
            argv.extend(["certify".to_string(), page_id]);
            if let Some(role) = owner {
                argv.extend(["--owner".to_string(), role]);
            }
            argv.push("--json".to_string());
        }
        Method::DemotePage => {
            expect_keys(params, &["page_id"])?;
            let page_id = require_page_id(&req_string(params, "page_id")?, "page_id")?;
            argv.extend([
                "certify".to_string(),
                page_id,
                "--draft".to_string(),
                "--json".to_string(),
            ]);
        }
        Method::Discard => {
            expect_keys(params, &["candidate_id"])?;
            let candidate_id = require_name(&req_string(params, "candidate_id")?, "candidate_id")?;
            argv.extend(["discard".to_string(), candidate_id, "--json".to_string()]);
        }
        Method::Feedback => {
            expect_keys(params, &["target", "kind"])?;
            let target = require_target(&req_string(params, "target")?, "target")?;
            let kind = req_string(params, "kind")?;
            if !matches!(kind.as_str(), "helpful" | "unhelpful") {
                return Err(format!("invalid feedback kind: {kind}"));
            }
            argv.extend(["feedback".to_string(), target, kind, "--json".to_string()]);
        }
    }
    Ok(argv)
}

// Stdin payload for methods that transport a body without a repository temp file.
pub fn build_stdin(method: Method, params: &Map<String, Value>) -> Result<Option<String>, String> {
    match method {
        Method::Revise => match opt_string(params, "body")? {
            Some(value) => Ok(Some(require_body(&value)?)),
            None => Ok(None),
        },
        _ => Ok(None),
    }
}

// ---- Process execution (std only) ----

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum CliSource {
    Setting,
    Env,
    Path,
    Python,
}

impl CliSource {
    pub fn as_str(self) -> &'static str {
        match self {
            CliSource::Setting => "setting",
            CliSource::Env => "env",
            CliSource::Path => "path",
            CliSource::Python => "python",
        }
    }
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct CliSpec {
    pub program: String,
    pub args: Vec<String>,
    pub source: CliSource,
}

impl CliSpec {
    pub fn label(&self) -> String {
        if self.args.is_empty() {
            self.program.clone()
        } else {
            format!("{} {}", self.program, self.args.join(" "))
        }
    }
}

pub fn bin_candidates(bin: &str, source: CliSource) -> Vec<CliSpec> {
    let trimmed = bin.trim();
    if trimmed.to_ascii_lowercase().ends_with(".py") {
        // A .py script is run with the Python interpreter (useful for wrappers and tests).
        vec![
            CliSpec {
                program: "python".to_string(),
                args: vec![trimmed.to_string()],
                source,
            },
            CliSpec {
                program: "python3".to_string(),
                args: vec![trimmed.to_string()],
                source,
            },
        ]
    } else {
        vec![CliSpec {
            program: trimmed.to_string(),
            args: Vec::new(),
            source,
        }]
    }
}

// Resolution order: onto_bin setting, ONTO_BIN, onto on PATH, python -m ontopunk.
pub fn resolve_candidates(configured: Option<&str>) -> Vec<CliSpec> {
    let mut out: Vec<CliSpec> = Vec::new();
    let configured_trim = configured.map(str::trim).filter(|bin| !bin.is_empty());
    if let Some(bin) = configured_trim {
        out.extend(bin_candidates(bin, CliSource::Setting));
    }
    if let Ok(env_bin) = env::var("ONTO_BIN") {
        let env_trim = env_bin.trim();
        if !env_trim.is_empty() && Some(env_trim) != configured_trim {
            out.extend(bin_candidates(env_trim, CliSource::Env));
        }
    }
    out.push(CliSpec {
        program: "onto".to_string(),
        args: Vec::new(),
        source: CliSource::Path,
    });
    for python in ["python", "python3"] {
        out.push(CliSpec {
            program: python.to_string(),
            args: vec!["-m".to_string(), "ontopunk".to_string()],
            source: CliSource::Python,
        });
    }
    out
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct ProcessOutcome {
    pub exit_code: Option<i32>,
    pub stdout: String,
    pub stderr: String,
    pub spawn_error: Option<String>,
    pub timed_out: bool,
}

enum StreamTag {
    Out,
    Err,
}

pub fn run_process(
    spec: &CliSpec,
    extra_args: &[String],
    cwd: Option<&Path>,
    timeout: Duration,
) -> ProcessOutcome {
    run_process_with_input(spec, extra_args, cwd, timeout, None)
}

pub fn run_process_with_input(
    spec: &CliSpec,
    extra_args: &[String],
    cwd: Option<&Path>,
    timeout: Duration,
    input: Option<&str>,
) -> ProcessOutcome {
    let mut command = Command::new(&spec.program);
    command.args(&spec.args).args(extra_args);
    if let Some(dir) = cwd {
        command.current_dir(dir);
    }
    command
        .stdin(if input.is_some() {
            Stdio::piped()
        } else {
            Stdio::null()
        })
        .stdout(Stdio::piped())
        .stderr(Stdio::piped());
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        const CREATE_NO_WINDOW: u32 = 0x0800_0000;
        command.creation_flags(CREATE_NO_WINDOW);
    }

    let mut child = match command.spawn() {
        Ok(child) => child,
        Err(error) => {
            return ProcessOutcome {
                exit_code: None,
                stdout: String::new(),
                stderr: String::new(),
                spawn_error: Some(format!("cannot start {}: {error}", spec.label())),
                timed_out: false,
            };
        }
    };

    if let Some(text) = input {
        if let Some(mut pipe) = child.stdin.take() {
            let bytes = text.as_bytes().to_vec();
            thread::spawn(move || {
                let _ = pipe.write_all(&bytes);
                let _ = pipe.flush();
            });
        }
    }

    let (sender, receiver) = mpsc::channel::<(StreamTag, Vec<u8>)>();
    if let Some(mut pipe) = child.stdout.take() {
        let out_sender = sender.clone();
        thread::spawn(move || {
            let mut buffer = Vec::new();
            let _ = pipe.read_to_end(&mut buffer);
            let _ = out_sender.send((StreamTag::Out, buffer));
        });
    }
    if let Some(mut pipe) = child.stderr.take() {
        let err_sender = sender.clone();
        thread::spawn(move || {
            let mut buffer = Vec::new();
            let _ = pipe.read_to_end(&mut buffer);
            let _ = err_sender.send((StreamTag::Err, buffer));
        });
    }
    drop(sender);

    let start = Instant::now();
    let mut timed_out = false;
    let mut exit_code: Option<i32> = None;
    loop {
        match child.try_wait() {
            Ok(Some(status)) => {
                exit_code = status.code();
                break;
            }
            Ok(None) => {
                if start.elapsed() >= timeout {
                    timed_out = true;
                    let _ = child.kill();
                    let _ = child.wait();
                    break;
                }
                thread::sleep(Duration::from_millis(20));
            }
            Err(error) => {
                let _ = child.kill();
                let _ = child.wait();
                return ProcessOutcome {
                    exit_code: None,
                    stdout: String::new(),
                    stderr: String::new(),
                    spawn_error: Some(format!("cannot wait for {}: {error}", spec.label())),
                    timed_out: false,
                };
            }
        }
    }

    let mut out_bytes = Vec::new();
    let mut err_bytes = Vec::new();
    let deadline = Instant::now() + Duration::from_secs(5);
    let mut received = 0;
    while received < 2 {
        let remaining = deadline.saturating_duration_since(Instant::now());
        if remaining.is_zero() {
            break;
        }
        match receiver.recv_timeout(remaining) {
            Ok((StreamTag::Out, bytes)) => {
                out_bytes = bytes;
                received += 1;
            }
            Ok((StreamTag::Err, bytes)) => {
                err_bytes = bytes;
                received += 1;
            }
            Err(_) => break,
        }
    }

    ProcessOutcome {
        exit_code: if timed_out { None } else { exit_code },
        stdout: String::from_utf8_lossy(&out_bytes).into_owned(),
        stderr: String::from_utf8_lossy(&err_bytes).into_owned(),
        spawn_error: None,
        timed_out,
    }
}

fn append_diagnostic(stderr: &str, diagnostic: &str) -> String {
    let trimmed = stderr.trim_end();
    if trimmed.is_empty() {
        diagnostic.to_string()
    } else {
        format!("{trimmed}\n{diagnostic}")
    }
}

// Map the process outcome (exit code + stdout/stderr) to the webview result.
pub fn interpret(method: Method, outcome: ProcessOutcome) -> CallResult {
    let expected = method.expected_schema();
    if let Some(error) = outcome.spawn_error {
        return CallResult {
            ok: false,
            exit_code: None,
            schema: None,
            payload: None,
            stderr: error,
        };
    }
    if outcome.timed_out {
        return CallResult {
            ok: false,
            exit_code: None,
            schema: None,
            payload: None,
            stderr: "onto CLI timed out and was killed".to_string(),
        };
    }
    let Some(exit_code) = outcome.exit_code else {
        return CallResult {
            ok: false,
            exit_code: None,
            schema: None,
            payload: None,
            stderr: append_diagnostic(&outcome.stderr, "onto bridge: CLI ended without an exit code"),
        };
    };

    let trimmed = outcome.stdout.trim();
    let parsed = if trimmed.is_empty() {
        None
    } else {
        match serde_json::from_str::<Value>(trimmed) {
            Ok(Value::Object(map)) => Some(map),
            _ => None,
        }
    };

    let Some(object) = parsed else {
        let mut stderr = outcome.stderr.clone();
        if exit_code == 0 || !trimmed.is_empty() {
            let diagnostic = if trimmed.is_empty() {
                "onto bridge: CLI exited 0 without a JSON envelope"
            } else {
                "onto bridge: CLI stdout is not a single JSON object"
            };
            stderr = append_diagnostic(&stderr, diagnostic);
        }
        return CallResult {
            ok: false,
            exit_code: Some(exit_code),
            schema: None,
            payload: None,
            stderr,
        };
    };

    let schema = object
        .get("schema")
        .and_then(Value::as_str)
        .map(str::to_string);
    let payload = Value::Object(object);

    match schema.as_deref() {
        Some(name) if name == expected => CallResult {
            ok: exit_code == 0,
            exit_code: Some(exit_code),
            schema: Some(expected.to_string()),
            payload: Some(payload),
            stderr: outcome.stderr,
        },
        Some(ERROR_SCHEMA) if exit_code == 1 || exit_code == 2 => CallResult {
            ok: false,
            exit_code: Some(exit_code),
            schema: Some(ERROR_SCHEMA.to_string()),
            payload: Some(payload),
            stderr: outcome.stderr,
        },
        Some(name) => {
            let diagnostic =
                format!("onto bridge: stdout schema {name} does not match expected {expected}");
            CallResult {
                ok: false,
                exit_code: Some(exit_code),
                schema: Some(name.to_string()),
                payload: None,
                stderr: append_diagnostic(&outcome.stderr, &diagnostic),
            }
        }
        None => {
            let diagnostic =
                format!("onto bridge: JSON envelope is missing schema (expected {expected})");
            CallResult {
                ok: false,
                exit_code: Some(exit_code),
                schema: None,
                payload: None,
                stderr: append_diagnostic(&outcome.stderr, &diagnostic),
            }
        }
    }
}

// Run onto --version for the candidate; Ok(version) when it answers as the onto CLI.
pub fn probe_candidate(spec: &CliSpec, cwd: Option<&Path>, timeout: Duration) -> Result<String, String> {
    let outcome = run_process(spec, &["--version".to_string()], cwd, timeout);
    if let Some(error) = outcome.spawn_error {
        return Err(error);
    }
    if outcome.timed_out {
        return Err(format!("{} --version timed out", spec.label()));
    }
    let stdout = outcome.stdout.trim();
    if outcome.exit_code == Some(0) && stdout.starts_with("onto") {
        return Ok(stdout.to_string());
    }
    let detail = outcome.stderr.trim();
    if detail.is_empty() {
        Err(format!(
            "{} --version exited with {:?}",
            spec.label(),
            outcome.exit_code
        ))
    } else {
        Err(format!("{} --version: {detail}", spec.label()))
    }
}

pub fn validate_repo_dir(repo: &str) -> Result<PathBuf, String> {
    let trimmed = repo.trim();
    if trimmed.is_empty() {
        return Err("repository path is empty".to_string());
    }
    if has_control(trimmed) {
        return Err("repository path contains control characters".to_string());
    }
    let path = PathBuf::from(trimmed);
    if !path.exists() {
        return Err(format!("repository path does not exist: {trimmed}"));
    }
    if !path.is_dir() {
        return Err(format!("repository path is not a directory: {trimmed}"));
    }
    Ok(path)
}

// Full pipeline with explicit candidates: validation, probe, execution, interpretation.
pub fn execute_with_candidates(
    method_name: &str,
    params: &Value,
    repo: &str,
    candidates: &[CliSpec],
    timeout: Duration,
    probe_timeout: Duration,
) -> CallResult {
    let method = match Method::parse(method_name) {
        Ok(method) => method,
        Err(error) => return CallResult::failure(format!("invalid request: {error}")),
    };
    let empty = Map::new();
    let map = match params {
        Value::Object(map) => map,
        Value::Null => &empty,
        _ => return CallResult::failure("invalid request: params must be an object"),
    };
    let argv = match build_argv(method, map) {
        Ok(argv) => argv,
        Err(error) => return CallResult::failure(format!("invalid request: {error}")),
    };
    let stdin = match build_stdin(method, map) {
        Ok(value) => value,
        Err(error) => return CallResult::failure(format!("invalid request: {error}")),
    };
    let repo_path = if method.needs_repo() {
        match validate_repo_dir(repo) {
            Ok(path) => Some(path),
            Err(error) => return CallResult::failure(format!("invalid repository: {error}")),
        }
    } else {
        None
    };

    let mut diagnostics: Vec<String> = Vec::new();
    let mut chosen: Option<&CliSpec> = None;
    for candidate in candidates {
        match probe_candidate(candidate, repo_path.as_deref(), probe_timeout) {
            Ok(_) => {
                chosen = Some(candidate);
                break;
            }
            Err(detail) => diagnostics.push(detail),
        }
    }
    let Some(spec) = chosen else {
        let mut stderr = String::from("no onto CLI candidate answered --version");
        for detail in diagnostics {
            stderr.push_str("\n  tried: ");
            stderr.push_str(&detail);
        }
        return CallResult {
            ok: false,
            exit_code: None,
            schema: None,
            payload: None,
            stderr,
        };
    };

    let outcome = run_process_with_input(
        spec,
        &argv,
        repo_path.as_deref(),
        timeout,
        stdin.as_deref(),
    );
    interpret(method, outcome)
}

// Entry point used by the Tauri command onto_call.
pub fn call_cli(method_name: &str, params: &Value, repo: &str, configured_bin: Option<&str>) -> CallResult {
    let candidates = resolve_candidates(configured_bin);
    execute_with_candidates(
        method_name,
        params,
        repo,
        &candidates,
        CALL_TIMEOUT,
        PROBE_TIMEOUT,
    )
}
