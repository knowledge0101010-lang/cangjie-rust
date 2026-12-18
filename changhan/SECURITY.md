# Security

이 저장소는 이력 보존용이며, 활성 개발은
[cangjie-forge](https://github.com/knowledge0101010-lang/cangjie-forge)에서
이뤄집니다. 엔진 자체의 취약점은 cangjie-forge 쪽에도 함께 신고해 주세요.

## Reporting

Report suspected vulnerabilities privately via GitHub Security Advisories
(repository **Security** tab → *Report a vulnerability*) instead of a public
issue. Do not include real credentials or tokens in a report.

## Scope and trust boundaries

- `./cjh test` / `translate` only read the named `.cjh` file
  (`translate -o` writes the named output file).
- `./cjh run` executes the local Cangjie toolchain (`cjpm build` / `run`)
  on the translated source and overwrites the tracked
  `smoke_proj/src/main.cj`. An SDK env script is sourced **only** when you
  explicitly set `CHANGHAN_ENVSETUP` to its path — neighbouring files next
  to the clone are never auto-executed.
- `scripts/verify.sh` runs `cargo test` and `cjpm` only when those tools
  are already on `PATH`; `--light` runs Python checks only.
- The Cangjie SDK is not redistributed here; see [`NOTICE.md`](./NOTICE.md).
- Never commit secrets. `.env` files are git-ignored; the translator needs
  no credentials.
