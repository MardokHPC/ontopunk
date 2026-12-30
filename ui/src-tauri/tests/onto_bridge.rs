//! Integration tests for the allowlisted onto CLI bridge (argv, validation, mapping, stub CLI).

use std::env;
use std::fs;
use std::path::PathBuf;
use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::{Mutex, MutexGuard};
use std::time::Duration;

use serde_json::{json, Value};

use ontopunk_desktop_lib::onto::{
    self, CliSource, CliSpec, Method, ProcessOutcome, CALL_TIMEOUT, PROBE_TIMEOUT,
};

static ENV_LOCK: Mutex<()> = Mutex::new(());
static TEMP_COUNTER: AtomicUsize = AtomicUsize::new(0);

struct StubEnv {
    _lock: MutexGuard<'static, ()>,
    saved: Vec<(&'static str, Option<String>)>,
}

impl StubEnv {
    fn new() -> StubEnv {
        let lock = ENV_LOCK.lock().unwrap_or_else(|poisoned| poisoned.into_inner());
        StubEnv {
            _lock: lock,
            saved: Vec::new(),
        }
    }

    fn set(&mut self, key: &'static str, value: Option<&str>) {
        if !self.saved.iter().any(|(saved_key, _)| *saved_key == key) {
            self.saved.push((key, env::var(key).ok()));
        }
        match value {
            Some(text) => env::set_var(key, text),
            None => env::remove_var(key),
        }
    }
}

impl Drop for StubEnv {
    fn drop(&mut self) {
        for (key, previous) in self.saved.drain(..) {
            match previous {
                Some(text) => env::set_var(key, text),
                None => env::remove_var(key),
            }
        }
    }
}

fn temp_repo(name: &str) -> PathBuf {
    let serial = TEMP_COUNTER.fetch_add(1, Ordering::SeqCst);
    let dir = env::temp_dir().join(format!(
        "ontopunk-bridge-{}-{}-{}",
        name,
        std::process::id(),
        serial
    ));
    let _ = fs::remove_dir_all(&dir);
    fs::create_dir_all(&dir).expect("create temp repo");
    dir
}

fn stub_path() -> String {
    PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("tests")
        .join("fixtures")
        .join("onto_stub.py")
        .to_string_lossy()
        .into_owned()
}

fn argv_for(method: &str, params: Value) -> Vec<String> {
    let parsed = Method::parse(method).expect("known method");
    let map = params.as_object().expect("params object");
    onto::build_argv(parsed, map).expect("argv")
}

fn expect_argv(method: &str, params: Value, expected: &[&str]) {
    let got = argv_for(method, params);
    let wanted: Vec<String> = expected.iter().map(|item| item.to_string()).collect();
    assert_eq!(got, wanted, "argv for {method}");
}

fn argv_err(method: &str, params: Value) -> String {
    let parsed = Method::parse(method).expect("known method");
    let map = params.as_object().expect("params object");
    match onto::build_argv(parsed, map) {
        Ok(argv) => panic!("expected validation error for {method} {params}, got {argv:?}"),
        Err(error) => error,
    }
}

fn stdin_for(method: &str, params: Value) -> Result<Option<String>, String> {
    let parsed = Method::parse(method).expect("known method");
    let map = params.as_object().expect("params object");
    onto::build_stdin(parsed, map)
}

#[test]
fn allowlist_maps_every_method_to_fixed_argv() {
    expect_argv("review", json!({}), &["review", "--json"]);
    expect_argv("inbox", json!({}), &["inbox", "--json"]);
    expect_argv("init", json!({}), &["init", "--json"]);
    expect_argv(
        "init",
        json!({"domain": "billing"}),
        &["init", "--domain", "billing", "--json"],
    );
    expect_argv("learn", json!({}), &["learn", "--json"]);
    expect_argv(
        "learn",
        json!({"history": 25}),
        &["learn", "--history", "25", "--json"],
    );
    expect_argv(
        "page",
        json!({"page_id": "deploy/runbook"}),
        &["page", "deploy/runbook", "--json"],
    );
    expect_argv("candidates", json!({}), &["candidates", "--json"]);
    expect_argv(
        "candidates",
        json!({"status": "pending"}),
        &["candidates", "--status", "pending", "--json"],
    );
    expect_argv("graph", json!({}), &["graph", "--json"]);
    expect_argv(
        "graph",
        json!({"domain": "billing"}),
        &["graph", "--domain", "billing", "--json"],
    );
    expect_argv("domains", json!({}), &["domain", "--json"]);
    expect_argv(
        "domain",
        json!({"name": "billing"}),
        &["domain", "show", "billing", "--json"],
    );
    expect_argv(
        "brief_preview",
        json!({"task": "refund idempotency", "domain": "billing", "max_chars": 4000}),
        &[
            "brief",
            "--task",
            "refund idempotency",
            "--domain",
            "billing",
            "--max-chars",
            "4000",
            "--no-usage",
            "--json",
        ],
    );
    expect_argv(
        "brief_mark_used",
        json!({"task": "refund idempotency"}),
        &["brief", "--task", "refund idempotency", "--json"],
    );
    expect_argv(
        "search",
        json!({"query": "refund", "domain": "billing", "status": "pending", "kind": "candidate", "limit": 10}),
        &[
            "search",
            "refund",
            "--domain",
            "billing",
            "--status",
            "pending",
            "--kind",
            "candidate",
            "--limit",
            "10",
            "--json",
        ],
    );
    expect_argv("check", json!({}), &["check", "--json"]);
    expect_argv("repos", json!({}), &["repos", "--json"]);
    expect_argv(
        "knowledge_state",
        json!({}),
        &["knowledge", "state", "--json"],
    );
    expect_argv(
        "knowledge_inbox",
        json!({}),
        &["knowledge", "inbox", "--json"],
    );
    expect_argv(
        "knowledge_graph",
        json!({}),
        &["knowledge", "graph", "--json"],
    );
    expect_argv(
        "knowledge_keys",
        json!({}),
        &["knowledge", "keys", "--json"],
    );
    let actor_handle = "sha256:".to_string() + &"11".repeat(32);
    let proof_handle = "sha256:".to_string() + &"22".repeat(32);
    let doubt_handle = "sha256:".to_string() + &"33".repeat(32);
    let evidence_handle = "sha256:".to_string() + &"44".repeat(32);
    expect_argv(
        "knowledge_doubt",
        json!({
            "target": "kp:claim:demo:cited",
            "actor": actor_handle.clone(),
            "reason": "check this",
            "proof": proof_handle.clone()
        }),
        &[
            "knowledge",
            "doubt",
            "kp:claim:demo:cited",
            "--actor",
            actor_handle.as_str(),
            "--reason",
            "check this",
            "--proof",
            proof_handle.as_str(),
            "--json",
        ],
    );
    expect_argv(
        "knowledge_resolve",
        json!({
            "doubt_id": doubt_handle.clone(),
            "actor": actor_handle.clone(),
            "outcome": "cleared",
            "basis": "decision",
            "evidence": evidence_handle.clone(),
            "note": "reviewed"
        }),
        &[
            "knowledge",
            "resolve",
            doubt_handle.as_str(),
            "--actor",
            actor_handle.as_str(),
            "--outcome",
            "cleared",
            "--basis",
            "decision",
            "--evidence",
            evidence_handle.as_str(),
            "--note",
            "reviewed",
            "--json",
        ],
    );
    expect_argv(
        "revise",
        json!({
            "target": "90394b59a266",
            "owner": "billing-team",
            "domain": "billing",
            "page": "retry-budget",
            "title": "Retry budget",
            "anchors": ["src/config.py#load_config", "docs/retry.md"],
            "text": "Retry budget is per tenant.",
            "draft": false
        }),
        &[
            "revise",
            "90394b59a266",
            "--owner",
            "billing-team",
            "--domain",
            "billing",
            "--page",
            "retry-budget",
            "--title",
            "Retry budget",
            "--anchors",
            "src/config.py#load_config,docs/retry.md",
            "--text",
            "Retry budget is per tenant.",
            "--json",
        ],
    );
    expect_argv(
        "revise",
        json!({"target": "deploy/runbook", "body": "## Facts\n- x\n", "draft": true}),
        &[
            "revise",
            "deploy/runbook",
            "--body-file",
            "-",
            "--draft",
            "--json",
        ],
    );
    expect_argv(
        "certify_candidate",
        json!({
            "candidate_id": "90394b59a266",
            "owner": "billing-team",
            "domain": "billing",
            "page": "retry-budget",
            "title": "Retry budget",
            "anchors": ["src/config.py#load_config", "docs/retry.md"],
            "draft": false
        }),
        &[
            "certify",
            "90394b59a266",
            "--owner",
            "billing-team",
            "--domain",
            "billing",
            "--page",
            "retry-budget",
            "--title",
            "Retry budget",
            "--anchors",
            "src/config.py#load_config,docs/retry.md",
            "--json",
        ],
    );
    expect_argv(
        "certify_candidate",
        json!({"candidate_id": "90394b59a266", "owner": "billing-team", "draft": true}),
        &["certify", "90394b59a266", "--owner", "billing-team", "--draft", "--json"],
    );
    expect_argv(
        "certify_page",
        json!({"page_id": "deploy/runbook"}),
        &["certify", "deploy/runbook", "--json"],
    );
    expect_argv(
        "certify_page",
        json!({"page_id": "deploy/runbook", "owner": "deploy-team"}),
        &["certify", "deploy/runbook", "--owner", "deploy-team", "--json"],
    );
    expect_argv(
        "demote_page",
        json!({"page_id": "deploy/runbook"}),
        &["certify", "deploy/runbook", "--draft", "--json"],
    );
    expect_argv(
        "discard",
        json!({"candidate_id": "90394b59a266"}),
        &["discard", "90394b59a266", "--json"],
    );
    expect_argv(
        "feedback",
        json!({"target": "billing/refunds", "kind": "helpful"}),
        &["feedback", "billing/refunds", "helpful", "--json"],
    );
    expect_argv(
        "feedback",
        json!({"target": "90394b59a266", "kind": "unhelpful"}),
        &["feedback", "90394b59a266", "unhelpful", "--json"],
    );
}

#[test]
fn allowlist_declares_expected_schemas_and_read_write_split() {
    let expected = [
        ("review", "ontopunk.review/1", false),
        ("inbox", "ontopunk.inbox/1", false),
        ("page", "ontopunk.page/1", false),
        ("candidates", "ontopunk.candidates/1", false),
        ("graph", "ontopunk.graph/1", false),
        ("domains", "ontopunk.domains/1", false),
        ("domain", "ontopunk.domain/1", false),
        ("brief_preview", "ontopunk.brief/1", false),
        ("search", "ontopunk.search/1", false),
        ("check", "ontopunk.check/2", false),
        ("certify_candidate", "ontopunk.certify/1", true),
        ("certify_page", "ontopunk.certify/1", true),
        ("demote_page", "ontopunk.certify/1", true),
        ("revise", "ontopunk.revise/1", true),
        ("discard", "ontopunk.discard/1", true),
        ("feedback", "ontopunk.feedback/1", true),
        ("brief_mark_used", "ontopunk.brief/1", true),
        ("init", "ontopunk.init/1", true),
        ("learn", "ontopunk.learn/1", true),
        ("repos", "ontopunk.repos/1", false),
        ("knowledge_state", "ontopunk.knowledge_state/1", false),
        ("knowledge_inbox", "ontopunk.knowledge_inbox/1", false),
        ("knowledge_graph", "ontopunk.knowledge_graph/1", false),
        ("knowledge_keys", "ontopunk.knowledge_keys/1", false),
        ("knowledge_doubt", "ontopunk.knowledge_event/1", true),
        ("knowledge_resolve", "ontopunk.knowledge_event/1", true),
    ];
    for (name, schema, is_write) in expected {
        let method = Method::parse(name).expect("method parses");
        assert_eq!(method.name(), name);
        assert_eq!(method.expected_schema(), schema);
        assert_eq!(method.is_write(), is_write, "write flag for {name}");
    }
    assert!(Method::parse("shell").is_err());
    assert!(Method::parse("ui").is_err());
    assert!(Method::parse("").is_err());
    assert!(!Method::parse("repos").expect("repos parses").needs_repo());
    assert!(!Method::parse("knowledge_keys").expect("keys parses").needs_repo());
    assert!(Method::parse("review").expect("review parses").needs_repo());
}

#[test]
fn validation_rejects_bad_slugs_ids_and_injected_flags() {
    assert!(argv_err("review", json!({"extra": 1})).contains("unknown parameter"));
    assert!(argv_err("page", json!({"page_id": "Billing/refunds"})).contains("invalid page_id"));
    assert!(argv_err("page", json!({"page_id": "billing"})).contains("invalid page_id"));
    assert!(argv_err("page", json!({"page_id": "billing/refunds/extra"})).contains("invalid page_id"));
    assert!(argv_err("page", json!({"page_id": "--json"})).contains("invalid page_id"));
    assert!(argv_err("page", json!({"page_id": 7})).contains("must be a string"));
    assert!(argv_err("domain", json!({"name": "Bad_Domain"})).contains("invalid name"));
    assert!(argv_err("domain", json!({"name": "a/b"})).contains("invalid name"));
    assert!(argv_err("candidates", json!({"status": "done"})).contains("invalid candidate status"));
    assert!(argv_err("certify_candidate", json!({"owner": "team"})).contains("missing parameter"));
    assert!(
        argv_err("certify_candidate", json!({"candidate_id": "ABC", "owner": "team"}))
            .contains("invalid candidate_id")
    );
    assert!(
        argv_err("certify_candidate", json!({"candidate_id": "okid", "owner": "-evil"}))
            .contains("owner")
    );
    assert!(argv_err(
        "certify_candidate",
        json!({"candidate_id": "okid", "owner": "team; rm -rf"})
    )
    .contains("owner"));
    assert!(argv_err(
        "certify_candidate",
        json!({"candidate_id": "okid", "owner": "team", "page": "Bad_Slug"})
    )
    .contains("invalid page"));
    assert!(argv_err(
        "certify_candidate",
        json!({"candidate_id": "okid", "owner": "team", "title": "--draft"})
    )
    .contains("title"));
    assert!(argv_err(
        "certify_candidate",
        json!({"candidate_id": "okid", "owner": "team", "title": "line\nbreak"})
    )
    .contains("title"));
    assert!(argv_err(
        "certify_candidate",
        json!({"candidate_id": "okid", "owner": "team", "anchors": ["--draft"]})
    )
    .contains("invalid anchor"));
    assert!(argv_err(
        "certify_candidate",
        json!({"candidate_id": "okid", "owner": "team", "anchors": ["src/a.py#x; rm"]})
    )
    .contains("invalid anchor"));
    assert!(argv_err(
        "certify_candidate",
        json!({"candidate_id": "okid", "owner": "team", "anchors": ["src/../a.py"]})
    )
    .contains("invalid anchor"));
    assert!(argv_err(
        "certify_candidate",
        json!({"candidate_id": "okid", "owner": "team", "anchors": ["/abs/path.py"]})
    )
    .contains("invalid anchor"));
    assert!(argv_err(
        "certify_candidate",
        json!({"candidate_id": "okid", "owner": "team", "anchors": "src/a.py"})
    )
    .contains("list of strings"));
    assert!(argv_err(
        "certify_candidate",
        json!({"candidate_id": "okid", "owner": "team", "draft": "yes"})
    )
    .contains("boolean"));
    assert!(argv_err(
        "certify_candidate",
        json!({"candidate_id": "okid", "owner": "team", "extra": true})
    )
    .contains("unknown parameter"));
    assert!(argv_err("demote_page", json!({"page_id": "billing/refunds", "owner": "team"}))
        .contains("unknown parameter"));
    assert!(argv_err("certify_page", json!({"page_id": "billing"})).contains("invalid page_id"));
    assert!(argv_err("search", json!({"query": "   "})).contains("must not be empty"));
    assert!(argv_err("search", json!({"query": "--status"})).contains("must not start"));
    assert!(argv_err("search", json!({"query": "a\nb"})).contains("control characters"));
    assert!(argv_err("search", json!({"query": "refund", "status": "stale"})).contains("status filter"));
    assert!(argv_err("search", json!({"query": "refund", "kind": "snippet"})).contains("kind filter"));
    assert!(argv_err("search", json!({"query": "refund", "domain": "Bad"})).contains("invalid domain"));
    assert!(argv_err("search", json!({"query": "refund", "limit": 0})).contains("limit"));
    assert!(argv_err("search", json!({"query": "refund", "limit": 201})).contains("limit"));
    assert!(argv_err("search", json!({"query": "refund", "limit": 1.5})).contains("integer"));
    assert!(argv_err("brief_preview", json!({"max_chars": 0})).contains("max_chars"));
    assert!(argv_err("brief_preview", json!({"max_chars": -5})).contains("max_chars"));
    assert!(argv_err("brief_preview", json!({"max_chars": "6000"})).contains("integer"));
    assert!(argv_err("brief_mark_used", json!({"task": "--no-usage"})).contains("must not start"));
    assert!(argv_err("feedback", json!({"target": "billing/refunds", "kind": "great"})).contains("kind"));
    assert!(argv_err("feedback", json!({"target": "bad target", "kind": "helpful"})).contains("target"));
    assert!(argv_err("check", json!({"staged": true})).contains("unknown parameter"));
    assert!(argv_err("graph", json!({"domain": "bad_domain"})).contains("invalid domain"));
    assert!(argv_err("revise", json!({})).contains("missing parameter"));
    assert!(argv_err("revise", json!({"target": "Bad_Target"})).contains("invalid target"));
    assert!(argv_err("revise", json!({"target": "okid", "owner": "-evil"})).contains("owner"));
    assert!(argv_err("revise", json!({"target": "okid", "title": "--draft"})).contains("title"));
    assert!(argv_err("revise", json!({"target": "okid", "anchors": ["--draft"]})).contains("invalid anchor"));
    assert!(argv_err("revise", json!({"target": "okid", "text": "   "})).contains("must not be empty"));
    assert!(argv_err("revise", json!({"target": "okid", "text": "line\nbreak"})).contains("control"));
    assert!(argv_err("revise", json!({"target": "okid", "body": "  \n"})).contains("body"));
    assert!(argv_err(
        "revise",
        json!({"target": "okid", "text": "x", "body": "y"})
    )
    .contains("mutually exclusive"));
    assert!(argv_err("revise", json!({"target": "okid", "draft": "yes"})).contains("boolean"));
    assert!(argv_err("revise", json!({"target": "okid", "extra": 1})).contains("unknown parameter"));
    assert!(argv_err("init", json!({"domain": "Bad"})).contains("invalid domain"));
    assert!(argv_err("learn", json!({"history": 0})).contains("history"));
    assert!(argv_err("learn", json!({"history": "10"})).contains("integer"));
    assert!(argv_err("inbox", json!({"extra": 1})).contains("unknown parameter"));
    assert!(argv_err("repos", json!({"extra": 1})).contains("unknown parameter"));
    assert!(argv_err("knowledge_state", json!({"extra": 1})).contains("unknown parameter"));
    assert!(argv_err("knowledge_inbox", json!({"extra": 1})).contains("unknown parameter"));
    assert!(argv_err("knowledge_graph", json!({"extra": 1})).contains("unknown parameter"));
    assert!(argv_err("knowledge_keys", json!({"extra": 1})).contains("unknown parameter"));
    assert!(argv_err(
        "knowledge_doubt",
        json!({"target": "bad-id", "actor": "sha256:".to_string() + &"11".repeat(32)})
    )
    .contains("target"));
    assert!(argv_err(
        "knowledge_doubt",
        json!({"target": "kp:claim:demo:cited", "actor": "not-a-handle"})
    )
    .contains("actor"));
    assert!(argv_err(
        "knowledge_resolve",
        json!({
            "doubt_id": "sha256:".to_string() + &"33".repeat(32),
            "actor": "sha256:".to_string() + &"11".repeat(32),
            "outcome": "maybe",
            "basis": "decision"
        })
    )
    .contains("outcome"));
    assert!(argv_err(
        "knowledge_resolve",
        json!({
            "doubt_id": "sha256:".to_string() + &"33".repeat(32),
            "actor": "sha256:".to_string() + &"11".repeat(32),
            "outcome": "cleared",
            "basis": "magic"
        })
    )
    .contains("basis"));

    assert_eq!(
        stdin_for("revise", json!({"target": "deploy/runbook", "body": "## Facts\n- x\n"}))
            .expect("stdin body"),
        Some("## Facts\n- x\n".to_string())
    );
    assert_eq!(stdin_for("revise", json!({"target": "okid", "text": "x"})).expect("no stdin"), None);
    assert!(stdin_for("revise", json!({"target": "okid", "body": " "})).is_err());
    assert_eq!(stdin_for("inbox", json!({})).expect("no stdin"), None);
}

#[test]
fn validation_rejects_control_characters_in_owner_and_task() {
    assert!(argv_err(
        "certify_candidate",
        json!({"candidate_id": "okid", "owner": "team\n--draft"})
    )
    .contains("owner"));
    assert!(argv_err("certify_page", json!({"page_id": "a/b", "owner": "team\tx"})).contains("owner"));
    assert!(argv_err("brief_preview", json!({"task": "hello\nworld"})).contains("control characters"));
}

#[test]
fn repo_must_be_an_existing_directory() {
    let repo = temp_repo("repo-check");
    let file = repo.join("not-a-dir.txt");
    fs::write(&file, "x").expect("write file");

    assert!(onto::validate_repo_dir("").is_err());
    assert!(onto::validate_repo_dir(&repo.join("missing").to_string_lossy()).is_err());
    assert!(onto::validate_repo_dir(&file.to_string_lossy()).is_err());
    assert!(onto::validate_repo_dir(&repo.to_string_lossy()).is_ok());

    let candidates: Vec<CliSpec> = Vec::new();
    let result = onto::execute_with_candidates(
        "review",
        &json!({}),
        repo.join("missing").to_string_lossy().as_ref(),
        &candidates,
        Duration::from_millis(500),
        Duration::from_millis(500),
    );
    assert!(!result.ok);
    assert_eq!(result.exit_code, None);
    assert!(result.stderr.contains("invalid repository"));
    assert!(result.stderr.contains("does not exist"));

    let result = onto::execute_with_candidates(
        "review",
        &json!({"unknown": true}),
        repo.to_string_lossy().as_ref(),
        &candidates,
        Duration::from_millis(500),
        Duration::from_millis(500),
    );
    assert!(!result.ok);
    assert_eq!(result.exit_code, None);
    assert!(result.stderr.contains("invalid request"));
    assert!(result.stderr.contains("unknown parameter"));

    let result = onto::execute_with_candidates(
        "shell",
        &json!({}),
        repo.to_string_lossy().as_ref(),
        &candidates,
        Duration::from_millis(500),
        Duration::from_millis(500),
    );
    assert!(!result.ok);
    assert!(result.stderr.contains("unknown method"));

    let _ = fs::remove_dir_all(&repo);
}

fn outcome(exit_code: Option<i32>, stdout: &str, stderr: &str) -> ProcessOutcome {
    ProcessOutcome {
        exit_code,
        stdout: stdout.to_string(),
        stderr: stderr.to_string(),
        spawn_error: None,
        timed_out: false,
    }
}

#[test]
fn interpret_maps_exit_zero_to_ok_payload() {
    let stdout = r#"{"schema":"ontopunk.review/1","counts":{"pages":0,"fresh":0,"needs_review":0,"stale":0,"draft":0}}"#;
    let result = onto::interpret(Method::Review, outcome(Some(0), stdout, "onto: warning: x\n"));
    assert!(result.ok);
    assert_eq!(result.exit_code, Some(0));
    assert_eq!(result.schema.as_deref(), Some("ontopunk.review/1"));
    assert_eq!(result.payload.as_ref().unwrap()["counts"]["pages"], 0);
    assert!(result.stderr.contains("warning"));
}

#[test]
fn interpret_maps_exit_one_payload_and_error_envelope() {
    let check = r#"{"schema":"ontopunk.check/2","ok":false,"lint":[{"path":"memory/a/b.md","line":1,"message":"bad header"}],"info":[{"page":"a/b","rule":"stale","reasons":["anchor-missing x.py"]}]}"#;
    let result = onto::interpret(Method::Check, outcome(Some(1), check, "onto: check failed\n"));
    assert!(!result.ok);
    assert_eq!(result.exit_code, Some(1));
    assert_eq!(result.schema.as_deref(), Some("ontopunk.check/2"));
    let payload = result.payload.expect("check payload kept on exit 1");
    assert_eq!(payload["lint"][0]["path"], "memory/a/b.md");
    assert_eq!(payload["info"][0]["rule"], "stale");
    assert!(result.stderr.contains("check failed"));

    let error = r#"{"schema":"ontopunk.error/1","category":"violation","message":"validation failed: x","exit_code":1}"#;
    let result = onto::interpret(Method::CertifyCandidate, outcome(Some(1), error, "onto: validation failed\n"));
    assert!(!result.ok);
    assert_eq!(result.exit_code, Some(1));
    assert_eq!(result.schema.as_deref(), Some("ontopunk.error/1"));
    assert_eq!(result.payload.unwrap()["message"], "validation failed: x");
}

#[test]
fn interpret_maps_exit_two_and_missing_payloads() {
    let error = r#"{"schema":"ontopunk.error/1","category":"cannot-judge","message":"unknown page: a/b","exit_code":2}"#;
    let result = onto::interpret(Method::Page, outcome(Some(2), error, "onto: unknown page: a/b\n"));
    assert!(!result.ok);
    assert_eq!(result.exit_code, Some(2));
    assert_eq!(result.schema.as_deref(), Some("ontopunk.error/1"));
    assert_eq!(result.payload.unwrap()["message"], "unknown page: a/b");

    let result = onto::interpret(Method::Page, outcome(Some(2), "", "onto: usage error\n"));
    assert!(!result.ok);
    assert_eq!(result.exit_code, Some(2));
    assert_eq!(result.payload, None);
    assert_eq!(result.stderr, "onto: usage error\n");

    let result = onto::interpret(Method::Review, outcome(Some(1), "", "onto: exit one without json\n"));
    assert!(!result.ok);
    assert_eq!(result.payload, None);
    assert!(result.stderr.contains("exit one without json"));
}

#[test]
fn interpret_flags_non_json_missing_envelope_and_schema_mismatch() {
    let result = onto::interpret(Method::Review, outcome(Some(0), "this is not json\n", "noise\n"));
    assert!(!result.ok);
    assert_eq!(result.exit_code, Some(0));
    assert_eq!(result.payload, None);
    assert!(result.stderr.contains("noise"));
    assert!(result.stderr.contains("not a single JSON object"));

    let result = onto::interpret(Method::Review, outcome(Some(0), "{\"value\":1}", ""));
    assert!(!result.ok);
    assert_eq!(result.payload, None);
    assert!(result.stderr.contains("missing schema"));

    let page = r#"{"schema":"ontopunk.page/1","id":"a/b"}"#;
    let result = onto::interpret(Method::Review, outcome(Some(0), page, ""));
    assert!(!result.ok);
    assert_eq!(result.schema.as_deref(), Some("ontopunk.page/1"));
    assert_eq!(result.payload, None);
    assert!(result.stderr.contains("does not match expected ontopunk.review/1"));

    let result = onto::interpret(Method::Review, outcome(Some(0), "[1,2,3]", ""));
    assert!(!result.ok);
    assert_eq!(result.payload, None);
    assert!(result.stderr.contains("not a single JSON object"));

    let result = onto::interpret(Method::Review, outcome(Some(0), "", ""));
    assert!(!result.ok);
    assert!(result.stderr.contains("without a JSON envelope"));

    let error_at_zero = r#"{"schema":"ontopunk.error/1","category":"cannot-judge","message":"x","exit_code":2}"#;
    let result = onto::interpret(Method::Review, outcome(Some(0), error_at_zero, ""));
    assert!(!result.ok);
    assert_eq!(result.payload, None);
}

#[test]
fn interpret_maps_spawn_failure_timeout_and_signal() {
    let mut spawn_failed = outcome(None, "", "");
    spawn_failed.spawn_error = Some("cannot start onto: program not found".to_string());
    let result = onto::interpret(Method::Review, spawn_failed);
    assert!(!result.ok);
    assert_eq!(result.exit_code, None);
    assert_eq!(result.payload, None);
    assert!(result.stderr.contains("cannot start onto"));

    let mut timed_out = outcome(None, "", "");
    timed_out.timed_out = true;
    let result = onto::interpret(Method::Review, timed_out);
    assert!(!result.ok);
    assert_eq!(result.exit_code, None);
    assert!(result.stderr.contains("timed out"));

    let result = onto::interpret(Method::Review, outcome(None, "", "killed\n"));
    assert!(!result.ok);
    assert_eq!(result.exit_code, None);
    assert!(result.stderr.contains("killed"));
    assert!(result.stderr.contains("without an exit code"));
}

#[test]
fn resolve_candidates_follows_setting_env_path_python_order() {
    let mut env = StubEnv::new();
    let repo = temp_repo("resolve");
    let stub = stub_path();
    env.set("ONTO_BIN", Some(&stub));
    let candidates = onto::resolve_candidates(Some("/opt/custom/onto"));
    let sources: Vec<CliSource> = candidates.iter().map(|candidate| candidate.source).collect();
    assert_eq!(sources[0], CliSource::Setting);
    assert_eq!(candidates[0].program, "/opt/custom/onto");
    assert!(sources.contains(&CliSource::Env));
    assert!(sources.contains(&CliSource::Path));
    assert!(sources.contains(&CliSource::Python));
    let env_spec = candidates
        .iter()
        .find(|candidate| candidate.source == CliSource::Env)
        .expect("env candidate");
    assert!(env_spec.program.ends_with(".py") || env_spec.args.first().map(|a| a.ends_with(".py")).unwrap_or(false));
    let onto_path = candidates
        .iter()
        .find(|candidate| candidate.source == CliSource::Path)
        .expect("path candidate");
    assert_eq!(onto_path.program, "onto");
    let python = candidates
        .iter()
        .find(|candidate| candidate.source == CliSource::Python)
        .expect("python candidate");
    assert_eq!(python.label(), "python -m ontopunk");

    let specs = onto::bin_candidates(&stub, CliSource::Env);
    assert!(specs.len() >= 1);
    let version = specs
        .iter()
        .find_map(|spec| onto::probe_candidate(spec, Some(&repo), PROBE_TIMEOUT).ok())
        .expect("stub answers --version");
    assert_eq!(version, "onto 0.0.0-stub");

    let _ = fs::remove_dir_all(&repo);
}

#[test]
fn spawn_failure_of_only_candidate_returns_blocking_failure() {
    let repo = temp_repo("spawn-fail");
    let candidates = vec![CliSpec {
        program: "ontopunk-definitely-missing-cli".to_string(),
        args: Vec::new(),
        source: CliSource::Path,
    }];
    let result = onto::execute_with_candidates(
        "review",
        &json!({}),
        repo.to_string_lossy().as_ref(),
        &candidates,
        Duration::from_secs(5),
        Duration::from_secs(2),
    );
    assert!(!result.ok);
    assert_eq!(result.exit_code, None);
    assert_eq!(result.payload, None);
    assert!(result.stderr.contains("no onto CLI candidate answered --version"));
    assert!(result.stderr.contains("cannot start"));
    let _ = fs::remove_dir_all(&repo);
}

fn read_log(path: &std::path::Path) -> Vec<Vec<String>> {
    fs::read_to_string(path)
        .unwrap_or_default()
        .lines()
        .filter(|line| !line.trim().is_empty())
        .map(|line| serde_json::from_str::<Vec<String>>(line).expect("argv log line"))
        .collect()
}

#[test]
fn stub_review_ok_runs_probe_then_fixed_argv() {
    let mut env = StubEnv::new();
    let repo = temp_repo("stub-review");
    let log = repo.join("argv.log");
    env.set("ONTO_BIN", Some(&stub_path()));
    env.set("ONTO_STUB_MODE", Some("review_ok"));
    env.set("ONTO_STUB_LOG", Some(log.to_string_lossy().as_ref()));

    let result = onto::call_cli("review", &json!({}), repo.to_string_lossy().as_ref(), None);
    assert!(result.ok, "stderr: {}", result.stderr);
    assert_eq!(result.exit_code, Some(0));
    assert_eq!(result.schema.as_deref(), Some("ontopunk.review/1"));
    assert_eq!(result.payload.as_ref().unwrap()["counts"]["pages"], 0);
    assert!(result.stderr.contains("stub warning"));

    let logged = read_log(&log);
    assert_eq!(logged.len(), 2);
    assert_eq!(logged[0], vec!["--version"]);
    assert_eq!(logged[1], vec!["review", "--json"]);
    let _ = fs::remove_dir_all(&repo);
}

#[test]
fn stub_page_call_logs_fixed_argv_and_returns_payload() {
    let mut env = StubEnv::new();
    let repo = temp_repo("stub-page");
    let log = repo.join("argv.log");
    env.set("ONTO_BIN", Some(&stub_path()));
    env.set("ONTO_STUB_MODE", Some("page_ok"));
    env.set("ONTO_STUB_LOG", Some(log.to_string_lossy().as_ref()));

    let result = onto::call_cli(
        "page",
        &json!({"page_id": "billing/refunds"}),
        repo.to_string_lossy().as_ref(),
        None,
    );
    assert!(result.ok, "stderr: {}", result.stderr);
    assert_eq!(result.schema.as_deref(), Some("ontopunk.page/1"));
    assert_eq!(result.payload.as_ref().unwrap()["id"], "billing/refunds");
    let logged = read_log(&log);
    assert_eq!(logged[1], vec!["page", "billing/refunds", "--json"]);
    let _ = fs::remove_dir_all(&repo);
}

#[test]
fn stub_exit_one_and_two_results_keep_envelopes() {
    let mut env = StubEnv::new();
    let repo = temp_repo("stub-exits");
    env.set("ONTO_BIN", Some(&stub_path()));

    env.set("ONTO_STUB_MODE", Some("check_exit1"));
    let result = onto::call_cli("check", &json!({}), repo.to_string_lossy().as_ref(), None);
    assert!(!result.ok);
    assert_eq!(result.exit_code, Some(1));
    assert_eq!(result.schema.as_deref(), Some("ontopunk.check/2"));
    assert_eq!(
        result.payload.as_ref().unwrap()["lint"][0]["path"],
        "memory/billing/refunds.md"
    );
    assert!(result.stderr.contains("check failed"));

    env.set("ONTO_STUB_MODE", Some("error_exit1"));
    let result = onto::call_cli(
        "certify_candidate",
        &json!({"candidate_id": "90394b59a266", "owner": "billing-team", "draft": true}),
        repo.to_string_lossy().as_ref(),
        None,
    );
    assert!(!result.ok);
    assert_eq!(result.exit_code, Some(1));
    assert_eq!(result.schema.as_deref(), Some("ontopunk.error/1"));
    assert!(result.payload.as_ref().unwrap()["message"]
        .as_str()
        .unwrap()
        .contains("validation failed"));

    env.set("ONTO_STUB_MODE", Some("error_exit2"));
    let result = onto::call_cli(
        "page",
        &json!({"page_id": "billing/missing"}),
        repo.to_string_lossy().as_ref(),
        None,
    );
    assert!(!result.ok);
    assert_eq!(result.exit_code, Some(2));
    assert_eq!(result.schema.as_deref(), Some("ontopunk.error/1"));
    assert_eq!(result.payload.as_ref().unwrap()["message"], "unknown page: billing/missing");

    env.set("ONTO_STUB_MODE", Some("exit2_no_stdout"));
    let result = onto::call_cli("review", &json!({}), repo.to_string_lossy().as_ref(), None);
    assert!(!result.ok);
    assert_eq!(result.exit_code, Some(2));
    assert_eq!(result.payload, None);
    assert!(result.stderr.contains("usage error"));

    let _ = fs::remove_dir_all(&repo);
}

#[test]
fn stub_non_json_and_bad_schema_become_blocking_errors() {
    let mut env = StubEnv::new();
    let repo = temp_repo("stub-bad");
    env.set("ONTO_BIN", Some(&stub_path()));

    env.set("ONTO_STUB_MODE", Some("nonjson"));
    let result = onto::call_cli("review", &json!({}), repo.to_string_lossy().as_ref(), None);
    assert!(!result.ok);
    assert_eq!(result.payload, None);
    assert!(result.stderr.contains("stub noisy stderr"));
    assert!(result.stderr.contains("not a single JSON object"));

    env.set("ONTO_STUB_MODE", Some("badschema"));
    let result = onto::call_cli("review", &json!({}), repo.to_string_lossy().as_ref(), None);
    assert!(!result.ok);
    assert_eq!(result.payload, None);
    assert_eq!(result.schema.as_deref(), Some("ontopunk.other/1"));
    assert!(result.stderr.contains("does not match expected"));

    env.set("ONTO_STUB_MODE", Some("noschema"));
    let result = onto::call_cli("review", &json!({}), repo.to_string_lossy().as_ref(), None);
    assert!(!result.ok);
    assert_eq!(result.payload, None);
    assert!(result.stderr.contains("missing schema"));

    env.set("ONTO_STUB_MODE", Some("empty"));
    let result = onto::call_cli("review", &json!({}), repo.to_string_lossy().as_ref(), None);
    assert!(!result.ok);
    assert_eq!(result.payload, None);
    assert!(result.stderr.contains("without a JSON envelope"));

    let _ = fs::remove_dir_all(&repo);
}

#[test]
fn stub_validation_error_never_spawns_the_cli() {
    let mut env = StubEnv::new();
    let repo = temp_repo("stub-invalid");
    let log = repo.join("argv.log");
    env.set("ONTO_BIN", Some(&stub_path()));
    env.set("ONTO_STUB_MODE", Some("review_ok"));
    env.set("ONTO_STUB_LOG", Some(log.to_string_lossy().as_ref()));

    let result = onto::call_cli(
        "certify_candidate",
        &json!({"candidate_id": "90394b59a266", "owner": "billing-team", "anchors": ["--draft"]}),
        repo.to_string_lossy().as_ref(),
        None,
    );
    assert!(!result.ok);
    assert_eq!(result.exit_code, None);
    assert!(result.stderr.contains("invalid request"));
    assert!(result.stderr.contains("invalid anchor"));
    assert!(!log.exists(), "validation failure must not spawn the stub");
    let _ = fs::remove_dir_all(&repo);
}

#[test]
fn stub_new_methods_return_their_envelopes_and_log_argv() {
    let mut env = StubEnv::new();
    let repo = temp_repo("stub-v2");
    let log = repo.join("argv.log");
    env.set("ONTO_BIN", Some(&stub_path()));
    env.set("ONTO_STUB_LOG", Some(log.to_string_lossy().as_ref()));

    env.set("ONTO_STUB_MODE", Some("inbox_ok"));
    let result = onto::call_cli("inbox", &json!({}), repo.to_string_lossy().as_ref(), None);
    assert!(result.ok, "stderr: {}", result.stderr);
    assert_eq!(result.schema.as_deref(), Some("ontopunk.inbox/1"));
    assert_eq!(result.payload.as_ref().unwrap()["counts"]["total"], 0);

    env.set("ONTO_STUB_MODE", Some("revise_ok"));
    let result = onto::call_cli(
        "revise",
        &json!({"target": "deploy/runbook", "body": "## Facts\n- edited\n", "draft": false}),
        repo.to_string_lossy().as_ref(),
        None,
    );
    assert!(result.ok, "stderr: {}", result.stderr);
    assert_eq!(result.schema.as_deref(), Some("ontopunk.revise/1"));
    assert_eq!(result.payload.as_ref().unwrap()["target"], "deploy/runbook");

    env.set("ONTO_STUB_MODE", Some("init_ok"));
    let result = onto::call_cli("init", &json!({}), repo.to_string_lossy().as_ref(), None);
    assert!(result.ok, "stderr: {}", result.stderr);
    assert_eq!(result.schema.as_deref(), Some("ontopunk.init/1"));
    assert_eq!(result.payload.as_ref().unwrap()["gitignore"], "created");

    env.set("ONTO_STUB_MODE", Some("learn_ok"));
    let result = onto::call_cli("learn", &json!({}), repo.to_string_lossy().as_ref(), None);
    assert!(result.ok, "stderr: {}", result.stderr);
    assert_eq!(result.schema.as_deref(), Some("ontopunk.learn/1"));
    assert_eq!(result.payload.as_ref().unwrap()["counts"]["total"], 0);

    env.set("ONTO_STUB_MODE", Some("knowledge_state_ok"));
    let result = onto::call_cli(
        "knowledge_state",
        &json!({}),
        repo.to_string_lossy().as_ref(),
        None,
    );
    assert!(result.ok, "stderr: {}", result.stderr);
    assert_eq!(result.schema.as_deref(), Some("ontopunk.knowledge_state/1"));
    assert_eq!(
        result.payload.as_ref().unwrap()["states"]["kp:claim:demo:cited"],
        "justified"
    );

    env.set("ONTO_STUB_MODE", Some("knowledge_inbox_ok"));
    let result = onto::call_cli(
        "knowledge_inbox",
        &json!({}),
        repo.to_string_lossy().as_ref(),
        None,
    );
    assert!(result.ok, "stderr: {}", result.stderr);
    assert_eq!(result.schema.as_deref(), Some("ontopunk.knowledge_inbox/1"));
    assert_eq!(result.payload.as_ref().unwrap()["counts"]["total"], 0);

    env.set("ONTO_STUB_MODE", Some("knowledge_graph_ok"));
    let result = onto::call_cli(
        "knowledge_graph",
        &json!({}),
        repo.to_string_lossy().as_ref(),
        None,
    );
    assert!(result.ok, "stderr: {}", result.stderr);
    assert_eq!(result.schema.as_deref(), Some("ontopunk.knowledge_graph/1"));
    assert_eq!(
        result.payload.as_ref().unwrap()["nodes"][0]["state"],
        "justified"
    );

    env.set("ONTO_STUB_MODE", Some("knowledge_keys_ok"));
    let result = onto::call_cli(
        "knowledge_keys",
        &json!({}),
        repo.to_string_lossy().as_ref(),
        None,
    );
    assert!(result.ok, "stderr: {}", result.stderr);
    assert_eq!(result.schema.as_deref(), Some("ontopunk.knowledge_keys/1"));
    assert_eq!(
        result.payload.as_ref().unwrap()["keys"][0]["role"],
        "human"
    );

    env.set("ONTO_STUB_MODE", Some("knowledge_doubt_ok"));
    let actor_handle = format!("sha256:{}", "11".repeat(32));
    let doubt_handle = format!("sha256:{}", "33".repeat(32));
    let result = onto::call_cli(
        "knowledge_doubt",
        &json!({
            "target": "kp:claim:demo:cited",
            "actor": actor_handle.clone()
        }),
        repo.to_string_lossy().as_ref(),
        None,
    );
    assert!(result.ok, "stderr: {}", result.stderr);
    assert_eq!(result.schema.as_deref(), Some("ontopunk.knowledge_event/1"));

    env.set("ONTO_STUB_MODE", Some("knowledge_resolve_ok"));
    let result = onto::call_cli(
        "knowledge_resolve",
        &json!({
            "doubt_id": doubt_handle,
            "actor": actor_handle.clone(),
            "outcome": "cleared",
            "basis": "decision"
        }),
        repo.to_string_lossy().as_ref(),
        None,
    );
    assert!(result.ok, "stderr: {}", result.stderr);
    assert_eq!(result.schema.as_deref(), Some("ontopunk.knowledge_event/1"));

    let logged = read_log(&log);
    assert!(logged
        .iter()
        .any(|argv| argv == &vec!["inbox".to_string(), "--json".to_string()]));
    assert!(logged.iter().any(|argv| argv
        == &vec![
            "revise".to_string(),
            "deploy/runbook".to_string(),
            "--body-file".to_string(),
            "-".to_string(),
            "--json".to_string(),
        ]));
    assert!(logged
        .iter()
        .any(|argv| argv == &vec!["init".to_string(), "--json".to_string()]));
    assert!(logged
        .iter()
        .any(|argv| argv == &vec!["learn".to_string(), "--json".to_string()]));
    assert!(logged.iter().any(|argv| argv
        == &vec![
            "knowledge".to_string(),
            "state".to_string(),
            "--json".to_string(),
        ]));
    assert!(logged.iter().any(|argv| argv
        == &vec![
            "knowledge".to_string(),
            "inbox".to_string(),
            "--json".to_string(),
        ]));
    assert!(logged.iter().any(|argv| argv
        == &vec![
            "knowledge".to_string(),
            "graph".to_string(),
            "--json".to_string(),
        ]));
    assert!(logged.iter().any(|argv| argv
        == &vec![
            "knowledge".to_string(),
            "keys".to_string(),
            "--json".to_string(),
        ]));
    assert!(logged.iter().any(|argv| argv
        == &vec![
            "knowledge".to_string(),
            "doubt".to_string(),
            "kp:claim:demo:cited".to_string(),
            "--actor".to_string(),
            "sha256:".to_string() + &"11".repeat(32),
            "--json".to_string(),
        ]));
    assert!(logged.iter().any(|argv| argv
        == &vec![
            "knowledge".to_string(),
            "resolve".to_string(),
            "sha256:".to_string() + &"33".repeat(32),
            "--actor".to_string(),
            "sha256:".to_string() + &"11".repeat(32),
            "--outcome".to_string(),
            "cleared".to_string(),
            "--basis".to_string(),
            "decision".to_string(),
            "--json".to_string(),
        ]));
    let _ = fs::remove_dir_all(&repo);
}

#[test]
fn stub_repos_runs_without_a_repository() {
    let mut env = StubEnv::new();
    let log_dir = temp_repo("stub-repos");
    let log = log_dir.join("argv.log");
    env.set("ONTO_BIN", Some(&stub_path()));
    env.set("ONTO_STUB_MODE", Some("repos_ok"));
    env.set("ONTO_STUB_LOG", Some(log.to_string_lossy().as_ref()));

    let result = onto::call_cli("repos", &json!({}), "", None);
    assert!(result.ok, "stderr: {}", result.stderr);
    assert_eq!(result.exit_code, Some(0));
    assert_eq!(result.schema.as_deref(), Some("ontopunk.repos/1"));
    let payload = result.payload.as_ref().expect("payload");
    assert_eq!(payload["counts"]["total"], 0);
    assert_eq!(payload["repos"].as_array().map(Vec::len), Some(0));
    assert!(payload["warning"].is_null());

    let missing_dir = temp_repo("stub-repos-missing");
    let missing = missing_dir.join("gone").to_string_lossy().into_owned();
    let result = onto::call_cli("repos", &json!({}), &missing, None);
    assert!(result.ok, "stderr: {}", result.stderr);
    assert_eq!(result.schema.as_deref(), Some("ontopunk.repos/1"));

    let logged = read_log(&log);
    assert_eq!(logged.len(), 4);
    assert_eq!(logged[0], vec!["--version"]);
    assert_eq!(logged[1], vec!["repos", "--json"]);
    assert_eq!(logged[2], vec!["--version"]);
    assert_eq!(logged[3], vec!["repos", "--json"]);

    env.set("ONTO_STUB_MODE", Some("knowledge_keys_ok"));
    let result = onto::call_cli("knowledge_keys", &json!({}), "", None);
    assert!(result.ok, "stderr: {}", result.stderr);
    assert_eq!(result.schema.as_deref(), Some("ontopunk.knowledge_keys/1"));

    let bad_log = log_dir.join("bad-argv.log");
    env.set("ONTO_STUB_LOG", Some(bad_log.to_string_lossy().as_ref()));
    let result = onto::call_cli("repos", &json!({"extra": true}), "", None);
    assert!(!result.ok);
    assert_eq!(result.exit_code, None);
    assert!(result.stderr.contains("invalid request"));
    assert!(result.stderr.contains("unknown parameter"));
    assert!(!bad_log.exists(), "validation failure must not spawn the stub");
    let _ = fs::remove_dir_all(&log_dir);
    let _ = fs::remove_dir_all(&missing_dir);
}

#[test]
fn stub_sleeping_cli_is_killed_after_timeout() {
    let mut env = StubEnv::new();
    let repo = temp_repo("stub-timeout");
    env.set("ONTO_STUB_MODE", Some("sleep"));
    let candidates = onto::bin_candidates(&stub_path(), CliSource::Setting);
    let result = onto::execute_with_candidates(
        "review",
        &json!({}),
        repo.to_string_lossy().as_ref(),
        &candidates,
        Duration::from_millis(400),
        Duration::from_secs(5),
    );
    assert!(!result.ok);
    assert_eq!(result.exit_code, None);
    assert_eq!(result.payload, None);
    assert!(result.stderr.contains("timed out"), "stderr: {}", result.stderr);
    let _ = fs::remove_dir_all(&repo);
}

#[test]
fn timeouts_are_the_contracted_sixty_seconds() {
    assert_eq!(CALL_TIMEOUT, Duration::from_secs(60));
}
