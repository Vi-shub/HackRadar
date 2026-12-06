.PHONY: install test morning evening

install:
	python -m pip install -r requirements.txt

test:
	python -m pytest -q

morning:
	python -m app.cli --slot morning

evening:
	python -m app.cli --slot evening
