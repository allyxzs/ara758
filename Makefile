.PHONY: build test demo grafico serve assets check clean

build:
	./bin/ara758 --version

test:
	python3 -m unittest discover -s tests -v

demo:
	./bin/ara758 demo

grafico:
	./bin/ara758 grafico assets/grafico.svg

serve:
	./bin/ara758 serve

assets:
	python3 tools/make_assets.py

check: test
	./bin/ara758 grafico /tmp/ara758-grafico-check.svg
	diff assets/grafico.svg /tmp/ara758-grafico-check.svg
	./bin/ara758 demo > /dev/null
	./bin/ara758 comparar exemplo/antiga.json exemplo/nova.json > /dev/null

clean:
	find . -name __pycache__ -type d -exec rm -rf {} +
