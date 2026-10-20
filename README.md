# icd11-mozc

ICD-11 の精神・行動・神経発達の疾患（CDDR 収載範囲）と関連章の分類名を、Mozc で変換できるようにする辞書を作ります。

- かな → 分類名（候補ウィンドウにコードを表示）
- ICD-11 コード → 分類名
- かな → 英語名（オプション）

それぞれ Mozc のユーザ辞書としてインポートできる形式と、Mozc に組み込んでビルドするための形式（Mozc UT 辞書と同様）で出力します。

## 対象範囲

- 第06章「精神、行動又は神経発達の疾患群」の全 MMS 分類名（章・Block を含む）
- CDDR の List of categories で第06章に再掲されている他章の分類（8A05.0 原発性チック又はチック障害 など 7 件）
- 第07章「睡眠・覚醒障害群」、第17章「性の健康に関連する状態群」の全 MMS 分類名

索引用語（旧称など）は含めず、MMS 分類名のみを扱います。

## 必要なもの

- [uv](https://docs.astral.sh/uv/)
- `curl`
- `data/` 以下の元データ（取得元は `data/data_sources.json`）。`make` がない場合にダウンロードします（`make fetch` でダウンロードだけ）。
  - `001699170.xlsx`, `001637934.xlsx`（厚生労働省。https://www.mhlw.go.jp/stf/toukei/goriyou/sippei.html も参照）
  - `mozc/id.def`, `mozc/romanji-hiragana.tsv`（[Mozc](https://github.com/google/mozc) の `data/mozc-commit` に記録したコミットのもの。`make update-mozc` でその時点の最新コミットに更新します。更新したら `data/mozc-commit` をコミットしてください）

CDDR は対象範囲を決めるためだけに使います。範囲に効くのは CDDR が第06章に再掲している他章の 7 分類だけなので、そのコードを `config/cddr_secondary.txt` に手で書いて管理しており、通常のビルドに CDDR は不要です。`make cddr-codes` は抽出を再現するためだけのもので、`icd11-cddr.pdf`（WHO、ダウンロードされます）と `pdftotext`（poppler-utils）を使って `build/` にコードを抽出し、`config/cddr_secondary.txt` と比較します。

## ビルド

```sh
make          # build/user/ にユーザ辞書、build/mozc/ に組み込み用ファイルを生成
make terms    # build/terms.tsv（対象用語の一覧）だけを生成
make dist     # 配布用アーカイブ build/dist/icd11-mozc-<version>.tar.gz
make update-mozc  # data/mozc-commit を Mozc の最新コミットにして id.def などを取り直す
make check    # ruff / pyright
make clean
```

`build/` 以下はすべて生成物で、git 管理外です。

## ユーザ辞書

`build/user/` に、Mozc の辞書ツールでインポートできるファイル（`読み<TAB>表記<TAB>品詞<TAB>コメント`）ができます。必要なものだけをインポートしてください。

| ファイル | 内容 | 例 |
|---|---|---|
| `icd11.txt` | 分類名（specifier のないもの、章・Block を含む。other specified を除く） | ちてきはったつしょう → 知的発達症 |
| `icd11-specified.txt` | specifier 付きの分類名、other specified（コード末尾 Y）、修飾として使う分類（`config/specifiers.txt`） | ちてきはったつしょうけいど → 知的発達症、軽度 |
| `icd11-parts.txt` | specifier 付きの分類名に含まれる病名・specifier 単独（コメントなし） | げんざいぶぶんかんかい → 現在部分寛解 |
| `icd11-codes.txt` | コード → 分類名 | 6a00.z → 知的発達症、特定不能 |
| `icd11-en.txt` | かな → 英語名 | ちてきはったつしょう → Disorders of intellectual development |

- コメント（候補ウィンドウの用例欄）には、コードと英語名（`icd11-en.txt` では日本語名）を表示します。Block はコード範囲（`6A00–6A0Z`）、章は `第06章` です。
- 分類名の `、` で区切られた 2 つめ以降は多くが specifier なので、`icd11-specified.txt` に分けています。Mozc のユーザ辞書には語ごとの優先度がないため、ファイルを分けて入れるかどうかで調整します。なお、`鎮静薬、睡眠薬又は抗不安薬` のような列挙の `、` は区切りとみなしません（`config/enumerations.txt`）。other specified の分類名と、`config/specifiers.txt` に挙げた修飾用の分類（6A25 一次性精神症における臨床症状、6A80、6D86、HA40 とその下位）も `icd11-specified.txt` に入れます。同じファイルの `lead` に挙げた前置き（`その他の特定された`、`認知症にみられる` など）は specifier として切り出します。
- `icd11-parts.txt` を入れると、`ちてきはったつしょう、けいど` のように読点を打ちながら入力しても句ごとに変換できます。`特定不能` などの一般的な語も含みます（`軽度`、`重度` など Mozc が元から変換できる語は `config/dictionary.toml` の `[parts]` で除いています）。
- 読みは `、` `・` と括弧書きを除いたものです（`かいりせいやくぶつしようしょう` → `解離性薬物（ケタミン、PCPを含む）使用症`）。

### 設定

`config/dictionary.toml` で次を切り替えられます（変更後に `make`）。

- `[comment]`: コメントの書式。`{label}`（コード、Block のコード範囲、`第06章`）、`{code}`、`{title_ja}`、`{title_en}` が使えます。辞書の種類ごとに指定します。
- `[codes]`: コード変換の候補（例: `"{title_ja}"`, `"{title_ja}（{code}）"`, `"{code}"` を複数並べられる）と、英字で始まるコードの大文字の読みを登録するか。
- `[parts]`: `icd11-parts.txt`（と組み込み用辞書）に単独では登録しない句。`軽度` `重度` など Mozc が元から変換できる一般語を指定します（分類名の一部としては登録されます）。
- `[index_terms]`: 索引用語（旧称・同義語など、約 3,000 語）を `icd11-index.txt` に出すか。有効にすると `make todo` に索引用語の読みの部品も出るので、読みを登録してから使います。

分類名の振り分け（列挙の `、` と修飾用の分類）は `config/enumerations.txt` と `config/specifiers.txt` で指定します。

### コードからの変換

`icd11-codes.txt` を入れると、ICD-11 のコードを打って分類名に変換できます。

**ローマ字入力のまま、小文字で打って変換**してください。Mozc はローマ字入力の規則どおりに読みを組み立てる（英字の一部がかなになる）ので、辞書にはその組み立て後の読みを登録しています。

| 打つキー | 入力中の表示 | Mozc が引く読み | 変換結果 |
|---|---|---|---|
| `6a00.z` | `６あ００．ｚ` | `6あ00.z` | 知的発達症、特定不能 |
| `6c40.2` | `６ｃ４０．２` | `6c40.2` | アルコール依存 |
| `6c4a.0` | `６ｃ４あ。０` | `6c4あ。0` | ニコチンの有害な使用エピソード |
| `ha60` | `は６０` | `は60` | 青年期又は成人期の性別不合 |
| `qe84` | `くぇ８４` | `くぇ84` | 急性ストレス反応 |

- 入力中は全角で表示されますが、そのまま変換すれば構いません。
- `.` は直前がかなのとき `。` になります（`6c4a.0`）。これも辞書側で合わせてあるので、気にせず打ってください。
- 対象は分類（カテゴリ）のコードだけです。章・Block、重症度などの拡張コード（`XS…`）や、`6A25.0&XS5W` のような組み合わせは含みません。
- 候補ウィンドウのコメントにはコードと英語名が出ます。候補として分類名以外（`分類名（コード）` やコードそのもの）を出したい場合や、コメントの書式は `config/dictionary.toml` の `[codes]` `[comment]` で変えられます。
- 入力途中にも、そのコードで始まる下位分類がサジェストに出ることがありますが、網羅的ではありません。

大文字で打つ場合の注意:

- 数字の後を大文字にした `6A00` は変換できません（Mozc が全角数字と半角英字の混ざった読みにするため）。
- 英字で始まるコード（`HA60`, `QE84`, `MB23.H`）は、Shift を押して大文字で打つとサジェストから選べます（大文字入力ではスペースが変換ではなく空白になります）。ただし、より長いコード（`HA00.Z` など）が先に並んで、ちょうどのコードがサジェストに出ないことがあります。確実なのは小文字での変換です。大文字の読みを登録しないようにもできます（`[codes] uppercase = false`）。

コードの読みは Mozc のローマ字表（`data/mozc/romanji-hiragana.tsv`）で、実際に Mozc が組み立てる読みを再現して作っています（`src/icd11_mozc/romaji.py`）。

## Mozc 組み込み用ファイル

`make`（または `make system`）で `build/mozc/` に次のファイルができます。Mozc のソースに追加してビルドするためのものです。

| ファイル | 形式 | 追加先 |
|---|---|---|
| `dictionary_icd11.txt` | `読み<TAB>左文脈ID<TAB>右文脈ID<TAB>コスト<TAB>表記`（Mozc UT 辞書と同じ） | `src/data/dictionary_oss/dictionary*.txt` |
| `usage_dict_icd11.txt` | `読み<TAB>表記<TAB>*<TAB>コメント` | 用例辞書 `usage_dict.txt`（japanese-usage-dictionary） |

- システム辞書にはコメント欄がないため、コメントは用例辞書に入れます。ユーザ辞書のコメントと同じく、候補ウィンドウの用例欄に表示されます。
- 品詞 ID は組み込む Mozc の `id.def` によって変わります。既定では `data/mozc-commit` に記録した upstream のコミットの `id.def`（`data/mozc/id.def`）を使います。別の版に組み込むときは `make system MOZC_ID_DEF=/path/to/mozc/src/data/dictionary_oss/id.def` としてください。
- どの辞書を含めるかとコストは `config/dictionary.toml` の `[system]` で指定します（既定: 分類名・コード 6000、specifier 付き・句 7000、英語名 8000）。

### 組み込み方

```sh
cat build/mozc/dictionary_icd11.txt >> /path/to/mozc/src/data/dictionary_oss/dictionary00.txt
```

を行ってから Mozc をビルドします（Mozc UT 辞書と同じ）。コメントも表示する場合は、ビルドに使う用例辞書 `usage_dict.txt`（Mozc が `MODULE.bazel` の `ja_usage_dict` として取得する japanese-usage-dictionary）の末尾に `build/mozc/usage_dict_icd11.txt` を追加します。品詞 ID は組み込む Mozc の `id.def` に合わせてください（上記）。

## 配布物

`make dist` で `build/dist/icd11-mozc-<version>.tar.gz` を作ります（バージョンは `pyproject.toml`）。ユーザ辞書、組み込み用ファイル、利用者向けの README と出典（`dist-templates/` から生成）、`SHA256SUMS` を含みます。同じコミットからは同じアーカイブができる（ファイルの時刻はコミット時刻）ので、ビルド側ではアーカイブの SHA-256 で固定して取り込めます。作業ツリーに未コミットの変更があると警告します。

## 読みの登録

読みは分類名ごとではなく、分類名を構成する **部品** ごとに一度だけ登録します。分類名の読みは、登録済みの部品をできるだけ少ない数で組み合わせて自動的に作られます。

- `readings/readings.tsv`: 登録済みの読み（`表記<TAB>読み`、git 管理）。手で編集して構いません。同じ表記を複数行書くと別の読みも生成されます。
- かな（ひらがな・カタカナ）は登録不要です。カタカナはひらがなに変換して読みに使います。
- 分類名の読みからは、括弧書き（例: `（ケタミン、PCPを含む）`）と `、` `・` を除きます。

### 作業の流れ

```sh
make todo
```

`readings/todo.tsv`（git 管理外）に、まだ読みのない部品が **多くの分類名で使われている順** に並びます。読みは SudachiPy による下書きです。

```
# status	surface	reading	terms	example	draft
?	症	しょう	442	知的発達症	しょう
?	特定	とくてい	323	特定不能	とくてい
```

1. 読みを確認し、誤っていれば直して、先頭の `?` を `o` に変えます。表記の側を変えても構いません（例: `I` ではなく `I型` として登録する）。
2. もう一度 `make todo` を実行すると、`o` の行が `readings/readings.tsv` に追記され、残りで todo が作り直されます。`?` のまま直した読みは作り直し後も保持されます。

`draft` 列は Sudachi の元の下書きで、作り直しの際に `?` のまま直した行を見分けるための目印です（編集不要）。表記（`surface`）を変えた行は作り直すと元に戻るので、その回のうちに `o` にしてください。

`terms` 列は、その部品が足りないために読めない分類名の数です。上から順に片付けると効率よく読める分類名が増えます。

### 部品の切り方の調整

todo に出る部品の切り方は `readings/units.tsv`（git 管理）で調整します。読みの組み立てには影響せず、todo の提示のしかただけを変えます。

| 種類 | 意味 | 例 |
|---|---|---|
| `join` | ひとまとめで提示する | `神経発達`, `関係付け` |
| `free` | 単独で提示する | `症`, `又` |
| `prefix` | 後ろの語に付ける | `非` → `非24時間` |
| `suffix` | 前の語に付ける（文頭なら後ろ） | `型` → `季節型`, `性` → `性機能` |

指定のない 1 文字の語は `suffix`、数字とローマ数字は `prefix` として扱います（`中等度`, `自己臭`, `I型`）。文脈で読みが変わる字（`型`: がた／けい、など）を単独で登録しないための仕組みです。読みの組み立てでは登録済みの長い部品が優先されるので、`季節型` と `典型的` をそれぞれ登録すれば正しく読み分けられます。

`units.tsv` を変えたら `make todo` で todo を作り直してください。

### 読みの確認

```sh
uv run icd11-mozc readings explain 6A60.4 '睡眠・覚醒相後退障害'
```

コードまたは表記を渡すと、どの部品の組み合わせで読んだかを表示します。

```sh
make changes   # build/reading-changes.tsv
```

登録した読みのうち SudachiPy の下書きと異なるものを一覧にします（誤変換の調査用）。下書きは todo と同じ方法で、その部品が現れるすべての文脈について作り直して比べます。

- `changed`: 登録した読みが、どの文脈の下書きとも異なる
- `added`: 表記そのものが提案されたことのない部品（手で追加した、または `units.tsv` の変更前に提案された）。下書き欄にはその表記単独での読みを示します。
