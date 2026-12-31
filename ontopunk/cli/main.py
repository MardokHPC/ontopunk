"""Argparse tree, dispatch to core.service and exit codes 0/1/2."""

from __future__ import annotations

import argparse
import os
import sys

from ontopunk import __version__, install_chat
from ontopunk.cli import render
from ontopunk.core import jsonfmt, model, service
from ontopunk.core.model import OntoError


def _configure_stdio():
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is None:
            continue
        try:
            reconfigure(encoding="utf-8", errors="replace", newline="\n")
        except (ValueError, OSError):
            pass


def build_parser():
    parser = argparse.ArgumentParser(
        prog="onto",
        description="Local plain-text memory scaffold for repositories worked on by coding agents.",
    )
    parser.add_argument("--version", action="version", version="onto %s" % __version__)
    commands = parser.add_subparsers(dest="command", metavar="command", required=True)

    p_init = commands.add_parser(
        "init", help="create memory/, memory/README.md, .onto/ and the .gitignore entry"
    )
    p_init.add_argument("--domain", metavar="NAME", help="also create memory/NAME/")
    p_init.add_argument(
        "--gnosis",
        action="store_true",
        help="also create local gnosis keys, sign the core vocabulary and write a first statement",
    )
    p_init.add_argument("--json", action="store_true", help="print the JSON envelope")

    p_inbox = commands.add_parser(
        "inbox", help="show the inbox and count N: proposals, needs review and new pages"
    )
    p_inbox.add_argument("--json", action="store_true", help="print the JSON envelope")

    p_domain = commands.add_parser("domain", help="list domains or show one domain")
    p_domain.add_argument("--json", action="store_true", help="print the JSON envelope")
    domain_commands = p_domain.add_subparsers(dest="domain_command", metavar="command")
    p_domain_list = domain_commands.add_parser("list", help="list domains with page counts")
    p_domain_list.add_argument(
        "--json", action="store_true", default=argparse.SUPPRESS, help="print the JSON envelope"
    )
    p_domain_show = domain_commands.add_parser("show", help="show one domain and its pages")
    p_domain_show.add_argument("name", metavar="NAME", help="domain name")
    p_domain_show.add_argument(
        "--json", action="store_true", default=argparse.SUPPRESS, help="print the JSON envelope"
    )

    p_review = commands.add_parser("review", help="memory dashboard by domain and state")
    p_review.add_argument("--json", action="store_true", help="print the JSON envelope")

    p_repos = commands.add_parser(
        "repos", help="list or register repositories initialized with onto init"
    )
    p_repos.add_argument("--json", action="store_true", help="print the JSON envelope")
    repos_commands = p_repos.add_subparsers(dest="repos_command", metavar="command")
    p_repos_list = repos_commands.add_parser("list", help="list registered repositories")
    p_repos_list.add_argument(
        "--json", action="store_true", default=argparse.SUPPRESS, help="print the JSON envelope"
    )
    p_repos_add = repos_commands.add_parser(
        "add", help="register an initialized repository"
    )
    p_repos_add.add_argument("path", metavar="PATH", help="repository directory")
    p_repos_add.add_argument(
        "--json", action="store_true", default=argparse.SUPPRESS, help="print the JSON envelope"
    )
    p_repos_remove = repos_commands.add_parser(
        "remove", help="remove a repository from the registry"
    )
    p_repos_remove.add_argument("path", metavar="PATH", help="repository directory or registered path")
    p_repos_remove.add_argument(
        "--json", action="store_true", default=argparse.SUPPRESS, help="print the JSON envelope"
    )

    p_knowledge = commands.add_parser(
        "knowledge", help="gnosis knowledge state and human doubt/resolution events"
    )
    p_knowledge.add_argument("--json", action="store_true", help="print the JSON envelope")
    knowledge_commands = p_knowledge.add_subparsers(
        dest="knowledge_command", metavar="command"
    )
    p_knowledge_state = knowledge_commands.add_parser(
        "state", help="verify gnosis knowledge pages and print computed states"
    )
    p_knowledge_state.add_argument(
        "--json", action="store_true", default=argparse.SUPPRESS, help="print the JSON envelope"
    )
    p_knowledge_inbox = knowledge_commands.add_parser(
        "inbox", help="show gnosis contested/refuted/affected/proposed attention lists"
    )
    p_knowledge_inbox.add_argument(
        "--json", action="store_true", default=argparse.SUPPRESS, help="print the JSON envelope"
    )
    p_knowledge_graph = knowledge_commands.add_parser(
        "graph", help="show gnosis statements and relation edges for the knowledge map"
    )
    p_knowledge_graph.add_argument(
        "--json", action="store_true", default=argparse.SUPPRESS, help="print the JSON envelope"
    )
    p_knowledge_keys = knowledge_commands.add_parser(
        "keys", help="list local gnosis public key metadata (never seeds)"
    )
    p_knowledge_keys.add_argument(
        "--json", action="store_true", default=argparse.SUPPRESS, help="print the JSON envelope"
    )
    p_knowledge_doubt = knowledge_commands.add_parser(
        "doubt", help="sign and append a human doubt on a statement"
    )
    p_knowledge_doubt.add_argument("target", metavar="KP_ID", help="statement id kp:...")
    p_knowledge_doubt.add_argument(
        "--actor", required=True, metavar="FINGERPRINT", help="human key fingerprint"
    )
    p_knowledge_doubt.add_argument("--reason", metavar="TEXT", help="optional reason")
    p_knowledge_doubt.add_argument(
        "--proof", metavar="PROOF_ID", help="undercut a defeasible rule proof"
    )
    p_knowledge_doubt.add_argument(
        "--json", action="store_true", default=argparse.SUPPRESS, help="print the JSON envelope"
    )
    p_knowledge_resolve = knowledge_commands.add_parser(
        "resolve", help="sign and append a resolution node closing a doubt"
    )
    p_knowledge_resolve.add_argument("doubt_id", metavar="DOUBT_ID", help="doubt event id")
    p_knowledge_resolve.add_argument(
        "--actor", required=True, metavar="FINGERPRINT", help="human key fingerprint"
    )
    p_knowledge_resolve.add_argument(
        "--outcome", required=True, choices=("withdrawn", "cleared", "refuted")
    )
    p_knowledge_resolve.add_argument(
        "--basis", required=True, choices=("withdrawal", "decision", "evidence")
    )
    p_knowledge_resolve.add_argument("--evidence", metavar="HANDLE", help="evidence object handle")
    p_knowledge_resolve.add_argument("--note", metavar="TEXT", help="optional note")
    p_knowledge_resolve.add_argument(
        "--json", action="store_true", default=argparse.SUPPRESS, help="print the JSON envelope"
    )

    p_check = commands.add_parser(
        "check", help="lint memory and report informational freshness"
    )
    p_check.add_argument("--json", action="store_true", help="print the JSON envelope")

    p_brief = commands.add_parser("brief", help="assemble a cited, budgeted memory brief")
    p_brief.add_argument("--task", metavar="TASK", help="task text to rank memory against")
    p_brief.add_argument("--domain", metavar="DOMAIN", help="restrict to one domain")
    p_brief.add_argument(
        "--max-chars", type=int, default=6000, metavar="N",
        help="Markdown budget in characters (default 6000)",
    )
    p_brief.add_argument("--json", action="store_true", help="print the JSON envelope")
    p_brief.add_argument(
        "--no-usage", action="store_true",
        help="do not record included items in .onto/usage.json",
    )

    p_search = commands.add_parser("search", help="rank pages and candidates for a query")
    p_search.add_argument("query", metavar="QUERY", help="search query")
    p_search.add_argument("--domain", metavar="DOMAIN", help="restrict to one domain")
    p_search.add_argument(
        "--status", metavar="STATUS",
        help="filter result status: certified, draft or pending",
    )
    p_search.add_argument("--kind", metavar="KIND", help="filter result kind: page or candidate")
    p_search.add_argument(
        "--limit", type=int, default=20, metavar="N", help="maximum results (default 20)"
    )
    p_search.add_argument("--json", action="store_true", help="print the JSON envelope")

    p_learn = commands.add_parser(
        "learn", help="rebuild .onto/learned/snippets.jsonl from docs, comments and commits"
    )
    p_learn.add_argument(
        "--history", type=int, default=200, metavar="N",
        help="maximum non-merge commits to scan (default 200)",
    )
    p_learn.add_argument(
        "--include", action="append", default=[], metavar="GLOB",
        help="only scan repo-relative paths matching GLOB (repeatable)",
    )
    p_learn.add_argument(
        "--exclude", action="append", default=[], metavar="GLOB",
        help="skip repo-relative paths matching GLOB (repeatable)",
    )
    p_learn.add_argument("--json", action="store_true", help="print the JSON envelope")

    p_feedback = commands.add_parser("feedback", help="record helpful or unhelpful feedback")
    p_feedback.add_argument("target", metavar="TARGET", help="page id or candidate id")
    p_feedback.add_argument("kind", metavar="KIND", help="helpful or unhelpful")
    p_feedback.add_argument("--json", action="store_true", help="print the JSON envelope")

    p_page = commands.add_parser("page", help="show one page: header, sections, anchors, view")
    p_page.add_argument("page_id", metavar="PAGE_ID", help="page id <domain>/<slug>")
    p_page.add_argument("--json", action="store_true", help="print the JSON envelope")

    p_candidates = commands.add_parser("candidates", help="list candidates by decision status")
    p_candidates.add_argument(
        "--status", metavar="STATUS", help="filter status: pending, promoted or dismissed"
    )
    p_candidates.add_argument("--json", action="store_true", help="print the JSON envelope")

    p_graph = commands.add_parser("graph", help="domains -> pages -> anchors graph payload")
    p_graph.add_argument("--domain", metavar="DOMAIN", help="restrict to one domain")
    p_graph.add_argument("--json", action="store_true", help="print the JSON envelope")

    p_note = commands.add_parser("note", help="append a note candidate to .onto/notes.jsonl")
    p_note.add_argument("text", metavar="TEXT", help="note text (whitespace collapsed, 1..1000 chars)")
    p_note.add_argument("--domain", metavar="NAME", help="domain for the note (required)")
    p_note.add_argument(
        "--page", metavar="PAGE", help="target page <domain>/<slug> or a slug with --domain"
    )
    p_note.add_argument(
        "--anchor", action="append", default=[], metavar="ANCHOR",
        help="code anchor (repeatable; at least one required)",
    )
    p_note.add_argument(
        "--source", action="append", default=[], metavar="SOURCE", help="source citation (repeatable)"
    )
    p_note.add_argument("--json", action="store_true", help="print the JSON envelope")

    p_certify = commands.add_parser(
        "certify", help="certify a page or promote a candidate (human action)"
    )
    p_certify.add_argument("target", metavar="TARGET", help="page path, domain/slug or candidate id")
    p_certify.add_argument(
        "--owner", metavar="ROLE",
        help="owner role (defaults to the domain steward for candidate targets)",
    )
    p_certify.add_argument("--domain", metavar="DOMAIN", help="domain for a candidate page")
    p_certify.add_argument("--page", metavar="SLUG", help="page slug for a candidate page")
    p_certify.add_argument("--title", metavar="TITLE", help="title for a candidate page")
    p_certify.add_argument("--anchors", metavar="ANCHORS", help="comma-separated anchors for a candidate page")
    p_certify.add_argument("--draft", action="store_true", help="create a draft page, or demote a page to draft")
    p_certify.add_argument("--json", action="store_true", help="print the JSON envelope")

    p_revise = commands.add_parser(
        "revise", help="edit fields and body then certify (edit and certify; human action)"
    )
    p_revise.add_argument("target", metavar="TARGET", help="page path, domain/slug or candidate id")
    p_revise.add_argument(
        "--owner", metavar="ROLE",
        help="owner role (defaults to the domain steward for candidate targets)",
    )
    p_revise.add_argument("--domain", metavar="DOMAIN", help="domain for a candidate page")
    p_revise.add_argument("--page", metavar="SLUG", help="page slug for a candidate page")
    p_revise.add_argument("--title", metavar="TITLE", help="page title")
    p_revise.add_argument("--anchors", metavar="ANCHORS", help="comma-separated anchors")
    p_revise.add_argument("--text", metavar="TEXT", help="replacement text or body paragraph")
    p_revise.add_argument(
        "--body-file", metavar="PATH",
        help="replace the body with a UTF-8 file (use - for stdin)",
    )
    p_revise.add_argument("--draft", action="store_true", help="create or keep a draft page")
    p_revise.add_argument("--json", action="store_true", help="print the JSON envelope")

    p_discard = commands.add_parser(
        "discard", help="dismiss a candidate proposal permanently (candidate-only)"
    )
    p_discard.add_argument("candidate_id", metavar="CANDIDATE_ID", help="candidate id")
    p_discard.add_argument("--json", action="store_true", help="print the JSON envelope")

    p_ui = commands.add_parser("ui", help="launch the desktop app")
    p_ui.add_argument("--repo", metavar="PATH", help="repository folder to open")

    p_install_chat = commands.add_parser(
        "install-chat",
        help="write the six chat slash commands and auto-discovery rule to user agent configs",
    )
    install_chat.add_arguments(p_install_chat)
    p_install_chat.add_argument("--json", action="store_true", help="print the JSON envelope")
    return parser


def _check_failure_summary(payload):
    return "onto: check failed: %d lint error(s)\n" % len(payload["lint"])


def _certify_dispatch(root, args):
    target = args.target
    if "/" in target or target.endswith(".md"):
        if (
            args.domain is not None
            or args.page is not None
            or args.title is not None
            or args.anchors is not None
        ):
            raise OntoError(
                "cannot-judge",
                "--domain, --page, --title and --anchors apply to candidate targets only",
                2,
            )
        if args.draft:
            if args.owner is not None:
                raise OntoError(
                    "cannot-judge",
                    "--owner cannot be combined with --draft on a page target",
                    2,
                )
            return service.demote_page(root, target)
        return service.certify_page(root, target, owner=args.owner)
    anchor_list = ()
    if args.anchors is not None:
        anchor_list = tuple(part.strip() for part in args.anchors.split(","))
    return service.certify_candidate(
        root,
        target,
        owner=args.owner,
        domain=args.domain,
        page=args.page,
        title=args.title,
        anchors=anchor_list,
        draft=args.draft,
    )


def _revise_dispatch(root, args):
    body = None
    body_file = None
    if args.body_file is not None:
        if args.body_file == "-":
            body = sys.stdin.read()
        else:
            body_file = args.body_file
    anchor_list = ()
    if args.anchors is not None:
        anchor_list = tuple(part.strip() for part in args.anchors.split(","))
    return service.revise(
        root,
        args.target,
        owner=args.owner,
        domain=args.domain,
        page=args.page,
        title=args.title,
        anchors=anchor_list,
        text=args.text,
        body=body,
        body_file=body_file,
        draft=args.draft,
    )


def _dispatch(args):
    command = args.command
    if command == "ui":
        service.launch_ui(repo=args.repo)
        return 0
    if command == "install-chat":
        try:
            outcome = install_chat.run_install(
                home=args.home,
                agent_rules=not args.no_agent_rules,
                agent_commands=not args.no_agent_commands,
                rules_only=args.rules_only,
            )
        except (install_chat.InstallError, OSError) as exc:
            raise OntoError(
                model.CATEGORY_CANNOT_JUDGE, str(exc), model.EXIT_CANNOT_JUDGE
            )
        if args.json:
            payload = jsonfmt.install_chat(
                outcome["home"],
                outcome["entries"],
                outcome["counts"],
                outcome["message"],
            )
            sys.stdout.write(render.dump_json(payload))
        else:
            for line in outcome["lines"]:
                sys.stdout.write(line + "\n")
            if outcome["message"]:
                sys.stdout.write(outcome["message"] + "\n")
        return 0
    if command == "repos":
        if args.repos_command == "add":
            payload = service.register_repo(args.path)
            if args.json:
                sys.stdout.write(render.dump_json(payload))
            else:
                sys.stdout.write(render.render_repos_change(payload))
        elif args.repos_command == "remove":
            payload = service.remove_repo(args.path)
            if args.json:
                sys.stdout.write(render.dump_json(payload))
            else:
                sys.stdout.write(render.render_repos_change(payload))
        else:
            payload = service.list_repos()
            if args.json:
                sys.stdout.write(render.dump_json(payload))
            else:
                sys.stdout.write(render.render_repos(payload))
            if payload.get("warning"):
                sys.stderr.write("onto: warning: %s\n" % payload["warning"])
        return 0
    root = os.getcwd()
    if command == "init":
        if args.gnosis:
            result = service.init_gnosis(root, domain=args.domain)
        else:
            result = service.init(root, domain=args.domain)
        if args.json:
            sys.stdout.write(render.dump_json(result))
        else:
            sys.stdout.write(render.render_init(result))
        try:
            service.register_repo(root)
        except OntoError as exc:
            sys.stderr.write("onto: warning: %s\n" % exc.message)
        return 0
    if command == "knowledge":
        if args.knowledge_command == "doubt":
            payload = service.knowledge_doubt(
                root,
                args.target,
                args.actor,
                reason=args.reason,
                proof=args.proof,
            )
        elif args.knowledge_command == "resolve":
            payload = service.knowledge_resolve(
                root,
                args.doubt_id,
                args.actor,
                args.outcome,
                args.basis,
                evidence=args.evidence,
                note=args.note,
            )
        elif args.knowledge_command == "graph":
            payload = service.knowledge_graph(root)
        elif args.knowledge_command == "keys":
            payload = service.knowledge_keys()
        elif args.knowledge_command == "inbox":
            payload = service.knowledge_inbox(root)
        else:
            payload = service.knowledge_state(root)
        if args.json:
            sys.stdout.write(render.dump_json(payload))
        elif args.knowledge_command in ("doubt", "resolve"):
            sys.stdout.write(render.render_knowledge_event(payload))
        elif args.knowledge_command == "inbox":
            sys.stdout.write(render.render_knowledge_inbox(payload))
        elif args.knowledge_command == "graph":
            sys.stdout.write(render.render_knowledge_graph(payload))
        elif args.knowledge_command == "keys":
            sys.stdout.write(render.render_knowledge_keys(payload))
        else:
            sys.stdout.write(render.render_knowledge_state(payload))
        return 0
    if command == "inbox":
        payload = service.inbox(root)
        if args.json:
            sys.stdout.write(render.dump_json(payload))
        else:
            sys.stdout.write(render.render_inbox(payload))
        return 0
    if command == "domain":
        if args.domain_command == "show":
            payload = service.domain_detail(root, args.name)
        else:
            payload = service.domain_list(root)
        if args.json:
            sys.stdout.write(render.dump_json(payload))
        elif args.domain_command == "show":
            sys.stdout.write(render.render_domain(payload))
        else:
            sys.stdout.write(render.render_domains(payload))
        return 0
    if command == "review":
        payload = service.review(root)
        if args.json:
            sys.stdout.write(render.dump_json(payload))
        else:
            sys.stdout.write(render.render_review(payload))
        return 0
    if command == "check":
        payload = service.check(root)
        if args.json:
            sys.stdout.write(render.dump_json(payload))
        else:
            sys.stdout.write(render.render_check(payload))
        if payload["ok"]:
            return 0
        sys.stderr.write(_check_failure_summary(payload))
        return 1
    if command == "brief":
        payload = service.brief(
            root, task=args.task, domain=args.domain, max_chars=args.max_chars
        )
        warnings = []
        for warning in payload.get("warnings", []):
            if warning and warning not in warnings:
                warnings.append(warning)
        if not args.no_usage:
            recorded = service.record_brief(
                root, [item["id"] for item in payload["items"]]
            )
            warning = recorded.get("warning")
            if warning:
                combined_prefix = "; ".join(warnings) + "; "
                if warning.startswith(combined_prefix):
                    warnings = [warning]
                elif warning not in warnings:
                    warnings.append(warning)
        if args.json:
            sys.stdout.write(render.dump_json(payload))
        else:
            sys.stdout.write(payload["markdown"])
        for warning in warnings:
            sys.stderr.write("onto: warning: %s\n" % warning)
        if payload.get("lint_errors", 0) > 0:
            sys.stderr.write(
                "onto: brief: %d lint error(s) in memory (run onto check)\n"
                % payload["lint_errors"]
            )
            return 1
        return 0
    if command == "search":
        payload = service.search(
            root,
            args.query,
            domain=args.domain,
            status=args.status,
            kind=args.kind,
            limit=args.limit,
        )
        if args.json:
            sys.stdout.write(render.dump_json(payload))
        else:
            sys.stdout.write(render.render_search(payload))
        for warning in payload.get("warnings", []):
            sys.stderr.write("onto: warning: %s\n" % warning)
        return 0
    if command == "learn":
        payload = service.learn(
            root,
            history=args.history,
            include=tuple(args.include),
            exclude=tuple(args.exclude),
        )
        if args.json:
            sys.stdout.write(render.dump_json(payload))
        else:
            sys.stdout.write(render.render_learn(payload))
        return 0
    if command == "feedback":
        payload = service.feedback(root, args.target, args.kind)
        if args.json:
            sys.stdout.write(render.dump_json(payload))
        else:
            sys.stdout.write(render.render_feedback(payload))
        if payload.get("warning"):
            sys.stderr.write("onto: warning: %s\n" % payload["warning"])
        return 0
    if command == "page":
        payload = service.page_detail(root, args.page_id)
        if args.json:
            sys.stdout.write(render.dump_json(payload))
        else:
            sys.stdout.write(render.render_page(payload))
        return 0
    if command == "candidates":
        payload = service.list_candidates(root, args.status)
        if args.json:
            sys.stdout.write(render.dump_json(payload))
        else:
            sys.stdout.write(render.render_candidates(payload))
        return 0
    if command == "graph":
        payload = service.graph(root, args.domain)
        if args.json:
            sys.stdout.write(render.dump_json(payload))
        else:
            sys.stdout.write(render.render_graph(payload))
        return 0
    if command == "note":
        payload = service.note(
            root,
            args.text,
            domain=args.domain,
            page=args.page,
            anchors=tuple(args.anchor),
            sources=tuple(args.source),
        )
        if args.json:
            sys.stdout.write(render.dump_json(payload))
        else:
            sys.stdout.write(render.render_note(payload))
        return 0
    if command == "certify":
        payload = _certify_dispatch(root, args)
        if args.json:
            sys.stdout.write(render.dump_json(payload))
        else:
            sys.stdout.write(render.render_certify(payload))
        return 0
    if command == "revise":
        payload = _revise_dispatch(root, args)
        if args.json:
            sys.stdout.write(render.dump_json(payload))
        else:
            sys.stdout.write(render.render_revise(payload))
        return 0
    if command == "discard":
        payload = service.discard(root, args.candidate_id)
        if args.json:
            sys.stdout.write(render.dump_json(payload))
        else:
            sys.stdout.write(render.render_discard(payload))
        return 0
    raise AssertionError("unhandled command: %s" % command)


def main(argv=None):
    _configure_stdio()
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return _dispatch(args)
    except OntoError as exc:
        if getattr(args, "json", False):
            payload = jsonfmt.error(exc.category, exc.message, exc.exit_code)
            sys.stdout.write(render.dump_json(payload))
        sys.stderr.write("onto: %s\n" % exc.message)
        return exc.exit_code
