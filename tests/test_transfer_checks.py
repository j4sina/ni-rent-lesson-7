from src.manager import Manager
from src.models import Parameters, Tenant, Transfer


def _create_manager_with_tenant() -> Manager:
    manager = Manager(Parameters())
    manager.tenants = {
        "tenant-1": Tenant(
            name="Jan Nowak",
            apartment="apart-polanka",
            room="room-bigger",
            rent_pln=1500.0,
            deposit_pln=3000.0,
            date_agreement_from="2024-03-01",
            date_agreement_to="2024-10-31",
        )
    }
    manager.transfers = []
    return manager


def test_validate_transfer_valid():
    manager = _create_manager_with_tenant()
    transfer = Transfer(
        amount_pln=1500.0,
        date="2024-05-05",
        settlement_year=2024,
        settlement_month=5,
        tenant="tenant-1",
    )
    manager.transfers = [transfer]

    assert manager.validate_transfer(transfer) == []
    assert manager.check_transfers() == []
    assert manager.has_valid_transfers() is True


def test_validate_transfer_deposit_without_settlement_period():
    manager = _create_manager_with_tenant()
    transfer = Transfer(
        amount_pln=3000.0,
        date="2024-03-01",
        settlement_year=None,
        settlement_month=None,
        tenant="tenant-1",
        type="deposit",
    )
    manager.transfers = [transfer]

    assert manager.validate_transfer(transfer) == []
    assert manager.has_valid_transfers() is True


def test_validate_transfer_missing_tenant():
    manager = _create_manager_with_tenant()
    transfer = Transfer(
        amount_pln=1500.0,
        date="2024-05-05",
        settlement_year=2024,
        settlement_month=5,
        tenant="unknown-tenant",
    )
    manager.transfers = [transfer]

    errors = manager.validate_transfer(transfer)
    assert len(errors) == 1
    assert "unknown-tenant" in errors[0]
    assert len(manager.check_transfers()) == 1
    assert manager.has_valid_transfers() is False


def test_validate_transfer_year_outside_agreement():
    manager = _create_manager_with_tenant()
    transfer = Transfer(
        amount_pln=1500.0,
        date="2025-01-05",
        settlement_year=2025,
        settlement_month=1,
        tenant="tenant-1",
    )
    manager.transfers = [transfer]

    errors = manager.validate_transfer(transfer)
    assert len(errors) == 1
    assert "2025" in errors[0]
    assert manager.has_valid_transfers() is False


def test_validate_transfer_month_outside_agreement():
    manager = _create_manager_with_tenant()
    transfer = Transfer(
        amount_pln=1500.0,
        date="2024-12-05",
        settlement_year=2024,
        settlement_month=12,
        tenant="tenant-1",
    )

    errors = manager.validate_transfer(transfer)
    assert len(errors) == 1
    assert "2024-12" in errors[0]


def test_validate_transfer_invalid_month_and_non_positive_amount():
    manager = _create_manager_with_tenant()
    transfer = Transfer(
        amount_pln=-100.0,
        date="2024-05-05",
        settlement_year=2024,
        settlement_month=13,
        tenant="tenant-1",
    )

    errors = manager.validate_transfer(transfer)
    assert len(errors) == 2
