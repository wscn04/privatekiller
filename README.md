# Privatekiller

**Privatekiller** is a standalone static analysis (SAST) CLI for detecting accidental sensitive data exposure (payment card data, PII, credentials, and tokens) flowing into application logs across **PHP, Go, TypeScript, and JavaScript** codebases.

Built on `tree-sitter` AST parsing and configurable YAML rule definitions, it traces sensitive sources through local assignments and context propagation into logging sinks, helping engineering teams catch compliance and privacy leaks before they reach production.

## Key Features

- **Multi-Language AST & Dataflow Analysis**
  - Supports **PHP**, **Go** (with repository-wide struct type indexing), **TypeScript**, and **JavaScript** via `tree-sitter`.
  - Tracks sensitive identifiers, struct/class annotations, and variable propagation into logging sinks rather than relying solely on brittle regex matching.
- **Configurable Rules & Dictionary**
  - Shared whole-word sensitive field dictionary (`rules/dictionary.yaml`) with `camelCase`/`snake_case` splitting and plural folding (e.g., `password`, `token`, `card_number`, `pan`, `cvv`, `iban`, `ssn`, `email`, `phone`, `jwt`).
  - Language-specific source and sink YAML rules under `rules/{go,javascript,php}/`, extensible via `--rules-dir`, `--profile`, or repository `.privatekiller.yml` settings.
- **CI/CD & DevSecOps Workflow Ready**
  - **Multiple Report Formats**: `console`, `json`, `sarif`, and `gitlab` (GitLab Code Quality), with multi-format output via `--output-dir`.
  - **Incremental Scanning**: `--changed-since <git-ref>` scans only modified files against a base branch while preserving full Go type context.
  - **Baseline & Suppression**: Generate baselines (`privatekiller baseline`) to track only newly introduced findings, filter by `--min-severity`, and enforce warning/blocking exit codes (`--mode warning|blocking`).
  - **Precision Review Sampling**: Built-in `review-sample` and `review-summary` commands for reproducible manual audit sampling on scan reports.

## Quick Start

Requires **Python 3.11+**.

```sh
python -m pip install .

# Scan a local repository (console output)
privatekiller scan /path/to/source

# Scan only files changed since origin/main and output SARIF + JSON
privatekiller scan --changed-since origin/main --repo . --format sarif --format json --output-dir ./reports

# Enforce blocking mode in CI with a baseline file
privatekiller scan . --baseline .privatekiller-baseline.json --mode blocking
```

### CLI Subcommands

| Command | Purpose |
| :--- | :--- |
| `privatekiller scan` | Scan files/directories and output console, JSON, SARIF, or GitLab reports |
| `privatekiller baseline` | Record existing findings into a baseline JSON file |
| `privatekiller review-sample` | Draw a reproducible random sample from a JSON scan report for review |
| `privatekiller review-summary` | Summarize manual review labels |

Run `privatekiller <subcommand> --help` for full options.

## Repository Structure

```text
├── rules/                  # Bundled generic YAML rules (dictionary, sources, sinks)
├── src/privatekiller/      # Core CLI, AST parsers, taint/dataflow analyzer, reporters
│   ├── parser/             # tree-sitter language parsers (PHP, Go, JS/TS)
│   ├── sources/            # Field dictionary, classification & Go type indexing
│   └── reporters/          # Console, JSON, SARIF, GitLab Code Quality formatters
└── tests/                  # Synthetic positive/negative test corpus and unit tests
```

## Development & Testing

```sh
python -m pip install '.[dev]'
python -m pytest
ruff check .
ruff format --check .
```

> **Note**: This repository contains the standalone scanner engine, generic language rules, and a synthetic positive/negative test corpus.
