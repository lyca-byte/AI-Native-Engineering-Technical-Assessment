
# from fastapi import FastAPI
# from fastapi.staticfiles import StaticFiles

# from app.core.config import settings

# # API routers
# from app.api.routes.health import router as health_router
# from app.api.routes.customers import router as customers_router
# from app.api.routes.risk import router as risk_router
# from app.api.routes.reviews import router as reviews_router
# from app.api.routes.method_comparison import (
#     router as method_comparison_router,
# )
# from app.api.routes.data_quality import router as data_quality_router

# # Web page router
# from app.web.routes import router as web_router


# # Initialize FastAPI application.
# app = FastAPI(
#     title=settings.APP_NAME,
#     description=settings.APP_DESCRIPTION,
#     version=settings.APP_VERSION,
#     debug=settings.DEBUG,
# )


# # Register API routers.
# app.include_router(health_router)
# app.include_router(customers_router)
# app.include_router(risk_router)
# app.include_router(reviews_router)
# app.include_router(method_comparison_router)
# app.include_router(data_quality_router)


# # Register HTML page routes.
# app.include_router(web_router)


# # Serve static files such as CSS and JavaScript.
# app.mount(
#     "/static",
#     StaticFiles(directory=str(settings.STATIC_DIR)),
#     name="static",
# )


# @app.get("/", tags=["General"])
# def root():
#     """Return basic application information."""

#     return {
#         "application": settings.APP_NAME,
#         "version": settings.APP_VERSION,
#         "description": settings.APP_DESCRIPTION,
#         "environment": settings.ENVIRONMENT,
#         "status": "running",
#     }


# @app.get("/health", tags=["General"])
# def health_check():
#     """Check application health."""

#     return {
#         "status": "healthy",
#         "application": settings.APP_NAME,
#     }



import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from app.core.config import settings

# API routers
from app.api.routes.health import router as health_router
from app.api.routes.customers import router as customers_router
from app.api.routes.risk import router as risk_router
from app.api.routes.reviews import router as reviews_router
from app.api.routes.method_comparison import (
    router as method_comparison_router,
)
from app.api.routes.data_quality import router as data_quality_router

# Web page router
from app.web.routes import router as web_router


# Configure an application-level logger.
logger = logging.getLogger(__name__)


# Initialize FastAPI application.
# Debug mode is disabled to prevent internal traceback disclosure.
app = FastAPI(
    title=settings.APP_NAME,
    description=settings.APP_DESCRIPTION,
    version=settings.APP_VERSION,
    debug=False,
)


# Handle request validation errors without exposing submitted input.
@app.exception_handler(RequestValidationError)
async def handle_validation_error(
    request: Request,
    exc: RequestValidationError,
):
    """Return safe validation details without raw input or internal context."""

    safe_errors = []

    for error in exc.errors():
        safe_errors.append(
            {
                "type": error.get("type"),
                "loc": list(error.get("loc", ())),
                "msg": error.get("msg", "Invalid input."),
            }
        )

    return JSONResponse(
        status_code=422,
        content={"detail": safe_errors},
    )


# Handle unexpected internal errors safely.
@app.exception_handler(Exception)
async def handle_unexpected_exception(
    request: Request,
    exc: Exception,
):
    """Log internal exception details and return a generic response."""

    logger.exception(
        "Unexpected internal error while processing %s %s",
        request.method,
        request.url.path,
    )

    return JSONResponse(
        status_code=500,
        content={
            "detail": "An unexpected internal error occurred."
        },
    )


# Configure signed session cookies.
app.add_middleware(
    SessionMiddleware,
    secret_key=settings.SECRET_KEY,
    session_cookie=settings.SESSION_COOKIE_NAME,
    max_age=settings.SESSION_MAX_AGE_SECONDS,
    same_site="lax",
    https_only=settings.SESSION_COOKIE_SECURE,
)


# Register API routers.
app.include_router(health_router)
app.include_router(customers_router)
app.include_router(risk_router)
app.include_router(reviews_router)
app.include_router(method_comparison_router)
app.include_router(data_quality_router)


# Register HTML page routes.
app.include_router(web_router)


# Serve static files such as CSS and JavaScript.
app.mount(
    "/static",
    StaticFiles(directory=str(settings.STATIC_DIR)),
    name="static",
)


@app.get("/", tags=["General"])
def root():
    """Return basic application information."""

    return {
        "application": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "description": settings.APP_DESCRIPTION,
        "environment": settings.ENVIRONMENT,
        "status": "running",
    }


@app.get("/health", tags=["General"])
def health_check():
    """Check application health."""

    return {
        "status": "healthy",
        "application": settings.APP_NAME,
    }
