# FieldCheck Review security policy

## Scope and maintained version
FieldCheck Review is an offline, experimental data-quality review tool for trusted, authorized field-research exports. Use the latest maintained source on the default branch and check its version in the project metadata. Earlier revisions remain in repository history; maintenance or long-term support for every old revision is not promised.

## Safe use
- Run against ordinary authorized local files only. FieldCheck Review is not an anonymizer, malware scanner, encryption tool, hostile-file parser sandbox, or certification of study coverage.
- Keep source exports, private mappings and rule configurations, roster inputs, local schema output and detailed receipts in a trusted private directory. Even summary counts and positions may be sensitive.
- No account, network service, telemetry, or automatic correction is needed for the supported local workflows. Dependencies and operating-system protections remain outside the application's guarantees.
- Reports are written to new filenames without overwriting existing files; Windows relies on the chosen directory's permissions. Read the [data-handling limits](docs/PRIVACY.md) before using participant data.

## Report a vulnerability responsibly
Use the repository Security tab's private vulnerability reporting if available. Otherwise open a minimal public issue requesting a private reporting channel; do not include exploit details, credentials, identifiers, survey data, or other sensitive material. Reproduce using fictional data. Include the exact commit/version, operating system and Python version, steps, expected and observed behavior, and potential impact.

Security reviews and regression checks support improvement, not a security certification or guaranteed response time. The project is distributed under the [MIT license](LICENSE).
