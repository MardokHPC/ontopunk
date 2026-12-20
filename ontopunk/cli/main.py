"""Argparse tree, dispatch to core.service and exit codes 0/1/2."""

from __future__ import annotations

import argparse
import os
import sys

from ontopunk import __version__
from ontopunk.cli import render
from ontopunk.core import jsonfmt, service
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

    p_check = commands.add_parser("check", help="lint memory and check certified page freshness")
    p_check.add_argument("--json", action="store_true", help="print the JSON envelope")

    p_note = commands.add_parser("note", help="append a note candidate to .onto/notes.jsonl")
    p_note.add_argument("text", metavar="TEXT", help="note text (whitespace collapsed, 1..1000 chars)")
    p_note.add_argument("--domain", metavar="NAME", help="domain hint for the note")
    p_note.add_argument(
        "--page", metavar="PAGE", help="target page <domain>/<slug> or a slug with --domain"
    )
    p_note.add_argument(
        "--anchor", action="append", default=[], metavar="ANCHOR", help="code anchor (repeatable)"
    )
    p_note.add_argument(
        "--source", action="append", default=[], metavar="SOURCE", help="source citation (repeatable)"
    )
    p_note.add_argument("--json", action="store_true", help="print the JSON envelope")

    p_certify = commands.add_parser("certify", help="certify a page or promote a candidate")
    p_certify.add_argument("target", metavar="TARGET", help="page path, domain/slug or candidate id")
    p_certify.add_argument("--owner", metavar="ROLE", help="owner role (required for candidate targets)")
    p_certify.add_argument("--domain", metavar="DOMAIN", help="domain for a candidate page")
    p_certify.add_argument("--page", metavar="SLUG", help="page slug for a candidate page")
    p_certify.add_argument("--title", metavar="TITLE", help="title for a candidate page")
    p_certify.add_argument("--anchors", metavar="ANCHORS", help="comma-separated anchors for a candidate page")
    p_certify.add_argument("--draft", action="store_true", help="create a draft page, or demote a page to draft")
    p_certify.add_argument("--json", action="store_true", help="print the JSON envelope")

    p_discard = commands.add_parser("discard", help="dismiss a candidate permanently")
    p_discard.add_argument("candidate_id", metavar="CANDIDATE_ID", help="candidate id")
    p_discard.add_argument("--json", action="store_true", help="print the JSON envelope")

    p_ui = commands.add_parser("ui", help="launch the desktop app (available from M9)")
    p_ui.add_argument("--repo", metavar="PATH", help="repository folder to open")
    return parser


def _check_failure_summary(payload):
    return "onto: check failed: %d violation(s), %d lint error(s)\n" % (
        len(payload["violations"]),
        len(payload["lint"]),
    )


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


def _dispatch(args):
    command = args.command
    if command == "ui":
        sys.stderr.write("onto: ui is available from M9\n")
        return 2
    root = os.getcwd()
    if command == "init":
        result = service.init(root, domain=args.domain)
        sys.stdout.write(render.render_init(result))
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
