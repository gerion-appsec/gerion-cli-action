# gerion-cli-action

Official GitHub Action for running [Gerion](https://gerion.dev) security scans in your workflows.

## Usage

```yaml
- uses: gerion-appsec/gerion-cli-action@v1
  with:
    api-url: ${{ vars.GERION_API_URL }}
    api-key: ${{ secrets.GERION_API_KEY }}
```

## Inputs

| Input | Required | Default | Description |
|---|---|---|---|
| `scan-type` | No | `all` | `all` \| `secrets` \| `sca` \| `iac` \| `sast` \| `cbom` (cryptographic inventory of Java, Kotlin and Python code; needs CLI 2.1.0) |
| `code-path` | No | `.` | Path to scan, relative to `GITHUB_WORKSPACE` |
| `api-url` | No | — | Gerion API Gateway URL |
| `api-key` | No | — | Gerion M2M API key |
| `output-format` | No | — | `json` \| `markdown` \| `sarif` |
| `output-file` | No | — | Output file path (relative to `GITHUB_WORKSPACE`) |
| `log-level` | No | `info` | `debug` \| `info` \| `warning` \| `error` |
| `timeout` | No | `180` | Per-scanner timeout in seconds |
| `fail-on` | No | — | Minimum severity that fails the scan: `critical`, `high`, `medium`, `low` |

## Outputs

| Output | Description |
|---|---|
| `findings-file` | Absolute path to the output file (only set when `output-file` is provided) |
| `exit-code` | Exit code from the CLI (`0` = success, `1` = execution error, `2` = invalid usage, `3` = findings threshold, `4` = API delivery failure) |

## Examples

### Minimal — send to Gerion API

```yaml
name: Security Scan

on: [push, pull_request]

jobs:
  scan:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: gerion-appsec/gerion-cli-action@v1
        with:
          api-url: ${{ vars.GERION_API_URL }}
          api-key: ${{ secrets.GERION_API_KEY }}
```

### SARIF upload to GitHub Advanced Security

```yaml
name: Security Scan

on: [push, pull_request]

jobs:
  scan:
    runs-on: ubuntu-latest
    permissions:
      contents: read
      security-events: write
    steps:
      - uses: actions/checkout@v4
      - uses: gerion-appsec/gerion-cli-action@v1
        with:
          output-format: sarif
          output-file: gerion-results.sarif
      - uses: github/codeql-action/upload-sarif@v3
        if: always()
        with:
          sarif_file: gerion-results.sarif
```

### JSON output + archive artifact

```yaml
- uses: gerion-appsec/gerion-cli-action@v1
  with:
    output-format: json
    output-file: gerion-results.json

- uses: actions/upload-artifact@v4
  with:
    name: gerion-results
    path: gerion-results.json
```

### Scan a subdirectory

```yaml
- uses: gerion-appsec/gerion-cli-action@v1
  with:
    code-path: backend/
    api-url: ${{ vars.GERION_API_URL }}
    api-key: ${{ secrets.GERION_API_KEY }}
```

## CI metadata and exit status

The action forwards GitHub run, repository, branch, author and commit variables,
including `GITHUB_RUN_ID` for per-run scan history. For pull request events it
mounts the GitHub event JSON read-only so the CLI can use the PR head commit.
It also forwards manual `GERION_*` metadata overrides and `GERION_CLIENT_ID`.
The workspace is mounted at `/code`; scan and output paths are relative to it.

Use `fail-on: high` to fail when findings reach high or critical severity. The
CLI reports all detected conditions and uses precedence `1 > 3 > 4`. The action
preserves the CLI exit status in its `exit-code` output even when the step fails.
These codes require a CLI image containing the updated exit-code contract.

Local wrapper checks (no Docker daemon required):

```sh
python3 -m unittest discover -s tests -v  # requires PyYAML
```
