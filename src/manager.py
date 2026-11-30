from datetime import date
from src.models import Apartment, Bill, BlacklistEntry, Parameters, Tenant, TenantSettlement, Transfer, ApartmentSettlement
from typing import List, Tuple


class Manager:
    def __init__(self, parameters: Parameters):
        self.parameters = parameters

        self.apartments = {}
        self.tenants = {}
        self.transfers = []
        self.bills = []
        self.blacklist = []

        self.min_transfer_amount: float = 1.0
        self.max_transfer_amount: float = 50000.0

        self.load_data()

    def load_data(self):
        self.apartments = Apartment.from_json_file(self.parameters.apartments_json_path)
        self.tenants = Tenant.from_json_file(self.parameters.tenants_json_path)
        self.transfers = Transfer.from_json_file(self.parameters.transfers_json_path)
        self.bills = Bill.from_json_file(self.parameters.bills_json_path)
        self.blacklist = BlacklistEntry.from_json_file(self.parameters.blacklist_json_path)

    def check_tenants_apartment_keys(self) -> bool:
        for tenant in self.tenants.values():
            if tenant.apartment not in self.apartments:
                return False
        return True

    def get_apartment(self, apartment_key: str) -> Apartment | None:
        return self.apartments.get(apartment_key)

    def get_apartment_costs(self, apartment_key: str, year: int = None, month: int = None) -> float | None:
        if month is not None and (month < 1 or month > 12):
            raise ValueError("Month must be between 1 and 12")
        if apartment_key not in self.apartments:
            return None
        total_cost = 0.0
        for bill in self.bills:
            if bill.apartment == apartment_key and (year is None or bill.settlement_year == year) and (month is None or bill.settlement_month == month):
                total_cost += bill.amount_pln
        return total_cost

    def get_settlement(self, apartment_key: str, year: int, month: int) -> ApartmentSettlement | None:
        if month < 1 or month > 12:
            raise ValueError("Month must be between 1 and 12")
        if apartment_key not in self.apartments:
            return None
        total_cost = self.get_apartment_costs(apartment_key, year, month)
        if total_cost is None:
            return None

        return ApartmentSettlement(
            key=f"{apartment_key}-{year}-{month}",
            apartment=apartment_key,
            year=year,
            month=month,
            total_due_pln=total_cost
        )

    def create_tenants_settlements(self, apartment_settlement: ApartmentSettlement) -> List[TenantSettlement] | None:
        if apartment_settlement.month < 1 or apartment_settlement.month > 12:
            raise ValueError("Month must be between 1 and 12")
        if apartment_settlement.apartment not in self.apartments:
            return None
        tenants_in_apartment = [tenant for tenant in self.tenants.values() if tenant.apartment == apartment_settlement.apartment]
        if not tenants_in_apartment:
            return []

        return [
            TenantSettlement(
                tenant=tenant.name,
                apartment_settlement=apartment_settlement.key,
                month=apartment_settlement.month,
                year=apartment_settlement.year,
                total_due_pln=apartment_settlement.total_due_pln / len(tenants_in_apartment)
            )
            for tenant in tenants_in_apartment
        ]

    def get_debtors(self, apartment_key: str, year: int, month: int) -> List[str]:
        if month < 1 or month > 12:
            raise ValueError("Month must be between 1 and 12")
        output = []
        settlement = self.get_settlement(apartment_key, year, month)
        tenant_settlements = self.create_tenants_settlements(settlement)

        for tenant_settlement in tenant_settlements:
            tenant_transfers = [transfer for transfer in self.transfers if self.tenants[transfer.tenant].name == tenant_settlement.tenant and transfer.settlement_year == year and transfer.settlement_month == month]
            total_paid = sum([transfer.amount_pln for transfer in tenant_transfers if transfer.settlement_year == year and transfer.settlement_month == month])
            if total_paid < tenant_settlement.total_due_pln:
                output.append(tenant_settlement.tenant)
        return output

    def calculate_tax(self, year: int, month: int, tax_rate: float) -> float:
        total_income = sum([transfer.amount_pln for transfer in self.transfers if transfer.settlement_year == year and transfer.settlement_month == month])
        return round(total_income * tax_rate, 0)

    def check_deposits(self) -> float:
        total_deposits = 0.0
        total_due = 0.0
        for tenant_key, tenant in self.tenants.items():
            total_deposits += sum([transfer.amount_pln for transfer in self.transfers if self.tenants[transfer.tenant].name == tenant.name and transfer.type == 'deposit'])
            total_due += tenant.deposit_pln

        return total_deposits - total_due

    def get_annual_balance(self, year: int) -> float:
        total_income = sum([transfer.amount_pln for transfer in self.transfers if transfer.settlement_year == year])
        total_due = sum([bill.amount_pln for bill in self.bills if bill.settlement_year == year])
        return total_income - total_due

    def has_any_bills(self, apartment_key: str, year: int, month: int) -> bool:
        if month < 1 or month > 12:
            raise ValueError("Month must be between 1 and 12")
        if apartment_key not in self.apartments:
            raise ValueError("Apartment key does not exist")
        return any([bill for bill in self.bills if bill.apartment == apartment_key and bill.settlement_year == year and bill.settlement_month == month])

    def set_transfer_limits(self, min_amount: float, max_amount: float) -> None:
        if min_amount > max_amount:
            raise ValueError("min_amount cannot be greater than max_amount")
        self.min_transfer_amount = min_amount
        self.max_transfer_amount = max_amount

    def validate_transfer_extremes(self) -> List[dict]:
        errors = []
        for index, transfer in enumerate(self.transfers):
            if transfer.amount_pln < self.min_transfer_amount:
                errors.append({
                    "index": index,
                    "transfer": transfer,
                    "reason": "below_min",
                    "message": f"Transfer amount {transfer.amount_pln} is below minimum {self.min_transfer_amount}"
                })
            elif transfer.amount_pln > self.max_transfer_amount:
                errors.append({
                    "index": index,
                    "transfer": transfer,
                    "reason": "above_max",
                    "message": f"Transfer amount {transfer.amount_pln} exceeds maximum {self.max_transfer_amount}"
                })
        return errors

    def is_tenant_blacklisted(self, tenant_name: str) -> bool:
        normalized_name = tenant_name.strip().lower()
        return any(entry.name.strip().lower() == normalized_name for entry in self.blacklist)

    def validate_transfer(self, transfer: Transfer) -> List[str]:
        """Validate a single transfer against existing tenants and agreement dates."""
        errors: List[str] = []

        if transfer.amount_pln <= 0:
            errors.append(f"Transfer amount must be positive, got {transfer.amount_pln}")

        if transfer.settlement_month is not None and (transfer.settlement_month < 1 or transfer.settlement_month > 12):
            errors.append(f"Invalid settlement month: {transfer.settlement_month}")

        tenant = self.tenants.get(transfer.tenant)
        if tenant is None:
            errors.append(f"Tenant '{transfer.tenant}' does not exist")
            return errors

        if transfer.settlement_year is not None:
            agreement_from = date.fromisoformat(tenant.date_agreement_from)
            agreement_to = date.fromisoformat(tenant.date_agreement_to)

            if transfer.settlement_year < agreement_from.year or transfer.settlement_year > agreement_to.year:
                errors.append(
                    f"Settlement year {transfer.settlement_year} is outside tenant's agreement "
                    f"({tenant.date_agreement_from} to {tenant.date_agreement_to})"
                )
            elif transfer.settlement_month is not None and 1 <= transfer.settlement_month <= 12:
                settlement_ym = (transfer.settlement_year, transfer.settlement_month)
                from_ym = (agreement_from.year, agreement_from.month)
                to_ym = (agreement_to.year, agreement_to.month)
                if settlement_ym < from_ym or settlement_ym > to_ym:
                    errors.append(
                        f"Settlement period {transfer.settlement_year}-{transfer.settlement_month:02d} "
                        f"is outside tenant's agreement ({tenant.date_agreement_from} to {tenant.date_agreement_to})"
                    )

        return errors

    def check_transfers(self) -> List[Tuple[Transfer, List[str]]]:
        """Return a list of (transfer, errors) for all transfers that contain validation errors."""
        invalid_transfers: List[Tuple[Transfer, List[str]]] = []
        for transfer in self.transfers:
            errors = self.validate_transfer(transfer)
            if errors:
                invalid_transfers.append((transfer, errors))
        return invalid_transfers

    def has_valid_transfers(self) -> bool:
        """Return True if all transfers pass validation, False otherwise."""
        return len(self.check_transfers()) == 0