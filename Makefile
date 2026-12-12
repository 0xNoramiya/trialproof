PYTHON ?= $(if $(wildcard .venv/bin/python),.venv/bin/python,python)
ARCHIVE ?= data/raw/Complete_dataset.zip
export UV_CACHE_DIR ?= $(CURDIR)/.uv-cache
.PHONY: setup data test integration doctor replay
setup:
	@python -c 'import sys; assert sys.version_info >= (3,11)'
	@uv --version
	@command -v docker || command -v graph-node
	@if test -f uv.lock; then uv lock --check; else uv lock; fi
	uv sync --frozen
	@.venv/bin/python -c 'import os; print("Missing settings:", [k for k in ("MAX_USD","MODEL_REVISION","MODEL_API_KEY") if not os.getenv(k)])'
data:
	$(PYTHON) -m trialproof.data "$(ARCHIVE)"
test:
	$(PYTHON) -m unittest discover -s tests -p 'test_*.py' -v
integration:
	$(PYTHON) -m tests.integration.gate
doctor: integration
	$(PYTHON) -m trialproof.doctor
replay:
	$(PYTHON) -m trialproof.eval.report "$(RUN)"

.PHONY: models smoke
models:
	$(PYTHON) -m trialproof.models
smoke: data models
	$(PYTHON) -c 'from trialproof.eval.pipeline import smoke; smoke()'

.PHONY: dev
dev: data models
	$(PYTHON) -u -c 'from trialproof.eval.pipeline import dev; dev()'
