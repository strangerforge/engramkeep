"""Tests for the agent installer and managed-block updates."""

from __future__ import annotations

import json
import os
import stat
from pathlib import Path

import pytest

from engramkeep.errors import InstallerError
from engramkeep.installer import (
    BEGIN_MARKER,
    END_MARKER,
    TOML_BEGIN_MARKER,
    TOML_END_MARKER,
    InstallResult,
    available_agents,
    install_agents,
    plan_installation,
)


def run_install(
    agent: str,
    tmp_path: Path,
    *,
    scope: str = "project",
    mcp: bool = False,
    dry_run: bool = True,
    remove: bool = False,
):
    return install_agents(
        agent,
        user_home=tmp_path / "home",
        project_dir=tmp_path / "project",
        backup_root=tmp_path / "backups",
        scope=scope,  # type: ignore[arg-type]
        mcp=mcp,
        dry_run=dry_run,
        remove=remove,
    )


def test_unknown_agent_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(KeyError):
        run_install("does-not-exist", tmp_path)


def test_available_agents_are_stable() -> None:
    agents = available_agents()
    assert agents[0] == "opencode"
    assert "claude-code" in agents
    assert len(agents) == len(set(agents))


def test_plan_lists_global_and_project_targets() -> None:
    plan = plan_installation("claude-code")
    assert plan.global_target == "~/.claude/CLAUDE.md"
    assert plan.project_target == "CLAUDE.md"
    assert plan.mcp_global == "~/.claude.json"


def test_dry_run_does_not_write(tmp_path: Path) -> None:
    target = tmp_path / "project" / "CLAUDE.md"
    target.parent.mkdir(parents=True)
    target.write_text("# User rules\n\nKeep this.\n", encoding="utf-8")

    result = run_install("claude-code", tmp_path)

    assert result.mode == "dry-run"
    assert result.operations[0].action == "would-update"
    assert target.read_text(encoding="utf-8") == "# User rules\n\nKeep this.\n"
    assert not (tmp_path / "backups").exists()


def test_apply_preserves_content_and_backs_up(tmp_path: Path) -> None:
    target = tmp_path / "project" / "CLAUDE.md"
    original = "# User rules\n\nKeep this.\n"
    target.parent.mkdir(parents=True)
    target.write_text(original, encoding="utf-8")

    result = run_install("claude-code", tmp_path, dry_run=False)

    updated = target.read_text(encoding="utf-8")
    assert "Keep this." in updated
    assert BEGIN_MARKER in updated
    assert END_MARKER in updated
    assert result.operations[0].action == "updated"
    assert result.backup_dir is not None
    assert result.backup_dir.is_dir()

    manifest = json.loads((result.backup_dir / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["operations"][0]["action"] == "updated"
    backup_name = result.operations[0].backup
    assert backup_name is not None
    assert (result.backup_dir / backup_name).read_text(encoding="utf-8") == original


def test_apply_is_idempotent(tmp_path: Path) -> None:
    target = tmp_path / "project" / "CLAUDE.md"
    target.parent.mkdir(parents=True)
    target.write_text("# User rules\n", encoding="utf-8")

    run_install("claude-code", tmp_path, dry_run=False)
    first = target.read_text(encoding="utf-8")
    second_result = run_install("claude-code", tmp_path, dry_run=False)

    assert target.read_text(encoding="utf-8") == first
    assert first.count(BEGIN_MARKER) == 1
    assert second_result.operations[0].action == "unchanged"


def test_uninstall_removes_only_the_managed_block(tmp_path: Path) -> None:
    target = tmp_path / "project" / "CLAUDE.md"
    original = "# User rules\n\nKeep this.\n"
    target.parent.mkdir(parents=True)
    target.write_text(original, encoding="utf-8")

    run_install("claude-code", tmp_path, dry_run=False)
    result = run_install("claude-code", tmp_path, dry_run=False, remove=True)

    assert result.operations[0].action == "removed"
    assert target.read_text(encoding="utf-8") == original
    assert BEGIN_MARKER not in target.read_text(encoding="utf-8")


def test_cursor_project_scope_has_frontmatter(tmp_path: Path) -> None:
    result = run_install("cursor", tmp_path, dry_run=False)
    target = tmp_path / "project" / ".cursor" / "rules" / "engramkeep.mdc"
    assert result.operations[0].target == str(target.resolve())
    text = target.read_text(encoding="utf-8")
    assert text.startswith("---\n")
    assert "alwaysApply: true" in text
    assert text.count(BEGIN_MARKER) == 1


def test_global_scope_uses_user_home(tmp_path: Path) -> None:
    result = run_install("claude-code", tmp_path, scope="global", dry_run=False)
    target = tmp_path / "home" / ".claude" / "CLAUDE.md"
    assert target.is_file()
    assert result.operations[0].target == str(target.resolve())


def test_mcp_registration_merges_existing_json(tmp_path: Path) -> None:
    config = tmp_path / "home" / ".claude.json"
    config.parent.mkdir(parents=True)
    config.write_text(
        json.dumps({"theme": "dark", "mcpServers": {"other": {"command": "other"}}}),
        encoding="utf-8",
    )

    result = run_install("claude-code", tmp_path, scope="global", mcp=True, dry_run=False)

    data = json.loads(config.read_text(encoding="utf-8"))
    assert data["theme"] == "dark"
    assert data["mcpServers"]["other"] == {"command": "other"}
    assert "engramkeep" in data["mcpServers"]
    assert any(op.target == str(config.resolve()) for op in result.operations)


def test_mcp_uninstall_removes_only_engramkeep(tmp_path: Path) -> None:
    config = tmp_path / "home" / ".claude.json"
    config.parent.mkdir(parents=True)
    config.write_text(
        json.dumps({"mcpServers": {"other": {"command": "other"}}}),
        encoding="utf-8",
    )

    run_install("claude-code", tmp_path, scope="global", mcp=True, dry_run=False)
    run_install("claude-code", tmp_path, scope="global", mcp=True, dry_run=False, remove=True)

    data = json.loads(config.read_text(encoding="utf-8"))
    assert "engramkeep" not in data["mcpServers"]
    assert data["mcpServers"]["other"] == {"command": "other"}


def test_invalid_mcp_json_is_refused(tmp_path: Path) -> None:
    config = tmp_path / "home" / ".claude.json"
    config.parent.mkdir(parents=True)
    config.write_text("{not json", encoding="utf-8")

    with pytest.raises(InstallerError):
        run_install("claude-code", tmp_path, scope="global", mcp=True, dry_run=False)
    assert config.read_text(encoding="utf-8") == "{not json"


_CODEX_USER_TOML = 'model = "synthetic-model"\n\n[profiles.example]\napproval = "never"\n'
_CODEX_ENTRY = '[mcp_servers.engramkeep]\ncommand = "stale"\nargs = ["mcp"]\n'
_UNBALANCED = "unbalanced or orphan managed-block markers"


def _run_codex_mcp(tmp_path: Path, *, dry_run: bool, remove: bool = False) -> InstallResult:
    return install_agents(
        "codex",
        user_home=tmp_path / "home",
        project_dir=tmp_path / "project",
        backup_root=tmp_path / "backups",
        scope="project",
        mcp=True,
        mcp_command="/opt/synthetic/engramkeep",
        dry_run=dry_run,
        remove=remove,
    )


@pytest.mark.parametrize(
    ("body", "message"),
    [
        pytest.param(
            f"{_CODEX_USER_TOML}\n{TOML_BEGIN_MARKER}\n{_CODEX_ENTRY}",
            _UNBALANCED,
            id="unclosed-begin",
        ),
        pytest.param(
            f"{_CODEX_USER_TOML}\n{_CODEX_ENTRY}{TOML_END_MARKER}\n",
            _UNBALANCED,
            id="orphan-end",
        ),
        pytest.param(
            f"{TOML_END_MARKER}\n{_CODEX_ENTRY}{TOML_BEGIN_MARKER}\n{_CODEX_USER_TOML}",
            _UNBALANCED,
            id="end-before-begin",
        ),
        pytest.param(
            f"{TOML_BEGIN_MARKER}\n{_CODEX_USER_TOML}{TOML_BEGIN_MARKER}\n"
            f"{_CODEX_ENTRY}{TOML_END_MARKER}\n",
            _UNBALANCED,
            id="nested-begin",
        ),
        pytest.param(
            f"{_CODEX_USER_TOML}\n{TOML_BEGIN_MARKER}\n{_CODEX_ENTRY}{END_MARKER}\n",
            _UNBALANCED,
            id="mismatched-markdown-end",
        ),
        pytest.param(
            f"{TOML_BEGIN_MARKER}\n{_CODEX_ENTRY}{TOML_END_MARKER}\n{_CODEX_USER_TOML}"
            f"{TOML_BEGIN_MARKER}\n{_CODEX_ENTRY}{TOML_END_MARKER}\n",
            "multiple managed blocks found",
            id="duplicate-blocks",
        ),
    ],
)
@pytest.mark.parametrize("remove", [False, True], ids=["install", "uninstall"])
@pytest.mark.parametrize("dry_run", [True, False], ids=["dry-run", "apply"])
def test_codex_toml_malformed_markers_are_refused_without_changes(
    tmp_path: Path, body: str, message: str, remove: bool, dry_run: bool
) -> None:
    config = tmp_path / "project" / ".codex" / "config.toml"
    config.parent.mkdir(parents=True)
    original = body.encode("utf-8")
    config.write_bytes(original)

    with pytest.raises(InstallerError, match=message) as excinfo:
        _run_codex_mcp(tmp_path, dry_run=dry_run, remove=remove)

    assert "refusing to edit" in str(excinfo.value)
    assert config.read_bytes() == original
    assert not (tmp_path / "project" / "AGENTS.md").exists()
    assert sorted(p.name for p in config.parent.iterdir()) == ["config.toml"]
    assert not (tmp_path / "backups").exists()


def test_all_preflights_invalid_codex_toml_before_writing_shared_rules(tmp_path: Path) -> None:
    project = tmp_path / "project"
    config = project / ".codex" / "config.toml"
    config.parent.mkdir(parents=True)
    config.write_text(TOML_BEGIN_MARKER, encoding="utf-8")
    rules = project / "AGENTS.md"
    rules.write_bytes(b"existing rules\r\n")
    with pytest.raises(InstallerError, match=_UNBALANCED):
        run_install("all", tmp_path, dry_run=False, mcp=True)
    assert rules.read_bytes() == b"existing rules\r\n"
    assert sorted(p.name for p in project.iterdir()) == [".codex", "AGENTS.md"]


@pytest.mark.parametrize("newline", ["\n", "\r\n"], ids=["lf", "crlf"])
def test_codex_toml_valid_block_dry_run_then_apply(tmp_path: Path, newline: str) -> None:
    config = tmp_path / "project" / ".codex" / "config.toml"
    config.parent.mkdir(parents=True)
    text = f"{_CODEX_USER_TOML}\n  {TOML_BEGIN_MARKER}  \n{_CODEX_ENTRY}{TOML_END_MARKER}\n"
    original = text.replace("\n", newline).encode("utf-8")
    config.write_bytes(original)

    preview = _run_codex_mcp(tmp_path, dry_run=True)
    assert preview.operations[-1].action == "would-update"
    assert config.read_bytes() == original

    applied = _run_codex_mcp(tmp_path, dry_run=False)
    assert applied.operations[-1].action == "updated"
    updated = config.read_text(encoding="utf-8")
    assert updated.count(TOML_BEGIN_MARKER) == 1
    assert updated.count(TOML_END_MARKER) == 1
    assert 'command = "/opt/synthetic/engramkeep"' in updated
    assert 'command = "stale"' not in updated
    assert 'model = "synthetic-model"' in updated
    backup = applied.operations[-1].backup
    assert applied.backup_dir is not None and backup is not None
    assert (applied.backup_dir / backup).read_bytes() == original

    removed = _run_codex_mcp(tmp_path, dry_run=False, remove=True)
    assert removed.operations[-1].action == "removed"
    remaining = config.read_text(encoding="utf-8")
    assert TOML_BEGIN_MARKER not in remaining
    assert remaining.replace("\r\n", "\n") == _CODEX_USER_TOML


def test_all_agents_project_scope(tmp_path: Path) -> None:
    result = run_install("all", tmp_path, dry_run=False)
    assert len(result.operations) == len(available_agents())
    assert (tmp_path / "project" / "AGENTS.md").is_file()
    assert (tmp_path / "project" / ".clinerules").is_file()
    assert (tmp_path / "project" / ".github" / "copilot-instructions.md").is_file()


def test_symlink_target_is_refused(tmp_path: Path) -> None:
    outside = tmp_path / "outside.md"
    outside.write_text("# Outside\n", encoding="utf-8")
    target = tmp_path / "project" / "CLAUDE.md"
    target.parent.mkdir(parents=True)
    try:
        os.symlink(outside, target)
    except (OSError, NotImplementedError):
        pytest.skip("symlinks are not available on this platform")

    with pytest.raises(InstallerError):
        run_install("claude-code", tmp_path, dry_run=False)
    assert outside.read_text(encoding="utf-8") == "# Outside\n"


def test_symlink_parent_dir_is_refused(tmp_path: Path) -> None:
    outside_dir = tmp_path / "outside_dir"
    outside_dir.mkdir()
    project_dir = tmp_path / "project"
    project_dir.mkdir()
    try:
        os.symlink(outside_dir, project_dir / ".cursor")
    except (OSError, NotImplementedError):
        pytest.skip("symlinks are not available on this platform")

    with pytest.raises(InstallerError):
        run_install("cursor", tmp_path, dry_run=False)
    assert not (outside_dir / "rules").exists()


def test_unreadable_utf16_target_raises_installer_error(tmp_path: Path) -> None:
    target = tmp_path / "project" / "CLAUDE.md"
    target.parent.mkdir(parents=True)
    target.write_bytes("# UTF-16 rules\n".encode("utf-16"))

    with pytest.raises(InstallerError, match="unreadable file"):
        run_install("claude-code", tmp_path, dry_run=False)


def test_uninstall_removes_file_when_only_managed_block_existed(tmp_path: Path) -> None:
    run_install("claude-code", tmp_path, dry_run=False)
    target = tmp_path / "project" / "CLAUDE.md"
    assert target.is_file()

    result = run_install("claude-code", tmp_path, dry_run=False, remove=True)
    assert result.operations[0].action == "removed"
    assert not target.exists()


def test_installer_preserves_parent_directory_permissions(tmp_path: Path) -> None:
    if os.name == "nt":
        pytest.skip("POSIX directory mode bits do not apply on Windows")
    expected_mode = stat.S_IRWXU | stat.S_IRGRP | stat.S_IXGRP
    project_dir = tmp_path / "project"
    project_dir.mkdir(mode=expected_mode)
    os.chmod(project_dir, expected_mode)
    run_install("claude-code", tmp_path, dry_run=False)
    assert stat.S_IMODE(project_dir.stat().st_mode) == expected_mode


def test_uninstall_without_mcp_notes_remaining_mcp_entry(tmp_path: Path) -> None:
    run_install("claude-code", tmp_path, mcp=True, dry_run=False)
    mcp_path = tmp_path / "project" / ".mcp.json"
    assert mcp_path.is_file()

    result = run_install("claude-code", tmp_path, mcp=False, dry_run=False, remove=True)
    actions = {op.action: op.reason for op in result.operations}
    assert actions.get("kept") == "MCP entry remains; pass --uninstall --mcp to remove"
    assert "engramkeep" in json.loads(mcp_path.read_text(encoding="utf-8"))["mcpServers"]


def test_apply_uninstall_and_restore_without_trailing_newline(tmp_path: Path) -> None:
    from engramkeep.installer import BEGIN_MARKER, END_MARKER, restore_installer_backup

    project_dir = tmp_path / "project"
    project_dir.mkdir(parents=True, exist_ok=True)
    target = project_dir / "CLAUDE.md"
    original_bytes = b"# Existing instructions without trailing newline"
    target.write_bytes(original_bytes)

    applied = run_install("claude-code", tmp_path, dry_run=False)
    assert applied.backup_dir is not None
    text_after_apply = target.read_text(encoding="utf-8")
    assert text_after_apply.startswith("# Existing instructions without trailing newline\n\n")
    assert BEGIN_MARKER in text_after_apply
    assert END_MARKER in text_after_apply

    # Second apply is idempotent
    second = run_install("claude-code", tmp_path, dry_run=False)
    assert second.operations[0].action == "unchanged"

    # Uninstall cleanly strips only the managed block
    removed = run_install("claude-code", tmp_path, dry_run=False, remove=True)
    assert removed.operations[0].action == "removed"
    text_after_uninstall = target.read_text(encoding="utf-8")
    assert BEGIN_MARKER not in text_after_uninstall
    assert text_after_uninstall.strip() == original_bytes.decode("utf-8")

    # Backup restore recovers exact byte-for-byte original (no trailing newline)
    restore_result = restore_installer_backup(
        applied.backup_dir.parent,
        applied.backup_dir.name,
        dry_run=False,
    )
    assert restore_result.operations[0].action == "restored"
    assert target.read_bytes() == original_bytes


def test_antigravity_global_targets_and_legacy_restore(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import hashlib

    from engramkeep.installer import restore_installer_backup

    monkeypatch.setattr("engramkeep.installer.shutil.which", lambda _: "/usr/bin/engramkeep")
    plan = plan_installation("antigravity")
    assert plan.global_target == "~/.gemini/config/GEMINI.md"
    assert plan.mcp_global == "~/.gemini/config/mcp_config.json"
    assert plan.skill_global == "~/.gemini/config/skills/engramkeep/SKILL.md"

    home = tmp_path / "home"
    project = tmp_path / "project"
    backups = tmp_path / "backups"
    result = install_agents(
        "antigravity",
        user_home=home,
        project_dir=project,
        backup_root=backups,
        scope="global",
        mcp=True,
        skill=True,
        dry_run=False,
    )
    assert result.mode == "apply"

    rules_file = home / ".gemini" / "config" / "GEMINI.md"
    mcp_file = home / ".gemini" / "config" / "mcp_config.json"
    skill_file = home / ".gemini" / "config" / "skills" / "engramkeep" / "SKILL.md"
    assert rules_file.is_file()
    assert mcp_file.is_file()
    assert skill_file.is_file()
    assert "engramkeep" in json.loads(mcp_file.read_text(encoding="utf-8"))["mcpServers"]

    # Legacy pre-2.0 Antigravity backup manifests remain restorable
    legacy_target = (home / ".gemini" / "antigravity" / "mcp_config.json").resolve()
    legacy_target.parent.mkdir(parents=True, exist_ok=True)
    legacy_target.write_text('{"mcpServers": {"engramkeep": {}}}\n', encoding="utf-8")
    legacy_run = backups / "legacy-run"
    legacy_run.mkdir(parents=True, exist_ok=True)
    original_legacy = '{"mcpServers": {"other": {"command": "other"}}}\n'
    (legacy_run / "mcp_config.json-old").write_bytes(original_legacy.encode("utf-8"))
    manifest = {
        "version": 1,
        "created": "2026-01-01T00:00:00+00:00",
        "operations": [
            {
                "agent": "antigravity",
                "target": str(legacy_target),
                "action": "updated",
                "backup": "mcp_config.json-old",
                "backup_sha256": hashlib.sha256(original_legacy.encode("utf-8")).hexdigest(),
            }
        ],
    }
    (legacy_run / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")

    restored = restore_installer_backup(
        backups,
        "legacy-run",
        dry_run=False,
        allowed_roots=(home,),
    )
    assert restored.operations[0].action == "restored"
    assert legacy_target.read_text(encoding="utf-8") == original_legacy
