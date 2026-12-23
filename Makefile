.PHONY: setup check-node audit test-agent lint-agent format-agent type-agent check-agent check-evals check-site static-artifact test-static-artifact check e2e

PYTHON ?= python3
export PYTEST_DISABLE_PLUGIN_AUTOLOAD ?= 1

test-agent:
	cd agent && uv run --locked coverage run -m pytest -q
	cd agent && uv run --locked coverage report

lint-agent:
	cd agent && uv run --locked ruff check .
	cd agent && uv run --locked vulture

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

check-site:
	$(PYTHON) scripts/build_site.py --check
	$(PYTHON) scripts/check_site_report.py
	$(PYTHON) scripts/check_site_renderer.py
	$(PYTHON) contracts/portfolio-primitives-verifier-v4.py verify-publication-kit --repo-root .

static-artifact:
	@test -n "$(REVISION)" && test -n "$(ARTIFACT_STORE)" && test -n "$(ARTIFACT_RECEIPTS)" || \
		{ echo "Set REVISION, ARTIFACT_STORE and ARTIFACT_RECEIPTS"; exit 2; }
	$(PYTHON) scripts/build_static_artifact.py --revision "$(REVISION)" \
		--output "$(ARTIFACT_STORE)" --receipts "$(ARTIFACT_RECEIPTS)"

test-static-artifact:
	uv run --locked --project agent python -m pytest -q scripts/tests -p no:cacheprovider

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

check: check-agent check-site test-static-artifact check-node

e2e:
	@bash scripts/integration/run_e2e.sh
