PYTHON ?= python3
MAP ?= maps/02_simple_fork.txt

VENV_DIRS = .venv,venv,env
VENV_REGEX = (^|/)(\.?venv|env)/

TITLE = @printf "\033[1;36m==> %s\033[0m\n" >&2

.PHONY: install run viewer debug clean lint lint-strict

install:
	$(TITLE) "Installing dependencies"
	$(PYTHON) -m pip install -r requirements.txt

run:
	$(TITLE) "Running the simulation on $(MAP)"
	$(PYTHON) fly_in.py $(MAP)

viewer:
	$(TITLE) "Opening the graphical viewer"
	$(PYTHON) fly_in.py --gui

debug:
	$(TITLE) "Debugging $(MAP) with pdb"
	$(PYTHON) -m pdb fly_in.py $(MAP)

clean:
	$(TITLE) "Cleaning caches"
	find . -type d -name __pycache__ -prune -exec rm -rf {} +
	rm -rf .mypy_cache .pytest_cache

lint:
	$(TITLE) "flake8"
	$(PYTHON) -m flake8 . --extend-exclude=$(VENV_DIRS)
	$(TITLE) "mypy"
	$(PYTHON) -m mypy . --warn-return-any --warn-unused-ignores --ignore-missing-imports --disallow-untyped-defs --check-untyped-defs --exclude '$(VENV_REGEX)'

lint-strict:
	$(TITLE) "flake8"
	$(PYTHON) -m flake8 . --extend-exclude=$(VENV_DIRS)
	$(TITLE) "mypy --strict"
	$(PYTHON) -m mypy . --strict --exclude '$(VENV_REGEX)'