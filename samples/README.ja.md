# 見本

[English](README.md) · [README](../README.ja.md) · [ユーザーマニュアル](../docs/USER_MANUAL.ja.md) · [形式](../docs/spec/FORMAT.ja.md) · 英語版が正です。日本語版はそれに合わせて書き、食い違うときは英語版に従います。

小さな実行データベースです。それぞれが 1 つのことを示します。`<name>.ksdb` の横に `<name>.expected` があります。良い見本では、読み手が出すべき行のすべてです。悪い見本では、`open`、`error`、`note` で始まる行です。どれも `tools/make_samples.py` が作り、出すべき行は、読み手からではなく自分の値から書きます。試験は、見本を作り直して比べます。

[良い見本](#良い見本) · [悪い見本](#悪い見本) · [トリアージの報告](#トリアージの報告) · [もとの素材](#もとの素材)

## 良い見本

読み手は、これらをすべて開けます。`kirima-db read samples/good/<name>.ksdb` で読みます。

| 見本 | 示すこと | 答え |
| --- | --- | --- |
| `assert-force` | force のためにアサーションが 2 回失敗した、kirimasim 0.7.3 の実行。波形、結果、設計情報、カバレッジ、事象のログ 3 つ、リンク 4 つ | `complete` |
| `sampled` | クロックのエッジごとに変わる信号。結果はすべてエッジの前の値で説明が付き、後の値では付かない。1 クロック遅れて知らされる試行もある | `complete` |
| `antecedent` | 含意の前件が 2 度一致した試行 | `complete` |
| `force-bits` | 信号の一部のビットへの force と、連結への force | `complete` |
| `deposit` | 信号に値を与えて保たない `deposit`。記録に `to` はない。値は作り物 | `complete` |
| `paused` | `$dumpoff` が 40、`$dumpon` が 70 の波形と、`recorded` が示す 2 つの区間。値は作り物 | `complete` |
| `uvm` | UVM 2020.3.1 が記録した 6 つのトランザクション。親があり、ログは gzip | `complete` |
| `scoreboard` | UVM のスコアボードが誤った和を 2 つ見つけた、kirimasim 0.7.3 の実行。結果にはエラーがなく、メッセージのログには 2 件ともある。ソースのダイジェスト、印字されたログとその行へのリンク、横に置いたトリアージの報告 2 つもある | `complete` |
| `scoreboard-fixed` | 設計を直した、同じテスト。エラーのメッセージはなく、スコアボードは前と同じ数の和を比べたと報告している。`scoreboard` の 2 つ目の報告が、この実行を挙げている | `complete` |
| `printed` | 印字されたログからメッセージを見つけた、kirimasim 0.7.4 の実行。メッセージごとに、ログの中の場所がある。スコアボードのエラーは、最初の行の後にアイテムの表が続く | `complete` |
| `printed-fixed` | 設計を直した、同じテスト。`summary` として、メッセージの数と、対象と ID ごとの最後の 1 件を残した。印字されたログは、別のところにある | `complete` |
| `summary` | `keep` が `summary`。結果と、共有の置き場所にある設計情報 | `complete` |
| `one-file` | `assert-force` を 1 つの ZIP にしたもの | `complete` |
| `one-file-folders` | `summary` を 1 つの ZIP にしたもの。`zip -r` が作るような、フォルダーの項目もある | `complete` |
| `axes` | すべての種類の軸、軸の対応、扱いに注意の要る名前。値は作り物 | `complete` |
| `newer` | 後のプログラムが書きうるもの。今の読み手が知らない機能、役割、種類、行、項目、リンク。注記が 11 個 | `complete` |
| `slips` | 書き手が間違えても、読み手には読めるもの。形式にない結果、重大度、確かさ、重大度のないメッセージ、何も指さない親、2 つのポインター、行、印字された行、2 つの形を兼ねた参照、区間のない波形。注記が 9 個 | `complete` |
| `opened` | 書き手が動き始めたところ。1 つのログには見出しだけがあり、もう 1 つにはまだ何もない | `incomplete` |
| `interrupted` | 書き手が行の途中で止まった | `incomplete` |

## 悪い見本

符号が `archive` の 2 つのほかは、同じ小さなデータベースに誤りを 1 つずつ入れたものです。結果と、3 行目と 4 行目に記録のあるログ `attempts` を持ちます。コロンの後の数は、ログの行です。

| 見本 | 誤り | 答え | 符号 |
| --- | --- | --- | --- |
| `archive-outside` | ZIP に `../outside.txt` という項目がある | `refused` | `archive` |
| `archive-bzip2` | 項目を bzip2 で圧縮した ZIP | `refused` | `archive` |
| `manifest-missing` | `manifest.json` がない | `refused` | `manifest-missing` |
| `manifest-cut` | 台帳の最後の括弧がない | `refused` | `manifest-json` |
| `manifest-twice` | `state` が 2 つあり、値が違う | `refused` | `manifest-json` |
| `schema-newer` | スキーマが `kirima-db.run/2` | `refused` | `schema` |
| `feature-required` | どの読み手も知らない機能が必須になっている | `refused` | `feature` |
| `field-missing` | 台帳に `keep` がない | `refused` | `manifest-field` |
| `field-wrong` | `bytes` が文字列 | `refused` | `manifest-field` |
| `axis-unknown` | ログが、存在しない軸を指す | `refused` | `manifest-field` |
| `part-without-stream` | ログが `parts` にあり、どのログの項目も指していない | `refused` | `manifest-field` |
| `source-twice` | `sources` に同じファイルが 2 回あり、ダイジェストが違う | `refused` | `manifest-field` |
| `span-on-another-axis` | `recorded` にあるログの区間が、ログとは別の軸で書いてある | `refused` | `manifest-field` |
| `map-without-point` | サンプルからティックへの対応が、どちらの値かを示していない | `refused` | `manifest-field` |
| `path-outside` | 部品のパスが `../result.json` | `refused` | `path` |
| `path-absolute` | 部品のパスが `/tmp/result.json` | `refused` | `path` |
| `path-case` | 2 つのパスが、大文字と小文字だけ違う | `refused` | `duplicate-id` |
| `part-twice` | 2 つの部品の ID が同じ | `refused` | `duplicate-id` |
| `part-missing` | 部品のファイルがない | `incomplete` | `part-missing result` |
| `part-longer` | ファイルが 1 バイト長い | `incomplete` | `part-size result` |
| `part-changed` | 大きさは同じで、中身が違う | `incomplete` | `part-digest result` |
| `log-not-gzip` | 名前が `.gz` で終わるのに、圧縮していない | `incomplete` | `log-gzip attempts` |
| `log-not-json` | 引用符が 1 つ足りない | `incomplete` | `log-line attempts:4` |
| `log-nan` | 時刻が `NaN` | `incomplete` | `log-line attempts:4` |
| `log-too-deep` | 1 行の入れ子が 65 段ある | `incomplete` | `log-line attempts:4` |
| `log-other-stream` | 見出しが別のログを名乗る | `incomplete` | `log-header attempts:1` |
| `log-object-unknown` | 記録が、定義していない対象を指す | `incomplete` | `log-object attempts:4` |
| `log-gap` | `n` が 0 から 2 に飛ぶ | `incomplete` | `log-number attempts:4` |
| `log-time-number` | ティックの時刻が、文字列ではなく数 | `incomplete` | `log-time attempts:4` |
| `log-time-65-bits` | 時刻が 2^64 | `incomplete` | `log-time attempts:4` |
| `log-time-backwards` | `to` が `at` より前 | `incomplete` | `log-time attempts:4` |
| `log-told-early` | `told` が `to` より前 | `incomplete` | `log-time attempts:4` |
| `log-order-54-bits` | `order` が 2^53 | `incomplete` | `log-time attempts:4` |
| `log-field-missing` | 見出しで宣言した項目が、記録にない | `incomplete` | `log-field attempts:4` |
| `log-no-end` | 最後の行がない | `incomplete` | `log-end attempts:5` |
| `log-cut` | 最後の行に LF がない | `incomplete` | `log-end attempts:5` |
| `log-end-count` | 最後の行は記録を 3 つと数えるが、2 つしかない | `incomplete` | `log-end attempts:5` |
| `log-records-differ` | 台帳は記録を 3 つと数えるが、2 つしかない | `incomplete` | `log-end attempts:5` |
| `log-after-end` | 最後の行の後ろに、もう 1 行ある | `incomplete` | `log-end attempts:6` |

## トリアージの報告

`triage/` には、見本 `scoreboard` についての[報告](../docs/spec/TRIAGE.ja.md)があります。最初のもののほかは、誤りを 1 つずつ入れてあります。`<name>.json` の横の `<name>.expected` は、pywellen がないときに次のコマンドが出す行です。

```sh
kirima-db check samples/good/scoreboard.ksdb samples/triage/<name>.json --sources samples/material
```

| 報告 | 誤り | 答え | 符号 |
| --- | --- | --- | --- |
| `holds` | なし。見本の最初の報告と同じもの | `ok` | |
| `Capital` | 名前が大文字で始まる | `wrong` | `report-name` |
| `not-json` | 括弧が 1 つない | `wrong` | `report-json` |
| `schema-other` | スキーマが `kirima-db.triage/2` | `wrong` | `report-schema /schema` |
| `database-other` | 別のデータベースについての報告 | `wrong` | `report-other /of` |
| `person-with-name` | 人が書いた報告に、名前がある | `wrong` | `report-field /by/name` |
| `cause-other` | 原因が、5 つのどれでもない `rtl` | `wrong` | `report-field /findings/0/cause` |
| `evidence-empty` | 所見に根拠がない | `wrong` | `report-field /findings/0/evidence` |
| `against-left-out` | 合わないことがあったかどうかを書いていない | `wrong` | `report-field /findings/0/against` |
| `first-wrong-too-late` | 最初におかしくなったところが、失敗より後にある | `wrong` | `report-field /findings/0/first_wrong` |
| `unknown-without-open` | 原因が分からないのに、足りないものを書いていない | `wrong` | `report-field /findings/0/open` |
| `ref-in-words` | 記録を、参照の形で書いていない | `wrong` | `ref-unknown /findings/0/evidence/0` |
| `record-made-up` | 存在しない記録を挙げている | `wrong` | `ref-missing /findings/0/evidence/0` |
| `quote-left-out` | 根拠に引用がない | `wrong` | `quote-missing /findings/0/evidence/0` |
| `quote-made-up` | 引用が、記録にあるものと違う | `wrong` | `quote-wrong /findings/0/evidence/0` |
| `line-next` | ソースの行が 1 つ上になっている | `wrong` | `quote-wrong /findings/0/evidence/3` |
| `confirmed-by-word` | AI が、それを示す実行を挙げずに所見を確定した | `wrong` | `answer-unproven /answers/0` |
| `confirmed-by-itself` | 挙げた実行が、失敗した実行そのもの | `wrong` | `answer-unproven /answers/0` |
| `confirmed-in-name` | 記録を挙げ、その横に値が `null` の `run` を書いた | `wrong` | `answer-unproven /answers/0` |
| `finding-made-up` | 存在しない所見に答えている | `wrong` | `ref-missing /answers/0/finding` |

## もとの素材

`material/` には、kirimasim 0.7.3 が書いたものがあります。もとのソースは、このリポジトリーのために書いたものです。ここの `.jsonl` は試作の記録器の形で、この形式ではありません。名前が `adder` で始まるものは、コミット `da17b645` と UVM 2020.3.1 で採りました。`printed` で始まるものは、kirimasim 0.7.4（`73b756fc`）と、同じ UVM で採りました。これらから [`kirima-db make`](../docs/USER_MANUAL.ja.md#実行からデータベースを作る) で作ったデータベースも、読み手の答えは 2 つの見本と同じです。

| ファイル | もとにしたもの | 使う見本 |
| --- | --- | --- |
| `demo.sv`、`demo.fst`、`demo.jsonl`、`demo.coverage.json`、`result.json`、`design.json` | アサーション付きのアービターと、その出力への force | `assert-force`、`one-file`、`summary`、`one-file-folders`、`slips` |
| `sampled.sv`、`sampled.vcd`、`sampled.jsonl` | 反転を繰り返す信号と、今の値と次の値についてのアサーション | `sampled` |
| `antecedent.sv`、`antecedent.vcd`、`antecedent.jsonl` | 2 度出して 1 度しか答えのない要求 | `antecedent` |
| `force_bits.sv`、`force_bits.vcd`、`force_bits.jsonl` | カウンターの一部への force | `force-bits`、`slips` |
| `uvm.jsonl` | アイテム 5 つのシーケンスを、UVM 2020.3.1 で記録したもの | `uvm` |
| `adder.sv`、`adder_fixed.sv`、`adder_tb.sv` | 桁上がりを失う加算器、それを直したもの、メッセージとアイテムをファイルに書く UVM のテスト | `scoreboard`、`scoreboard-fixed` |
| `adder.jsonl`、`adder.result.json`、`adder.stdout.txt`、`adder.vcd` | 最初の加算器でテストを動かしたもの | `scoreboard` |
| `adder_fixed.jsonl`、`adder_fixed.result.json` | 直した加算器で動かしたもの | `scoreboard-fixed` |
| `printed_tb.sv` | 同じ 2 つの加算器の、別のテスト。エラーが、印字されたログで何行にもなる。メッセージはファイルにも書く | `printed`、`printed-fixed` |
| `printed.jsonl`、`printed.result.json`、`printed.stdout.txt`、`printed.fst` | 最初の加算器で動かしたもの | `printed` |
| `printed_fixed.jsonl`、`printed_fixed.result.json`、`printed_fixed.stdout.txt` | 直した加算器で動かしたもの | `printed-fixed` |
| `random_tb.sv`、`random_plan.toml` | 最初の加算器に無作為な値を足させる、UVM を使わないテストと、それを 3 つのシードで動かす kirimasim-regress の計画 | なし。[`kirima-db regress`](../docs/USER_MANUAL.ja.md#回帰からデータベースを作る) のためのもの |
| `regression/` | その回帰。kirimasim-regress の `33024fa` と kirimasim 0.7.4 で、フォルダー `/tmp/adder` で動かした。`summary.md` と `junit.xml` は省いた | なし。上と同じ |

### 見本のログに含まれる UVM のコード

コンパイラの警告に、Accellera UVM 2020.3.1 の [`uvm_config_db_implementation.svh` の 375 行目](https://github.com/accellera-official/uvm-core/blob/2020.3.1/src/base/uvm_config_db_implementation.svh#L375)が引用されています。[失敗した実行のログ](material/printed.stdout.txt#L5)、[修正後の実行のログ](material/printed_fixed.stdout.txt#L5)、[データベース内のログ](good/printed.ksdb/attachments/log.txt#L5)のいずれも 5 行目です。

この 1 行には [Apache License 2.0](https://github.com/accellera-official/uvm-core/blob/2020.3.1/LICENSE.txt) が適用されます。[元のファイル](https://github.com/accellera-official/uvm-core/blob/2020.3.1/src/base/uvm_config_db_implementation.svh#L2-L4)には次の著作権表示があります。

> Copyright 2021-2022 Marvell International Ltd.\
> Copyright 2022-2024 NVIDIA Corporation\
> All Rights Reserved Worldwide

[UVM の NOTICE](https://github.com/accellera-official/uvm-core/blob/2020.3.1/NOTICE.txt) は、UVM 参照ライブラリの一部を開発した両社について、次のように記載しています。

- Copyright 2019-2024 Marvell International Ltd. All rights reserved.
- Copyright 2012-2024 NVIDIA Corporation. All rights reserved.
