import json
import pytest

from src.manager import Manager
from src.models import BlacklistEntry, Parameters


def test_blacklist_model_fields():
    entry = BlacklistEntry(name="Jan Nowak", reason="Zaległości w płatnościach")
    assert entry.name == "Jan Nowak"
    assert entry.reason == "Zaległości w płatnościach"


def test_blacklist_loaded_from_json(tmp_path):
    blacklist_file = tmp_path / "blacklist.json"
    blacklist_file.write_text(
        json.dumps([
            {"name": "Jan Nowak", "reason": "Brak płatności"},
            {"name": "Ewa Adamska", "reason": "Zniszczenie mienia"},
        ]),
        encoding="utf-8",
    )

    params = Parameters(blacklist_json_path=str(blacklist_file))
    manager = Manager(params)

    assert len(manager.blacklist) == 2
    assert isinstance(manager.blacklist[0], BlacklistEntry)
    assert manager.blacklist[0].name == "Jan Nowak"
    assert manager.blacklist[0].reason == "Brak płatności"


def test_is_tenant_blacklisted(tmp_path):
    blacklist_file = tmp_path / "blacklist.json"
    blacklist_file.write_text(
        json.dumps([
            {"name": "Jan Nowak", "reason": "Brak płatności"},
        ]),
        encoding="utf-8",
    )

    params = Parameters(blacklist_json_path=str(blacklist_file))
    manager = Manager(params)

    assert manager.is_tenant_blacklisted("Jan Nowak") is True
    assert manager.is_tenant_blacklisted("Adam Kowalski") is False


def test_is_tenant_blacklisted_empty_list(tmp_path):
    blacklist_file = tmp_path / "blacklist.json"
    blacklist_file.write_text("[]", encoding="utf-8")

    params = Parameters(blacklist_json_path=str(blacklist_file))
    manager = Manager(params)

    assert manager.is_tenant_blacklisted("Jan Nowak") is False