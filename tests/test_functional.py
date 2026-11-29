import pytest
from src.models import Bill, Parameters, TenantSettlement, ApartmentSettlement, Transfer
from src.manager import Manager


def test_settlement_due_between_tanants_and_apartment():
    manager = Manager(Parameters())

    settlement: ApartmentSettlement = manager.get_settlement('apart-polanka', 2025, 1)

    tenants_settlements: list[TenantSettlement] = manager.create_tenants_settlements(settlement)
    assert len(tenants_settlements) == 3

    total_due = sum([tenant_settlement.total_due_pln for tenant_settlement in tenants_settlements])
    assert total_due == settlement.total_due_pln


def test_debtors_calculation():
    manager = Manager(Parameters())

    debtors = manager.get_debtors('apart-polanka', 2025, 1)
    assert len(debtors) == 0

    debtors = manager.get_debtors('apart-polanka', 2025, 2)
    assert len(debtors) == 3


def test_tax_calculation():
    manager = Manager(Parameters())

    tax = manager.calculate_tax(2025, 1, 0.085)
    assert tax == 638  # 0.085 * 7500.0

    tax = manager.calculate_tax(2025, 2, 0.085)
    assert tax == 0


def test_deposits_calculation():
    manager = Manager(Parameters())

    deposit_balance = manager.check_deposits()
    assert deposit_balance == -8700.0  # no deposit in transfers

    manager.transfers.append(Transfer(
        tenant='tenant-1',
        date='2025-01-01',
        settlement_year=None,
        settlement_month=None,
        amount_pln=1000.0,
        type='deposit'
    ))

    deposit_balance = manager.check_deposits()
    assert deposit_balance == -7700.0  # 1000.0 deposit in transfers


def test_annual_balance_calculation():
    manager = Manager(Parameters())

    annual_balance = manager.get_annual_balance(2025)
    assert annual_balance == 6490.0  # 7500.0 in transfers minus 910.0 in bills

    manager.bills.append(Bill(
        apartment='apart-polanka',
        date_due='2025-02-15',
        settlement_year=2025,
        settlement_month=5,
        amount_pln=500.0,
        type='rent'
    ))

    manager.bills.append(Bill(
        apartment='apart-polanka',
        date_due='2025-02-15',
        settlement_year=2025,
        settlement_month=5,
        amount_pln=4500.0,
        type='renovation'
    ))

    annual_balance = manager.get_annual_balance(2025)
    assert annual_balance == 1490.0  # 7500.0 in transfers minus 910.0 in bills minus new bills 500.0 and 4500.0


def test_apartment_has_any_bills():
    manager = Manager(Parameters())

    has_bills = manager.has_any_bills('apart-polanka', 2025, 1)
    assert has_bills == True

    has_bills = manager.has_any_bills('apart-polanka', 2025, 3)
    assert has_bills == False


def test_functional_tenants_settlement_matches_apartment_costs():
    manager = Manager(Parameters())

    apartment_costs = manager.get_apartment_costs('apart-polanka', 2025, 1)
    settlement: ApartmentSettlement = manager.get_settlement('apart-polanka', 2025, 1)
    tenants_settlements: list[TenantSettlement] = manager.create_tenants_settlements(settlement)

    assert apartment_costs is not None
    assert settlement is not None
    assert len(tenants_settlements) == 3

    total_tenants_due = sum(ts.total_due_pln for ts in tenants_settlements)
    assert total_tenants_due == pytest.approx(apartment_costs)
    assert total_tenants_due == pytest.approx(settlement.total_due_pln)


def test_functional_all_deposits_match_declared():
    manager = Manager(Parameters())

    manager.transfers.extend([
        Transfer(
            tenant='tenant-1',
            date='2025-01-01',
            settlement_year=None,
            settlement_month=None,
            amount_pln=3000.0,
            type='deposit'
        ),
        Transfer(
            tenant='tenant-2',
            date='2025-01-01',
            settlement_year=None,
            settlement_month=None,
            amount_pln=2900.0,
            type='deposit'
        ),
        Transfer(
            tenant='tenant-3',
            date='2025-01-01',
            settlement_year=None,
            settlement_month=None,
            amount_pln=2800.0,
            type='deposit'
        ),
    ])

    assert manager.check_deposits() == 0.0


def test_transfer_extremes_validation():
    manager = Manager(Parameters())
    manager.set_transfer_limits(100.0, 2000.0)

    errors = manager.validate_transfer_extremes()
    assert len(errors) > 0
    assert all(err["reason"] == "above_max" for err in errors)

    manager.transfers.append(Transfer(
        tenant="tenant-1",
        date="2025-01-10",
        settlement_year=2025,
        settlement_month=1,
        amount_pln=50.0,
        type="rent"
    ))
    errors = manager.validate_transfer_extremes()
    assert any(err["reason"] == "below_min" and err["transfer"].amount_pln == 50.0 for err in errors)


def test_set_transfer_limits_invalid_range():
    manager = Manager(Parameters())
    with pytest.raises(ValueError):
        manager.set_transfer_limits(5000.0, 100.0)