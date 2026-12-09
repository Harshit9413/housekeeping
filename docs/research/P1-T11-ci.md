# P1-T11 research: CI on GitHub Actions (2026-12-09)

CI (continuous integration) is a robot on GitHub. On every push it runs the same checks we run with `make check`, on a clean machine.

## What our checks need

`make check` runs scripts/check.sh: the phase file check (plain Python), `uv run pytest` and `npm --prefix web run build`. The tests start a throwaway PostgreSQL in Docker (testcontainers, tests/conftest.py). They make their own fake passwords, so CI needs **no secrets**.

## Facts

| # | Fact | Source | How read |
|---|---|---|---|
| 1 | Latest releases: actions/checkout v7.0.1 (2026-07-20), actions/setup-node v7.2.0 (2026-12-02), astral-sh/setup-uv v10.4.2 (2026-12-03) | GitHub API `repos/<repo>/releases/latest`, checked 2026-12-09 | fetched |
| 2 | Commits for those tags: checkout `3d3c42e5aac5ba805825da76410c181273ba90b1`, setup-node `8fccf151e3ba8038c300f83b40c8fd1e94f9c5ce`, setup-uv `36300bab3f61b84e19f32b6bd26b7897f3c7e951` | GitHub API `repos/<repo>/commits/<tag>` | fetched |
| 3 | The ubuntu-24.04 runner (image 20261129.29.1) has Docker Server 28.0.4, Docker Compose 2.38.2 and Python 3.12.3. The `ubuntu-latest` label moved to Ubuntu 26.04 in November 2026. | actions/runner-images, images/ubuntu/Ubuntu2404-Readme.md | fetched |
| 4 | GitHub says to pin actions to a full commit SHA (a fixed fingerprint of the code), because a tag can be moved to other code | docs.github.com/en/actions/reference/security/secure-use | fetched (one paragraph matched) |
| 5 | setup-uv has `version` and `enable-cache` inputs | astral-sh/setup-uv README | fetched |
| 6 | setup-node has `node-version`, `cache` and `cache-dependency-path` inputs. For jobs with high privileges it advises turning off automatic caching. | actions/setup-node README | fetched |
| 7 | `uv run --locked` fails if uv.lock would change; the same switch can be set with the env value `UV_LOCKED` (help shows `[env: UV_LOCKED=]`) | `uv help run` (uv 0.13.6, local) | local command output |

## Choices [OWN]

- **Runner `ubuntu-24.04`, not `ubuntu-latest`.** We know what is on 24.04 (fact 3). `latest` has just moved to 26.04, which we have not checked.
- **Actions pinned by commit**, with the version tag in a comment (fact 4).
- **Read-only token** (`permissions: contents: read`) and `persist-credentials: false`. The job does not keep a token after checkout. It cannot push or write anything.
- **Same tool versions as here:** uv 0.13.6, Node 22. Install with `npm ci`, and let `uv run` install the Python packages with `UV_LOCKED=1` (same as `--locked`, fact 7), so a lock file out of step fails CI instead of being changed quietly.
- **Runs on every push** (task row) and by hand (`workflow_dispatch`). Pull requests from other people's forks are skipped on purpose (YAGNI: one owner).
- **One job runs `make check`.** CI runs the exact command you run, so the two cannot drift apart.

## Not verified

- The workflow has not run on GitHub yet. That needs a push, and you must approve it first. Only local proof exists (see the P1-T11 QA report).
- The repo is **public**, so anyone can read the CI logs. The tests use fake data only, and the logs mask PINs and passwords (api/logs.py). So nothing private should show.
