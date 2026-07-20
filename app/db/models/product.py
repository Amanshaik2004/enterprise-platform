from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import Float, ForeignKey, Text
from sqlalchemy.dialects.mysql import CHAR, VARCHAR, TEXT, JSON, TINYINT, DECIMAL, DATETIME
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import BaseModel, UUIDMixin, generate_uuid

if TYPE_CHECKING:
    pass


class ProductCategory(BaseModel, UUIDMixin):
    __tablename__ = "product_categories"

    name: Mapped[str] = mapped_column(VARCHAR(255), nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(TEXT, nullable=True)
    parent_id: Mapped[str | None] = mapped_column(
        CHAR(36), ForeignKey("product_categories.id", ondelete="SET NULL"), nullable=True
    )
    organization_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    sort_order: Mapped[int] = mapped_column(default=0, nullable=False)
    is_active: Mapped[bool] = mapped_column(TINYINT(1), default=True, nullable=False)

    children: Mapped[list["ProductCategory"]] = relationship(
        lazy="noload", back_populates="parent", cascade="all, delete-orphan"
    )
    parent: Mapped["ProductCategory | None"] = relationship(
        lazy="noload", back_populates="children", remote_side="ProductCategory.id"
    )
    products: Mapped[list["Product"]] = relationship(lazy="noload", back_populates="category")


class Product(BaseModel, UUIDMixin):
    __tablename__ = "products"

    organization_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    category_id: Mapped[str | None] = mapped_column(
        CHAR(36), ForeignKey("product_categories.id", ondelete="SET NULL"), nullable=True, index=True
    )
    sku: Mapped[str] = mapped_column(VARCHAR(100), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(VARCHAR(255), nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(TEXT, nullable=True)
    short_description: Mapped[str | None] = mapped_column(VARCHAR(500), nullable=True)
    barcode: Mapped[str | None] = mapped_column(VARCHAR(100), unique=True, nullable=True)
    unit_of_measure: Mapped[str] = mapped_column(VARCHAR(50), default="each", nullable=False)
    unit_price: Mapped[Decimal | None] = mapped_column(DECIMAL(18, 2), nullable=True)
    cost_price: Mapped[Decimal | None] = mapped_column(DECIMAL(18, 2), nullable=True)
    selling_price: Mapped[Decimal | None] = mapped_column(DECIMAL(18, 2), nullable=True)
    compare_price: Mapped[Decimal | None] = mapped_column(DECIMAL(18, 2), nullable=True)
    tax_percentage: Mapped[Decimal | None] = mapped_column(DECIMAL(5, 2), nullable=True)
    weight: Mapped[float | None] = mapped_column(Float, nullable=True)
    weight_unit: Mapped[str | None] = mapped_column(VARCHAR(20), nullable=True)
    length: Mapped[float | None] = mapped_column(Float, nullable=True)
    width: Mapped[float | None] = mapped_column(Float, nullable=True)
    height: Mapped[float | None] = mapped_column(Float, nullable=True)
    is_active: Mapped[bool] = mapped_column(TINYINT(1), default=True, nullable=False)
    is_featured: Mapped[bool] = mapped_column(TINYINT(1), default=False, nullable=False)
    is_taxable: Mapped[bool] = mapped_column(TINYINT(1), default=True, nullable=False)
    tags: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    search_keywords: Mapped[str | None] = mapped_column(TEXT, nullable=True)
    min_stock_level: Mapped[Decimal | None] = mapped_column(DECIMAL(18, 2), nullable=True)
    max_stock_level: Mapped[Decimal | None] = mapped_column(DECIMAL(18, 2), nullable=True)

    category: Mapped["ProductCategory | None"] = relationship(lazy="noload", back_populates="products")
    variants: Mapped[list["ProductVariant"]] = relationship(
        lazy="noload", back_populates="product", cascade="all, delete-orphan"
    )
    attribute_mappings: Mapped[list["ProductAttributeMapping"]] = relationship(
        lazy="noload", back_populates="product", cascade="all, delete-orphan"
    )


class ProductVariant(BaseModel, UUIDMixin):
    __tablename__ = "product_variants"

    product_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True
    )
    sku: Mapped[str] = mapped_column(VARCHAR(100), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(VARCHAR(255), nullable=False)
    description: Mapped[str | None] = mapped_column(TEXT, nullable=True)
    unit_price: Mapped[Decimal | None] = mapped_column(DECIMAL(18, 2), nullable=True)
    cost_price: Mapped[Decimal | None] = mapped_column(DECIMAL(18, 2), nullable=True)
    attributes: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    is_active: Mapped[bool] = mapped_column(TINYINT(1), default=True, nullable=False)

    product: Mapped[Product] = relationship(lazy="noload", back_populates="variants")


class ProductAttribute(BaseModel, UUIDMixin):
    __tablename__ = "product_attributes"

    name: Mapped[str] = mapped_column(VARCHAR(255), nullable=False)
    values: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    organization_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )

    mappings: Mapped[list["ProductAttributeMapping"]] = relationship(
        lazy="noload", back_populates="attribute", cascade="all, delete-orphan"
    )


class ProductAttributeMapping(BaseModel, UUIDMixin):
    __tablename__ = "product_attribute_mappings"

    product_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True
    )
    attribute_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("product_attributes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    value: Mapped[str] = mapped_column(VARCHAR(255), nullable=False)

    product: Mapped[Product] = relationship(lazy="noload", back_populates="attribute_mappings")
    attribute: Mapped[ProductAttribute] = relationship(lazy="noload", back_populates="mappings")


__all__ = [
    "ProductCategory",
    "Product",
    "ProductVariant",
    "ProductAttribute",
    "ProductAttributeMapping",
]
