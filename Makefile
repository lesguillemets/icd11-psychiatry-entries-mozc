RUN := uv run --frozen
SRC := $(wildcard src/icd11_mozc/*.py)
DATA := data/001699170.xlsx data/001637934.xlsx
ROMAJI_TSV := data/mozc/romanji-hiragana.tsv

.PHONY: all fetch update-mozc terms user system dist todo changes cddr-codes check clean

all: user system

terms: build/terms.tsv

USER_DICTS := $(addprefix build/user/,icd11.txt icd11-specified.txt icd11-parts.txt icd11-codes.txt icd11-en.txt)
READINGS := readings/readings.tsv
SYSTEM_FILES := build/mozc/dictionary_icd11.txt build/mozc/usage_dict_icd11.txt
# id.def of the Mozc to build the dictionary into (part-of-speech ids differ
# between versions). By default, that of the Mozc commit in data/mozc-commit.
MOZC_ID_DEF ?= data/mozc/id.def

build/terms.tsv build/index_terms.tsv &: $(DATA) config/cddr_secondary.txt config/enumerations.txt config/specifiers.txt $(SRC) pyproject.toml uv.lock
	$(RUN) icd11-mozc extract

user: $(USER_DICTS)

$(USER_DICTS) &: build/terms.tsv build/index_terms.tsv $(READINGS) config/dictionary.toml $(ROMAJI_TSV) $(SRC)
	$(RUN) icd11-mozc user-dict

system: $(SYSTEM_FILES)

$(SYSTEM_FILES) &: build/terms.tsv build/index_terms.tsv $(READINGS) config/dictionary.toml $(ROMAJI_TSV) $(MOZC_ID_DEF) $(SRC)
	$(RUN) icd11-mozc system-dict --id-def $(MOZC_ID_DEF)

# Archive of the dictionaries for distribution (build/dist/).
dist: user system
	$(RUN) icd11-mozc dist --id-def $(MOZC_ID_DEF)

# Move accepted lines of readings/todo.tsv into readings/readings.tsv and
# regenerate the todo list.
todo: build/terms.tsv build/index_terms.tsv
	$(RUN) icd11-mozc readings sync

# Registered readings that differ from Sudachi's drafts (for reviewing
# conversion errors later).
changes: build/reading-changes.tsv

build/reading-changes.tsv: build/terms.tsv build/index_terms.tsv readings/readings.tsv readings/units.tsv config/dictionary.toml $(SRC)
	$(RUN) icd11-mozc readings changes > $@

# Source data. The URLs are hard-coded here and must be kept in sync with
# data/data_sources.json by hand. Files already in data/ are never
# re-downloaded (delete them to fetch again).
URL_ALL_INDEX_TERMS := https://www.mhlw.go.jp/content/10700000/001699170.xlsx
URL_BASIC_TABLE := https://www.mhlw.go.jp/content/10700000/001637934.xlsx
URL_CDDR := https://iris.who.int/server/api/core/bitstreams/dcf73611-9e0f-4d5c-85f6-85a58b0da6de/content

fetch: $(DATA) $(ROMAJI_TSV) data/mozc/id.def

data/001699170.xlsx:
	curl -fsSL --retry 3 -o $@.part $(URL_ALL_INDEX_TERMS) && mv $@.part $@

data/001637934.xlsx:
	curl -fsSL --retry 3 -o $@.part $(URL_BASIC_TABLE) && mv $@.part $@

data/icd11-cddr.pdf:
	curl -fsSL --retry 3 -o $@.part $(URL_CDDR) && mv $@.part $@

# Files of Mozc, from the commit recorded in data/mozc-commit (tracked by git,
# so that the same commit of this repository gives the same dictionaries).
# They are fetched again whenever data/mozc-commit changes.
MOZC_REPO := https://github.com/google/mozc
MOZC_RAW = https://raw.githubusercontent.com/google/mozc/$$(cat data/mozc-commit)

data/mozc/id.def: data/mozc-commit
	mkdir -p $(@D)
	curl -fsSL --retry 3 -o $@.part $(MOZC_RAW)/src/data/dictionary_oss/id.def && mv $@.part $@

$(ROMAJI_TSV): data/mozc-commit
	mkdir -p $(@D)
	curl -fsSL --retry 3 -o $@.part $(MOZC_RAW)/src/data/preedit/romanji-hiragana.tsv && mv $@.part $@

# Record the latest commit of Mozc in data/mozc-commit and fetch its files.
# Commit data/mozc-commit afterwards.
update-mozc:
	git ls-remote $(MOZC_REPO) refs/heads/master | cut -f1 > data/mozc-commit.part
	test -s data/mozc-commit.part
	cmp -s data/mozc-commit.part data/mozc-commit && rm data/mozc-commit.part || mv data/mozc-commit.part data/mozc-commit
	$(MAKE) $(ROMAJI_TSV) data/mozc/id.def
	@echo "Mozc commit: $$(cat data/mozc-commit)"

# The CDDR only determines the scope, through config/cddr_secondary.txt,
# which is maintained by hand. This target is kept only to reproduce the
# extraction of its codes: it writes build/cddr_codes.txt and
# build/cddr_secondary.txt and compares the latter with the config.
cddr-codes: data/icd11-cddr.txt data/001699170.xlsx
	$(RUN) icd11-mozc cddr-codes

data/icd11-cddr.txt: data/icd11-cddr.pdf
	pdftotext $< $@

check:
	$(RUN) ruff format --check src
	$(RUN) ruff check src
	$(RUN) pyright src

clean:
	rm -rf build
