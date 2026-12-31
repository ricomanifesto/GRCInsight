.PHONY: setup check-node audit test-agent lint-agent format-agent type-agent check-agent check-evals check-site static-artifact test-static-artifact check e2e
.PHONY: test-agent-coverage test-agent-site test-publication-kit test-artifact-build test-scripts check-static

PYTHON ?= python3
export PYTEST_DISABLE_PLUGIN_AUTOLOAD ?= 1

# These tests render or check the full archive. They run without coverage
# tracing, so the coverage threshold is met by the other agent tests alone.
AGENT_SITE_TESTS := tests/test_finding_cve_provenance.py tests/test_regulatory_removal.py tests/test_site_builder.py

test-agent: test-agent-coverage test-agent-site

test-agent-coverage:
	cd agent && uv run --locked coverage run -m pytest -q $(addprefix --ignore=,$(AGENT_SITE_TESTS))
	cd agent && uv run --locked coverage report

test-agent-site:
	cd agent && uv run --locked python -m pytest -q -p no:cacheprovider $(AGENT_SITE_TESTS)

lint-agent:
	cd agent && uv run --locked ruff check .
	cd agent && uv run --locked vulture
	cd agent && uv run --locked pip-audit
	$(PYTHON) scripts/check_file_growth.py

format-agent:
	cd agent && uv run --locked black --check .

type-agent:
	cd agent && uv run --locked ty check .
	cd agent && uv run --locked mypy

check-agent: test-agent lint-agent format-agent type-agent check-evals

check-evals:
	uv run --locked --project agent ruff check --config agent/pyproject.toml evals scripts/tests/test_task_evals.py
	uv run --locked --project agent black --check --config agent/pyproject.toml evals scripts/tests/test_task_evals.py
	uv run --locked --project agent mypy --strict --cache-dir /dev/null evals/task_harness.py

setup:
	uv sync --locked --project agent
	npm ci --ignore-scripts --no-audit --no-fund

# Report runs replace this with the stricter form for new reports.
SITE_REPORT_CHECK = $(PYTHON) scripts/check_site_report.py

check-site:
	$(PYTHON) scripts/build_site.py --check
	$(SITE_REPORT_CHECK)
	$(PYTHON) scripts/check_site_renderer.py
	$(PYTHON) contracts/portfolio-primitives-verifier-v6.py verify-publication-kit --repo-root .

static-artifact:
	@test -n "$(REVISION)" && test -n "$(ARTIFACT_STORE)" && test -n "$(ARTIFACT_RECEIPTS)" || \
		{ echo "Set REVISION, ARTIFACT_STORE and ARTIFACT_RECEIPTS"; exit 2; }
	$(PYTHON) scripts/build_static_artifact.py --revision "$(REVISION)" \
		--output "$(ARTIFACT_STORE)" --receipts "$(ARTIFACT_RECEIPTS)"

# The slowest script tests have their own targets, and test-scripts runs
# everything else, so a new test file is always picked up.
SCRIPT_PYTEST := uv run --locked --project agent python -m pytest -q -p no:cacheprovider
PUBLICATION_KIT_TEST := scripts/tests/test_publication.py::test_shared_publication_kit
ARTIFACT_BUILD_TESTS := scripts/tests/test_static_artifact.py

test-static-artifact: test-publication-kit test-artifact-build test-scripts

test-publication-kit:
	$(SCRIPT_PYTEST) $(PUBLICATION_KIT_TEST)

test-artifact-build:
	$(SCRIPT_PYTEST) $(ARTIFACT_BUILD_TESTS)

test-scripts:
	$(SCRIPT_PYTEST) scripts/tests --deselect=$(PUBLICATION_KIT_TEST) --ignore=$(ARTIFACT_BUILD_TESTS)

# The artifact suite also exercises the bundled publication engine. Measure
# coverage separately on the hand-written scheduling code, excluding bundles.
check-node:
	node_modules/.bin/tsc -p publication/tsconfig.json
	node_modules/.bin/eslint publication/src scripts/*.mjs scripts/tests/*.mjs site/static/*.js
	node_modules/.bin/prettier --check scripts/*.mjs scripts/tests/*.mjs package.json eslint.config.mjs knip.json
	node_modules/.bin/knip --include files,exports,types
	node_modules/.bin/jscpd --threshold 1 --min-lines 10 --min-tokens 100 --ignore "**/contracts/*.json" agent/core agent/services agent/runtime_adapter publication/src scripts/*.py scripts/*.mjs site/static/*.js
	npm run test:schedule

audit:
	npm audit --audit-level=high

# Every check except the Python test suites.
check-static: lint-agent format-agent type-agent check-evals check-site check-node

check: check-agent check-site test-static-artifact check-node

e2e:
	@bash scripts/integration/run_e2e.sh
