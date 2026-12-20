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

    p_ui = commands.add_parser("ui", help="launch the desktop app (available from M9)")
    p_ui.add_argument("--repo", metavar="PATH", help="repository folder to open")
    return parser


def _check_failure_summary(payload):
    return "onto: check failed: %d violation(s), %d lint error(s)\n" % (
        len(payload["violations"]),
        len(payload["lint"]),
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
