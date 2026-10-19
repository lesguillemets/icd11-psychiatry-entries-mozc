RUN := uv run --frozen
SRC := $(wildcard src/icd11_mozc/*.py)
DATA := data/001699170.xlsx data/001637934.xlsx data/icd11-cddr.txt

.PHONY: all terms user system todo changes check clean

all: user system

terms: build/terms.tsv

USER_DICTS := $(addprefix build/user/,icd11.txt icd11-specified.txt icd11-parts.txt icd11-codes.txt icd11-en.txt)
READINGS := readings/readings.tsv
SYSTEM_FILES := build/mozc/dictionary_icd11.txt build/mozc/usage_dict_icd11.txt
# id.def of the Mozc to build the dictionary into (part-of-speech ids differ
# between versions).
MOZC_ID_DEF ?= third_party/mozc/id.def

build/terms.tsv build/index_terms.tsv &: $(DATA) config/enumerations.txt config/specifiers.txt $(SRC) pyproject.toml uv.lock
	$(RUN) icd11-mozc extract

user: $(USER_DICTS)

$(USER_DICTS) &: build/terms.tsv build/index_terms.tsv $(READINGS) config/dictionary.toml third_party/mozc/romanji-hiragana.tsv $(SRC)
	$(RUN) icd11-mozc user-dict

system: $(SYSTEM_FILES)

$(SYSTEM_FILES) &: build/terms.tsv build/index_terms.tsv $(READINGS) config/dictionary.toml third_party/mozc/romanji-hiragana.tsv $(MOZC_ID_DEF) $(SRC)
	$(RUN) icd11-mozc system-dict --id-def $(MOZC_ID_DEF)

# Move accepted lines of readings/todo.tsv into readings/readings.tsv and
# regenerate the todo list.
todo: build/terms.tsv
	$(RUN) icd11-mozc readings sync

# Registered readings that differ from Sudachi's drafts (for reviewing
# conversion errors later).
changes: build/reading-changes.tsv

build/reading-changes.tsv: build/terms.tsv build/index_terms.tsv readings/readings.tsv readings/units.tsv config/dictionary.toml $(SRC)
	$(RUN) icd11-mozc readings changes > $@

data/icd11-cddr.txt: data/icd11-cddr.pdf
	pdftotext $< $@

check:
	$(RUN) ruff format --check src
	$(RUN) ruff check src
	$(RUN) pyright src

clean:
	rm -rf build
