# 出典

この辞書は以下のデータを加工して作成したものです。加工の内容は、対象とする分類の抽出、読みの付与、Mozc の辞書形式への変換です。厚生労働省および WHO が作成したものではありません。

## 厚生労働省

- 「基本分類表（参考情報有）」 https://www.mhlw.go.jp/content/10700000/001637934.xlsx
- 「All Index Terms（2023年1月公表版）の和訳」 https://www.mhlw.go.jp/content/10700000/001699170.xlsx

これらのデータについては、厚生労働省「疾病、傷害及び死因の統計分類」 https://www.mhlw.go.jp/stf/toukei/goriyou/sippei.html を参照してください。

## WHO

分類コードと英語名称は、WHO の ICD-11 for Mortality and Morbidity Statistics（MMS）に由来します（上記の厚生労働省のデータに含まれるものを使用しています）。

対象とする分類の範囲は、WHO "Clinical descriptions and diagnostic requirements for ICD-11 mental, behavioural and neurodevelopmental disorders"（CDDR, 2024）の List of categories に基づいて決めています。
https://iris.who.int/server/api/core/bitstreams/dcf73611-9e0f-4d5c-85f6-85a58b0da6de/content

## Mozc

[Mozc](https://github.com/google/mozc)（BSD-3-Clause）の以下のファイルを使用しています（これらのファイル自体は含みません）。ビルド時点の master の最新コミット {mozc_commit} のものです。

- [`src/data/preedit/romanji-hiragana.tsv`]({mozc_url}/preedit/romanji-hiragana.tsv): ICD-11 コードをローマ字入力したときの読みの算出
- [`src/data/dictionary_oss/id.def`]({mozc_url}/dictionary_oss/id.def): `mozc/dictionary_icd11.txt` の品詞 ID（別の id.def で生成した場合は `README.md` に記載）

## 読み

読みは、SudachiPy / SudachiDict による推定を下書きとして、人手で確認・修正したものです。
