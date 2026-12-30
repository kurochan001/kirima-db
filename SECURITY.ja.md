# kirima-db の脆弱性の報告

[English](SECURITY.md) · [README](README.ja.md) · 英語版が正です。日本語版と食い違うときは英語版に従います。

## 非公開で報告する手順

GitHub にサインインして [Security and quality](https://github.com/kurochan001/kirima-db/security) を開きます。「Report a vulnerability」があれば、そこから[非公開で報告](https://docs.github.com/ja/code-security/how-tos/report-and-fix-vulnerabilities/report-privately)してください。

ボタンがないときは、[issue](https://github.com/kurochan001/kirima-db/issues) に「セキュリティについて、保守者に非公開で連絡する方法を教えてください」とだけ書いてください。詳細は非公開の連絡先が分かってから伝えてください。issue にファイルを添付しないでください。

## 非公開の報告に書くこと

- コミットまたは `kirima-db --version` の出力、使用した OS、実行したコマンド。
- 実際に起きたこと、期待した動作、誰にどのような影響があるか。
- 共有してよい小さな例を使って問題を再現する手順。

実行データベースには、設計内の名前、パス、コマンドライン、ログが含まれることがあります。元のデータに機密情報が含まれるときは、架空の例に置き換えてください。送る前に[データベースの中身](docs/FAQ.ja.md#データベースを人に渡してもよいですか)を確認してください。

## ほかの人から受け取ったデータベースを開くとき

読み手は ZIP ファイルの展開後の大きさに上限を設けていません。信頼できないファイルは、ディスクの使用量を制限した隔離環境で開いてください。[FAQ の安全に関する説明](docs/FAQ.ja.md#ほかの人のデータベースを開いても安全ですか)も参照してください。
