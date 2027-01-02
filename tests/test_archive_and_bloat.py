"""Tests for card bloat detection in doctor() and the archive command."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from engramkeep.cli import main
from engramkeep.errors import StoreError, ValidationError
from engramkeep.models import count_decisions
from engramkeep.store import Store
from engramkeep.sync import collect_allowlist, is_allowlisted_path


def _seed_bloated_card(store: Store, project: str = "docfix", count: int = 15) -> None:
    for i in range(1, count + 1):
        store.remember(project, f"Release v1.{i}: shipped feature set number {i}", tags=["pwa"])


def test_doctor_warns_on_bloated_card_by_decision_count(tmp_path: Path) -> None:
    store = Store(tmp_path / "mem")
    store.init()
    _seed_bloated_card(store, "docfix", count=15)

    report = store.doctor()
    assert report.ok is True  # bloat is a warning, never breaks sync/health
    assert len(report.bloated_cards) == 1
    assert report.bloated_cards[0]["id"] == "docfix"
    assert report.bloated_cards[0]["decisions"] == 15
    assert any("docfix" in w and "bloated" in w for w in report.warnings)


def test_doctor_warns_on_bloated_card_by_byte_size(tmp_path: Path) -> None:
    store = Store(tmp_path / "mem")
    store.init()
    for i in range(3):
        store.remember("verbose", f"Decision {i}: " + ("x" * 2000))

    report = store.doctor()
    assert report.ok is True
    assert len(report.bloated_cards) == 1
    assert report.bloated_cards[0]["id"] == "verbose"
    assert int(report.bloated_cards[0]["bytes"]) > 5_000

    # Custom high thresholds or 0 disable bloat warnings.
    quiet = store.doctor(max_card_decisions=0, max_card_bytes=0)
    assert quiet.bloated_cards == []
    assert not any("bloated" in w for w in quiet.warnings)


def test_archive_dry_run_and_apply_preserves_newest_and_appends(tmp_path: Path) -> None:
    store = Store(tmp_path / "mem")
    store.init()
    _seed_bloated_card(store, "docfix", count=10)

    preview = store.archive("docfix", keep=4, dry_run=True)
    assert preview.dry_run is True
    assert len(preview.archived_decisions) == 6
    assert preview.kept_decisions == 4
    assert not preview.archive_path.exists()
    # Original card untouched during dry-run
    card_before = store.get_card("docfix")
    assert card_before is not None
    assert count_decisions(card_before) == 10

    applied = store.archive("docfix", keep=4, dry_run=False)
    assert applied.dry_run is False
    assert len(applied.archived_decisions) == 6
    assert applied.kept_decisions == 4
    assert applied.archive_path.is_file()

    active = store.get_card("docfix")
    assert active is not None
    assert count_decisions(active) == 4
    assert "Release v1.10:" in active.body
    assert "Release v1.7:" in active.body
    assert "Release v1.1:" not in active.body

    archive_text = applied.archive_path.read_text(encoding="utf-8")
    assert "# Docfix — Archive" in archive_text
    assert "Release v1.1:" in archive_text
    assert "Release v1.6:" in archive_text
    assert "Release v1.10:" not in archive_text

    # Adding more decisions and archiving again appends a second dated section.
    store.remember("docfix", "Release v2.0: new architecture")
    store.remember("docfix", "Release v2.1: offline pdf")
    second = store.archive("docfix", keep=4, dry_run=False)
    assert len(second.archived_decisions) == 2
    archive_text_2 = applied.archive_path.read_text(encoding="utf-8")
    assert archive_text_2.count("## Archived ") == 2
    assert "Release v1.1:" in archive_text_2
    assert "Release v1.7:" in archive_text_2


def test_archive_include_superseded_and_validation(tmp_path: Path) -> None:
    store = Store(tmp_path / "mem")
    store.init()
    store.remember("alpha", "Use SQLite")
    store.supersede("alpha", "Use SQLite", "Use Markdown", reason="simpler")
    store.remember("alpha", "Keep local only")

    res = store.archive("alpha", keep=2, include_superseded=True)
    assert res.archived_decisions == []
    assert len(res.archived_superseded) == 1
    card = store.get_card("alpha")
    assert card is not None
    assert "## Superseded" not in card.body
    assert "### Superseded" in res.archive_path.read_text(encoding="utf-8")

    with pytest.raises(ValidationError):
        store.archive("alpha", keep=0)
    with pytest.raises(StoreError):
        store.archive("nonexistent", keep=3)


def test_doctor_scans_archive_for_secrets_and_sync_allowlists_archive(tmp_path: Path) -> None:
    store = Store(tmp_path / "mem")
    store.init()
    _seed_bloated_card(store, "docfix", count=8)
    res = store.archive("docfix", keep=3)

    assert is_allowlisted_path("archive/docfix.md") is True
    assert is_allowlisted_path("archive/../secret.md") is False
    assert is_allowlisted_path("archive/nested/docfix.md") is False
    assert "archive/docfix.md" in collect_allowlist(store)

    # Tampering an archive file with a secret must be caught by doctor().
    secret_token = "ghp_" + "A" * 36
    res.archive_path.write_text(
        res.archive_path.read_text(encoding="utf-8") + f"\n- leaked {secret_token}\n",
        encoding="utf-8",
    )
    report = store.doctor()
    assert report.ok is False
    assert "archive:docfix" in report.unredacted


def test_cli_archive_and_doctor_json(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    home = tmp_path / "mem"
    store = Store(home)
    store.init()
    _seed_bloated_card(store, "docfix", count=14)

    rc = main(["--home", str(home), "doctor", "--json"])
    assert rc == 0
    doc_payload = json.loads(capsys.readouterr().out)
    assert doc_payload["bloated_cards"][0]["id"] == "docfix"

    rc = main(["--home", str(home), "archive", "docfix", "--keep", "5", "--dry-run", "--json"])
    assert rc == 0
    dry_payload = json.loads(capsys.readouterr().out)
    assert dry_payload["dry_run"] is True
    assert len(dry_payload["archived_decisions"]) == 9

    rc = main(["--home", str(home), "archive", "docfix", "--keep", "5", "--json"])
    assert rc == 0
    apply_payload = json.loads(capsys.readouterr().out)
    assert apply_payload["dry_run"] is False
    assert apply_payload["kept_decisions"] == 5

    # After archiving, doctor reports zero bloated cards.
    rc = main(["--home", str(home), "doctor", "--json"])
    assert rc == 0
    after_payload = json.loads(capsys.readouterr().out)
    assert after_payload["bloated_cards"] == []
