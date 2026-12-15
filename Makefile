PYTHON ?= $(if $(wildcard .venv/bin/python),.venv/bin/python,python)
ARCHIVE ?= data/raw/Complete_dataset.zip
export UV_CACHE_DIR ?= $(CURDIR)/.uv-cache
.PHONY: setup data test integration doctor replay
setup:
	@python -c 'import sys; assert sys.version_info >= (3,11)'
	@uv --version
	@command -v docker && command -v bwrap && command -v curl
	@if test -f uv.lock; then uv lock --check; else uv lock; fi
	uv sync --frozen
	@.venv/bin/python -c 'from trialproof.local import budget; print("Local CPU model, no API keys. Cap USD", budget().remaining)'
data:
	$(PYTHON) -m trialproof.data "$(ARCHIVE)"
test:
	$(PYTHON) -m unittest discover -s tests -p 'test_*.py' -v
integration:
	$(PYTHON) -m tests.integration.gate
doctor: models integration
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

.PHONY: freeze eval
freeze: test
	$(PYTHON) -m trialproof.eval.freeze freeze
eval:
	$(MAKE) setup
	$(PYTHON) -m trialproof.eval.freeze check
	$(MAKE) data test doctor
	$(PYTHON) -u -m trialproof.eval.freeze eval

.PHONY: resume
resume: models
	$(PYTHON) -u -m trialproof.eval.freeze resume "$(RUN)"

.PHONY: resume-dev
resume-dev: models
	$(PYTHON) -u -c 'from trialproof.eval.pipeline import dev; import sys; dev(sys.argv[1])' "$(RUN)"

.PHONY: site deploy-site
SITE_RUNS ?= tp-d1d2670fec904442821585ed248d956a-fixtures tp-c3abf13392b74864b96257f2c5886b6b tp-ab267e6d201541b7a121e5b4270994d2
SITE_NOTE ?= tp-ab267e6d201541b7a121e5b4270994d2=The first 22 predictions (reused from tp-fae6e1b48b7d4f1cb99824dde428b035) were recorded with the CPU verifier; the remaining predictions ran on a GPU with the same llama.cpp build and model weights. The manifest provider field reads "loopback CPU" for the whole run.
SITE_NOTE_FULL ?= tp-c3abf13392b74864b96257f2c5886b6b=All 800 predictions were served by a GPU (llama.cpp b13171 CUDA build, same Qwen3-1.7B GGUF). The manifest provider field reads "loopback CPU".
site:
	$(PYTHON) -m trialproof.web.export --out site --note '$(SITE_NOTE)' --note '$(SITE_NOTE_FULL)' $(SITE_RUNS)
deploy-site: site
	cd site && vercel deploy --prod --yes

# Static, replay-only preview. Never starts a verifier or replaces a local export.
.PHONY: demo demo-data
PORT ?= 4173
demo-data:
	python3 scripts/demo_data.py
demo: demo-data
	python3 -m http.server $(PORT) --bind 127.0.0.1 --directory site
