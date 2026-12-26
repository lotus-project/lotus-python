# Publishing the official Lotus SDK

The package is named `lotus-project-sdk`. Only a maintainer authorized by Lotus
Project should register and publish this distribution. Do not use a personal or
unrelated project token.

## One-time setup: PyPI Trusted Publishing

Sign in to the intended, authorized PyPI account (with verified email and 2FA).
For the first release, open [PyPI account publishing](https://pypi.org/manage/account/publishing/)
and add a pending GitHub Trusted Publisher:

| Field | Value |
| --- | --- |
| PyPI project name | `lotus-project-sdk` |
| Repository owner | `lotus-project` |
| Repository name | `lotus-python` |
| Publishing workflow | `publish.yml` |
| Environment | `pypi` |

Follow [PyPI's official pending-publisher guide](https://docs.pypi.org/trusted-publishers/creating-a-project-through-oidc/).
The project is created by the first successful publication, not by adding the
pending publisher; the name is not reserved in the interim. Do not paste tokens
or passwords into GitHub, the repository or chat.

## Release

1. Check that CI is green and the `main` commit is the intended version.
2. In [Actions → Publish to PyPI](https://github.com/lotus-project/lotus-python/actions/workflows/publish.yml),
   choose `main` and enter the exact version from `pyproject.toml`. Leave `publish`
   unchecked for a dry run; this builds, validates and tests both artifacts only.
3. After confirming the pending Trusted Publisher, select `publish` and start the
   workflow for the same approved version. The separate publish job receives the
   already tested distributions and uses ephemeral OIDC credentials; it does not
   build or retrieve other source code with publishing permissions.
4. Verify the [official PyPI release](https://pypi.org/project/lotus-project-sdk/)
   and install the exact new version in a clean environment.

Only the workflow on `main` may build or publish. Keep the `pypi` GitHub Actions
environment restricted to approved release branches, and review any change to the
workflow before releases. No long-lived PyPI token is required.
