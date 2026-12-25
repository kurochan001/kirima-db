# kirima-db

[English](README.md)

kirima-db は、実行データベースの形式を定めます。実行データベースは、[kirimasim](https://github.com/kurochan001/kirimasim) や周りのツールの 1 回の実行で得たものを持つフォルダーです。波形、結果、カバレッジは、ツールが書いたまま入れます。そこに入らないアサーションの試行、トランザクション、force は、ログとして入れ、リンクで結びます。

2026-12-25 の状態：形式は承認済みですが、まだ凍結していないので、変わることがあります。形式を確かめる見本と 2 つの読み手があります。リリースはまだなく、実行データベースを書くツールもまだありません。

| パス | 内容 |
| --- | --- |
| [docs/spec/FORMAT.ja.md](docs/spec/FORMAT.ja.md) | 形式 |
| [docs/notes/m0-proposal.ja.md](docs/notes/m0-proposal.ja.md) | 選んだこと、試したこと、未確認のこと |
| [docs/notes/m1-proposal.ja.md](docs/notes/m1-proposal.ja.md) | 今あるファイルからデータベースを作るプログラムの提案。未承認 |
| `samples/good`、`samples/bad` | 見本のデータベース。読み手が答えるべき行を、それぞれに付けてある |
| `samples/material` | 見本のうち 5 つのもとにした、kirimasim の出力 |
| `tools/make_samples.py` | 見本を作る |
| `tools/read_ksdb.py`、`tools/reader_cpp/ksdb_dump.cpp` | 同じ文章から別々に書いた 2 つの読み手 |

## 試してみる

Python 3.11 以降で動きます。

```sh
python3 tools/read_ksdb.py samples/good/assert-force.ksdb
```

`force` のためにアサーションが失敗した実行の、部品と記録を並べます。終わりのほうのリンクが、2 件の失敗をその force に結び付けています。

試験には、C++20 のコンパイラと zlib も要ります。

```sh
python3 -m unittest tests/test_samples.py
```

すべての見本を 2 つの読み手で読み、続けて、少しずつ変えた 3,000 個のデータベースで 2 つの答えを比べます。個数は `KSDB_CHANGES` で変えられます。

## ライセンス

Apache-2.0 WITH LLVM-exception（[LICENSE](LICENSE)）。
