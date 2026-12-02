#!/usr/bin/env python3
"""Comet Model Registry CLI for agents; `--help` lists the commands.

Every input is a separate argv entry, so model names, versions, statuses and
tags never pass through shell or Python string interpolation.

    python registry.py list-models
    python registry.py allowed-statuses
    python registry.py list --model NAME [--status Production]
    python registry.py set-status --model NAME --version 1.2.0 --status Staging
    python registry.py add-tag --model NAME --version 1.2.0 --tag champion
    python registry.py remove-tag --model NAME --version 1.2.0 --tag champion

The workspace comes from --workspace, else COMET_WORKSPACE, else the API key's
default workspace. The API key is read by comet_ml (environment or
~/.comet.config); this script never prints it.
"""

import argparse
import json
import os
import sys

import comet_ml


def _workspace(api, args):
    ws = args.workspace or os.environ.get("COMET_WORKSPACE") or api.get_default_workspace()
    if not ws:
        sys.exit("Could not determine the workspace; pass --workspace or set COMET_WORKSPACE.")
    return ws


def _model(args):
    api = comet_ml.API()
    ws = _workspace(api, args)
    if args.model not in api.get_registry_model_names(ws):
        sys.exit(f"Model '{args.model}' not found in workspace '{ws}'; see: registry.py list-models")
    return api.get_model(ws, args.model)


def cmd_list_models(args):
    api = comet_ml.API()
    print(json.dumps(api.get_registry_model_names(_workspace(api, args)), indent=2))


def cmd_allowed_statuses(args):
    api = comet_ml.API()
    print(json.dumps(api.model_registry_allowed_status_values(_workspace(api, args)), indent=2))


def cmd_list(args):
    model = _model(args)
    rows = []
    for version in model.find_versions(status=args.status):
        try:
            details = model.get_details(version=version)
        except Exception as exc:  # one broken version must not hide the others
            rows.append({"version": version, "error": str(exc)})
            continue
        rows.append(
            {
                "version": version,
                "status": details.get("status") or "None",
                "tags": details.get("tags") or [],
                "experimentKey": details.get("experimentKey"),
            }
        )
    print(json.dumps(rows, indent=2))


def cmd_set_status(args):
    _model(args).set_status(version=args.version, status=args.status)
    print(f"OK: {args.model} {args.version} status -> {args.status}")


def cmd_add_tag(args):
    _model(args).add_tag(version=args.version, tag=args.tag)
    print(f"OK: {args.model} {args.version} +tag {args.tag!r}")


def cmd_remove_tag(args):
    _model(args).delete_tag(version=args.version, tag=args.tag)
    print(f"OK: {args.model} {args.version} -tag {args.tag!r}")


def build_parser():
    parser = argparse.ArgumentParser(description="Comet Model Registry CLI")
    parser.add_argument("--workspace", help="defaults to COMET_WORKSPACE or the key's default")
    sub = parser.add_subparsers(dest="cmd", required=True)

    model_args = argparse.ArgumentParser(add_help=False)
    model_args.add_argument("--model", required=True)
    version_args = argparse.ArgumentParser(add_help=False, parents=[model_args])
    version_args.add_argument("--version", required=True)

    sub.add_parser("list-models", help="registered model names").set_defaults(func=cmd_list_models)
    sub.add_parser("allowed-statuses", help="the workspace's status values").set_defaults(
        func=cmd_allowed_statuses
    )
    p = sub.add_parser("list", parents=[model_args], help="versions with status, tags, source run")
    p.add_argument("--status", help="only versions with this status")
    p.set_defaults(func=cmd_list)
    p = sub.add_parser("set-status", parents=[version_args], help="set a version's status")
    p.add_argument("--status", required=True)
    p.set_defaults(func=cmd_set_status)
    p = sub.add_parser("add-tag", parents=[version_args], help="add a tag to a version")
    p.add_argument("--tag", required=True)
    p.set_defaults(func=cmd_add_tag)
    p = sub.add_parser("remove-tag", parents=[version_args], help="remove a tag from a version")
    p.add_argument("--tag", required=True)
    p.set_defaults(func=cmd_remove_tag)
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
