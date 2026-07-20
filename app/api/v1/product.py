from __future__ import annotations
from datetime import datetime
from decimal import Decimal
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import select, func, or_
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_active_user, get_db, pagination_params
from app.core.exceptions import NotFoundError, ConflictError
from app.db.models.product import ProductCategory, Product, ProductVariant, ProductAttribute, ProductAttributeMapping
from app.db.models.user import User
from app.schemas.common import PaginatedResponse



class ProductCategoryResponse(BaseModel):
    id: str
    name: str
    description: str | None
    parent_id: str | None
    organization_id: str
    sort_order: int
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ProductCategoryDetailResponse(ProductCategoryResponse):
    children: list[ProductCategoryResponse] = []


class ProductCategoryCreateRequest(BaseModel):
    name: str = Field(..., max_length=255)
    description: str | None = None
    parent_id: str | None = None
    organization_id: str
    sort_order: int = 0
    is_active: bool = True


class ProductCategoryUpdateRequest(BaseModel):
    name: str | None = Field(default=None, max_length=255)
    description: str | None = None
    parent_id: str | None = None
    sort_order: int | None = None
    is_active: bool | None = None


class ProductResponse(BaseModel):
    id: str
    organization_id: str
    category_id: str | None
    sku: str
    name: str
    description: str | None
    short_description: str | None
    barcode: str | None
    unit_of_measure: str
    unit_price: Decimal | None
    cost_price: Decimal | None
    selling_price: Decimal | None
    compare_price: Decimal | None
    tax_percentage: Decimal | None
    weight: float | None
    weight_unit: str | None
    length: float | None
    width: float | None
    height: float | None
    is_active: bool
    is_featured: bool
    is_taxable: bool
    tags: dict | None
    search_keywords: str | None
    min_stock_level: Decimal | None
    max_stock_level: Decimal | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ProductDetailResponse(ProductResponse):
    category: ProductCategoryResponse | None = None
    variants: list[ProductVariantResponse] = []
    attribute_mappings: list[ProductAttributeMappingResponse] = []


class ProductCreateRequest(BaseModel):
    organization_id: str
    category_id: str | None = None
    sku: str = Field(..., max_length=100)
    name: str = Field(..., max_length=255)
    description: str | None = None
    short_description: str | None = Field(default=None, max_length=500)
    barcode: str | None = Field(default=None, max_length=100)
    unit_of_measure: str = "each"
    unit_price: Decimal | None = None
    cost_price: Decimal | None = None
    selling_price: Decimal | None = None
    compare_price: Decimal | None = None
    tax_percentage: Decimal | None = None
    weight: float | None = None
    weight_unit: str | None = Field(default=None, max_length=20)
    length: float | None = None
    width: float | None = None
    height: float | None = None
    is_active: bool = True
    is_featured: bool = False
    is_taxable: bool = True
    tags: dict | None = None
    search_keywords: str | None = None
    min_stock_level: Decimal | None = None
    max_stock_level: Decimal | None = None


class ProductUpdateRequest(BaseModel):
    category_id: str | None = None
    sku: str | None = Field(default=None, max_length=100)
    name: str | None = Field(default=None, max_length=255)
    description: str | None = None
    short_description: str | None = Field(default=None, max_length=500)
    barcode: str | None = Field(default=None, max_length=100)
    unit_of_measure: str | None = None
    unit_price: Decimal | None = None
    cost_price: Decimal | None = None
    selling_price: Decimal | None = None
    compare_price: Decimal | None = None
    tax_percentage: Decimal | None = None
    weight: float | None = None
    weight_unit: str | None = Field(default=None, max_length=20)
    length: float | None = None
    width: float | None = None
    height: float | None = None
    is_active: bool | None = None
    is_featured: bool | None = None
    is_taxable: bool | None = None
    tags: dict | None = None
    search_keywords: str | None = None
    min_stock_level: Decimal | None = None
    max_stock_level: Decimal | None = None


class ProductVariantResponse(BaseModel):
    id: str
    product_id: str
    sku: str
    name: str
    description: str | None
    unit_price: Decimal | None
    cost_price: Decimal | None
    attributes: dict | None
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ProductVariantCreateRequest(BaseModel):
    product_id: str
    sku: str = Field(..., max_length=100)
    name: str = Field(..., max_length=255)
    description: str | None = None
    unit_price: Decimal | None = None
    cost_price: Decimal | None = None
    attributes: dict | None = None
    is_active: bool = True


class ProductVariantUpdateRequest(BaseModel):
    sku: str | None = Field(default=None, max_length=100)
    name: str | None = Field(default=None, max_length=255)
    description: str | None = None
    unit_price: Decimal | None = None
    cost_price: Decimal | None = None
    attributes: dict | None = None
    is_active: bool | None = None


class ProductAttributeResponse(BaseModel):
    id: str
    name: str
    values: dict | None
    organization_id: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ProductAttributeCreateRequest(BaseModel):
    name: str = Field(..., max_length=255)
    values: dict | None = None
    organization_id: str


class ProductAttributeUpdateRequest(BaseModel):
    name: str | None = Field(default=None, max_length=255)
    values: dict | None = None


class ProductAttributeMappingResponse(BaseModel):
    id: str
    product_id: str
    attribute_id: str
    value: str
    attribute: ProductAttributeResponse | None = None

    model_config = {"from_attributes": True}



router = APIRouter(prefix="/products", tags=["Products"])


@router.get("", response_model=PaginatedResponse[ProductResponse], operation_id="list_products")
async def list_products(
    pagination: dict = Depends(pagination_params),
    search: str | None = Query(default=None, description="Search by name, sku, or barcode"),
    category_id: str | None = Query(default=None),
    is_active: bool | None = Query(default=None),
    organization_id: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    query = select(Product)

    if search:
        query = query.where(
            or_(
                Product.name.ilike(f"%{search}%"),
                Product.sku.ilike(f"%{search}%"),
                Product.barcode.ilike(f"%{search}%"),
            )
        )

    if category_id:
        query = query.where(Product.category_id == category_id)

    if is_active is not None:
        query = query.where(Product.is_active == is_active)

    if organization_id:
        query = query.where(Product.organization_id == organization_id)

    count_query = select(func.count()).select_from(query.subquery())
    total_result = await db.execute(count_query)
    total = total_result.scalar()

    offset = (pagination["page"] - 1) * pagination["page_size"]
    query = query.offset(offset).limit(pagination["page_size"])

    sort_field = pagination.get("sort_by")
    if sort_field and hasattr(Product, sort_field):
        sort_col = getattr(Product, sort_field)
        query = query.order_by(
            sort_col.desc() if pagination["sort_order"] == "desc" else sort_col.asc()
        )
    else:
        query = query.order_by(Product.created_at.desc())

    result = await db.execute(query)
    products = result.scalars().all()

    total_pages = max(1, (total + pagination["page_size"] - 1) // pagination["page_size"])

    return PaginatedResponse(
        items=[ProductResponse.model_validate(p) for p in products],
        total=total,
        page=pagination["page"],
        page_size=pagination["page_size"],
        total_pages=total_pages,
        has_next=pagination["page"] < total_pages,
        has_prev=pagination["page"] > 1,
    )


@router.post("", response_model=ProductResponse, status_code=201, operation_id="create_product")
async def create_product(
    data: ProductCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    existing = await db.execute(
        select(Product).where(Product.sku == data.sku)
    )
    if existing.scalar_one_or_none():
        raise ConflictError("Product with this SKU already exists")

    if data.barcode:
        existing_barcode = await db.execute(
            select(Product).where(Product.barcode == data.barcode)
        )
        if existing_barcode.scalar_one_or_none():
            raise ConflictError("Product with this barcode already exists")

    product = Product(**data.model_dump())
    db.add(product)
    await db.commit()
    await db.refresh(product)

    return ProductResponse.model_validate(product)


@router.get("/{id}", response_model=ProductDetailResponse, operation_id="get_product")
async def get_product(
    id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(
        select(Product)
        .options(
            selectinload(Product.category),
            selectinload(Product.variants),
            selectinload(Product.attribute_mappings).selectinload(ProductAttributeMapping.attribute),
        )
        .where(Product.id == id)
    )
    product = result.scalar_one_or_none()
    if not product:
        raise NotFoundError("Product not found")
    return ProductDetailResponse.model_validate(product)


@router.put("/{id}", response_model=ProductResponse, operation_id="update_product")
async def update_product(
    id: str,
    data: ProductUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(select(Product).where(Product.id == id))
    product = result.scalar_one_or_none()
    if not product:
        raise NotFoundError("Product not found")

    if data.sku and data.sku != product.sku:
        existing = await db.execute(select(Product).where(Product.sku == data.sku))
        if existing.scalar_one_or_none():
            raise ConflictError("Product with this SKU already exists")

    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(product, field, value)

    await db.commit()
    await db.refresh(product)
    return ProductResponse.model_validate(product)


@router.delete("/{id}", operation_id="delete_product")
async def delete_product(
    id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(select(Product).where(Product.id == id))
    product = result.scalar_one_or_none()
    if not product:
        raise NotFoundError("Product not found")

    await db.delete(product)
    await db.commit()
    return {"message": "Product deleted successfully"}


@router.get("/search", response_model=PaginatedResponse[ProductResponse], operation_id="search_products")
async def search_products(
    pagination: dict = Depends(pagination_params),
    q: str = Query(..., description="Search query for name, SKU, or barcode"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    query = select(Product).where(
        or_(
            Product.name.ilike(f"%{q}%"),
            Product.sku.ilike(f"%{q}%"),
            Product.barcode.ilike(f"%{q}%"),
        )
    )

    count_query = select(func.count()).select_from(query.subquery())
    total_result = await db.execute(count_query)
    total = total_result.scalar()

    offset = (pagination["page"] - 1) * pagination["page_size"]
    query = query.offset(offset).limit(pagination["page_size"]).order_by(Product.name)

    result = await db.execute(query)
    products = result.scalars().all()

    total_pages = max(1, (total + pagination["page_size"] - 1) // pagination["page_size"])

    return PaginatedResponse(
        items=[ProductResponse.model_validate(p) for p in products],
        total=total,
        page=pagination["page"],
        page_size=pagination["page_size"],
        total_pages=total_pages,
        has_next=pagination["page"] < total_pages,
        has_prev=pagination["page"] > 1,
    )


category_router = APIRouter(prefix="/categories", tags=["Product Categories"])


@category_router.get("", response_model=PaginatedResponse[ProductCategoryResponse], operation_id="list_product_categories")
async def list_product_categories(
    pagination: dict = Depends(pagination_params),
    search: str | None = Query(default=None),
    organization_id: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    query = select(ProductCategory)

    if search:
        query = query.where(ProductCategory.name.ilike(f"%{search}%"))

    if organization_id:
        query = query.where(ProductCategory.organization_id == organization_id)

    count_query = select(func.count()).select_from(query.subquery())
    total_result = await db.execute(count_query)
    total = total_result.scalar()

    offset = (pagination["page"] - 1) * pagination["page_size"]
    query = query.offset(offset).limit(pagination["page_size"]).order_by(ProductCategory.sort_order, ProductCategory.name)

    result = await db.execute(query)
    categories = result.scalars().all()

    total_pages = max(1, (total + pagination["page_size"] - 1) // pagination["page_size"])

    return PaginatedResponse(
        items=[ProductCategoryResponse.model_validate(c) for c in categories],
        total=total,
        page=pagination["page"],
        page_size=pagination["page_size"],
        total_pages=total_pages,
        has_next=pagination["page"] < total_pages,
        has_prev=pagination["page"] > 1,
    )


@category_router.post("", response_model=ProductCategoryResponse, status_code=201, operation_id="create_product_category")
async def create_product_category(
    data: ProductCategoryCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    if data.parent_id:
        parent_result = await db.execute(select(ProductCategory).where(ProductCategory.id == data.parent_id))
        if not parent_result.scalar_one_or_none():
            raise NotFoundError("Parent category not found")

    category = ProductCategory(**data.model_dump())
    db.add(category)
    await db.commit()
    await db.refresh(category)
    return ProductCategoryResponse.model_validate(category)


@category_router.get("/{id}", response_model=ProductCategoryDetailResponse, operation_id="get_product_category")
async def get_product_category(
    id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(
        select(ProductCategory)
        .options(selectinload(ProductCategory.children))
        .where(ProductCategory.id == id)
    )
    category = result.scalar_one_or_none()
    if not category:
        raise NotFoundError("Product category not found")
    return ProductCategoryDetailResponse.model_validate(category)


@category_router.put("/{id}", response_model=ProductCategoryResponse, operation_id="update_product_category")
async def update_product_category(
    id: str,
    data: ProductCategoryUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(select(ProductCategory).where(ProductCategory.id == id))
    category = result.scalar_one_or_none()
    if not category:
        raise NotFoundError("Product category not found")

    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(category, field, value)

    await db.commit()
    await db.refresh(category)
    return ProductCategoryResponse.model_validate(category)


@category_router.delete("/{id}", operation_id="delete_product_category")
async def delete_product_category(
    id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(select(ProductCategory).where(ProductCategory.id == id))
    category = result.scalar_one_or_none()
    if not category:
        raise NotFoundError("Product category not found")

    await db.delete(category)
    await db.commit()
    return {"message": "Product category deleted successfully"}


variant_router = APIRouter(prefix="/variants", tags=["Product Variants"])


@variant_router.post("", response_model=ProductVariantResponse, status_code=201, operation_id="create_product_variant")
async def create_product_variant(
    data: ProductVariantCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    product_result = await db.execute(select(Product).where(Product.id == data.product_id))
    if not product_result.scalar_one_or_none():
        raise NotFoundError("Product not found")

    existing = await db.execute(select(ProductVariant).where(ProductVariant.sku == data.sku))
    if existing.scalar_one_or_none():
        raise ConflictError("Product variant with this SKU already exists")

    variant = ProductVariant(**data.model_dump())
    db.add(variant)
    await db.commit()
    await db.refresh(variant)
    return ProductVariantResponse.model_validate(variant)


@variant_router.get("/{id}", response_model=ProductVariantResponse, operation_id="get_product_variant")
async def get_product_variant(
    id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(select(ProductVariant).where(ProductVariant.id == id))
    variant = result.scalar_one_or_none()
    if not variant:
        raise NotFoundError("Product variant not found")
    return ProductVariantResponse.model_validate(variant)


@variant_router.put("/{id}", response_model=ProductVariantResponse, operation_id="update_product_variant")
async def update_product_variant(
    id: str,
    data: ProductVariantUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(select(ProductVariant).where(ProductVariant.id == id))
    variant = result.scalar_one_or_none()
    if not variant:
        raise NotFoundError("Product variant not found")

    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(variant, field, value)

    await db.commit()
    await db.refresh(variant)
    return ProductVariantResponse.model_validate(variant)


@variant_router.delete("/{id}", operation_id="delete_product_variant")
async def delete_product_variant(
    id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(select(ProductVariant).where(ProductVariant.id == id))
    variant = result.scalar_one_or_none()
    if not variant:
        raise NotFoundError("Product variant not found")

    await db.delete(variant)
    await db.commit()
    return {"message": "Product variant deleted successfully"}


attribute_router = APIRouter(prefix="/attributes", tags=["Product Attributes"])


@attribute_router.get("", response_model=PaginatedResponse[ProductAttributeResponse], operation_id="list_product_attributes")
async def list_product_attributes(
    pagination: dict = Depends(pagination_params),
    search: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    query = select(ProductAttribute)

    if search:
        query = query.where(ProductAttribute.name.ilike(f"%{search}%"))

    count_query = select(func.count()).select_from(query.subquery())
    total_result = await db.execute(count_query)
    total = total_result.scalar()

    offset = (pagination["page"] - 1) * pagination["page_size"]
    query = query.offset(offset).limit(pagination["page_size"]).order_by(ProductAttribute.name)

    result = await db.execute(query)
    attributes = result.scalars().all()

    total_pages = max(1, (total + pagination["page_size"] - 1) // pagination["page_size"])

    return PaginatedResponse(
        items=[ProductAttributeResponse.model_validate(a) for a in attributes],
        total=total,
        page=pagination["page"],
        page_size=pagination["page_size"],
        total_pages=total_pages,
        has_next=pagination["page"] < total_pages,
        has_prev=pagination["page"] > 1,
    )


@attribute_router.post("", response_model=ProductAttributeResponse, status_code=201, operation_id="create_product_attribute")
async def create_product_attribute(
    data: ProductAttributeCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    attribute = ProductAttribute(**data.model_dump())
    db.add(attribute)
    await db.commit()
    await db.refresh(attribute)
    return ProductAttributeResponse.model_validate(attribute)


@attribute_router.get("/{id}", response_model=ProductAttributeResponse, operation_id="get_product_attribute")
async def get_product_attribute(
    id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(select(ProductAttribute).where(ProductAttribute.id == id))
    attribute = result.scalar_one_or_none()
    if not attribute:
        raise NotFoundError("Product attribute not found")
    return ProductAttributeResponse.model_validate(attribute)


@attribute_router.put("/{id}", response_model=ProductAttributeResponse, operation_id="update_product_attribute")
async def update_product_attribute(
    id: str,
    data: ProductAttributeUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(select(ProductAttribute).where(ProductAttribute.id == id))
    attribute = result.scalar_one_or_none()
    if not attribute:
        raise NotFoundError("Product attribute not found")

    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(attribute, field, value)

    await db.commit()
    await db.refresh(attribute)
    return ProductAttributeResponse.model_validate(attribute)


@attribute_router.delete("/{id}", operation_id="delete_product_attribute")
async def delete_product_attribute(
    id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(select(ProductAttribute).where(ProductAttribute.id == id))
    attribute = result.scalar_one_or_none()
    if not attribute:
        raise NotFoundError("Product attribute not found")

    await db.delete(attribute)
    await db.commit()
    return {"message": "Product attribute deleted successfully"}

