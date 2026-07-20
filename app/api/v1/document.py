from __future__ import annotations
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select, func, update as sa_update
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_active_user, get_db, pagination_params
from app.core.exceptions import NotFoundError, ConflictError
from app.core.audit import audit_service
from app.db.models.user import User
from app.db.models.document import DocumentFolder, Document, DocumentVersion, DocumentShare
from app.schemas.common import APIResponse, PaginatedResponse
from pydantic import BaseModel, Field




class DocumentFolderCreate(BaseModel):
    name: str
    description: str | None = None
    parent_id: str | None = None
    is_shared: bool = False


class DocumentFolderResponse(BaseModel):
    id: str
    name: str
    description: str | None = None
    parent_id: str | None = None
    is_shared: bool
    created_at: datetime
    updated_at: datetime


class DocumentFolderTreeResponse(DocumentFolderResponse):
    children: list[DocumentFolderTreeResponse] = []


class DocumentCreate(BaseModel):
    folder_id: str | None = None
    name: str
    description: str | None = None
    file_url: str
    file_size: int | None = None
    file_type: str | None = None
    content_type: str | None = None
    document_type: str
    tags: dict | list | None = None
    uploaded_by: str | None = None
    organization_id: str | None = None


class DocumentUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    folder_id: str | None = None
    file_url: str | None = None
    file_size: int | None = None
    file_type: str | None = None
    content_type: str | None = None
    document_type: str | None = None
    tags: dict | list | None = None


class DocumentResponse(BaseModel):
    id: str
    folder_id: str | None = None
    name: str
    description: str | None = None
    file_url: str
    file_size: int | None = None
    file_type: str | None = None
    content_type: str | None = None
    document_type: str
    tags: dict | list | None = None
    uploaded_by: str | None = None
    is_archived: bool
    version: int
    created_at: datetime
    updated_at: datetime


class DocumentVersionCreate(BaseModel):
    file_url: str
    file_size: int | None = None
    notes: str | None = None
    uploaded_by: str | None = None


class DocumentVersionResponse(BaseModel):
    id: str
    document_id: str
    version_number: int
    file_url: str
    file_size: int | None = None
    notes: str | None = None
    uploaded_by: str | None = None
    created_at: datetime
    updated_at: datetime


class DocumentShareCreate(BaseModel):
    shared_with_type: str
    shared_with_id: str | None = None
    permission: str = "view"
    expires_at: datetime | None = None


class DocumentShareResponse(BaseModel):
    id: str
    document_id: str
    shared_with_type: str
    shared_with_id: str | None = None
    permission: str
    expires_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class DocumentDetailResponse(DocumentResponse):
    versions: list[DocumentVersionResponse]



router = APIRouter(prefix="/documents", tags=["Documents"])


@router.post("/document-folders", response_model=DocumentFolderResponse, operation_id="create_document_folder")
async def create_document_folder(
    data: DocumentFolderCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    folder = DocumentFolder(**data.model_dump())
    db.add(folder)
    await db.flush()
    await db.commit()
    await db.refresh(folder)

    await audit_service.log(
        db, action="create", resource_type="document_folder", resource_id=folder.id,
        actor_id=current_user.id, details={"name": folder.name},
    )

    return DocumentFolderResponse(
        id=folder.id,
        name=folder.name,
        description=folder.description,
        parent_id=folder.parent_id,
        is_shared=folder.is_shared,
        created_at=folder.created_at,
        updated_at=folder.updated_at,
    )


@router.get("/document-folders", response_model=list[DocumentFolderTreeResponse], operation_id="list_document_folders")
async def list_document_folders(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(
        select(DocumentFolder).order_by(DocumentFolder.name.asc())
    )
    folders = result.scalars().all()

    folder_map: dict[str, dict] = {}
    tree: list[dict] = []

    for f in folders:
        node = DocumentFolderTreeResponse(
            id=f.id,
            name=f.name,
            description=f.description,
            parent_id=f.parent_id,
            is_shared=f.is_shared,
            children=[],
            created_at=f.created_at,
            updated_at=f.updated_at,
        )
        folder_map[f.id] = node

    for f in folders:
        node = folder_map[f.id]
        if f.parent_id and f.parent_id in folder_map:
            folder_map[f.parent_id].children.append(node)
        else:
            tree.append(node)

    return tree


@router.post("", response_model=DocumentResponse, operation_id="upload_document")
async def upload_document(
    data: DocumentCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    data_dict = data.model_dump()
    org_id = getattr(current_user, "current_tenant_id", None) or "default"
    data_dict["organization_id"] = org_id
    document = Document(**data_dict)
    db.add(document)
    await db.flush()
    await db.commit()
    await db.refresh(document)

    await audit_service.log(
        db, action="create", resource_type="document", resource_id=document.id,
        actor_id=current_user.id, details={"name": document.name, "document_type": document.document_type},
    )

    return DocumentResponse(
        id=document.id,
        folder_id=document.folder_id,
        name=document.name,
        description=document.description,
        file_url=document.file_url,
        file_size=document.file_size,
        file_type=document.file_type,
        content_type=document.content_type,
        document_type=document.document_type,
        tags=document.tags,
        uploaded_by=document.uploaded_by,
        is_archived=document.is_archived,
        version=document.version,
        created_at=document.created_at,
        updated_at=document.updated_at,
    )


@router.get("", response_model=PaginatedResponse, operation_id="list_documents")
async def list_documents(
    pagination: dict = Depends(pagination_params),
    folder_id: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    query = select(Document).where(Document.is_archived == False)

    if folder_id:
        query = query.where(Document.folder_id == folder_id)

    count_query = select(func.count()).select_from(query.subquery())
    total_result = await db.execute(count_query)
    total = total_result.scalar()

    offset = (pagination["page"] - 1) * pagination["page_size"]
    query = query.offset(offset).limit(pagination["page_size"]).order_by(Document.created_at.desc())

    result = await db.execute(query)
    documents = result.scalars().all()

    total_pages = max(1, (total + pagination["page_size"] - 1) // pagination["page_size"])

    return PaginatedResponse(
        items=[
            DocumentResponse(
                id=d.id,
                folder_id=d.folder_id,
                name=d.name,
                description=d.description,
                file_url=d.file_url,
                file_size=d.file_size,
                file_type=d.file_type,
                content_type=d.content_type,
                document_type=d.document_type,
                tags=d.tags,
                uploaded_by=d.uploaded_by,
                is_archived=d.is_archived,
                version=d.version,
                created_at=d.created_at,
                updated_at=d.updated_at,
            )
            for d in documents
        ],
        total=total,
        page=pagination["page"],
        page_size=pagination["page_size"],
        total_pages=total_pages,
        has_next=pagination["page"] < total_pages,
        has_prev=pagination["page"] > 1,
    )


@router.get("/{document_id}", response_model=DocumentDetailResponse, operation_id="get_document")
async def get_document(
    document_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(select(Document).where(Document.id == document_id))
    document = result.scalar_one_or_none()
    if not document:
        raise NotFoundError("Document not found")

    versions_result = await db.execute(
        select(DocumentVersion)
        .where(DocumentVersion.document_id == document_id)
        .order_by(DocumentVersion.version_number.desc())
    )
    versions = versions_result.scalars().all()

    return DocumentDetailResponse(
        id=document.id,
        folder_id=document.folder_id,
        name=document.name,
        description=document.description,
        file_url=document.file_url,
        file_size=document.file_size,
        file_type=document.file_type,
        content_type=document.content_type,
        document_type=document.document_type,
        tags=document.tags,
        uploaded_by=document.uploaded_by,
        is_archived=document.is_archived,
        version=document.version,
        created_at=document.created_at,
        updated_at=document.updated_at,
        versions=[
            DocumentVersionResponse(
                id=v.id,
                document_id=v.document_id,
                version_number=v.version_number,
                file_url=v.file_url,
                file_size=v.file_size,
                notes=v.notes,
                uploaded_by=v.uploaded_by,
                created_at=v.created_at,
                updated_at=v.updated_at,
            )
            for v in versions
        ],
    )


@router.put("/{document_id}", response_model=DocumentResponse, operation_id="update_document")
async def update_document(
    document_id: str,
    data: DocumentUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(select(Document).where(Document.id == document_id))
    document = result.scalar_one_or_none()
    if not document:
        raise NotFoundError("Document not found")

    updates = data.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(document, field, value)

    await db.flush()
    await db.commit()
    await db.refresh(document)

    await audit_service.log(
        db, action="update", resource_type="document", resource_id=document.id,
        actor_id=current_user.id, details={"changes": updates},
    )

    return DocumentResponse(
        id=document.id,
        folder_id=document.folder_id,
        name=document.name,
        description=document.description,
        file_url=document.file_url,
        file_size=document.file_size,
        file_type=document.file_type,
        content_type=document.content_type,
        document_type=document.document_type,
        tags=document.tags,
        uploaded_by=document.uploaded_by,
        is_archived=document.is_archived,
        version=document.version,
        created_at=document.created_at,
        updated_at=document.updated_at,
    )


@router.delete("/{document_id}", response_model=APIResponse, operation_id="delete_document")
async def delete_document(
    document_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(select(Document).where(Document.id == document_id))
    document = result.scalar_one_or_none()
    if not document:
        raise NotFoundError("Document not found")

    document.is_archived = True
    await db.flush()
    await db.commit()

    await audit_service.log(
        db, action="soft_delete", resource_type="document", resource_id=document_id,
        actor_id=current_user.id,
    )

    return APIResponse(message="Document archived successfully")


@router.post("/{document_id}/versions", response_model=DocumentVersionResponse, operation_id="add_document_version")
async def add_document_version(
    document_id: str,
    data: DocumentVersionCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(select(Document).where(Document.id == document_id))
    document = result.scalar_one_or_none()
    if not document:
        raise NotFoundError("Document not found")

    document.version += 1
    version = DocumentVersion(
        document_id=document_id,
        version_number=document.version,
        **data.model_dump(),
    )
    db.add(version)
    await db.flush()
    await db.commit()
    await db.refresh(version)

    return DocumentVersionResponse(
        id=version.id,
        document_id=version.document_id,
        version_number=version.version_number,
        file_url=version.file_url,
        file_size=version.file_size,
        notes=version.notes,
        uploaded_by=version.uploaded_by,
        created_at=version.created_at,
        updated_at=version.updated_at,
    )


@router.post("/{document_id}/share", response_model=DocumentShareResponse, operation_id="share_document")
async def share_document(
    document_id: str,
    data: DocumentShareCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(select(Document).where(Document.id == document_id))
    document = result.scalar_one_or_none()
    if not document:
        raise NotFoundError("Document not found")

    share = DocumentShare(
        document_id=document_id,
        **data.model_dump(),
    )
    db.add(share)
    await db.flush()
    await db.commit()
    await db.refresh(share)

    return DocumentShareResponse(
        id=share.id,
        document_id=share.document_id,
        shared_with_type=share.shared_with_type,
        shared_with_id=share.shared_with_id,
        permission=share.permission,
        expires_at=share.expires_at,
        created_at=share.created_at,
        updated_at=share.updated_at,
    )

