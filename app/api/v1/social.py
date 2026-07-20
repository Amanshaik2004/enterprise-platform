from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db
from app.core.exceptions import ValidationError
from app.db.models.user import User
from app.schemas.oauth import (
    SocialAccountResponse,
    SocialLoginRequest,
    SocialLoginResponse,
)
from app.services.social_service import (
    SOCIAL_PROVIDERS,
    get_social_accounts,
    get_social_auth_url,
    handle_social_callback,
    unlink_social_account,
)

router = APIRouter(prefix="/auth/social", tags=["Social Login"])


@router.get("/{provider}/url", operation_id="social_get_auth_url")
async def get_provider_auth_url(
    provider: str,
    request: Request,
):
    if provider not in SOCIAL_PROVIDERS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported provider: {provider}",
        )
    base_url = str(request.base_url).rstrip("/")
    redirect_uri = f"{base_url}/api/v1/auth/social/callback"
    auth_url = get_social_auth_url(provider, redirect_uri)
    return {"auth_url": auth_url, "provider": provider}


@router.get("/{provider}", operation_id="social_redirect_provider")
async def redirect_to_provider(
    provider: str,
    request: Request,
):
    if provider not in SOCIAL_PROVIDERS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported provider: {provider}",
        )
    base_url = str(request.base_url).rstrip("/")
    redirect_uri = f"{base_url}/api/v1/auth/social/callback"
    auth_url = get_social_auth_url(provider, redirect_uri)
    from fastapi.responses import RedirectResponse
    return RedirectResponse(url=auth_url)


@router.post("/callback", response_model=SocialLoginResponse, operation_id="social_handle_callback")
async def social_callback(
    data: SocialLoginRequest,
    db: AsyncSession = Depends(get_db),
):
    if data.provider not in SOCIAL_PROVIDERS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported provider: {data.provider}",
        )

    try:
        user, access_token, refresh_token, is_new_user = await handle_social_callback(
            db, data.provider, data.code, data.redirect_uri
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(e),
        )

    await db.commit()

    return SocialLoginResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        is_new_user=is_new_user,
    )


@router.get(
    "/accounts",
    response_model=list[SocialAccountResponse],
    operation_id="social_list_accounts",
)
async def list_social_accounts(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    accounts = await get_social_accounts(db, current_user.id)
    return [
        SocialAccountResponse(
            id=a.id,
            provider=a.provider,
            email=a.email,
            name=a.name,
            avatar_url=a.avatar_url,
            created_at=a.created_at,
        )
        for a in accounts
    ]


@router.delete(
    "/accounts/{provider}",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="social_unlink_account",
)
async def delete_social_account(
    provider: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if provider not in SOCIAL_PROVIDERS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported provider: {provider}",
        )
    await unlink_social_account(db, current_user.id, provider)
    await db.commit()
