from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db
from app.core.exceptions import AuthenticationError, ValidationError
from app.db.models.user import User
from app.schemas.oauth import (
    AuthorizeRequest,
    OAuth2ClientCreate,
    OAuth2ClientResponse,
    OAuth2ClientSecretResponse,
    TokenRequest,
    TokenResponse,
)
from app.services.oauth_service import (
    authenticate_client,
    create_authorization_code,
    get_client_by_id,
    get_user_clients,
    issue_oauth_tokens,
    refresh_oauth_tokens,
    register_client,
    revoke_token,
    verify_authorization_code,
)

router = APIRouter(prefix="/oauth", tags=["OAuth2"])


@router.post(
    "/clients",
    response_model=OAuth2ClientSecretResponse,
    status_code=status.HTTP_201_CREATED,
    operation_id="oauth_register_client",
)
async def create_oauth_client(
    data: OAuth2ClientCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    client, client_secret = await register_client(
        db=db,
        user_id=current_user.id,
        client_name=data.client_name,
        redirect_uris=data.redirect_uris,
        allowed_grant_types=data.allowed_grant_types,
        scopes=data.scopes,
        is_confidential=data.is_confidential,
        logo_url=data.logo_url,
    )
    await db.commit()
    return OAuth2ClientSecretResponse(
        id=client.id,
        client_id=client.client_id,
        client_name=client.client_name,
        redirect_uris=client.redirect_uris,
        allowed_grant_types=client.allowed_grant_types,
        scopes=client.scopes,
        is_active=client.is_active,
        created_at=client.created_at,
        client_secret=client_secret,
    )


@router.get(
    "/clients",
    response_model=list[OAuth2ClientResponse],
    operation_id="oauth_list_clients",
)
async def list_oauth_clients(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    clients = await get_user_clients(db, current_user.id)
    return [
        OAuth2ClientResponse(
            id=c.id,
            client_id=c.client_id,
            client_name=c.client_name,
            redirect_uris=c.redirect_uris,
            allowed_grant_types=c.allowed_grant_types,
            scopes=c.scopes,
            is_active=c.is_active,
            created_at=c.created_at,
        )
        for c in clients
    ]


@router.post("/authorize", operation_id="oauth_authorize")
async def authorize(
    data: AuthorizeRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if data.response_type != "code":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"error": "unsupported_response_type", "error_description": "Only authorization_code grant is supported"},
        )

    client = await get_client_by_id(db, data.client_id)
    if not client or not client.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"error": "invalid_client", "error_description": "Client not found or inactive"},
        )

    if data.redirect_uri not in client.redirect_uris:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"error": "invalid_redirect_uri", "error_description": "Redirect URI not registered"},
        )

    scopes = data.scope.split() if data.scope else []
    code = await create_authorization_code(
        db=db,
        client=client,
        user_id=current_user.id,
        scopes=scopes,
        redirect_uri=data.redirect_uri,
        code_challenge=data.code_challenge,
        code_challenge_method=data.code_challenge_method,
    )
    await db.commit()

    return {"code": code, "state": data.state, "redirect_uri": data.redirect_uri}


@router.post("/token", response_model=TokenResponse, operation_id="oauth_token")
async def token(
    data: TokenRequest,
    db: AsyncSession = Depends(get_db),
):
    if data.grant_type == "authorization_code":
        if not data.code or not data.redirect_uri:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"error": "invalid_request", "error_description": "Missing required parameters"},
            )

        if data.client_id and data.client_secret:
            client = await authenticate_client(db, data.client_id, data.client_secret)
        elif data.client_id:
            client = await get_client_by_id(db, data.client_id)
            if not client or not client.is_active:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail={"error": "invalid_client", "error_description": "Invalid client"},
                )
        else:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail={"error": "invalid_client", "error_description": "Client authentication required"},
            )

        auth_code = await verify_authorization_code(
            db, data.code, client.client_id, data.redirect_uri, data.code_verifier
        )

        access_token_obj, refresh_token_obj = await issue_oauth_tokens(
            db, client.client_id, auth_code.user_id, auth_code.scopes
        )
        await db.commit()

        return TokenResponse(
            access_token=access_token_obj.token,
            expires_in=settings_oauth_token_expire_minutes() * 60,
            refresh_token=refresh_token_obj.token,
            scope=" ".join(auth_code.scopes) if auth_code.scopes else None,
        )

    elif data.grant_type == "refresh_token":
        if not data.refresh_token:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"error": "invalid_request", "error_description": "Missing refresh_token"},
            )
        if not data.client_id:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail={"error": "invalid_client", "error_description": "Client authentication required"},
            )

        if data.client_secret:
            client = await authenticate_client(db, data.client_id, data.client_secret)
        else:
            client = await get_client_by_id(db, data.client_id)
            if not client or not client.is_active or client.is_confidential:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail={"error": "invalid_client", "error_description": "Invalid or unauthorized client"},
                )

        access_token_obj, refresh_token_obj = await refresh_oauth_tokens(
            db, data.refresh_token, data.client_id
        )
        await db.commit()

        return TokenResponse(
            access_token=access_token_obj.token,
            expires_in=settings_oauth_token_expire_minutes() * 60,
            refresh_token=refresh_token_obj.token,
        )

    elif data.grant_type == "client_credentials":
        if not data.client_id or not data.client_secret:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail={"error": "invalid_client", "error_description": "Client credentials required"},
            )

        client = await authenticate_client(db, data.client_id, data.client_secret)
        access_token_obj, refresh_token_obj = await issue_oauth_tokens(
            db, client.client_id, client.user_id, client.scopes
        )
        await db.commit()

        return TokenResponse(
            access_token=access_token_obj.token,
            expires_in=settings_oauth_token_expire_minutes() * 60,
            refresh_token=refresh_token_obj.token,
            scope=" ".join(client.scopes) if client.scopes else None,
        )

    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail={"error": "unsupported_grant_type", "error_description": f"Grant type '{data.grant_type}' not supported"},
    )


@router.post("/revoke", status_code=status.HTTP_200_OK, operation_id="oauth_revoke_token")
async def revoke_oauth_token(
    data: dict,
    db: AsyncSession = Depends(get_db),
):
    token_str = data.get("token")
    token_type_hint = data.get("token_type_hint")
    if not token_str:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"error": "invalid_request", "error_description": "Missing token parameter"},
        )
    await revoke_token(db, token_str, token_type_hint)
    await db.commit()
    return {}


def settings_oauth_token_expire_minutes() -> int:
    from app.config.settings import get_settings
    return get_settings().oauth_token_expire_minutes
