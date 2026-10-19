RUN := uv run --frozen
SRC := $(wildcard src/icd11_mozc/*.py)
DATA := data/001699170.xlsx data/001637934.xlsx data/icd11-cddr.txt

.PHONY: all terms todo check clean

all: terms

terms: build/terms.tsv

build/terms.tsv: $(DATA) $(SRC) pyproject.toml uv.lock
	$(RUN) icd11-mozc extract

# Move accepted lines of readings/todo.tsv into readings/readings.tsv and
# regenerate the todo list.
todo: build/terms.tsv
	$(RUN) icd11-mozc readings sync

data/icd11-cddr.txt: data/icd11-cddr.pdf
	pdftotext $< $@

check:
	$(RUN) ruff format --check src
	$(RUN) ruff check src
	$(RUN) pyright src

clean:
	rm -rf build
