#!/usr/bin/env python3
"""
Sync the public comet-python-sdk repo with a comet-ml release from PyPI.

The repo holds only the `comet_ml/` package as it ships in the published
wheel, plus hand-written files around it. Each release becomes one commit and
one tag named after the version. One change is made to the wheel's files: the
SDK's built-in Sentry DSN (its crash-report address) is removed, see scrub().

Usage:
    python update_repo.py [path_to_repo] [--version X.Y.Z] [--push]
    python update_repo.py --scrub-only     # re-apply scrub() to comet_ml/
"""

import argparse
import email.parser
import glob
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

PACKAGE = "comet_ml"
DIST_NAME = "comet-ml"

# A Sentry DSN: https://<public key>@<org>.ingest[.<region>].sentry.io/<project>
SENTRY_DSN = re.compile(r"https://[0-9a-f]+@[\w.-]*sentry\.io/\d+")

# Internal details that comet-ml 3.59.0 shipped and this repo removed by hand:
# author lines, Jira keys and links, a staging URL and a home path. Until
# comet-python-client#2800 removes them upstream, a release can bring them
# back, so check_internal_details() stops the sync if one appears.
INTERNAL_DETAILS = re.compile(
    r"^Author: "
    r"|__author__ = .*@"
    r"|atlassian\.net"
    r"|\bCM-\d+\b"
    r"|staging\.comet\.com"
    r"|/home/[a-z]",
    re.MULTILINE,
)
CONFIG_MAP = os.path.join(PACKAGE, "config", "config_map.py")


def run(cmd, cwd=None, capture=False):
    print("+", " ".join(cmd))
    result = subprocess.run(
        cmd, cwd=cwd, check=True, text=True, capture_output=capture
    )
    return result.stdout.strip() if capture else None


def tag_exists(repo, tag):
    result = subprocess.run(
        ["git", "rev-parse", "-q", "--verify", f"refs/tags/{tag}"],
        cwd=repo,
        capture_output=True,
    )
    return result.returncode == 0


def download_wheel(version, workdir):
    """Download the wheel (no deps, no sdist) and unzip it. Returns extract dir."""
    spec = f"{DIST_NAME}=={version}" if version else DIST_NAME
    dl_dir = os.path.join(workdir, "download")
    run(
        [
            sys.executable, "-m", "pip", "download", spec,
            "--no-deps", "--only-binary=:all:", "--no-cache-dir",
            "--disable-pip-version-check", "-d", dl_dir,
        ]
    )
    wheels = glob.glob(os.path.join(dl_dir, "*.whl"))
    if len(wheels) != 1:
        sys.exit(f"Expected exactly one wheel in {dl_dir}, found: {wheels}")

    extract_dir = os.path.join(workdir, "wheel")
    with zipfile.ZipFile(wheels[0]) as zf:
        zf.extractall(extract_dir)
    return extract_dir


def read_version(extract_dir):
    metadata_files = glob.glob(
        os.path.join(extract_dir, f"{PACKAGE}-*.dist-info", "METADATA")
    )
    if len(metadata_files) != 1:
        sys.exit(f"Expected one METADATA file, found: {metadata_files}")
    with open(metadata_files[0], encoding="utf-8") as fp:
        return email.parser.Parser().parse(fp, headersonly=True)["Version"]


def scrub(repo):
    """Remove the built-in Sentry DSN from the synced package.

    The SDK reports its own crashes to Comet's Sentry project through the
    default of `comet.internal.sentry_dsn`. Nobody installs the SDK from this
    repository (it comes from PyPI), so the copy here doesn't need it: the
    default becomes None, which the SDK reads as "error tracking off". Fails
    if a DSN is left anywhere in the package, so one is never published.
    """
    path = os.path.join(repo, CONFIG_MAP)
    with open(path, encoding="utf-8") as fp:
        text = fp.read()
    entry = re.compile(
        r'("comet\.internal\.sentry_dsn":\s*\{[^}]*?"default":\s*)"[^"]*"'
    )
    text, count = entry.subn(r"\1None", text)
    if count:
        with open(path, "w", encoding="utf-8") as fp:
            fp.write(text)
        print(f"Removed the Sentry DSN default from {CONFIG_MAP}")

    left = []
    for root, _, files in os.walk(os.path.join(repo, PACKAGE)):
        for name in files:
            if name.endswith(".pyc"):
                continue
            file_path = os.path.join(root, name)
            with open(file_path, encoding="utf-8", errors="ignore") as fp:
                if SENTRY_DSN.search(fp.read()):
                    left.append(os.path.relpath(file_path, repo))
    if left:
        sys.exit(f"A Sentry DSN is still in {left}: extend scrub() to remove it")


def check_internal_details(repo):
    """Stop the sync if the package has internal details in it.

    Nothing is committed or pushed: remove them by hand (as for 3.59.0) and
    commit, or wait for a release with comet-python-client#2800 in it.
    """
    found = []
    for root, _, files in os.walk(os.path.join(repo, PACKAGE)):
        for name in files:
            if not name.endswith(".py"):
                continue
            file_path = os.path.join(root, name)
            with open(file_path, encoding="utf-8", errors="ignore") as fp:
                for lineno, line in enumerate(fp, 1):
                    if INTERNAL_DETAILS.search(line):
                        found.append(f"{os.path.relpath(file_path, repo)}:{lineno}")
    if found:
        sys.exit(
            "Internal details (author names, Jira keys, staging URL, home "
            "paths) are in the synced package; nothing was committed:\n  "
            + "\n  ".join(found)
        )


def main():
    parser = argparse.ArgumentParser(
        prog="update_repo",
        description="Sync the public comet-python-sdk repo from a PyPI release",
    )
    parser.add_argument(
        "path_to_repo", nargs="?", default=".",
        help="path to the local clone of comet-python-sdk (default: .)",
    )
    parser.add_argument(
        "--version", help="comet-ml version to sync (default: latest on PyPI)"
    )
    parser.add_argument(
        "--push", action="store_true", help="push the commit and tag to origin"
    )
    parser.add_argument(
        "--scrub-only", action="store_true",
        help="only re-apply scrub() to the comet_ml/ already in the repo",
    )
    args = parser.parse_args()

    repo = os.path.abspath(args.path_to_repo)
    if not os.path.isdir(os.path.join(repo, ".git")):
        sys.exit(f"{repo} is not a git repository")

    if args.scrub_only:
        scrub(repo)
        check_internal_details(repo)
        return

    # Cheap early exit when a specific, already-synced version is requested.
    if args.version and tag_exists(repo, args.version):
        print(f"Version {args.version} is already tagged; nothing to do.")
        return

    with tempfile.TemporaryDirectory(prefix="comet-sync-") as workdir:
        extract_dir = download_wheel(args.version, workdir)
        version = read_version(extract_dir)

        if tag_exists(repo, version):
            print(f"Version {version} is already tagged; nothing to do.")
            return

        src = os.path.join(extract_dir, PACKAGE)
        dest = os.path.join(repo, PACKAGE)
        if not os.path.isdir(src):
            sys.exit(f"Wheel does not contain a top-level {PACKAGE}/ directory")

        # Replace the whole package so files removed upstream disappear here too.
        print(f"Replacing {dest} with {PACKAGE} {version} from the wheel...")
        shutil.rmtree(dest, ignore_errors=True)
        shutil.copytree(
            src, dest, ignore=shutil.ignore_patterns("__pycache__", "*.pyc")
        )
    scrub(repo)
    check_internal_details(repo)

    run(["git", "add", "-A", "--", PACKAGE], cwd=repo)
    staged = subprocess.run(
        ["git", "diff", "--cached", "--quiet"], cwd=repo
    ).returncode != 0
    if staged:
        run(["git", "commit", "-m", f"comet_ml {version}"], cwd=repo)
    else:
        print("No file changes; tagging the current commit.")
    run(["git", "tag", "-a", version, "-m", f"comet_ml {version}"], cwd=repo)

    if args.push:
        branch = run(["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=repo,
                     capture=True)
        run(["git", "push", "origin", branch, f"refs/tags/{version}"], cwd=repo)
    else:
        print("Not pushing (use --push).")

    print(f"Done: synced comet_ml {version}")


if __name__ == "__main__":
    main()
