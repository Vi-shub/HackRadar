.PHONY: install test morning afternoon night

install:
	python -m pip install -r requirements.txt

test:
	python -m pytest -q

morning:
	python -m app.cli --slot morning

afternoon:
	python -m app.cli --slot afternoon

night:
	python -m app.cli --slot night
