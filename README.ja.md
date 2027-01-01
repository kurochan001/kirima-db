# kirima-db

本プロジェクトの開発に AI を利用しています。人が仕様と変更の採否を判断します。[AI 開発方針](AI_POLICY.ja.md)

[English](README.md)

[ユーザーマニュアル](docs/USER_MANUAL.ja.md) · [AI によるトリアージ](docs/AI_TRIAGE.ja.md) · [形式](docs/spec/FORMAT.ja.md) · [見本](samples/README.ja.md) · [文書の案内](docs/README.ja.md) · [用語集](docs/GLOSSARY.ja.md) · [FAQ](docs/FAQ.ja.md) · [セキュリティ](SECURITY.ja.md)

[![CI](https://github.com/kurochan001/kirima-db/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/kurochan001/kirima-db/actions/workflows/ci.yml?query=branch%3Amain)
[![形式は版 1。承認済みで、まだ凍結していない](https://img.shields.io/badge/format-1%2C%20not%20frozen-875400)](docs/spec/FORMAT.ja.md)
[![M1a、M1b、M1c の取り込みに対応](https://img.shields.io/badge/M1a%20to%20M1c-available-40556B)](docs/USER_MANUAL.ja.md#形式検証の結果を取り込む)
[![Python 3.12 以降](https://img.shields.io/badge/Python-3.12%2B-326487?logo=python&logoColor=white)](#試してみる)
[![C++20](https://img.shields.io/badge/C%2B%2B-20-00599C?logo=cplusplus&logoColor=white)](docs/USER_MANUAL.ja.md#データベースを読む)
[![Linux と macOS で試験済み](https://img.shields.io/badge/tested%20on-Linux%20and%20macOS-40556B)](#状態)
[![ライセンス：Apache-2.0 WITH LLVM-exception](https://img.shields.io/badge/license-Apache--2.0%20WITH%20LLVM--exception-blue)](LICENSE)

### 商用シミュレータおよびその他の商用EDAツールの取り扱い

商用製品のライセンス契約では、リバースエンジニアリング、競合製品の開発を目的とした利用、比較・評価結果の公開などが制限されている場合があります。

本プロジェクトでは、ライセンス契約への抵触を防ぎ、開発の独立性と検証の再現性を確保するため、個々の製品のライセンス条件にかかわらず、以下の行為を禁止します。

- 本プロジェクトの開発・調査・比較・検証を目的として、商用シミュレータやその他の商用EDAツールを実行すること
- これらの製品との動作・性能・実行結果の比較
- リバースエンジニアリングや内部動作の調査
- 上記の行為を第三者に依頼すること
- これらの製品の出力や診断情報を利用・投稿すること

第三者が取得した結果や、匿名化した抜粋・要約も禁止の対象です。ファイルの添付や外部リンクによる共有も禁止します。

実装や検証の根拠には、公開された規格・仕様、自作の最小再現例、解析解、独立した参照モデル、[プロジェクトが認めたオープンソースツール](docs/OPEN_SOURCE_TOOLS.ja.md)を使用してください。

## プロジェクトの概要

kirima-db は、実行データベースの形式を定めます。実行データベースは、[kirimasim](https://github.com/kurochan001/kirimasim) や周りのツールの 1 回の実行で得たものを持つフォルダーです。波形、結果、カバレッジは、ツールが書いたまま入れます。そこに入らないアサーションの試行、トランザクション、force は、ログとして入れ、リンクで結びます。

実行が失敗したとき、手がかりはいくつものファイルに分かれています。波形には値が、結果ファイルには最初のエラーがあります。失敗した試行がいつ始まったか、どの force が効いていたか、アサーションがどの値を読んだかは、どのファイルにもありません。実行データベースはこれらをまとめて持ち、人もプログラムも、失敗から原因までたどれるようにします。

![左は、実行が残すもの。ツールが今も書いているファイルと、記録器が採る事象。中央は実行データベースで、台帳、ファイル、ログ、リンクを持つフォルダー。右は、答えられる問い。たとえば、アサーションが失敗したときにどの force が効いていたか。ファイルはコマンド make が入れる。試作の記録器は試行と文による force に対応。](docs/diagrams/overview.ja.svg)

## 状態

| 項目 | 2026-12-26 の状態 |
| --- | --- |
| [形式](docs/spec/FORMAT.ja.md)、版 1 | 承認済みで、まだ凍結していない。変わることがあり、変えるたびにメンテナーの承認が要る。2026-12-26 には、形式と報告の決まりについて、[AI によるトリアージのための 6 点](docs/notes/ai-triage-2026-12-26.ja.md)、[レビューを受けた 10 点](docs/notes/review-2026-12-26.ja.md#文書で変えたこと)、[M1 のための 4 点](docs/notes/m1-proposal.ja.md#形式で変わること)、[M1a の後の 1 点](docs/notes/m1a-2026-12-26.ja.md#残っていること)が承認された |
| [見本](samples/README.ja.md)と、Python と C++ の 2 つの読み手 | ここにある。Linux と macOS で試験済み |
| [AI によるトリアージ](docs/AI_TRIAGE.ja.md)：失敗した実行の要約と、プログラムが検査する[報告](docs/spec/TRIAGE.ja.md) | ここにある。報告の決まりは承認済みで、まだ凍結していない。コマンドは変わることがある |
| [`kirima-db make`](docs/USER_MANUAL.ja.md#実行からデータベースを作る)：kirimasim の実行 1 つが残したファイルから、データベースを作る | ここにある。kirimasim 0.7.4 と UVM 2020.3.1、続いて [0.7.5 と 2 種類の UVM](docs/notes/m1-integration-2026-12-30.ja.md) で確かめた。コマンドは変わることがある |
| [`kirima-db regress`](docs/USER_MANUAL.ja.md#回帰からデータベースを作る)：kirimasim-regress の回帰から、試行ごとにデータベースを作る | ここにある。kirimasim-regress の `33024fa` で確かめた。コマンドは変わることがある |
| [`kirima-db formal`](docs/USER_MANUAL.ja.md#形式検証の結果を取り込む) で形式検証の報告、反例、UNR の判定を保存する | ここにある。[M1c の提案](docs/notes/m1c-proposal.ja.md)に沿って実装した。コマンドは変わることがある |
| [実行中に事象を書く記録器](docs/USER_MANUAL.ja.md#試作記録器を使う) | アサーションの試行と文による force を採る試作版。UVM トランザクションは未対応 |
| リリース | まだない |

[2026-12-25 のレビュー](docs/notes/review-2026-12-25.ja.md)に、見つけて直したことと、形式についての 6 つの問いと答えがあります。[2026-12-26 のレビュー](docs/notes/review-2026-12-26.ja.md)はトリアージについてのもので、別の AI が見つけた 12 件の誤りを直しました。

## 試してみる

Python 3.12 以降で動きます。このリポジトリーを clone して、そのルートで次のようにします。

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install .
```

これで、コマンド `kirima-db` が使えます。見本を読ませてみます。

```sh
kirima-db read samples/good/assert-force.ksdb
```

`force` のためにアサーションが失敗した実行の、部品と記録を並べます。

```text
open complete
part waves waveform ok
…
record attempts#0 at="285" to="325" region="Observed" object=assertion["tb","a_gnt"] data={"expression":"gnt","result":"fail"}
…
record forces#0 at="300" to="380" object=signal["tb","dut","gnt"] data={"action":"force","after":"0","by":"statement","value":"0"}
…
record links#0 data={"by":"make_samples","certainty":"derived","from":{"record":"attempts#0"},"relation":"active_during","to":{"record":"forces#0"}}
…
```

終わりのほうのリンクが、2 件の失敗をその force に結び付けています。同じ実行を波形で見ると、次のとおりです。

![270 ns から 400 ns までの clk、req、gnt。gnt は 295 に立ち上がるが、300 から 380 まで force が 0 に保つ。285 と 335 に始まる 2 つの試行は、4 つのエッジのどれでも 0 を読み、325 と 375 で失敗する。](docs/diagrams/force-and-failure.ja.svg)

[ユーザーマニュアル](docs/USER_MANUAL.ja.md)では、この失敗を順にたどります。小さなデータベースを書くプログラムもあります。

試験には、C++20 のコンパイラと zlib も要ります。

```sh
python3 -m unittest discover -s tests
```

すべての見本を 2 つの読み手で読み、続けて、少しずつ変えた 3,000 個のデータベースで 2 つの答えを比べます。個数は `KSDB_CHANGES` で変えられます。

## 自分の実行から作る

kirimasim を動かした後で、`kirima-db make` が、そのファイルをデータベースにまとめます。1 行目は、実行の前に動かします。

```sh
kirima-db sources rtl tb > sources.json
kirimasim <options and files> --result=result.json --wave=run.fst --wave-digest=sha256 > run.log 2>&1
kirima-db make run.ksdb --result result.json --log run.log --sources sources.json
```

印字された文から、UVM と `$error` などのメッセージも見つけて数え、UVM とシミュレータが示す数と比べます。確かめられなかったものと、入れられなかったものは、そう示します。オプションと、何が入るかは、[ユーザーマニュアル](docs/USER_MANUAL.ja.md#実行からデータベースを作る)にあります。

kirimasim-regress の回帰の後なら、1 つのコマンドで、試行ごとに同じことをします。

```sh
kirima-db regress out/nightly --out databases --log out/run.log --sources sources.json
```

`kirimasim-regress triage` は、失敗をまとめ、まとまりごとに試行を 1 つ挙げます。[最初に見る](docs/USER_MANUAL.ja.md#回帰からデータベースを作る)のは、その試行のデータベースです。

## AI に原因を探させる

AI は、失敗から原因までさかのぼれますが、見ていないものをでっち上げることもあります。そこで、AI の前と後にプログラムを置きます。`brief` は、何が失敗したか、そのとき何が動いていたか、データベースから何が分からないかを、数行で示します。

```sh
kirima-db brief samples/good/scoreboard.ksdb --sources samples/material
```

AI はそこから、事象を `records` で、信号の値を `signal` で調べ、実行が最初におかしくなったところまでさかのぼります。見つけたことはデータベースの横に報告として書き、根拠を引用します。`check` は、引用を 1 つずつ、そこに書いてあることと比べます。人か、もう一度の実行が確定するまで、所見は候補のままです。その実行が裏付けになるかどうかは、`compare` で分かります。

![失敗した実行から、確かめた原因まで、5 つの手順で進む。プログラムによる要約、AI による調査と報告、プログラムによる引用の検査、人かもう一度の実行による答え。](docs/diagrams/ai-triage.ja.svg)

[手引き](docs/AI_TRIAGE.ja.md)では、失敗した UVM のテストをこの手順でたどります。AI が守る決まりもあります。AI に頼むときは、データベースとこの手引きの名前を伝えてください。

## 入れるもの

| 入れるもの | 書くプログラム | データベースでの役割 |
| --- | --- | --- |
| 波形（FST か VCD） | `kirimasim --wave=<file>` | `waveform` |
| 実行の結果 | `kirimasim --result=<file>` | `result` |
| カバレッジ | `kirimasim --coverage=<file>` | `coverage` |
| 設計情報 | `kirimasim inspect --format=json` | `design` |
| 形式検証と kirimasim-unr の報告 | それぞれのツール | `formal` |
| 実行の出力など、印字された文 | シミュレータ | `log` |
| メッセージと、その数 | `kirima-db make`。印字された文から見つける | `stream` |
| アサーションの試行、force、トランザクション | 記録器。VPI と UVM から採る | `stream` |
| リンク | 関係を見つけるプログラム | `stream` |
| トリアージの報告 | 実行のあとで、AI、プログラム、人のどれか | なし。データベースの横の `extensions/triage/` に置く |

## リポジトリーの内容

| パス | 内容 |
| --- | --- |
| [docs/spec/FORMAT.ja.md](docs/spec/FORMAT.ja.md) | 形式 |
| [docs/USER_MANUAL.ja.md](docs/USER_MANUAL.ja.md) | データベースの作り方と読み方、小さなものの書き方、うまくいかないときの見方 |
| [docs/AI_TRIAGE.ja.md](docs/AI_TRIAGE.ja.md)、[docs/spec/TRIAGE.ja.md](docs/spec/TRIAGE.ja.md) | AI が失敗をトリアージする手順と、その報告に書くこと |
| [docs/FAQ.ja.md](docs/FAQ.ja.md)、[docs/GLOSSARY.ja.md](docs/GLOSSARY.ja.md) | よくある質問と、用語 |
| [docs/notes/m0-proposal.ja.md](docs/notes/m0-proposal.ja.md) | 選んだこと、試したこと、未確認のこと |
| [docs/diagrams](docs/diagrams/README.ja.md) | 図 |
| [samples/good、samples/bad](samples/README.ja.md) | 見本のデータベース。読み手が答えるべき行を、それぞれに付けてある |
| [samples/triage](samples/README.ja.md#トリアージの報告) | トリアージの報告。検査が示すべき行を、それぞれに付けてある |
| [samples/material](samples/README.ja.md#もとの素材) | 見本のもとにした、kirimasim の出力 |
| `src/kirima_db` | コマンド `kirima-db`。データベースを作るプログラム、読み手、失敗した実行の要約、条件に合う記録、信号の値、2 つの実行の比較、報告の検査 |
| `tools/reader_cpp/ksdb_dump.cpp` | もう 1 つの読み手。同じ文章から別に書いた |
| `tools/make_samples.py` | 見本を作る |
| `tools/local_ci.py` | push の前の検査。CI も同じものを動かす |
| [CONTRIBUTING.ja.md](CONTRIBUTING.ja.md)、[AGENTS.ja.md](AGENTS.ja.md) | このリポジトリーで作業するときの規則と、AI アシスタントがそれに加えてすること |

## kirimasim シリーズ

このリポジトリーは kirimasim シリーズの一つです。リポジトリーどうしの関係は [kirimasim の README](https://github.com/kurochan001/kirimasim/blob/main/README.ja.md#関連リポジトリ)にあります。

| リポジトリー | 実行データベースとの関係 |
| --- | --- |
| [kirimasim](https://github.com/kurochan001/kirimasim) | SystemVerilog シミュレータ本体。波形、結果、カバレッジ、設計情報を書く |
| [kirimasim-regress](https://github.com/kurochan001/kirimasim-regress) | 検証計画を実行し、合否を判定する。合否、目標、除外はそちらに置く |
| [kirimasim-formal](https://github.com/kurochan001/kirimasim-formal)、[kirimasim-formal-native](https://github.com/kurochan001/kirimasim-formal-native) | 2 つの形式検証器。報告とトレースを、サンプルの軸で入れられる |
| [kirimasim-unr](https://github.com/kurochan001/kirimasim-unr) | 届いていないカバレッジの点を調べる。報告と再生を入れられる |
| [kirimasim-vscode](https://github.com/kurochan001/kirimasim-vscode) | シリーズの結果を VS Code で表示する。実行データベースはまだ読まない |
| [kirima-uvm](https://github.com/kurochan001/kirima-uvm)、[kirimasim-uvm-template](https://github.com/kurochan001/kirimasim-uvm-template) | UVM ライブラリと、写して使う UVM の環境。そのトランザクションは、ログに入れる事象になる |
| [kirimaspice](https://github.com/kurochan001/kirimaspice)、[kirimasim-ams](https://github.com/kurochan001/kirimasim-ams)、[kirimasim-fmi](https://github.com/kurochan001/kirimasim-fmi) | SPICE、混在シミュレーション、FMI 3。軸 `seconds` と `superdense` はこれらのためのもので、まだ組み合わせて試していない |

## ライセンス

Apache-2.0 WITH LLVM-exception（[LICENSE](LICENSE)）。

[見本のログ](samples/README.ja.md#見本のログに含まれる-uvm-のコード)には、Apache-2.0 が適用される UVM のソースコードが 1 行含まれています。
