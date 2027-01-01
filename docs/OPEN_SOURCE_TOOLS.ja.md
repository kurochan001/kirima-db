# kirima-db が認めているオープンソースツールと用途

[English](OPEN_SOURCE_TOOLS.md) · [README](../README.ja.md) · [AI 開発方針](../AI_POLICY.ja.md)

データベースは個々の実行の証拠を保存します。診断の根拠は元の試行と成果物までたどり、根拠を確認できない診断は未確認とします。

表では最低要件（≥）、固定版、動作確認例を区別します。ツールは記載した用途に限って使います。

| ツール | 認められている用途 | 利用条件と制限 | 根拠 |
| --- | --- | --- | --- |
| kirimasim | 単独実行のファイルを `kirima-db make` で取り込みます。 | ソース位置と実行識別子を保持します。0.7.4 と 0.7.5 は取り込みの確認例です。 | [README](../README.ja.md) |
| kirimasim-regress | 各試行を `kirima-db regress` で取り込みます。 | 元の判定を残し、再試行を区別します。`33024fa` は連携の確認例です。 | [手引き](USER_MANUAL.ja.md) · [README](../README.ja.md) |
| kirimasim-regress、kirimasim-formal、kirimasim-unr | 対応する検査結果、反例、到達性の判定を取り込みます。 | 作成元と根拠を各レコードに残します。取り込みだけで証明が成立するわけではありません。 | [手引き](USER_MANUAL.ja.md) · [診断手順](AI_TRIAGE.ja.md) |
| Python ≥ 3.12、unittest、Ruff、Clang | リーダー、例、報告書のテストとコードの検査に使います。 | 形式仕様と照合し、テスト用データと実行記録を区別します。 | [形式仕様](spec/FORMAT.ja.md) · [local_ci.py](../tools/local_ci.py) |

## 一覧にない用途とソースコードの扱い

一覧にないツールや用途は、名前、版、目的、根拠にしたい情報を添えて事前に[保守者に確認](https://github.com/kurochan001/kirima-db/issues/new/choose)してください。CI で使用した実績だけで、出力を期待値の根拠にはできません。

ツールの実行許可はソースの閲覧や移植の許可を含みません。どの版でも GPL・LGPL・EUPL のソースは読みません。[商用 EDA ツールの制限と承認手順](../AI_POLICY.ja.md)に従ってください。
