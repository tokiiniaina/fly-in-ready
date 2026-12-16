PYTHON ?= python3

UV := $(shell command -v uv 2>/dev/null || echo $(PYTHON) -m uv)
MAP ?= maps/02_simple_fork.txt

comma := ,
empty :=
space := $(empty) $(empty)
VENV_FOUND = $(patsubst ./%,%,$(patsubst %/pyvenv.cfg,%,\
	$(shell find . -maxdepth 4 -name pyvenv.cfg 2>/dev/null)))
VENV_NAMES = $(sort .venv venv env $(VENV_FOUND))
VENV_DIRS = $(subst $(space),$(comma),$(VENV_NAMES))
VENV_REGEX = (^|/)($(subst .,\.,$(subst $(space),|,$(VENV_NAMES))))/

TITLE = @printf "\033[1;36m==> %s\033[0m\n" >&2

.PHONY: install run viewer debug clean lint lint-strict

install:
	$(TITLE) "Installing dependencies"
	@command -v uv >/dev/null 2>&1 || $(PYTHON) -m pip install --user uv
	$(UV) sync --locked

run:
	$(TITLE) "Running the simulation on $(MAP)"
	$(UV) run python fly_in.py $(MAP)

viewer:
	$(TITLE) "Opening the graphical viewer"
	$(UV) run python fly_in.py --gui

debug:
	$(TITLE) "Debugging $(MAP) with pdb"
	$(UV) run python -m pdb fly_in.py $(MAP)

clean:
	$(TITLE) "Cleaning caches"
	find . -type d -name __pycache__ -prune -exec rm -rf {} +
	rm -rf .mypy_cache .pytest_cache

lint:
	$(TITLE) "flake8"
	$(UV) run flake8 . --extend-exclude=$(VENV_DIRS)
	$(TITLE) "mypy"
	$(UV) run mypy . --warn-return-any --warn-unused-ignores --ignore-missing-imports --disallow-untyped-defs --check-untyped-defs --exclude '$(VENV_REGEX)'

lint-strict:
	$(TITLE) "flake8"
	$(UV) run flake8 . --extend-exclude=$(VENV_DIRS)
	$(TITLE) "mypy --strict"
	$(UV) run mypy . --strict --exclude '$(VENV_REGEX)'