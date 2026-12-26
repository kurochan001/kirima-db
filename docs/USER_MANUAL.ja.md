# ユーザーマニュアル

[English](USER_MANUAL.md) · [README](../README.ja.md) · [形式](spec/FORMAT.ja.md) · [見本](../samples/README.ja.md) · [用語集](GLOSSARY.ja.md) · [FAQ](FAQ.ja.md) · 英語版が正です。日本語版はそれに合わせて書き、食い違うときは英語版に従います。

実行データベースの読み方、小さなデータベースの書き方、読み手が問題を示したときの対処をまとめます。決まりは[形式](spec/FORMAT.ja.md)にあり、このマニュアルと食い違うときは形式に従います。

[用意するもの](#用意するもの) · [コマンドを入れる](#コマンドを入れる) · [データベースを読む](#データベースを読む) · [失敗をたどる](#失敗をたどる) · [ファイルを直接見る](#ファイルを直接見る) · [自分のプログラムで読む](#自分のプログラムで読む) · [小さなデータベースを書く](#小さなデータベースを書く) · [1 つのファイルにして渡す](#1-つのファイルにして渡す) · [うまくいかないとき](#うまくいかないとき) · [試験を動かす](#試験を動かす) · [2 つの読み手の限界](#2-つの読み手の限界)

## 用意するもの

| すること | 要るもの |
| --- | --- |
| `kirima-db read` でデータベースを読む | Python 3.11 以降。ほかには何も要らない |
| `tools/reader_cpp/ksdb_dump.cpp` で読む | C++20 のコンパイラと zlib |
| `kirima-db` のほかのコマンドで失敗をトリアージする | Python 3.11 以降。信号の値を見るには [pywellen](https://pypi.org/project/pywellen/) も要る |
| 試験を動かす | Python のほかに、C++20 のコンパイラと zlib |
| 波形を見る | Surfer や GTKWave など、手元のビューア。このリポジトリーにはないが、信号の動きは `kirima-db signal` で表示できる |

実行データベースを書くプログラムは、まだありません。[M1](notes/m1-proposal.ja.md) で、今あるファイルから作れるようにします。それまでは、`samples/good` に読めるデータベースがあり、[下のスクリプト](#小さなデータベースを書く)で小さなものを書けます。

## コマンドを入れる

このリポジトリーを clone して、そのルートで次のようにします。

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install .
kirima-db --version
```

コマンドは、`.venv/bin/activate` を動かしたシェルで使えます。pip は、パッケージを作るために setuptools を取ってきます。コマンドそのものは、Python のほかに何も要りません。できることの一覧は `kirima-db --help` で見られます。

何も入れずに使うこともできます。このリポジトリーのルートで、`kirima-db` の代わりに `PYTHONPATH=src python3 -m kirima_db` と書きます。

## データベースを読む

```sh
kirima-db read samples/good/assert-force.ksdb
```

```text
open complete
part waves waveform ok
part design design ok
…
span waves sim from="0" to="1060" scopes=[["tb"]]
stream attempts assert.attempt 2 records, kept some
record attempts#0 at="285" to="325" region="Observed" object=assertion["tb","a_gnt"] data={"expression":"gnt","result":"fail"}
record attempts#1 at="335" to="375" region="Observed" object=assertion["tb","a_gnt"] data={"expression":"gnt","result":"fail"}
…
stream forces force 1 records, kept all
record forces#0 at="300" to="380" object=signal["tb","dut","gnt"] data={"action":"force","after":"0","by":"statement","value":"0"}
…
```

最初の行が答えです。残りの行は、その中身です。

| 行 | 意味 |
| --- | --- |
| `open complete` | データベースは閉じていて、すべて読めた。ほかの答えは `incomplete` と `refused` |
| `error <code> <where>` | 読めなかった部品やログ。`attempts:4` は、ログ `attempts` の 4 行目 |
| `note <code> <where>` | 読むのを妨げないこと |
| `part <id> <role> <state>` | ファイル 1 つ。状態は `ok`、`unreadable`、ほかの場所にあるファイルなら `external` |
| `span <part> <axis> from=… to=…` | 波形を、いつからいつまで記録したか。両端も入る |
| `revision …`、`source "<file>" <digest>` | ソースのどの版が実行されたか。データベースに書いてあるときに出る |
| `stream <id> <kind> <n> records, kept <kept>` | ログ 1 つ。`kept some` は、書き手が一部の事象を省いたことを示す |
| `record <id>#<n> …` | 事象 1 つ。時刻、対象、データ |

符号は[形式](spec/FORMAT.ja.md#10-読み手が示すこと)に挙げてあります。スクリプトでは、終了コードで答えが分かります。

| 終了コード | 答え |
| --- | --- |
| 0 | `complete` |
| 1 | `incomplete` |
| 2 | `refused` |
| 3 | なし。プログラムの呼び方が誤っている |

C++ の読み手は、同じ行を出し、同じコードで終わります。読めるのはフォルダーだけで、1 ファイルの形は読めません。

```sh
c++ -std=c++20 -O2 tools/reader_cpp/ksdb_dump.cpp -lz -o ksdb_dump
./ksdb_dump samples/good/assert-force.ksdb
```

## 失敗をたどる

見本 `assert-force` は、アサーションが 2 回失敗した実行です。シミュレータの最初のメッセージは、325 ns の `no grant` です。分かるのは失敗が報告された時刻だけで、試行がいつ始まったかも、なぜ失敗したかも分かりません。データベースは、そこから原因までたどれます。

![270 ns から 400 ns までの信号 clk、req、gnt と、300 から 380 まで gnt を 0 に保つ force と、その間に 325 と 375 で失敗した 2 つの試行。](diagrams/force-and-failure.ja.svg)

1. `attempts#0` は 325 で失敗し、`at` から、始まりは 285 だったと分かります。見るべき時間はそこからで、メッセージの時刻からではありません。
2. `attempts#0` の最初のリンクは、関係 `active_during` で `forces#0` を指します。試行が動いている間、300 から 380 まで、force が `tb.dut.gnt` を 0 に保っていました。
3. ログ `events/forces.jsonl` を見ると、`forces#0` に `source` があり、`demo.sv` の 26 行目です。見るべき文はここです。2 つの読み手は `source` を調べますが、表示はしません。
4. リンク `reads` は、時刻 325 の信号 `tb.gnt` を、`sampled` の値として指します。波形ビューアでは、325 のエッジの後ではなく、直前を見ます。
5. ログ `counts` から、実行全体でのアサーションの様子が分かります。成功が 18 回、空虚な成功が 84 回、無効が 2 回です。失敗したのは、force の間に動いていた 2 つだけです。

波形だけでは、`gnt` が 0 であることは分かっても、force がそうしていることは分かりません。

`kirima-db brief samples/good/assert-force.ksdb` は、この 5 つを、記録ごとの `source` も付けて 1 ページにまとめます。AI がそこから先をどう進めるかは、[AI によるトリアージ](AI_TRIAGE.ja.md)にあります。

## ファイルを直接見る

台帳、ログ、結果はテキストです。このリポジトリーのルートで、次のようにします。

```sh
python3 -m json.tool samples/good/assert-force.ksdb/manifest.json
grep '"n":' samples/good/assert-force.ksdb/events/attempts.jsonl
grep '"result":"fail"' samples/good/antecedent.ksdb/events/attempts.jsonl
gzip -dc samples/good/uvm.ksdb/events/transactions.jsonl.gz | head -3
```

エディターで開いても、保存はしないでください。閉じたデータベースは変わらない決まりで、1 バイトでも変わると、読み手は `part-size` か `part-digest` を示します。

## 自分のプログラムで読む

失敗した試行と、それに結ばれたものを表示するプログラムです。標準ライブラリだけで動き、中で `kirima-db` を呼びます。このリポジトリーのルートに `failures.py` という名前で保存してください。

```python
"""Prints the failed attempts of a database, and what is linked to them."""
import gzip
import json
import subprocess
import sys
from pathlib import Path

database = Path(sys.argv[1])
answer = subprocess.run(["kirima-db", "read", database], capture_output=True, encoding="utf-8").stdout
if not answer.startswith("open complete\n"):
    sys.exit(answer.partition("\npart ")[0])  # say what is wrong, not half of an answer

manifest = json.loads((database / "manifest.json").read_text(encoding="utf-8"))
paths = {part["id"]: part.get("path") for part in manifest["parts"]}
records = {}
for stream in manifest["streams"]:
    path = database / paths[stream["part"]]
    unpack = gzip.open if path.suffix == ".gz" else open
    names = []
    with unpack(path, "rt", encoding="utf-8", newline="\n") as log:
        for line in map(json.loads, log):
            if "n" in line:
                line["name"] = names[line["object"]] if "object" in line else ""
                records[f"{stream['id']}#{line['n']}"] = line
            elif "def" in line:
                names.append(".".join(line["path"]))

for name, record in records.items():
    if record["data"].get("result") == "fail":
        print(f"{name}: {record['name']} from {record['at']} to {record['to']}")
        for link in (r["data"] for r in records.values()):
            if link.get("from") == {"record": name}:
                print(f"  {link['relation']} {json.dumps(link['to'])} ({link['certainty']})")
```

```sh
python3 failures.py samples/good/assert-force.ksdb
```

```text
attempts#0: tb.a_gnt from 285 to 325
  active_during {"record": "forces#0"} (derived)
  reads {"signal": ["tb", "gnt"], "axis": "sim", "at": "325", "point": "sampled"} (observed)
  same_as {"part": "result", "pointer": "/first_error"} (derived)
attempts#1: tb.a_gnt from 335 to 375
  active_during {"record": "forces#0"} (derived)
```

自分でプログラムを書くときに、気を付けることです。

| 気を付けること | 理由 |
| --- | --- |
| 記録より先に、答えを見る | 読めないログを、事象のないログに見せてはならない |
| 数える前に、`kept` を見る | `some` なら、書き手が一部の事象を省いている |
| ログは LF だけで行に分ける | Python の `str.splitlines` は U+0085 などでも分ける。そうした文字は名前の中にありうる |
| 時刻は、桁数に限りのない整数として読む | 2^64 − 1 まである。JavaScript の `Number` が正確なのは 2^53 まで |
| 対象のパスは、一覧のまま持つ | 名前に点が入ることがある。上のプログラムがつなぐのは、表示のためだけ |
| `candidate` のリンクと、確かさを知らないリンクを、原因として示さない | 間違っているかもしれない |
| x を信じる前に、`recorded` を見る | `$dumpoff` はどの信号も x と書く。設計の x と同じに見える |
| 知らないメンバー、種類、行は読み飛ばす | 後の版の書き手が足すことがある（[互換性](spec/FORMAT.ja.md#9-互換性)） |

## 小さなデータベースを書く

書き手は、次の 5 つの手順を踏みます。こうすると、データベースが半分だけ閉じることはありません。

![5 つの手順。状態が open の台帳、1 行ずつのログ、ログの最後の行、大きさとダイジェストを入れて別のファイルに書く新しい台帳、データベースを閉じる改名。改名するまで、読み手は incomplete と答える。](diagrams/writer-steps.ja.svg)

波形 1 つと、その波形に現れている force 1 つを、データベースに入れるプログラムです。`small.py` という名前で保存してください。

```python
"""Writes a small database: a waveform, and the log of one force that it shows."""
import hashlib
import json
import os
import shutil
import sys
from pathlib import Path

waveform, database = Path(sys.argv[1]), Path(sys.argv[2])
manifest = {
    "schema": "kirima-db.run/1",
    "state": "open",
    "keep": "all",
    "writer": {"name": "small", "version": "1"},
    "features": {"required": [], "append": [], "optional": []},
    "axes": [{"id": "sim", "kind": "ticks", "precision": "1ns"}],
    "parts": [
        {"id": "waves", "role": "waveform", "path": "waves/run.vcd", "axis": "sim"},
        {"id": "forces", "role": "stream", "path": "events/forces.jsonl"},
    ],
    "streams": [{"id": "forces", "kind": "force", "version": 1, "axis": "sim", "part": "forces", "kept": "all"}],
    "recorded": [{"part": "waves", "axis": "sim", "from": "0", "to": "78"}],  # the run ended at 78
}
log = [
    {"stream": "forces", "kind": "force", "version": 1, "axis": "sim", "fields": [
        {"name": "action", "type": "text"}, {"name": "value", "type": "bits"}, {"name": "by", "type": "text"}]},
    {"def": 0, "type": "signal", "path": ["tb", "d", "n"], "range": [3, 0]},
    {"n": 0, "at": "22", "to": "42", "object": 0, "data": {"action": "force", "value": "1010", "by": "statement"}},
    {"end": 1},
]


def write_manifest():
    new = database / "manifest.json.new"
    new.write_text(json.dumps(manifest, indent=1, allow_nan=False) + "\n", encoding="utf-8")
    os.replace(new, database / "manifest.json")


database.mkdir()
write_manifest()                                       # 1. open
for part in manifest["parts"]:
    (database / part["path"]).parent.mkdir()
shutil.copyfile(waveform, database / "waves/run.vcd")
with open(database / "events/forces.jsonl", "w", encoding="utf-8", newline="\n") as file:
    for line in log:                                   # 2. record, and 3. end the log
        file.write(json.dumps(line, allow_nan=False) + "\n")
for part in manifest["parts"]:                         # 4. sizes and digests
    raw = (database / part["path"]).read_bytes()
    part.update(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
manifest["streams"][0]["records"] = 1
manifest["state"] = "closed"
write_manifest()                                       # 5. one rename closes it
```

```sh
python3 small.py samples/material/force_bits.vcd small.ksdb
kirima-db read small.ksdb
```

```text
open complete
part waves waveform ok
part forces stream ok
span waves sim from="0" to="78"
stream forces force 1 records, kept all
record forces#0 at="22" to="42" object=signal["tb","d","n"][3,0] data={"action":"force","by":"statement","value":"1010"}
```

`allow_nan=False` を付けると、JSON にない値があれば Python が止まります。付けないと `json.dumps` は `NaN` と書き、読み手は `log-line` を示します。

## 1 つのファイルにして渡す

フォルダーは、名前の終わりが同じ 1 つのファイルにまとめられます。中身は ZIP です。

```sh
cp -r samples/good/assert-force.ksdb run.ksdb
(cd run.ksdb && zip -X -r ../one.ksdb manifest.json . -x '.*' '*/.*')
kirima-db read one.ksdb
unzip one.ksdb -d back.ksdb
```

| 指定 | 理由 |
| --- | --- |
| `.` の前の `manifest.json` | 台帳を ZIP の最初に置くため |
| `-x '.*' '*/.*'` | 隠しファイルを入れない。macOS の Finder が残す `.DS_Store` は、名前がパスの決まりに反する |
| `-X` | 手元のマシンのユーザーやグループの番号を入れない |

データベースを人に渡す前に、ツールがファイルに何を書いたかを見てください。kirimasim の結果は `args` にコマンドラインを持ち、VCD は見出しに出力先の名前を持ちます。どちらにも、手元のマシンのパスが入りえます（[11 節](spec/FORMAT.ja.md#11-入れてはならないもの)）。

## うまくいかないとき

| 読み手の答え | まず見るところ |
| --- | --- |
| `refused manifest-missing` | パスは、`manifest.json` のあるフォルダーを指しているか。その上のフォルダーではないか |
| `refused manifest-json` | ファイルを編集していないか。コピーの途中で切れていないか。`python3 -m json.tool` で誤りの場所が分かる。ただし、同じメンバーが 2 つあることは分からない |
| `refused schema`、`refused feature` | もっと新しいプログラムが書いたもの。新しい読み手を使う |
| `refused manifest-field` | メンバーがないか、値が誤っているか、ない軸や部品を指している。または、`parts` にあるログが `streams` にない。書き手の誤り |
| `refused path`、`refused duplicate-id` | [3 節](spec/FORMAT.ja.md#3-フォルダー)のパスと ID の決まり。書き手の誤り |
| `refused archive` | 隠しファイルがあるか、パスワード付きか、deflate ではない圧縮を使った ZIP。[まとめ直す](#1-つのファイルにして渡す) |
| `error part-missing`、`part-size`、`part-digest` | ファイルが移されたか、編集されたか、コピーが途中で終わっている。元のファイルを使う |
| `error log-…` | コロンの後の数が行。書き手の誤りか、変えた後でダイジェストまで合わせたもの |
| `note not-closed` | 書き手がまだ動いているか、途中で止まった。最後の完全な行までの記録は使える |
| `note span-unknown` | 波形をいつからいつまで記録したかを、書き手が示していない。波形の x は、記録を止めた間のものかもしれない |
| `note value-unknown` | 書き手の書き間違いか、もっと新しいプログラム。失敗を数えるプログラムが、事象を見落とすことがある |
| `note ref-missing`、`ref-unknown` | 何も指していないリンク、親、印字された行。書き手の書き間違いか、途中で切れたログや読めなかったログを指している |
| `note file-unlisted` | `.DS_Store` のような、書き手の知らないファイル |
| `note kind-unknown`、`role-unknown` など | もっと新しいプログラムか、独自の種類。残りは読めている |

`incomplete` のデータベースも役に立ちます。エラーのないものは読めていて、書き手が書いたとおりです。

## 試験を動かす

```sh
python3 -m unittest discover -s tests
```

試験は、見本を作り直してリポジトリーのものと比べ、それぞれを 2 つの読み手で読み、文書が見本について述べたことを確かめます。続けて、少しずつ変えたデータベースで 2 つの読み手を比べます。`tests/test_triage.py` は、トリアージのコマンドと報告について同じことをします。コンパイラは要りません。波形の試験は、pywellen があるときだけ動きます。次の変数で変えられます。

| 変数 | 意味 |
| --- | --- |
| `KSDB_CHANGES` | 変えたデータベースの数。なければ 3,000。試験全体で、3,000 個なら 48 秒、30,000 個なら 169 秒（[最後の節](#2-つの読み手の限界)のマシンで）。`tests/test_triage.py` は、この数の 10 分の 1 を使う |
| `KSDB_SEED` | 変え方。なければ 1。数を変えると、別のデータベースになる |
| `KSDB_COUNTS` | 値があれば、それぞれの答えが何回出たかを表示する |
| `CXX` | C++ コンパイラ。なければ `c++` |

2 つの読み手の答えが違ったとき、試験はそのデータベースを一時ファイルのフォルダーに `ksdb-differs.ksdb` として残し、その場所を示します。違いは、読み手の誤りか、形式の文章が 2 通りに読めるところです。

`python3 tools/local_ci.py` は、g++ と clang++ の両方で試験を動かし、push の前に要るほかの検査もすべて行います（[CONTRIBUTING](../CONTRIBUTING.ja.md#push-の前)）。CI も同じものを動かします。

見本を変えるときは、`tools/make_samples.py` を変えて `python3 tools/make_samples.py samples` を動かします。それぞれが何を示すかは、[見本の一覧](../samples/README.ja.md)にあります。

## 2 つの読み手の限界

2 つの読み手は、形式を確かめるためのもので、速さは求めていません。どちらも、出力する行と、読んでいる間のログをメモリーに持ちます。波形は少しずつ読みます。2026-12-26 に、2 コアの仮想マシン（Xeon、2.3 GHz。Ubuntu 24.04.5、Python 3.13.18、GCC 13.3 の `-O2`）で測りました。

| 読んだもの | Python | C++ |
| --- | --- | --- |
| 試行 200 万件のログ。199 MB | 31〜44 秒、メモリー 1.0 GiB | 5〜6 秒、0.9 GiB |
| 1 GiB の波形のダイジェスト | 0.8 秒、21 MiB | 4 秒、12 MiB |

大きなログを扱うプログラムでは、[上のプログラム](#自分のプログラムで読む)のように 1 行ずつ読み、要るものだけを持ってください。
