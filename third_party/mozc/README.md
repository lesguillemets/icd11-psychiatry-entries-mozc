Files copied from [Mozc](https://github.com/google/mozc) (BSD-3-Clause, see
LICENSE), commit 0136c35782536cb43d710575c311cd4185982738:

- `romanji-hiragana.tsv` — `src/data/preedit/romanji-hiragana.tsv`, used to
  compute what Mozc receives when an ICD-11 code is typed in romaji mode.
- `id.def` — `src/data/dictionary_oss/id.def`, the part-of-speech ids of the
  system dictionary. Ids differ between Mozc versions: when building for
  another version, pass that version's id.def (`make MOZC_ID_DEF=...`).
