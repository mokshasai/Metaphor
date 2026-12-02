.PHONY: install run test forms versions
install:
	python -m pip install -r requirements.txt
run:
	python run_web.py
test:
	python -m pytest -q tests
forms:
	@echo 'Usage: python -m scripts.process_forms "path/to/form_export.xlsx"'
versions:
	python -m scripts.list_versions
