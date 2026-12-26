# 図

[English](README.md) · [文書の案内](../README.ja.md)

SVG ファイルがもとのファイルです。直接編集してください。それぞれがスタイルと白い背景を持ち、外のフォントやスクリプトは使いません。`X.svg` と `X.ja.svg` は、箱、矢印、数字をそろえて一緒に直します。図を直したら、`desc` と、文書の中の代替テキストも直します。

| 図 | 示すこと | 使っているところ |
| --- | --- | --- |
| [overview](overview.ja.svg) | 実行データベースに入るものと、答えられること | [README](../../README.ja.md) |
| [force-and-failure](force-and-failure.ja.svg) | 失敗した 2 つの試行と、そのとき効いていた force。見本 `assert-force` から | [README](../../README.ja.md)、[ユーザーマニュアル](../USER_MANUAL.ja.md#失敗をたどる) |
| [ai-triage](ai-triage.ja.svg) | 失敗した実行から、確かめた原因までの 5 つの手順 | [README](../../README.ja.md)、[AI によるトリアージ](../AI_TRIAGE.ja.md#5-つの手順) |
| [manifest-map](manifest-map.ja.svg) | 台帳の項目が指すもの | [形式の 4 節](../spec/FORMAT.ja.md#4-台帳) |
| [from-files](from-files.ja.svg) | `kirima-db make` が受け取るもの、確かめ方、できるもの | [ユーザーマニュアル](../USER_MANUAL.ja.md#何が入るか)、[M1 の提案書](../notes/m1-proposal.ja.md#m1akirimasim-の実行-1-つ) |
| [regression](regression.ja.svg) | 回帰のデータベースと、そのうちどれから見るか | [ユーザーマニュアル](../USER_MANUAL.ja.md#回帰からデータベースを作る) |
| [writer-steps](writer-steps.ja.svg) | open から closed までの 5 つの手順 | [形式の 4 節](../spec/FORMAT.ja.md#4-台帳)、[ユーザーマニュアル](../USER_MANUAL.ja.md#小さなデータベースを書く) |
| [spans](spans.ja.svg) | 途中で止めた波形が持つもの。見本 `paused` から | [形式の 4 節](../spec/FORMAT.ja.md#4-台帳)、[FAQ](../FAQ.ja.md#40-で-dumpoff-したのになぜ区間は-39-で終わるのですか) |
| [sampled-and-end](sampled-and-end.ja.svg) | クロックのエッジでの、信号の 2 つの値。見本 `sampled` から | [形式の 5 節](../spec/FORMAT.ja.md#同じ時刻の-2-つの値)、[FAQ](../FAQ.ja.md#なぜ-1-つの時刻に値が-2-つあるのですか) |
| [maps](maps.ja.svg) | 形式検証のサンプルが、2 つの波形のどこにあるか | [形式の 5 節](../spec/FORMAT.ja.md#軸の対応) |
| [log-lines](log-lines.ja.svg) | ログの 4 種類の行 | [形式の 6 節](../spec/FORMAT.ja.md#6-ログ) |
| [record-times](record-times.ja.svg) | 4 つの記録の `at`、`to`、`told` | [形式の 6 節](../spec/FORMAT.ja.md#6-ログ) |
| [antecedents](antecedents.ja.svg) | 前件が 2 度一致した試行。見本 `antecedent` から | [形式の 7 節](../spec/FORMAT.ja.md#7-この版の事象の種類) |
| [links](links.ja.svg) | 見本 `assert-force` の 4 つのリンク | [形式の 8 節](../spec/FORMAT.ja.md#8-リンク) |
| [reader-answers](reader-answers.ja.svg) | 読み手が `complete`、`incomplete`、`refused` のどれかに至るまで | [形式の 10 節](../spec/FORMAT.ja.md#10-読み手が示すこと) |

タイミング図は、見本の波形とログから描いたものです。見本を変えたら、描き直してください。
