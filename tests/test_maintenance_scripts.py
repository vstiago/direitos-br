"""Testes offline dos scripts de manutenção (`prune_data_releases` e `check_normative_schedule`)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from scripts.check_normative_schedule import audit_normative_tables, render_audit_markdown
from scripts.prune_data_releases import main as prune_main
from scripts.prune_data_releases import select_releases_to_prune

ROOT_DIR = Path(__file__).resolve().parents[1]


def test_select_releases_to_prune_preserves_code_tags_drafts_and_protected() -> None:
    releases: list[dict[str, Any]] = [
        {"tagName": "v0.17.0", "createdAt": "2026-12-06T09:00:00Z", "isDraft": False},
        {"tagName": "v0.16.0", "createdAt": "2026-12-06T08:00:00Z", "isDraft": False},
        {"tagName": "data-saude-draft", "createdAt": "2026-12-05T00:00:00Z", "isDraft": True},
        {"tagName": "data-saude-2026-12", "createdAt": "2026-12-05T06:00:00Z", "isDraft": False},
        {"tagName": "data-saude-2026-11", "createdAt": "2026-11-05T06:00:00Z", "isDraft": False},
        {"tagName": "data-saude-2026-10", "createdAt": "2026-10-05T06:00:00Z", "isDraft": False},
        {"tagName": "data-saude-2026-09", "createdAt": "2026-09-05T06:00:00Z", "isDraft": False},
        {"tagName": "data-saude-2026-08", "createdAt": "2026-08-05T06:00:00Z", "isDraft": False},
    ]

    to_prune = select_releases_to_prune(
        releases,
        prefix="data-saude-",
        keep=3,
        protect_tags={"data-saude-2026-08"},
    )
    assert to_prune == ["data-saude-2026-09"]

    to_prune_unprotected = select_releases_to_prune(releases, prefix="data-saude-", keep=3)
    assert to_prune_unprotected == ["data-saude-2026-08", "data-saude-2026-09"]


def test_select_releases_to_prune_validation_and_dry_run(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    with pytest.raises(ValueError):
        select_releases_to_prune([], prefix="", keep=3)
    with pytest.raises(ValueError):
        select_releases_to_prune([], prefix="data-saude-", keep=0)

    deleted: list[str] = []
    sample = [
        {"tagName": "data-saude-2026-12", "createdAt": "2026-12-05T06:00:00Z", "isDraft": False},
        {"tagName": "data-saude-2026-11", "createdAt": "2026-11-05T06:00:00Z", "isDraft": False},
        {"tagName": "data-saude-2026-10", "createdAt": "2026-10-05T06:00:00Z", "isDraft": False},
        {"tagName": "v0.17.0", "createdAt": "2026-12-06T09:00:00Z", "isDraft": False},
    ]

    class _FakeCompleted:
        def __init__(self, stdout: str = "") -> None:
            self.stdout = stdout

    def _fake_run(cmd: list[str], **_kwargs: Any) -> _FakeCompleted:
        if cmd[:3] == ["gh", "release", "list"]:
            return _FakeCompleted(stdout=json.dumps(sample))
        if cmd[:3] == ["gh", "release", "delete"]:
            deleted.append(cmd[3])
        return _FakeCompleted()

    monkeypatch.setattr("scripts.prune_data_releases.subprocess.run", _fake_run)
    rc_dry = prune_main(["--keep", "1", "--dry-run"])
    assert rc_dry == 0
    assert deleted == []

    rc_apply = prune_main(["--keep", "1"])
    assert rc_apply == 0
    assert deleted == ["data-saude-2026-10", "data-saude-2026-11"]


def test_audit_normative_tables_2026_vs_2027_and_markdown() -> None:
    report_2026 = audit_normative_tables(
        ROOT_DIR,
        target_year=2026,
        require_next_year_scaffold=True,
    )
    assert report_2026["needs_action"] is False
    assert report_2026["provisional_tables"] == []
    assert report_2026["missing_next_year_scaffolds"] == []

    report_2027 = audit_normative_tables(
        ROOT_DIR,
        target_year=2027,
        require_next_year_scaffold=True,
    )
    assert report_2027["needs_action"] is True
    assert len(report_2027["provisional_tables"]) == 3
    assert len(report_2027["missing_next_year_scaffolds"]) == 3

    md = render_audit_markdown(report_2027)
    assert "2027-01" in md
    assert "2028-01.toml" in md
    assert "`provisional`" in md
