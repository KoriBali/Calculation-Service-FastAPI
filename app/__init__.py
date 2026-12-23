from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
from app.config import Config
from app.engine import PYTHON_CALC_COMMIT
import os
from datetime import datetime, timezone
from app.shared.errors import register_error_handlers


def create_app():
    # redirect_slashes=False: "/health/" is 404 like Flask, not a 307 redirect.
    app = FastAPI(
        title="Kori Bali Calculation Service",
        version="1.0.0",
        debug=Config.DEBUG,
        redirect_slashes=False,
    )

    # Echo the request Origin like flask-cors CORS(app) instead of sending "*".
    app.add_middleware(
        CORSMiddleware,
        allow_origin_regex=".*",
        allow_methods=["*"],
        allow_headers=["*"],
    )

    API_KEY = os.getenv("SECRET_KEY", "secret_cadangan")

    # Security with SECRET_KEY PENTING JANGAN DI HAPUS
    # @app.middleware("http")
    # async def validate_api_key(request: Request, call_next):
    #     incoming_key = request.headers.get("X-Internal-Key")
    #     print(incoming_key)

    #     if incoming_key != API_KEY:
    #         return JSONResponse({"detail": "Unauthorized"}, status_code=401)
    #     return await call_next(request)

    # ganti "*" di allow_origins dengan URL Railway API Gateway
    # app.add_middleware(CORSMiddleware, allow_origins=["*"])


    """Entry Point Start"""
    @app.get("/")
    def root():
        return {
            "name": "Kori Bali Calculation Service",
            "description": (
                "Stateless pole calculations for the Kori Bali gateway: pole, opening part, "
                "baseplate, foundation caisson, and all of them in one call (structure)."
            ),
            "status": "online",
            "version": "1.0.0",
            "engine_version": f"python_calc {PYTHON_CALC_COMMIT}",
            "server_time": datetime.now(timezone.utc).isoformat()
        }

    @app.get("/health")
    def health():
        return {
            "status": "healthy"
        }

    @app.exception_handler(StarletteHTTPException)
    async def http_error(request: Request, error: StarletteHTTPException):
        if error.status_code == 404:
            return JSONResponse({
                "error": "Route not found",
                "path": request.url.path
            }, status_code=404)
        return JSONResponse(
            {"detail": error.detail},
            status_code=error.status_code,
            headers=getattr(error, "headers", None),
        )

    @app.exception_handler(Exception)
    async def internal_error(request: Request, error: Exception):
        return JSONResponse({
            "error": "Internal server error"
        }, status_code=500)
    """Entry Point End"""

    register_error_handlers(app)

    # Register Routers

    # add the import here
    from app.baseplate.routes import baseplate_router
    from app.foundation_caisson.routes import foundation_caisson_router
    from app.opening_part.routes import opening_part_router
    from app.pole.routes import pole_router
    from app.structure.routes import structure_router

    # add the router here
    app.include_router(pole_router)
    app.include_router(opening_part_router)
    app.include_router(baseplate_router)
    app.include_router(foundation_caisson_router)
    app.include_router(structure_router)


    return app
