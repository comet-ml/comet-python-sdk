# Security Policy

We take security bugs in the Comet SDK seriously, and we appreciate the work of
researchers who report them responsibly. This document explains how to reach us
privately and what happens after you do.

## Reporting a vulnerability

**Please do not report security vulnerabilities in public GitHub issues,
discussions, or pull requests.**

Report them through
[GitHub's private vulnerability reporting](https://github.com/comet-ml/comet-python-sdk/security/advisories/new).
The report is visible only to you and the maintainers, and we use that advisory
to discuss details, develop a fix, and coordinate public disclosure with you.

If you are unable to use GitHub Security Advisories, email **<support@comet.com>**.

### What to include

The more of this you can provide, the faster we can triage:

- The type of issue (credential exposure, code execution, path traversal,
  injection, unsafe deserialization, ...)
- The affected `comet-ml` version (`python -c "import comet_ml; print(comet_ml.__version__)"`),
  or the file in this repository
- Whether you used Comet Cloud (`comet.com`) or a self-hosted server
- Step-by-step reproduction instructions, and proof-of-concept code if you have it
- The impact, and how you think an attacker would use it

### What to expect

We will acknowledge your report, assess it, and keep you updated as we work on a
fix. How long that takes depends on the severity and complexity of the issue.

We will credit you in the published advisory unless you prefer to remain anonymous.
Please give us a chance to ship a fix before disclosing publicly.

## Scope

This repository is a read-only copy of the `comet_ml` package as published on
[PyPI](https://pypi.org/project/comet-ml/), plus agent skills and examples.
SDK code is not developed here: fixes are made upstream and arrive with the next
release.

| Component | In scope |
| --- | --- |
| The `comet_ml` Python SDK (`comet_ml/`) | Yes |
| The agent skills (`skills/`) and examples (`examples/`) | Yes |
| This repository's sync workflow and scripts | Yes |
| Comet Cloud and self-hosted Comet servers | Yes, report them here too |

## Supported versions

Security fixes land in the next `comet-ml` release rather than being backported.
Only the latest release is supported. Upgrade with `pip install -U comet-ml`
before reporting, and check whether the issue still exists.

## Learn more

For Comet's certifications, subprocessors, and security documentation, see the
[Comet Trust Center](https://trust.comet.com).
