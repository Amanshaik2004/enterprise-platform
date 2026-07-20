from fastapi.middleware.cors import CORSMiddleware

from app.config.settings import get_settings

settings = get_settings()


def setup_cors_middleware(app):
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.app_cors_origins,
        allow_credentials=True,
        allow_methods=settings.app_cors_allow_methods,
        allow_headers=settings.app_cors_allow_headers,
        expose_headers=settings.app_cors_expose_headers,
        max_age=settings.app_cors_max_age,
    )
