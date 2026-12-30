# ユーザーマニュアル

[English](USER_MANUAL.md) · [README](../README.ja.md) · [形式](spec/FORMAT.ja.md) · [見本](../samples/README.ja.md) · [用語集](GLOSSARY.ja.md) · [FAQ](FAQ.ja.md) · 英語版が正です。日本語版はそれに合わせて書き、食い違うときは英語版に従います。

実行や回帰からデータベースを作る方法、データベースの読み方、小さなデータベースの書き方、読み手が問題を示したときの対処をまとめます。決まりは[形式](spec/FORMAT.ja.md)にあり、このマニュアルと食い違うときは形式に従います。

[用意するもの](#用意するもの) · [コマンドを入れる](#コマンドを入れる) · [実行からデータベースを作る](#実行からデータベースを作る) · [回帰からデータベースを作る](#回帰からデータベースを作る) · [形式検証の結果を取り込む](#形式検証の結果を取り込む) · [データベースを読む](#データベースを読む) · [失敗をたどる](#失敗をたどる) · [ファイルを直接見る](#ファイルを直接見る) · [自分のプログラムで読む](#自分のプログラムで読む) · [小さなデータベースを書く](#小さなデータベースを書く) · [1 つのファイルにして渡す](#1-つのファイルにして渡す) · [うまくいかないとき](#うまくいかないとき) · [試験を動かす](#試験を動かす) · [2 つの読み手の限界](#2-つの読み手の限界)

## 用意するもの

| すること | 要るもの |
| --- | --- |
| `kirima-db make` で実行からデータベースを作る | Python 3.11 以降と、[kirimasim](https://github.com/kurochan001/kirimasim) の実行 |
| `kirima-db regress` で回帰からデータベースを作る | Python 3.11 以降と、kirimasim を動かした [kirimasim-regress](https://github.com/kurochan001/kirimasim-regress) の回帰 |
| `kirima-db read` でデータベースを読む | Python 3.11 以降。ほかには何も要らない |
| `tools/reader_cpp/ksdb_dump.cpp` で読む | C++20 のコンパイラと zlib |
| `kirima-db` のほかのコマンドで失敗をトリアージする | Python 3.11 以降。信号の値を見るには [pywellen](https://pypi.org/project/pywellen/) も要る |
| 試験を動かす | Python のほかに、C++20 のコンパイラと zlib |
| 波形を見る | Surfer や GTKWave など、手元のビューア。このリポジトリーにはないが、信号の動きは `kirima-db signal` で表示できる |

自分の実行がなくても、`samples/good` に読めるデータベースがあります。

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

## 実行からデータベースを作る

`kirima-db make` は、kirimasim の実行 1 つが残したファイルからデータベースを作ります。実行の後で動き、何も起動せず、もとのファイルも変えません。ファイルの名前は kirimasim が動いたフォルダーから見たものなので、そこで呼び出してください。

```sh
kirima-db sources rtl tb > sources.json
kirimasim <options and files> --result=result.json --wave=run.fst --wave-digest=sha256 > run.log 2>&1
kirima-db make run.ksdb --result result.json --log run.log --sources sources.json
kirima-db brief run.ksdb
```

| すること | 理由 |
| --- | --- |
| 実行の前に `sources` | ソースファイルのダイジェストを取る。実行されたソースがどれだったかを、データベースで示せる。ファイルかフォルダーを指定する。フォルダーなら、名前がドットで始まるものを除いて、中のファイルをすべて取る。Git の作業ツリーで、どのファイルもコミットと違わなければ、コミットの名前も入れる |
| `--result` | 実行がどう終わったか。どの波形とカバレッジがその実行のものか |
| `--wave-digest=sha256` | 波形のダイジェストを結果に入れる。これがないと、`make` は、波形がその実行のものかどうかを確かめられない |
| `> run.log 2>&1` | 印字された文。UVM は標準出力に、kirimasim は `$error` などを標準エラー出力に書くので、両方が要る |

見本 `printed` の実行を例にします。

```sh
cd samples/material
kirima-db sources adder.sv printed_tb.sv > sources.json
kirima-db make run.ksdb --result printed.result.json --log printed.stdout.txt --sources sources.json
```

```text
made run.ksdb, keep failure: a message is an error or a fatal
part result attachments/result.json
part waves waves/printed.fst
part log attachments/log.txt
stream messages 9 records, kept all
sources 2 files…
…
```

### 何が入るか

![5 つの行に、実行のファイルと、それを確かめる方法と、データベースの部品がある。結果はスキーマを見る。波形とカバレッジは、結果に書かれたダイジェストと比べる。印字されたログは、UVM とシミュレータの件数、実行が終わった時刻と比べる。ソースは、実行の前と後のダイジェストを比べる。比べられなかったことと、入れなかったものは、そう知らせる。](diagrams/from-files.ja.svg)

| ファイル | 入る条件 |
| --- | --- |
| 結果 | いつも入る |
| 結果に名前があるカバレッジ | 結果にあるダイジェストと一致するとき |
| 結果に名前がある波形 | 失敗した実行で、ダイジェストが一致するとき。1 GiB まで |
| 印字された文 | 失敗した実行なら、部品 `log` として入る。合格した実行なら、後でそのファイルを見分けられるように、ダイジェストだけを残す |
| 印字された文の中のメッセージ | 失敗した実行なら、1 件ずつ、文の中の場所を付けた記録になる。合格した実行なら、その数と、対象と ID ごとの最後の 1 件になる |
| ソースのダイジェスト | 実行の後にも、ファイルが同じダイジェストを持つとき |

結果にダイジェストがないファイルは、結果より新しくなく、その種類のファイルらしく始まっていれば入れて、比べられなかったと示します。1 MiB を超えるログは gzip で圧縮します。

失敗した実行と見なすのは、終了コードが 0 でないとき、結果に `first_error` があるとき、エラーか fatal のメッセージがあるとき、結果のファイルがないときです。ここで決まるのは、何を残すかだけです。合否を判定するのは [kirimasim-regress](https://github.com/kurochan001/kirimasim-regress) です。

| オプション | 意味 |
| --- | --- |
| `--result <file>`、`--log <file>` | 上の 2 つのファイル。どちらか 1 つでもよい。強制終了した実行には、結果のファイルがない |
| `--sources <file>` | 実行の前に `kirima-db sources` が出力したもの |
| `--design <file>` | `kirimasim inspect --format=json` が出力したもの |
| `--root <folder>` | データベースの中で、ソースファイルの名前の起点になるフォルダー。なければ作業フォルダー |
| `--keep auto\|summary\|failure\|all` | 何を残すか（形式の [12 節](spec/FORMAT.ja.md#12-何を残すか)）。`auto` は、失敗した実行なら `failure`、そうでなければ `summary` にする |
| `--events <file>` | [試作記録器](#試作記録器を使う)の出力。`--result` が必要 |
| `--failed` | ファイルから分からなくても、実行は失敗したものとする |
| `--one-file` | [1 つのファイル](#1-つのファイルにして渡す)として書く |

### 何が表示されるか

入れたものは標準出力に示します。それ以外に伝えることは、標準エラー出力に示します。

| 行 | 意味 |
| --- | --- |
| `without <what>: <why>` | 入れられなかった。ダイジェストが違う波形など |
| `unproven <what>: <why>` | 入れたか、数えたが、確かめられなかった |
| `note <text>` | 知っておくとよいこと。足りないものはない |
| `error <why>` | データベースを書かなかった |

データベースだけを受け取った人も、これらの行を読めます。`make` が部品 `make` として入れ、`brief` が示します。

| 終了コード | 意味 |
| --- | --- |
| 0 | すべて入れた |
| 1 | データベースはできたが、`without` か `unproven` の行がある |
| 2 | データベースを書かなかった。すでにあるものには、決して上書きしない |
| 3 | プログラムの呼び方が誤っている |

### どのメッセージを見つけるか

UVM の標準のレポートサーバーが書く形のメッセージ、`$info` から `$fatal` までのメッセージ、シミュレータのエラーを見つけます。設計が印字した行が、メッセージに見えることもあります。テストベンチが、メッセージを別の形で印字することもあります。そこで `make` は、見つけた数を、UVM が最後に印字する集計と、結果のファイルの両方と比べます。どちらとも一致したときだけ、メッセージのログの `kept` が `all` になります。一致しなければ `some` とし、どこが違うかを示します。

UVM は、時刻を `$timeformat` のとおりに印字し、単位を付けないことがよくあります。そのとき `make` は、UVM の集計の時刻が、実行の終わりの時刻と一致する単位を選びます。合う単位がなければ、メッセージに時刻を付けません。時刻の桁が精度より粗ければ、丸められています。その場合は、記録に `at` と `to` を書き、その間のどこかで起きたことを表します。`$timeformat(-9, 3, " ns")` とすれば、どの時刻にも単位が付くので、UVM が集計を印字する前に止まった実行でも時刻が分かります。精度が 1 ps なら、丸められることもありません。

次のものは見つけられません。

- 設計が `$write` で印字した文と同じ行に、続けて印字された UVM のメッセージ。数が合わなくなる
- シミュレータが、スコープと時刻を付けずに印字するもの。ソースについての警告や、タイミング違反など。印字された文には残っている
- アサーションの試行、force、トランザクション。前の 2 つは記録器で補える

kirimasim 0.7.4 と UVM 2020.3.1、さらに [2 つの構成](notes/m1-integration-2026-12-30.ja.md)で確かめました。ほかの版では未確認なので、一度、メッセージを印字された文と見比べてください。

### 試作記録器を使う

[試作版](notes/m2a-proposal.ja.md)は kirimasim 0.7.5（`b6266ce0e`）で試しました。`KIRIMASIM_INCLUDE` に同じ版の `sv_vpi_user.h` と `vpi_user.h` があるディレクトリを指定します。新しい出力名を使い、リポジトリのルートで実行します。macOS ではコンパイラの引数に `-undefined dynamic_lookup` を加えます。ライブラリを読み込むのはシミュレータです。

```sh
c++ -std=c++20 -O2 -shared -fPIC -I"$KIRIMASIM_INCLUDE" tools/recorder/events.cpp -o events.so
run_id=$(python3 -c 'import secrets; print(secrets.token_hex(16))')
KIRIMA_DB_EVENTS=events.txt kirimasim --vpi=./events.so --result=result.json --wave=run.vcd --wave-digest=sha256 tools/recorder/example.sv "+KSDB_RUN=$run_id" > run.log 2>&1
kirima-db make recorded.ksdb --result result.json --log run.log --events events.txt
kirima-db brief recorded.ksdb
kirima-db records recorded.ksdb --stream attempts
```

例ではアサーションが意図的に失敗します。`brief` は時刻 5 から 15 の失敗と 7 から 17 の強制を示します。成功した試行は省略されるので、時刻 15 から 25 の成功も見るには `records` を使います。時刻 25 からの試行は終了時に継続中です。時間の重なりだけでは原因を確定できません。

毎回新しい ID を使います。取り込み時に結果の引数と ID、時間精度、終了時刻を照合します。ID は取り違えの検出用です。既存の記録ファイルには書きません。途中で切れた記録、対応の付かない通知、同一信号への重複した強制は取り込みを止めます。`summary` では結果ごとの試行数を残し、強制の区間を省きます。

対象は単純な階層名を持つ並行アサーションと、文による信号全体の強制と解除です。記録の範囲は `some` とします。ビット選択、制御による打ち切り、UVM 経由の強制、トランザクションには未対応です。強制値は通知時の値です。実行中の値の変化は波形を見てください。[UVM での試行](notes/recorder-2026-12-30.ja.md)では 21,280 件の試行を集計と照合しました。

### 時間とメモリー

[試した実行](notes/m1a-2026-12-26.ja.md#試したこと)では、ほとんどのログが数 KB で、`make` にかかったのは、Python の起動を除けば数ミリ秒でした。もっと大きなログ 2 つでは、[最後の節](#2-つの読み手の限界)のマシンで次のとおりでした。

| 印字された文 | `make` | `brief` |
| --- | --- | --- |
| 9.4 MB。メッセージ 60,021 件 | 0.8 秒、メモリー 54 MiB | 1.8 秒、135 MiB |
| 103 MB。メッセージ 659,981 件 | 7 秒、353 MiB | 22 秒、1.2 GiB |

## 回帰からデータベースを作る

`kirima-db regress` は、[kirimasim-regress](https://github.com/kurochan001/kirimasim-regress) の回帰から、試行ごとにデータベースを作ります。ここでいう試行は、1 つのテストを 1 つのシードで 1 回動かすことです。波形を採るための動かし直しは、別の試行になります。回帰を始めたフォルダーで呼び出してください。

![回帰の 4 つの試行と、それぞれのデータベース。random/1 と random/3 は合格し、1 つのファイルになる。random/2 は 2 回失敗した。attempt-1 には、すべてのメッセージと印字された文がある。動かし直した attempt-2 には、波形もある。下は、kirimasim-regress triage が失敗をまとめて試行を 1 つずつ挙げ、kirima-db brief がその実行の最初の失敗から始めるところ。](diagrams/regression.ja.svg)

```sh
kirima-db sources rtl tb > sources.json
kirimasim-regress run <plan> --out out/nightly --wave-rerun
kirima-db regress out/nightly --out databases --log out/run.log --sources sources.json
kirimasim-regress triage out/nightly
kirima-db brief databases/<test>/<seed>/<attempt>.ksdb
```

`samples/material` の小さな回帰を例にします。この加算器は桁上がりを落とし、3 つのシードのうち 1 つでそれが現れます。

```sh
cd samples/material
kirima-db regress regression --out databases
```

```text
note random/2/attempt-1: attempt-2 is another run of this test with this seed, and has a waveform
made databases/random/1/attempt-1.ksdb, keep summary: kirimasim-regress says pass
made databases/random/2/attempt-1.ksdb, keep failure: kirimasim-regress says fail, and the exit code is 1
made databases/random/2/attempt-2.ksdb, keep failure, with waves: kirimasim-regress says fail, and the exit code is 1
made databases/random/3/attempt-1.ksdb, keep summary: kirimasim-regress says pass
regression 4 attempts, 2 failed: 4 databases, 1 with waves
```

この回帰では、`triage` が `random / 2 / attempt 1` を挙げます。その試行のデータベースか、波形のある動かし直しのデータベースから見てください。波形がどちらにあるかは、最初の試行のデータベースからも分かります。`note` の行が、その要約にも出るからです。1 つのまとまりは同じ症状の失敗で、原因まで同じとは限りません。まず、まとまりごとに 1 つを見てください。

### 直した後で

失敗したシードだけをもう一度動かし、そのデータベースも作り、同じ名前の 2 つを並べて比べます。

```sh
kirima-db sources rtl tb > sources-2.json
kirimasim-regress run --rerun out/nightly --root . --out out/confirm
kirima-db regress out/confirm --out confirmed --log out/run.log --sources sources-2.json
kirima-db compare databases/<test>/<seed>/attempt-1.ksdb confirmed/<test>/<seed>/attempt-1.ksdb
```

`compare` は、どの失敗が消えたかと、2 回目の実行を証拠とするうえでの弱点を示します。合格したときに何も言わない検査は、弱点の 1 つです。動かなかった検査も、何も言わないからです。何をいくつ比べたかを、テストベンチから `$info` か UVM のメッセージで報告させてください。

### どこにあるファイルを使うか

| kirimasim を起動したもの | 結果 | 印字された文 |
| --- | --- | --- |
| kirimasim-regress 自身 | 試行のフォルダーの `result.json` | `output.log` |
| ランナーのスクリプト | `out/result.json` | `--log` で指定したファイル。`out/run.log` など。指定がなければ `output.log` |
| シミュレーションをいくつも動かす、ランナーのスクリプト | それぞれの `out/<name>/result.json` | それぞれのフォルダーにある、同じ名前のファイル。`out/<name>/run.log` など |

1 つのデータベースが持つのは、1 つの実行です。そこで、1 つの試行がシミュレーションをいくつも動かしたときは、`attempt-1.<name>.ksdb` のように、1 つずつ作ります。kirimasim が動かなかった試行のデータベースは作りません。その試行が失敗していれば、そう示します。

### make と違うところ

- 試行が失敗したかどうかは kirimasim-regress が決め、`--keep auto` はそれに従います。`pass` とされたものは `summary` として 1 つのファイルに、それ以外は `failure` としてフォルダーに残します。[1 ファイルの上限](#1-つのファイルにして渡す)を超えた合格の試行もフォルダーに残します。
- 試行には、それぞれ新しいフォルダーがあります。そのため、そこにある波形は、結果にダイジェストがなくても、その試行のものだと分かります。
- 回帰は、動かした場所から移してあってもかまいません。サーバーから取ってきたときなどです。もとの場所は `regression.json` に書いてあり、ファイルは今ある場所で探します。
- ソースの名前は、計画のルートから始まります。
- いくつもの試行に当てはまることは、最初の試行と残りの数を付けて、1 回だけ示します。

| オプション | 意味 |
| --- | --- |
| `--out <folder>` | データベースを入れる、新しいフォルダー。すでにあってはならない |
| `--log <file>` | シミュレータのログ。試行のフォルダーから見た名前で指定する |
| `--sources <file>` | 回帰の前に `kirima-db sources` が出力したもの |
| `--root <folder>`、`--keep <what>` | `make` と同じ |

| 終了コード | 意味 |
| --- | --- |
| 0 | kirimasim の実行のすべてにデータベースがあり、すべて入れた |
| 1 | データベースはできたが、`without` か `unproven` の行がある |
| 2 | あるはずのデータベースができなかった試行がある。または、1 つもできなかった |
| 3 | プログラムの呼び方が誤っている |

kirimasim-regress の `33024fa` で[確かめました](notes/m1b-2026-12-26.ja.md)。[最後の節](#2-つの読み手の限界)のマシンでは、1,000 回の試行に 8 秒かかり、メモリーは 33 MiB でした。データベースには、入れたファイルと同じだけの容量が要ります。この例では 2.4 GB で、ほとんどがカバレッジでした。

## 形式検証の結果を取り込む

検証器を実行した後に使います。[M1c の提案](notes/m1c-proposal.ja.md)に、確かめた版と結果があります。保存先には新しい名前を指定します。1 ファイルにまとめるときは `--one-file` を付けます。

```sh
kirima-db formal checks.ksdb --report out/formal.json --root out
kirima-db formal failure.ksdb --report failed/report.json
kirima-db formal proof.ksdb --unr out/unr
kirima-db brief proof.ksdb
kirima-db records proof.ksdb --stream links
```

`--report` は `kirimasim-regress.formal/1` または `kirimasim-formal/1` をそのまま保存します。`brief` に検査ごとの結果と、報告にある深さやサンプル番号が出ます。`bounded` と `unreached` は深さの範囲内での結果です。終了値 0 は保存ができたことを表します。合否は検証器の報告で確認してください。

トレースのパスは報告と同じディレクトリ、または `--root` からの相対パスです。VCD と FST は波形、`.json`、`.yw`、`.trace`、`.witness` は添付ファイルです。各ファイルは 1 GiB までです。報告が波形のダイジェストを持たないときは、同じ実行のものか確かめてください。別に出した波形は、例えば `--trace cp_pattern replay.vcd --map cp_pattern 10000 5000 sampled` で候補として結べます。ファイルを指す検査には `--map` だけを指定できます。検査ごとに繰り返せます。

`--map` の引数は検査名、サンプル当たりの刻み数、ずれ、変化前の `sampled` または変化後の `end` です。この例ではサンプル 4 を時刻 45000 の変化前に読みます。`signal` には刻み数を渡します。既知の VCD の形式と時刻に合う InFormal のトレースと UNR の再生には[対応](spec/FORMAT.ja.md#5-時間軸と時刻)が自動で付きます。対応がなければサンプルを時刻に換算できません。

`--unr` には解析が完了したディレクトリを指定します。マニフェスト、元の報告、あれば共通形式の報告と点の一覧、レビュー候補を残します。再生波形、検査と証明の報告、証明書など、取り込んだ出力の SHA-256 を照合します。元のソースやスクリプトは取り込みません。`unreached` だけでは到達不能かどうかは分かりません。`brief` の `unr` の行で判定と理由を確認します。証明の再検査、再生コマンドの実行、除外の決定は行いません。

報告や波形には設計の名前、絶対パスやコマンドが残ることがあります。データベースを渡す前に添付ファイルも確認してください。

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
| `stream <id> <kind> <n> records, kept <kept>` | ログ 1 つ。`kept some` は、その種類の事象がすべて入っているとは限らないことを示す |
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

Python のツールが自動でまとめたり展開したりするのは、フォルダーを数に含めて 4,096 項目まで、展開後のファイルの合計が 4 GiB まで、台帳が 16 MiB までです。ZIP の中央ディレクトリの一括読み取りは 4 MiB までです。超える場合はフォルダーのまま使います。この[運用上の上限](notes/archive-proposal.ja.md)は外側の ZIP に適用します。中の gzip ログの展開や解析に必要なメモリは別です。

データベースを人に渡す前に、ツールがファイルに何を書いたかを見てください。kirimasim の結果は `args` にコマンドラインを持ち、VCD は見出しに出力先の名前を持ちます。どちらにも、手元のマシンのパスが入りえます（[11 節](spec/FORMAT.ja.md#11-入れてはならないもの)）。

## うまくいかないとき

| 読み手の答え | まず見るところ |
| --- | --- |
| `refused manifest-missing` | パスは、`manifest.json` のあるフォルダーを指しているか。その上のフォルダーではないか |
| `refused manifest-json` | ファイルを編集していないか。コピーの途中で切れていないか。`python3 -m json.tool` で誤りの場所が分かる。ただし、同じメンバーが 2 つあることは分からない |
| `refused schema`、`refused feature` | もっと新しいプログラムが書いたもの。新しい読み手を使う |
| `refused manifest-field` | メンバーがないか、値が誤っているか、ない軸や部品を指している。または、`parts` にあるログが `streams` にない。書き手の誤り |
| `refused path`、`refused duplicate-id` | [3 節](spec/FORMAT.ja.md#3-フォルダー)のパスと ID の決まり。書き手の誤り |
| `refused archive` | 隠しファイル、パスワード、台帳の順番、上限超過、deflate 以外の圧縮を調べる。[まとめ直す](#1-つのファイルにして渡す) |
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

試験は、見本を作り直してリポジトリーのものと比べ、それぞれを 2 つの読み手で読み、文書が見本について述べたことを確かめます。続けて、少しずつ変えたデータベースで 2 つの読み手を比べます。`tests/test_make.py` と `tests/test_regress.py` は、`samples/material` のファイルと、それを少しずつ変えたものからデータベースを作り、2 つの読み手で読みます。`tests/test_triage.py` は、トリアージのコマンドと報告を同じように試します。コンパイラは要りません。波形の試験は、pywellen があるときだけ動きます。次の変数で変えられます。

| 変数 | 意味 |
| --- | --- |
| `KSDB_CHANGES` | 変えたデータベースの数。なければ 3,000。試験全体で、3,000 個なら 97 秒、30,000 個なら 271 秒（[最後の節](#2-つの読み手の限界)のマシンで）。`tests/test_make.py` と `tests/test_triage.py` は、この数の 10 分の 1 を、`tests/test_regress.py` は 20 分の 1 を使う |
| `KSDB_SEED` | 変え方。なければ 1。数を変えると、別のデータベースになる |
| `KSDB_COUNTS` | 値があれば、それぞれの答えが何回出たかを表示する |
| `CXX` | C++ コンパイラ。なければ `c++` |

2 つの読み手の答えが違ったとき、試験はそのデータベースを一時ファイルのフォルダーに `ksdb-differs.ksdb` として残し、その場所を示します。違いは、読み手の誤りか、形式の文章が 2 通りに読めるところです。

`python3 tools/local_ci.py` は、g++ と clang++ の両方で試験を動かし、push の前に要るほかの検査もすべて行います（[CONTRIBUTING](../CONTRIBUTING.ja.md#push-の前)）。CI も同じものを動かします。

見本を変えるときは、`tools/make_samples.py` を変えて `python3 tools/make_samples.py samples` を動かします。それぞれが何を示すかは、[見本の一覧](../samples/README.ja.md)にあります。

[盲検試験](notes/triage-trial-proposal.ja.md)の採点後に、`python3 tools/score_triage.py reviews.csv` で 4 条件を集計できます。列の順序と採点方法は `--help` にあります。事例ごとに全条件と同数の繰り返しが必要です。分母が 0 の比率は `null` になります。

## 2 つの読み手の限界

2 つの読み手は、形式を確かめるためのもので、速さは求めていません。どちらも、出力する行と、読んでいる間のログをメモリーに持ちます。波形は少しずつ読みます。2026-12-26 に、2 コアの仮想マシン（Xeon、2.3 GHz。Ubuntu 24.04.5、Python 3.13.18、GCC 13.3 の `-O2`）で測りました。

| 読んだもの | Python | C++ |
| --- | --- | --- |
| 試行 200 万件のログ。199 MB | 31〜44 秒、メモリー 1.0 GiB | 5〜6 秒、0.9 GiB |
| 1 GiB の波形のダイジェスト | 0.8 秒、21 MiB | 4 秒、12 MiB |

大きなログを扱うプログラムでは、[上のプログラム](#自分のプログラムで読む)のように 1 行ずつ読み、要るものだけを持ってください。
