# kirima-db

[English](README.md)

[ユーザーマニュアル](docs/USER_MANUAL.ja.md) · [形式](docs/spec/FORMAT.ja.md) · [見本](samples/README.ja.md) · [文書の案内](docs/README.ja.md) · [用語集](docs/GLOSSARY.ja.md) · [FAQ](docs/FAQ.ja.md)

[![形式は版 1。承認済みで、まだ凍結していない](https://img.shields.io/badge/format-1%2C%20not%20frozen-875400)](docs/spec/FORMAT.ja.md)
[![M0（形式）は完了](https://img.shields.io/badge/M0%20format-done-40556B)](docs/notes/m0-proposal.ja.md)
[![Python 3.11 以降](https://img.shields.io/badge/Python-3.11%2B-326487?logo=python&logoColor=white)](#試してみる)
[![C++20](https://img.shields.io/badge/C%2B%2B-20-00599C?logo=cplusplus&logoColor=white)](docs/USER_MANUAL.ja.md#データベースを読む)
[![Linux で試験済み](https://img.shields.io/badge/tested%20on-Linux-FCC624?logo=linux&logoColor=black)](#状態)
[![ライセンス：Apache-2.0 WITH LLVM-exception](https://img.shields.io/badge/license-Apache--2.0%20WITH%20LLVM--exception-blue)](LICENSE)

kirima-db は、実行データベースの形式を定めます。実行データベースは、[kirimasim](https://github.com/kurochan001/kirimasim) や周りのツールの 1 回の実行で得たものを持つフォルダーです。波形、結果、カバレッジは、ツールが書いたまま入れます。そこに入らないアサーションの試行、トランザクション、force は、ログとして入れ、リンクで結びます。

実行が失敗したとき、手がかりはいくつものファイルに分かれています。波形には値が、結果ファイルには最初のエラーがあります。失敗した試行がいつ始まったか、どの force が効いていたか、アサーションがどの値を読んだかは、どのファイルにもありません。実行データベースはこれらをまとめて持ち、人もプログラムも、失敗から原因までたどれるようにします。

![左は、実行が残すもの。ツールが今も書いているファイルと、記録器が採る事象。中央は実行データベースで、台帳、ファイル、ログ、リンクを持つフォルダー。右は、答えられる問い。たとえば、アサーションが失敗したときにどの force が効いていたか。データベースを書くプログラムは計画中。](docs/diagrams/overview.ja.svg)

## 状態

| 項目 | 2026-12-25 の状態 |
| --- | --- |
| [形式](docs/spec/FORMAT.ja.md)、版 1 | 承認済みで、まだ凍結していない。変わることがあり、変えるたびにメンテナーの承認が要る |
| [見本](samples/README.ja.md)と、Python と C++ の 2 つの読み手 | ここにある。Linux で試験済み。macOS では未確認 |
| M1：今あるファイルからデータベースを作るプログラム | 次に行う（[計画](docs/notes/m0-proposal.ja.md#次に行うこと)） |
| 実行中に事象を書く記録器 | その後。見本のログは試作のもので採った |
| リリース | まだない |

[2026-12-25 のレビュー](docs/notes/review-2026-12-25.ja.md)に、見つけて直したことと、形式についてまだ決まっていない 6 つのことがあります。

## 試してみる

Python 3.11 以降で動きます。

```sh
python3 tools/read_ksdb.py samples/good/assert-force.ksdb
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
python3 -m unittest tests/test_samples.py
```

すべての見本を 2 つの読み手で読み、続けて、少しずつ変えた 3,000 個のデータベースで 2 つの答えを比べます。個数は `KSDB_CHANGES` で変えられます。

## 入れるもの

| 入れるもの | 書くプログラム | データベースでの役割 |
| --- | --- | --- |
| 波形（FST か VCD） | `kirimasim --wave=<file>` | `waveform` |
| 実行の結果 | `kirimasim --result=<file>` | `result` |
| カバレッジ | `kirimasim --coverage=<file>` | `coverage` |
| 設計情報 | `kirimasim inspect --format=json` | `design` |
| 形式検証と kirimasim-unr の報告 | それぞれのツール | `formal` |
| アサーションの試行、force、トランザクション | 記録器。VPI と UVM から採る | `stream` |
| リンク | 関係を見つけるプログラム | `stream` |

## リポジトリーの内容

| パス | 内容 |
| --- | --- |
| [docs/spec/FORMAT.ja.md](docs/spec/FORMAT.ja.md) | 形式 |
| [docs/USER_MANUAL.ja.md](docs/USER_MANUAL.ja.md) | データベースの読み方、小さなものの書き方、うまくいかないときの見方 |
| [docs/FAQ.ja.md](docs/FAQ.ja.md)、[docs/GLOSSARY.ja.md](docs/GLOSSARY.ja.md) | よくある質問と、用語 |
| [docs/notes/m0-proposal.ja.md](docs/notes/m0-proposal.ja.md) | 選んだこと、試したこと、未確認のこと |
| [docs/diagrams](docs/diagrams/README.ja.md) | 図 |
| [samples/good、samples/bad](samples/README.ja.md) | 見本のデータベース。読み手が答えるべき行を、それぞれに付けてある |
| [samples/material](samples/README.ja.md#もとの素材) | 見本のもとにした、kirimasim の出力 |
| `tools/make_samples.py` | 見本を作る |
| `tools/read_ksdb.py`、`tools/reader_cpp/ksdb_dump.cpp` | 同じ文章から別々に書いた 2 つの読み手 |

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
