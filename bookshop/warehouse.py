"""Stock receipts, suppliers and physical copies."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from .commerce import UserError

WAREHOUSE_PAGES = ("receipts", "suppliers", "copies")
ON_HAND, RESERVED, SOLD = "На складе", "Зарезервирован", "Продан"


@dataclass(frozen=True)
class SupplierDraft:
    name: str
    kind: str
    building: str
    account: str
    city_id: int
    street_id: int
    bank_id: int


@dataclass(frozen=True)
class Supplier:
    id: int
    name: str
    kind: str
    city: str
    street: str
    building: str
    bank: str
    account: str
    city_id: int
    street_id: int
    bank_id: int

    @property
    def address(self):
        return f"{self.street}, {self.building}"


@dataclass(frozen=True)
class ReceiptDraft:
    invoice: str
    supplier_id: int
    book_id: int
    arrived: date
    quantity: int
    unit_cost: Decimal


@dataclass(frozen=True)
class Receipt:
    id: int
    invoice: str
    arrived: date
    supplier: str
    title: str
    quantity: int
    unit_cost: Decimal
    supplier_id: int
    book_id: int
    linked: int = 0
    available: int = 0

    @property
    def total(self):
        return self.quantity * self.unit_cost


@dataclass(frozen=True)
class Copy:
    id: int
    title: str
    status: str
    invoice: str
    book_id: int
    receipt_id: int | None = None


class PostgresWarehouse:
    def suppliers(self):
        self._require("suppliers")
        return [Supplier(*row) for row in self._query(
            "SELECT * FROM bookshop_ui.suppliers ORDER BY name, id"
        )]

    def supplier_fields(self, editing=False):
        self._require("suppliers", "update" if editing else "create")
        return {
            "cities": self._query('SELECT "Город_ID", "Название города" FROM public."Город" ORDER BY 2'),
            "streets": self._query('SELECT "Улица_ID", "Название улицы" FROM public."Улица" ORDER BY 2'),
            "banks": self._query('SELECT "Банк_ID", "Название" FROM public."Банк" ORDER BY 2'),
        }

    def save_supplier(self, draft, supplier_id=None):
        self._require("suppliers", "update" if supplier_id is not None else "create")
        values = (draft.name, draft.kind or None, draft.building, draft.account,
                  draft.city_id, draft.street_id, draft.bank_id)
        if supplier_id is None:
            return self._query(
                """INSERT INTO public."Поставщик"
                     ("Название","Аббревиатура","Дом","Номер счета","Город_ID","Улица_ID","Банк_ID")
                   VALUES (%s,%s,%s,%s,%s,%s,%s) RETURNING "Поставщик_ID" """, values
            )[0][0]
        rows = self._query(
            """UPDATE public."Поставщик"
               SET ("Название","Аббревиатура","Дом","Номер счета","Город_ID","Улица_ID","Банк_ID")
                    = (%s,%s,%s,%s,%s,%s,%s)
               WHERE "Поставщик_ID" = %s RETURNING "Поставщик_ID" """, (*values, supplier_id)
        )
        if not rows:
            raise UserError("Поставщик уже удалён.")
        return supplier_id

    def delete_supplier(self, supplier_id):
        self._require("suppliers", "delete")
        deleted = self._query(
            'DELETE FROM public."Поставщик" WHERE "Поставщик_ID" = %s RETURNING "Поставщик_ID"',
            (supplier_id,)
        )
        if not deleted:
            raise UserError("Поставщик уже удалён.")

    def receipts(self):
        self._require("receipts")
        return [Receipt(*row) for row in self._query(
            "SELECT * FROM bookshop_ui.receipts ORDER BY arrived DESC, id DESC"
        )]

    def receipt_fields(self, editing=False):
        self._require("receipts", "update" if editing else "create")
        return {
            "suppliers": self._query("SELECT id, name FROM bookshop_ui.suppliers ORDER BY name, id"),
            "books": self._query(
                """SELECT id, title || ' · ' || year || ' · ' || publisher
                   FROM bookshop_ui.catalog ORDER BY title, id"""
            ) if not editing else [],
        }

    def save_receipt(self, draft, receipt_id=None):
        if receipt_id is None:
            self._require("receipts", "create")
            return self._query(
                "SELECT bookshop_ui.receive_supply(%s, %s, %s, %s, %s, %s)",
                (draft.invoice, draft.supplier_id, draft.book_id, draft.arrived,
                 draft.quantity, draft.unit_cost)
            )[0][0]
        self._require("receipts", "update")
        self._query("SELECT bookshop_ui.edit_supply(%s, %s, %s, %s, %s)",
                    (receipt_id, draft.invoice, draft.supplier_id, draft.arrived, draft.unit_cost))
        return receipt_id

    def delete_receipt(self, receipt_id):
        self._require("receipts", "delete")
        self._query("SELECT bookshop_ui.remove_supply(%s)", (receipt_id,))

    def copies(self):
        self._require("copies")
        return [Copy(row[0], row[1], row[2], row[3] or "", row[4]) for row in self._query(
            "SELECT * FROM bookshop_ui.copies ORDER BY title, id"
        )]
