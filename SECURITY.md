# Reporting a security vulnerability in kirima-db

[日本語](SECURITY.ja.md) · [README](README.md)

## How to report privately

Sign in to GitHub and open [Security and quality](https://github.com/kurochan001/kirima-db/security). If you see “Report a vulnerability”, use it to [send a private report](https://docs.github.com/en/code-security/how-tos/report-and-fix-vulnerabilities/report-privately).

If the button is missing, ask “How can I contact the maintainer privately about security?” in an [issue](https://github.com/kurochan001/kirima-db/issues). Wait for a private contact before sharing any details. Do not attach files to the issue.

## What to include in the private report

- The commit or the output of `kirima-db --version`, your operating system and the command you ran.
- What happened, what you expected and who could be affected.
- Steps to reproduce the problem with a small example you can share.

A run database may contain design names, paths, command lines and logs. Use a made-up example if the original contains confidential data. Check [what the database contains](docs/FAQ.md#may-i-give-a-database-to-someone-else) before sending it.

## Opening a database from someone else

The reader sets no limit on the size of a ZIP file after extraction. Open untrusted files only in an isolated environment with limited disk space. See the [FAQ on opening databases safely](docs/FAQ.md#is-it-safe-to-open-a-database-from-someone-else).
