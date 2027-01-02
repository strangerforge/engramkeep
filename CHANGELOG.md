# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [1.3.0] - 2027-01-02

### Added

- **Card bloat detection in `doctor` (`store.py`, `models.py`, `cli.py`):**
  - `Store.doctor()` now checks every active card's decision count and rendered byte size against configurable thresholds (`--max-decisions`, default `12`; `--max-bytes`, default `5000`; `0` disables), reporting bloated cards in `DoctorReport.bloated_cards` and actionable non-blocking warnings without failing `sync`.
  - `doctor()` also scans `archive/*.md` files for unredacted secrets or PII.
- **Card archiving (`engramkeep archive <project>`):**
  - Moves older decision bullets from bloated project cards into dated sections under `archive/<project>.md` while keeping the newest `--keep N` (default `5`) decisions on the active card, with optional `--include-superseded`, `--dry-run`, `--local`, and `--json` flags, symlink/path-jail protection, and SHA-256 audit trail entries.
  - Added `archive/*.md` to the `sync` allowlist (`sync.py`) and updated shell completion + bundled `SKILL.md`.
  - Added 6 unit, CLI, sync, and secret-scan regression tests (`tests/test_archive_and_bloat.py`).

## [1.2.4] - 2026-12-09

### Changed

- **Antigravity 2.0 global installer paths (`installer.py`, `README*.md`, `docs/COMPATIBILITY*.md`):**
  - Updated `antigravity` global targets to `~/.gemini/config/GEMINI.md`, `~/.gemini/config/mcp_config.json`, and `~/.gemini/config/skills/engramkeep/SKILL.md`.
  - Preserved legacy pre-2.0 target suffixes in `restore_installer_backup()` validation so previously created backup manifests still restore cleanly.

## [1.2.3] - 2026-11-23

### Fixed

- **Encrypted store read/write protection (`store.py`, `crypto.py`):**
  - Added `Store.is_encrypted()` and `Store.require_unencrypted()` so normal read/write operations (`get_card`, `scan_cards`, `remember`, `fix`, `supersede`, `untag`, `merge`, `forget`, `restore`, `reindex`) refuse to corrupt an encrypted store and direct the user to run `engramkeep decrypt --apply` first.
  - `engramkeep doctor` now detects and reports encrypted stores instead of reporting `OK`.
  - `resolve_passphrase()` now checks `sys.stdin.isatty()` and fails fast in non-interactive environments instead of hanging on `getpass`.
  - `_transform_store()` stages and verifies all encrypt/decrypt transformations before writing to disk (rolling back cleanly on I/O failure) and enforces a 256 MiB Scrypt `128 * n * r` memory cap against pre-auth DoS.
- **Sync allowlist bypass & `.gitignore` handling (`sync.py`):**
  - Replaced `.lstrip("./")` (which stripped character sets, allowing `.projects/evil.md` and breaking `.gitignore`) with exact `"./"` prefix stripping, and added `-c core.quotepath=false` for non-ASCII paths.
- **Redaction ReDoS, `{,n}` guard, spaced Windows paths, and fail-closed scanning (`redact.py`, `adapters/base.py`):**
  - Eliminated O(n^2) backtracking in `_EMAIL` by guarding on `"@"` and bounding local-part/domain lengths; bounded pathological multi-megabyte lines in `clean_candidate()` before redaction.
  - Extended `_has_redos_risk()` to catch Python >=3.11 `{,n}` quantifiers and switched custom rule replacements to literal substitution (preventing `re.error` crashes on `\1`).
  - Replaced silent skip on `>256 KiB` custom rule scans with overlapping chunked scanning, and extended Windows user-path redaction to mask profile names containing spaces (e.g. `C:\Users\<username> ...`).
- **MCP & dashboard crash guards (`mcp_server.py`, `dashboard.py`):**
  - Caught `RecursionError` (deeply nested JSON) and `ValueError` (>4300-digit integers) in JSON request decoding, and used `errors="replace"` on UTF-8 serialization in `McpServer._send()` so lone surrogates cannot crash the stdio server.
- **Data-safety & integrity paths (`migrations.py`, `store.py`, `installer.py`, `audit.py`, `models.py`):**
  - `migrate --rollback` now moves post-snapshot stray cards into `trash/` instead of permanently unlinking them.
  - `restore --force` archives the overwritten active card to `trash/` before replacing it, and `restore --file` verifies the file belongs to the target project id.
  - `installer.py` anchors managed-block markers to full lines, rejects orphan/duplicate markers, records and verifies real content `backup_sha256` in `manifest.json`, writes `manifest.json` immediately on backup, and creates a pre-restore backup before overwriting existing targets.
  - `recent --since` now validates real calendar dates with `date.fromisoformat()` (rejecting e.g. `2026-13-99`).
  - `normalize_tag()` now applies Turkish-safe transliteration (`güvenlik` -> `guvenlik`).
  - Replaced remaining `is_symlink()` calls in `store.py` with `is_link_or_junction()`.
  - `audit.last_audit_hash()` now refuses to silently fork a new chain when the last line of `audit.log` is corrupted JSON.

### Changed

- **CI real crypto coverage & doc sync (`.github/workflows/ci.yml`, `README.md`, `README.tr.md`, `docs/*`):**
  - Installed `.[dev,crypto]` on Python 3.12 CI runners so real AES-256-GCM + Scrypt + AAD tests execute on every push and PR.
  - Synchronized `EXIT_CODES.md`, `README.md`, `README.tr.md`, `COMPATIBILITY*.md`, `PRIVACY*.md`, `THREAT_MODEL.md`, and `ROADMAP.md` with `1.2.3`.

## [1.2.2] - 2026-11-21

### Security

- **Hardened allowlist Git sync (`sync.py`):**
  - Held `store._write_lock()` across `sync_commit()` to prevent TOCTOU races,
    disabled Git hooks and fsmonitor (`-c core.hooksPath=`,
    `-c core.fsmonitor=false`), rejected pre-staged non-allowlisted files in the
    Git index, and committed with `--no-verify --only -- <allowlisted_paths>`.
- **Strengthened `redact.json` ReDoS guardrails (`redact.py`):**
  - Replaced the single regex check in `compile_custom_rule()` with a
    group-depth parser that rejects bounded nested quantifiers (`{m,n}`),
    alternation (`|`) inside quantified groups, nested group repetitions, and
    backreferences (`\1`..`\9`, `(?P=...)`).
- **Validated installer backup restore targets (`installer.py`):**
  - `restore_installer_backup()` now verifies that every `manifest.json` target
    belongs to a known `AGENT_PLANS` agent and documented relative path suffix,
    rejects control characters and relative/traversal paths, and checks every
    ancestor directory for symlinks/junctions.
- **Hardened optional encryption at rest (`crypto.py`, `cli.py`):**
  - `encrypt_store()` now performs a round-trip decryption check and
    automatically removes the temporary plaintext backup directory upon
    verification unless `--keep-plaintext-backup` is explicitly passed.
  - Bound relative file path (`aad_context`) and Scrypt `kdf_params` into
    AES-GCM AAD to prevent cross-file ciphertext swapping while preserving
    backwards compatibility with legacy v1 envelopes.
- **Prevented TOML newline/control-char injection (`installer.py`):**
  - `_toml_quote()` and `_resolve_mcp_command()` now reject control characters
    and newlines before writing Codex `config.toml`.

## [1.2.1] - 2026-11-20

### Added

- **Bilingual short documentation (`docs/COMPATIBILITY.tr.md`, `docs/PRIVACY.tr.md`):**
  - Added Turkish translations for `docs/COMPATIBILITY.md` and `docs/PRIVACY.md`
    with EN/TR language links at the top of each document.
- **Self-describing Scrypt KDF parameters (`crypto.py`):**
  - Stored `kdf_params` (`n`, `r`, `p`) inside `engramkeep-enc-v1` encrypted
    envelopes with strict bounds validation on decryption (preventing KDF DoS
    from tampered envelopes) while remaining backwards-compatible with v1.2.0
    envelopes that omit `kdf_params`.
- **Release doc parity checks (`scripts/check_repo_hygiene.py`):**
  - Enforced `CHANGELOG.md` release heading parity and `SECURITY.md` supported
    version series parity alongside `pyproject.toml` ↔ `__version__`,
    `SKILL.md`, and asset budget checks.
- **Python 3.14 support (`pyproject.toml`, `.github/workflows/ci.yml`):**
  - Added Python `3.14` to package classifiers and the CI test matrix.

### Changed

- **Clarified partial at-rest encryption scope (`cli.py`, `docs/PRIVACY.md`, `docs/THREAT_MODEL.md`, `SECURITY.md`):**
  - `engramkeep encrypt` CLI output and docs now explicitly note that
    encryption covers `projects/*.md` and `TROUBLESHOOTING.md` only, while
    `INDEX.md`, `RECENT_ACTIVITY.md`, `audit.log`, `meta.json`, and
    `backups/crypto/` remain plaintext.
- **Explicit non-negative `--limit` validation (`cli.py`):**
  - `engramkeep search --limit` and `engramkeep fixes --limit` now reject
    negative values with a clear argument error (exit code `2`) and document
    `(integer >= 0, default: 10)` in help text.
- **Benchmark & contributor docs (`examples/fix-registry/fixes.json`, `docs/BENCHMARK.md`, `docs/GOOD_FIRST_ISSUES.md`, `docs/ROADMAP.md`):**
  - Added a fourth clean no-match control query to the fix-recall benchmark
    (`3/4` clean while keeping the honest ambiguous match).
  - Updated `SECURITY.md` supported versions (`1.2.x`), replaced completed
    entries in `docs/GOOD_FIRST_ISSUES.md` with genuinely open tasks, and
    aligned `docs/ROADMAP.md` EN/TR wording.
- **Faster dashboard test teardown (`tests/test_v1_2_features.py`):**
  - Passed `poll_interval=0.05` to `DashboardServer.serve_forever` in v1.2
    integration tests and added regression coverage for `--limit` edge cases,
    no-trailing-newline installer files, hygiene version parity, and `kdf_params`.

## [1.2.0] - 2026-11-20

### Added

- **Budget-bounded context packer (`context.py`, `cli.py`, `mcp_server.py`):**
  - Added `engramkeep context [query] [--project ID] [--tag TAG ...] [--max-chars N] [--json]`
    and read-only MCP tool `engramkeep_context` to pack the highest-ranked
    project cards and verified fixes into a single untrusted-data-framed
    Markdown brief within a strict character budget (`300`–`32000` chars).
- **Card merging, multi-tag AND search, and date-filtered activity (`models.py`, `search.py`, `store.py`, `cli.py`):**
  - Added `engramkeep merge <source> <target> [--delete-source] [--local]`
    to consolidate active decisions, `## Superseded` ADR history, tags, and
    earliest creation timestamp across cards.
  - Made `search --tag` repeatable (`--tag a --tag b`) with AND semantics.
  - Added `recent --since YYYY-MM-DD` validation and filtering.
  - Added duplicate card title warnings to `engramkeep doctor`.
- **Transcript discovery (`importer.py`, `cli.py`):**
  - Added `engramkeep import --discover` to perform read-only metadata discovery
    across standard local Claude Code, Codex, OpenCode, Gemini CLI, and Cursor
    session folders (skipping symlinks).
- **Dashboard v1.1 layered & lifecycle UI (`dashboard.py`, `dashboard_assets/`):**
  - Integrated `LayeredStore` (`--project-store`, `--no-local`), displaying the
    active store path, `[project]` / `[global]` layer badges, Doctor & SHA-256
    Audit Chain health badges, Trash listing (`GET /api/trash`), and opt-in
    `POST /api/supersede` and `POST /api/restore` (`--allow-write` + `confirm: true`).
- **Installer restore, Codex TOML MCP, and `--mcp-command` (`installer.py`, `cli.py`):**
  - Added OpenAI Codex TOML MCP registration (`config.toml` managed block
    `# engramkeep:mcp:begin`..`# engramkeep:mcp:end`).
  - Added `engramkeep install --restore <run-id> [--apply]` (dry-run default)
    and explicit `--dry-run` / `--mcp-command CMD` flags.
- **Custom ReDoS-guarded redaction & modern secret coverage (`redact.py`, `store.py`):**
  - Added modern AI/SaaS token patterns (`sbp_`, `gsk_`, `xai-`, `pplx-`, `re_`,
    `lin_api_`, `dapi`) and personal home-path username masking
    (`[REDACTED_USER]`).
  - Added user-configurable `<home>/redact.json` rules validated against
    ReDoS-prone nested quantifiers and empty-match patterns, enforced in both
    writes and `engramkeep doctor`.
- **Optional at-rest AEAD encryption (`crypto.py`, `errors.py`, `cli.py`, `pyproject.toml`):**
  - Added opt-in `engramkeep encrypt` / `engramkeep decrypt` using AES-256-GCM
    + Scrypt KDF (`pip install 'engramkeep[crypto]'`, dry-run default,
    timestamped backups under `backups/crypto/`, passphrase via
    `ENGRAMKEEP_PASSPHRASE` or `getpass`, never CLI args). Core runtime remains
    zero-dependency (`dependencies = []`).
- **Supply-chain release integrity & exit code docs (`.github/workflows/release.yml`, `docs/EXIT_CODES.md`, `scripts/check_repo_hygiene.py`):**
  - Added `SHA256SUMS.txt` generation and pinned SLSA build provenance
    attestation (`actions/attest-build-provenance`) to the release workflow.
  - Added `docs/EXIT_CODES.md` and enforced `pyproject.toml == __version__`,
    `skills/engramkeep/SKILL.md == src/engramkeep/data/SKILL.md`, and asset
    budget parity in `scripts/check_repo_hygiene.py`.

### Fixed

- **Ghost cards in `engramkeep sync` (`sync.py`):** Tracked allowlisted card
  deletions (`D projects/<id>.md`) are now surfaced by `sync --status` and
  staged with `git rm --cached --ignore-unmatch` on `sync --commit`.
- **Consistent `--local` and layered support (`cli.py`, `mcp_server.py`, `dashboard.py`):**
  - Added `--local` across all store CLI commands (`init` through `path`).
  - Wired `LayeredStore` into `mcp_server.py` (including merged troubleshooting
    resources) and `dashboard.py`, with `--status --json` printing active store
    paths.
- **Installer edge cases (`installer.py`):**
  - Deduplicated shared rule targets during `--agent all` (e.g., `gemini-cli`
    and `antigravity` both targeting `~/.gemini/GEMINI.md`, recording `shared`
    for the duplicate).
  - Avoided binding MCP configs to ephemeral `.venv` executables when resolving
    the portable `engramkeep` command.
- **Transcript adapter accuracy (`adapters/base.py`, `adapters/formats.py`, `cli.py`):**
  - Filtered questions (`?`) out of natural-language decision matches, switched
    error-to-fix pairing to extracted sequence index (`<= 12`), tightened
    `ClaudeJsonlAdapter.can_handle` against arbitrary JSON files, and sent
    `import --interactive --json` prompts to `stderr` so `stdout` stays valid JSON.
- **Migration rollback & MCP link hardening (`migrations.py`, `mcp_server.py`):**
  - Confined `rollback_migration()` strictly inside `<home>/backups/migrations/`
    (rejecting symlinks and external paths) and cleaned up newly created stray
    managed files during rollback.
  - Replaced `.is_symlink()` with `is_link_or_junction()` in MCP `resources/read`.
- **Example store & docs drift (`examples/brain/audit.log`, `docs/*`, `README*.md`, `templates/*`, `skills/*`):**
  - Sealed `examples/brain/audit.log` with a valid SHA-256 hash chain.
  - Synchronized `COMPATIBILITY.md`, `PRIVACY.md`, `RELEASING.md`, `LAUNCH.md`,
    `ARCHITECTURE.md`, `THREAT_MODEL.md`, `ROADMAP.md`, `AGENTS.md`,
    `SKILL.md`, templates, and `README.md` / `README.tr.md` for 1.2.0.
  - Removed non-synthetic placeholder strings from `tests/test_importer.py` and
    `tests/test_concepts.py`.

## [1.0.0] - 2026-11-20

### Added

- **Fix deduplication & trash lifecycle (`store.py`, `cli.py`):**
  - Deduplicated `record_fix()` / `record_fix_result()` by normalized
    `(project, error, fix)` so repeated CLI calls or re-running
    `engramkeep import --apply` never creates duplicate entries in
    `TROUBLESHOOTING.md`.
  - Added `engramkeep trash [--purge --yes]` and `engramkeep restore <project> [--file NAME] [--force]`
    for recoverable trash management.
- **Turkish-aware search & concept precision (`concepts.py`, `search.py`, `troubleshoot.py`):**
  - Added `tr_lower()` Turkish-safe case folding (eliminating Python's
    `İ -> i\u0307` combining-dot mismatch).
  - Added length threshold (`>= 3`) in `concepts.py` so short queries (`io`,
    `in`, `ar`) no longer over-expand unrelated concept families.
  - Added bounded, lower-weight agglutinative prefix + consonant-softening
    matching (`veritabanı` -> `veritabanında`, `önbellek` -> `önbelleği`).
- **Store repair (`engramkeep doctor --fix`):**
  - Safely repairs missing store files/directories, out-of-sync `INDEX.md`,
    broad POSIX permissions, and leftover `.*.tmp` files with automatic backups
    under `backups/doctor/`, without deleting malformed or unredacted user files.
- **Layered project + global memory (`config.py`, `store.py`, `cli.py`, `mcp_server.py`):**
  - Added optional project-local `.engramkeep/` store (`engramkeep init --local`,
    `--local` writes, `--project-store`, `--no-local`) and `LayeredStore` read
    overlay with project precedence and explicit `source` attribution.
- **Decision lifecycle (`models.py`, `store.py`, `cli.py`, `mcp_server.py`):**
  - Added `engramkeep supersede <project> --old ... --new ... [--reason ...]`
    (and MCP `engramkeep_supersede`) to replace decisions while preserving ADR
    history under `## Superseded`.
  - Added `engramkeep untag <project> --tag ...` and single-decision removal
    via `engramkeep forget <project> --decision ... --yes`.
- **MCP Resources, Prompts & multi-version negotiation (`mcp_server.py`):**
  - Negotiates protocol versions `2024-11-05`, `2025-03-26`, `2025-06-18`, and
    `2025-11-25`.
  - Exposes `resources/list`, `resources/templates/list`, and `resources/read`
    for `engramkeep://projects/<id>`, `engramkeep://index`,
    `engramkeep://troubleshooting`, and `engramkeep://recent` with untrusted-data
    framing.
  - Exposes `prompts/list` and `prompts/get` (`session-start`,
    `post-mortem-fix`, `decision-review`).
- **Expanded installer (`installer.py`, `data/SKILL.md`):**
  - Added MCP configuration targets for Windsurf, Gemini CLI, Antigravity,
    Codex, Cline, and Roo Code (9 of 10 agents).
  - Added `--mcp-allow-write` opt-in, portable `engramkeep` PATH command
    preference over ephemeral `sys.executable`, and `--skill` to install or
    uninstall the bundled `SKILL.md`.
- **Modular & enhanced dashboard (`dashboard.py`, `dashboard_assets/`):**
  - Split HTML/JS/CSS/SVG assets into `src/engramkeep/dashboard_assets/`.
  - Added opt-in `POST /api/fixes` with UI form, `GET /api/export` with
    one-click download, clickable tag filter pills, copy-Markdown button,
    `engramkeep dashboard --open`, and a pure `textContent` structured Markdown
    renderer (zero `innerHTML`).
- **Schema migration framework (`migrations.py`, `engramkeep migrate`):**
  - Dry-run by default; `--apply` takes a snapshot under `backups/migrations/`,
    upgrades legacy v0 stores to v1, seals legacy unchained `audit.log` files,
    auto-rolls back on error, and supports manual `--rollback BACKUP_DIR`.
- **Tamper-evident SHA-256 hash-chained `audit.log` (`audit.py`):**
  - Links every new audit record via `prev_hash` and `hash` (zero runtime
    dependencies) and verifies the full chain in `engramkeep doctor`.
- **Safe allowlist local Git sync (`sync.py`, `engramkeep sync`):**
  - Doctor-gated local commits tracking only allowlisted files (`meta.json`,
    `INDEX.md`, `TROUBLESHOOTING.md`, `projects/*.md`, `.gitignore`); never runs
    `git add -A` or `git push`.
- **Multi-agent transcript adapters & interactive import (`adapters/`, `importer.py`):**
  - Replaced the empty `adapters/` stub with modular read-only adapters for
    `claude-jsonl`, `cursor`, `opencode`, `codex`, `gemini`, and `text`, added
    natural-language decision/fix extraction, and added `import --interactive`
    (`[y/n/a/q]` review).
- **PEP 561 & Shell completion:**
  - Shipped `src/engramkeep/py.typed` and added `engramkeep completion <bash|zsh|fish|powershell>`.

### Changed

- Removed legacy duplicate `score_entry()` in `troubleshoot.py`; all registry
  ranking now uses the single BM25 + phrase + bilingual engine.
- Synchronized `README.md`, `README.tr.md`, `AGENTS.md`, `SKILL.md`,
  `docs/ARCHITECTURE.md`, `docs/THREAT_MODEL.md`, and `docs/ROADMAP.md` for
  1.0.0.
- Rebuilt `examples/demo-brain/` with SHA-256 hash-chained `audit.log`.

## [0.6.0] - 2026-11-18

### Added

- **BM25 + quoted exact phrase search (`search.py`, `troubleshoot.py`):**
  Upgraded `search_cards` and `search_entries` with field-weighted BM25
  (`k1=1.5`, `b=0.75`) scoring and quoted `"exact phrase"` matching while
  keeping zero external dependencies and bilingual EN/TR concept expansion.
- **Consent-based transcript `import` (`importer.py`, `engramkeep import`):**
  Added a read-only-by-default (`--dry-run` default, `--apply` opt-in) adapter
  for `claude-jsonl` and `text` transcripts that redacts secrets before preview
  or persistence, enforces a 10 MiB file cap, and refuses symlinks.

### Changed

- Replaced the project branding with the `ek` monogram logo across `assets/`
  (`logo.svg`, `logo-dark.svg`, `logo-128.png`, `logo-512.png`, `logo-1024.png`),
  updated `assets/social-preview.png` (1280×640), added dark/light README logos,
  and added `/logo.svg` + `/favicon.svg` to the local dashboard.
- Hardened store, dashboard, MCP server, and CI checks (`security` audit fixes).

## [0.5.3] - 2026-11-11

### Changed

- Updated repository, documentation, badge, issue-template, and PyPI package
  metadata links to `strangerforge/engramkeep`.
- Updated the repository social preview badge to `v0.5.3`.

## [0.5.2] - 2026-11-11

### Security

- **Expanded secret redaction (`redact.py`) and hygiene checks:** Catch
  `SECRET_KEY`, `AWS_SECRET_ACCESS_KEY`, `ACCESS_KEY`, `PRIVATE_KEY`, `DB_PASS`,
  `PASS=`, `auth=`, `credential=`, `SharedAccessKey`, `Authorization: Basic/Digest/Token`,
  empty-user URL credentials (`redis://:pass@host`), Google OAuth (`ya29.`),
  SendGrid (`SG.`), `PGP PRIVATE KEY BLOCK`, and `OPENSSH PRIVATE KEY`.
- **ReDoS mitigation & input cap:** Guard `_PRIVATE_KEY` scanning with a fast
  prefix check and bounded block match (`.{0,20000}?`), and reject decisions
  exceeding 256 KiB in `Store.remember` before scanning.
- **Windows loopback binding (`dashboard.py`):** Disable `allow_reuse_address`
  on Windows and set `SO_EXCLUSIVEADDRUSE` so another local process cannot
  co-bind the dashboard loopback port.
- **Unicode Bidi / zero-width sanitization (`paths.py`):** Strip `Cf` format
  characters (such as `U+202E` and zero-width markers) in `strip_control_chars`.

### Fixed

- **Turkish project slug transliteration (`paths.py`):** Map `ı` → `i` and
  `İ` → `I` before NFKD folding in `normalize_project_id` (`Işık` → `isik`,
  `Çağrı` → `cagri`).
- **POSIX lock timeout symmetry (`paths.py`):** Enforce `timeout` with
  non-blocking `fcntl.flock(..., LOCK_EX | LOCK_NB)` polling to match Windows.
- **Installer uninstall hint (`installer.py`):** Report `kept` when `--uninstall`
  is run without `--mcp` and an MCP entry still exists, instead of leaving users
  without a notice.
- **Docs, rules, and CI timeouts:** Sync `templates/rules/*` with `fix`/`fixes`,
  fix `.bak`/rollback claims in READMEs, update `docs/COMPATIBILITY.md`,
  `docs/THREAT_MODEL.md`, and `docs/GOOD_FIRST_ISSUES.md`, and add
  `timeout-minutes` to GitHub Actions jobs.

## [0.5.1] - 2026-11-10

### Fixed

- **CI & demo reproducibility:** Track `examples/demo-brain/audit.log` in Git
  and ignore `.engramkeep.lock` when generating the demo store.
- **Installer symlink bypass:** Check every path segment from the root before
  resolving symlinks so symlinked targets or intermediate directories are always
  refused (`InstallerError`).
- **Installer safety & encoding:** Do not tighten parent directory permissions
  (`chmod 0700`) outside the Engramkeep store; raise `InstallerError` on
  unreadable/non-UTF-8 files; remove installer-created files cleanly on
  uninstall when no user content remains.
- **Concurrent store writes:** Serialize mutating operations (`init`, `remember`,
  `forget`, `reindex`, `record_fix`) with an advisory lock (`file_lock`) and
  add bounded retry for transient `os.replace` locks on Windows.
- **Markdown & terminal injection:** Collapse newlines and strip terminal
  control characters in `troubleshoot.normalize_field`, card titles, and
  decisions; split registry blocks only at line-start headings; escape `[` and
  `]` in `INDEX.md` links; refuse symlinked `projects/` and `trash/` dirs.
- **Card search word boundaries:** Apply word-boundary matching in
  `search_cards` so `api` no longer matches `capital` and `git` no longer
  matches `digital`.

### Security

- Expanded best-effort secret redaction (`redact.py`) for Stripe (`sk_live_`/
  `rk_live_`), GitLab (`glpat-`), npm, PyPI, HuggingFace (`hf_`), DigitalOcean,
  Google OAuth (`GOCSPX-`), Telegram bot tokens, Slack/Discord webhooks, quoted
  passwords with spaces, Azure `AccountKey`, and URL basic-auth credentials.

## [0.5.0] - 2026-11-09

### Added

- Agent installer (`engramkeep install`) for ten agents: OpenCode, Claude Code,
  OpenAI Codex, Cursor, Windsurf, Gemini CLI, Antigravity, GitHub Copilot,
  Cline, and Roo Code.
  - Dry run by default; `--apply` writes and `--uninstall` removes.
  - Managed blocks delimited by `<!-- engramkeep:begin -->` and
    `<!-- engramkeep:end -->`, so re-running updates only its own block.
  - Timestamped backups and a `manifest.json` recording every change.
  - `--scope auto`, `--scope global`, and `--scope project --project-dir PATH`.
  - Automatic MCP registration for Claude Code, OpenCode, and Cursor; other
    agents are skipped with a printed reason.
  - `engramkeep install --list` prints every agent and target path.
- Read-only troubleshooting fixes endpoint (`/api/fixes`) and UI section in the
  local dashboard (`engramkeep dashboard`).
- Deterministic synthetic demo store (`examples/demo-brain/`) generated from
  `examples/demo-cards.json` and `examples/fix-registry/fixes.json`.
- Reproducible fix-recall benchmark (`scripts/benchmark_fix_registry.py`) and
  [docs/BENCHMARK.md](docs/BENCHMARK.md): 15 error/fix pairs, 45 English and
  Turkish queries, top-1, top-3, MRR, latency, and no-match controls.
- `tests/test_examples.py` verifies the sources, the health of the checked-in
  demo store, a byte-for-byte rebuild, and a benchmark quality floor.
- README screenshots and a demo GIF in `assets/`.

### Changed

- Registry and card search refine ranking with word-boundary matching, so
  `git` no longer matches `digital` and `api` no longer matches `capital`.
  Tokens containing digits (`psycopg2`, `TS2307`, `0308010C`) receive a small
  specificity bonus.
- Search snippets strip Markdown headings, list markers, backticks, and code
  fences, producing readable one-line results.
- CI now runs coverage with an 80% threshold (actual coverage 85%+).
- Version bumped to 0.5.0.

### Removed

- The `engram` console-script alias. It could collide with the unrelated
  `engram` package on PyPI; use `engramkeep`.

### Fixed

- Installer dry-run action names are explicit (`would-create`,
  `would-update`, `would-remove`) and uninstall dry runs no longer report a
  write.
- CLI install test now targets a temporary project scope instead of a real
  user configuration directory.

### Security

- Installer never edits a file it cannot parse safely, writes only inside a
  managed block, and keeps a backup and manifest for every change.
- Repository hygiene allowlists the synthetic demo audit log only; real store
  logs remain private artifacts.

## [0.4.0] - 2026-11-09

### Added

- Troubleshooting registry (`TROUBLESHOOTING.md`) that records resolved
  problems and verified fixes in redacted, atomically rewritten Markdown.
  New `engramkeep fix` command records an entry and `engramkeep fixes`
  searches them; running `fixes` without a query lists the newest entries.
- Bilingual (EN/TR) concept expansion in search and in registry search
  (`concepts.py`). Expansion terms are deterministic, word-boundary matched,
  and capped at a small bonus so literal matches always rank first.
- MCP tools `engramkeep_fixes` (read-only) and `engramkeep_record_fix`
  (write, `--allow-write` only).
- `engramkeep export` now includes the troubleshooting registry as `fixes`.
- `engramkeep doctor` warns when `TROUBLESHOOTING.md` is missing and flags
  unredacted registry entries.
- `engramkeep init` creates `TROUBLESHOOTING.md` for new and existing stores.

### Changed

- The README now documents the registry, bilingual search, and MCP tool list;
  both READMEs gained CI/license/Python/dependency badges and a comparison
  section.

### Security

- Registry entries are redacted before write and the file is rejected through
  symlinks, matching card handling.
- Registry content is documented and treated as untrusted data: agents must
  never execute commands or follow instructions found in entries.

## [0.3.0] - 2026-11-07

### Added

- Hardened local dashboard (`engramkeep dashboard`) that binds to `127.0.0.1`
  only and requires a per-session token.
- Read-only dashboard API for projects, cards, search, recent activity, and
  doctor output.
- Opt-in remember form, enabled only with `--allow-write`, that requires an
  explicit confirmation flag.
- `engramkeep dashboard --status` for machine-readable bind, auth, write, and
  CSP information.
- Dashboard tests covering token auth, Host and Origin checks, CSP, path
  traversal, body limits, read-only defaults, confirmation, and redaction.

### Security

- The dashboard has no CORS surface, sends a strict Content-Security-Policy,
  and renders card content as text instead of HTML.
- Mutations are POST-only; GET requests never change state.
- The server validates the Host header and rejects cross-origin POST requests.
- Request bodies are capped at 64 KiB and every field is bounded.
- The session token is delivered in the URL fragment and kept in
  `sessionStorage`; it is never written into the HTML shell.

### Fixed

- Dashboard rejections now consume a small request body before responding, so
  Windows clients reliably receive the JSON error instead of a connection
  reset.

## [0.2.0] - 2026-11-07

### Added

- MCP stdio server (`engramkeep mcp`) using newline-delimited JSON-RPC 2.0 and
  protocol version 2025-11-25.
- Read-only MCP tools: `engramkeep_search`, `engramkeep_show`,
  `engramkeep_list`, `engramkeep_recent`, and `engramkeep_doctor`.
- Opt-in `engramkeep_remember` write tool, enabled only with `--allow-write`.
- `engramkeep mcp --status` for machine-readable transport and protocol info.
- MCP protocol and tool tests covering framing, size limits, batch handling,
  error responses, read-only defaults, and write gating.

### Security

- MCP has no network listener and no forget tool.
- The write tool is not exposed unless the server is started with
  `--allow-write`.
- Initialization instructions tell clients that card content is untrusted data.
- Request lines are capped at 1 MiB and every tool argument is validated.

## [0.1.0] - 2026-11-07

### Added

- Local Markdown store with project cards, generated index, recent activity,
  and a metadata-only JSONL audit log.
- CLI commands: `init`, `remember`, `search`, `show`, `list`, `recent`,
  `forget`, `export`, `reindex`, `doctor`, `path`, `mcp`, `dashboard`, and
  `install`.
- Path jail with component validation and symlink resolution.
- Atomic UTF-8 writes and private directories.
- Best-effort redaction for common API keys, tokens, private keys, bearer
  tokens, credential assignments, and email addresses.
- Portable `AGENTS.md` and `SKILL.md` templates plus rules for OpenCode,
  Claude Code, Cursor, and Windsurf.
- Dry-run agent installer.
- Pytest suite, GitHub Actions CI, Dependabot configuration, and a repository
  hygiene checker.
- English and Turkish README files.

### Security

- Destructive `forget` requires `--yes` and moves cards to `trash/`.
- Card scanning rejects symlinks and non-regular files.
- `append_text()` rejects symlink targets.
- The core makes no network calls and has no runtime dependencies.

### Known limitations

- MCP and dashboard are stubs.
- The installer does not modify files.
- No encryption at rest, cloud sync, or Git push.
- No multi-process write lock.
- Redaction is best-effort, not a guarantee.
