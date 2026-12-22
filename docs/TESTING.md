# Testing

> Technical reference for [Hidden Opportunities Agent](../README.md).

## Running Tests

```bash
# Backend (seed once: several modules read the demo database)
python scripts/seed_db.py
python -m pytest                          # full suite
python -m pytest --cov                    # with coverage; fails below 90%
ruff check .

# Frontend
cd frontend
npm test                                  # Vitest
npm run coverage                          # with coverage thresholds
npm run build                             # type-check + build
```

**Test isolation:** tests that write to the database use a temporary one, and external services are mocked. The older data-source and daily-job tests read the seeded demo database.

| File | What it covers |
|---|---|
| `test_sprint0.py` – `test_sprint7.py` | The features as first built: seeding, rules, scoring, alerts, proposals, autonomy, ML, text signals, negotiation |
| `test_audit_fixes.py` | One regression test or more per audited defect |
| `test_api.py` | Every router except contracts, over HTTP |
| `test_integrations.py` | Production-mode integrations with fake providers; CLI scripts; webhooks |
| `test_contracts.py` | Contract extraction, review, renewals, consent gate. One test runs real OCR and is skipped without `TOMD_PYTHON` |
| `test_docs.py` | The documentation against the code (below) |

At the time of writing: 536 backend tests (535 run by default), 94% line coverage; 29 frontend tests,
92% of lines. `python -m pytest --co -q` gives the current count.

Frontend tests cover the API client, navigation to every page and the interactive behaviour of the
main screens.

### Documentation tests

`tests/test_docs.py` fails when README.md or `docs/*.md` say something the code contradicts: broken links,
anchors or images; file paths that do not exist; documented endpoints missing from the API; `from … import`
snippets that cannot run; script flags that do not exist; environment variables nothing reads; log files
the code does not write; and wrong counts of routers, pages and tables. When it fails, fix whichever side
is wrong.

### GitHub Actions

| Workflow | Runs on | Does |
|---|---|---|
| `ci.yml` | PRs, pushes to `master` | ruff, backend tests + coverage, frontend tests + build |
| `codeql.yml` | PRs and pushes to `master`, weekly | Security analysis (Python, TypeScript, workflows) |
| `claude-code-review.yml` | PRs from this repository | Claude reviews the diff |
| `claude.yml` | `@claude` mentions by collaborators | Claude answers or implements |

Both Claude workflows need the `ANTHROPIC_API_KEY` repository secret. Dependabot opens weekly update PRs.
