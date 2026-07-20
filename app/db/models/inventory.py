from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Text
from sqlalchemy.dialects.mysql import CHAR, VARCHAR, TEXT, TINYINT, DECIMAL, DATETIME
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import BaseModel, UUIDMixin, generate_uuid

if TYPE_CHECKING:
    pass


class Warehouse(BaseModel, UUIDMixin):
    __tablename__ = "warehouses"

    organization_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(VARCHAR(255), nullable=False, index=True)
    code: Mapped[str] = mapped_column(VARCHAR(50), unique=True, nullable=False, index=True)
    address_line1: Mapped[str | None] = mapped_column(VARCHAR(500), nullable=True)
    address_line2: Mapped[str | None] = mapped_column(VARCHAR(500), nullable=True)
    city: Mapped[str | None] = mapped_column(VARCHAR(100), nullable=True)
    state: Mapped[str | None] = mapped_column(VARCHAR(100), nullable=True)
    postal_code: Mapped[str | None] = mapped_column(VARCHAR(20), nullable=True)
    country: Mapped[str | None] = mapped_column(VARCHAR(100), nullable=True)
    is_active: Mapped[bool] = mapped_column(TINYINT(1), default=True, nullable=False)

    inventories: Mapped[list["Inventory"]] = relationship(
        lazy="noload", back_populates="warehouse", cascade="all, delete-orphan"
    )


class Inventory(BaseModel, UUIDMixin):
    __tablename__ = "inventory"

    warehouse_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("warehouses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    product_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True
    )
    product_variant_id: Mapped[str | None] = mapped_column(
        CHAR(36), ForeignKey("product_variants.id", ondelete="CASCADE"), nullable=True, index=True
    )
    quantity_on_hand: Mapped[Decimal] = mapped_column(DECIMAL(18, 4), default=0, nullable=False)
    quantity_reserved: Mapped[Decimal] = mapped_column(DECIMAL(18, 4), default=0, nullable=False)
    quantity_available: Mapped[Decimal] = mapped_column(DECIMAL(18, 4), default=0, nullable=False)
    reorder_point: Mapped[Decimal | None] = mapped_column(DECIMAL(18, 4), nullable=True)
    reorder_quantity: Mapped[Decimal | None] = mapped_column(DECIMAL(18, 4), nullable=True)
    location_code: Mapped[str | None] = mapped_column(VARCHAR(100), nullable=True)

    warehouse: Mapped[Warehouse] = relationship(lazy="noload", back_populates="inventories")
    transactions: Mapped[list["InventoryTransaction"]] = relationship(
        lazy="noload", back_populates="inventory", cascade="all, delete-orphan"
    )


class InventoryTransaction(BaseModel, UUIDMixin):
    __tablename__ = "inventory_transactions"

    inventory_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("inventory.id", ondelete="CASCADE"), nullable=False, index=True
    )
    transaction_type: Mapped[str] = mapped_column(
        VARCHAR(50), nullable=False, comment="in/out/adjustment/transfer"
    )
    quantity: Mapped[Decimal] = mapped_column(DECIMAL(18, 4), nullable=False)
    reference_type: Mapped[str | None] = mapped_column(VARCHAR(100), nullable=True)
    reference_id: Mapped[str | None] = mapped_column(CHAR(36), nullable=True)
    notes: Mapped[str | None] = mapped_column(TEXT, nullable=True)
    created_by: Mapped[str | None] = mapped_column(CHAR(36), nullable=True)

    inventory: Mapped[Inventory] = relationship(lazy="noload", back_populates="transactions")


class StockTransfer(BaseModel, UUIDMixin):
    __tablename__ = "stock_transfers"

    from_warehouse_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("warehouses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    to_warehouse_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("warehouses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(
        VARCHAR(50), default="pending", nullable=False, comment="pending/in_transit/completed/cancelled"
    )
    notes: Mapped[str | None] = mapped_column(TEXT, nullable=True)
    created_by: Mapped[str | None] = mapped_column(CHAR(36), nullable=True)

    items: Mapped[list["StockTransferItem"]] = relationship(
        lazy="noload", back_populates="stock_transfer", cascade="all, delete-orphan"
    )


class StockTransferItem(BaseModel, UUIDMixin):
    __tablename__ = "stock_transfer_items"

    stock_transfer_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("stock_transfers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    product_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True
    )
    variant_id: Mapped[str | None] = mapped_column(
        CHAR(36), ForeignKey("product_variants.id", ondelete="CASCADE"), nullable=True
    )
    quantity: Mapped[Decimal] = mapped_column(DECIMAL(18, 4), nullable=False)

    stock_transfer: Mapped[StockTransfer] = relationship(lazy="noload", back_populates="items")


__all__ = [
    "Warehouse",
    "Inventory",
    "InventoryTransaction",
    "StockTransfer",
    "StockTransferItem",
]
