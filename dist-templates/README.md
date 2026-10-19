# icd11-mozc {version}

ICD-11 の精神・行動・神経発達の疾患（第06章、CDDR で再掲される他章の分類）、睡眠・覚醒障害（第07章）、性の健康に関連する状態（第17章）の分類名を Mozc で変換するための辞書です。

生成元: {source}

## ユーザ辞書（`user/`）

Mozc の辞書ツールで「インポート」してください（`読み<TAB>表記<TAB>品詞<TAB>コメント`）。必要なものだけで構いません。

| ファイル | 内容 |
|---|---|
| `icd11.txt` | 分類名（かな → 分類名） |
| `icd11-specified.txt` | specifier 付き・other specified などの分類名 |
| `icd11-parts.txt` | 分類名に含まれる病名・specifier 単独 |
| `icd11-codes.txt` | コード → 分類名（ローマ字入力のまま小文字で `6a00.z` と打って変換） |
| `icd11-en.txt` | かな → 英語名 |
{index_row}
候補ウィンドウの用例欄に ICD-11 コードと英語名（英語名の辞書では日本語名）が表示されます。

コードは **ローマ字入力のまま小文字で** 打って変換してください（例: `6a00.z` → 知的発達症、特定不能、`ha60` → 青年期又は成人期の性別不合）。入力中は `６あ００．ｚ` のように表示されますが、そのまま変換できます。数字の後を大文字にした `6A00` は変換できません。英字で始まるコード（`HA60` など）は大文字で打つとサジェストから選べますが、出ないこともあるので小文字での変換が確実です。対象は分類（カテゴリ）のコードで、章・Block、拡張コード（`XS…`）は含みません。

## Mozc への組み込み（`mozc/`）

- `dictionary_icd11.txt`: Mozc のシステム辞書と同じ形式です（Mozc UT 辞書と同様）。Mozc のソースの辞書に追加してビルドします。

  ```sh
  cat mozc/dictionary_icd11.txt >> /path/to/mozc/src/data/dictionary_oss/dictionary00.txt
  ```

  品詞 ID（2・3 列目）は Mozc の `src/data/dictionary_oss/id.def` に依存します。この辞書は {id_def}の id.def（`名詞,一般` = {pos_id}）で生成しています。異なる版の Mozc に組み込む場合は、その版の id.def で ID を確認してください。

- `usage_dict_icd11.txt`: 候補ウィンドウにコードを表示するための、Mozc の用例辞書（[japanese-usage-dictionary](https://github.com/hiroyuki-komatsu/japanese-usage-dictionary) の `usage_dict.txt`）への追加分です。ビルドに使う `usage_dict.txt` の末尾に追加してください。追加しなくても変換はできます（コメントが表示されないだけです）。

出典は `NOTICE.md` を参照してください。
