from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

# from config.settings import get_settings
# from dependencies.database import DatabaseFactory, postgres_database
# from dependencies.memstore import MemoryStoreFactory
# from dependencies.redis import RedisService
# from handlers.exception import exception_handler
# from routes.example import router as example_router
from routes.health import router as health_router
# add this near other imports (top of file)
from routes.ocr_jobs import router as ocr_router

def create_app(
    # database_factory: DatabaseFactory = postgres_database,
    # memstore_factory: MemoryStoreFactory = RedisService,
    # other dependencies can be added here
):
    app = FastAPI(
        title='Python Template API',
        description='A template FastAPI application with best practices',
        version='1.0.0',
        docs_url='/docs',
        redoc_url='/redoc',
    )

    # inject dependecies to the context of fastapi app here
    # app.state.db = database_factory()
    # app.state.memstore = memstore_factory()

    # Remove this middleware in case of an Internal Service
    app.add_middleware(
        CORSMiddleware,
        allow_origins=['https://pythontemplate.com'],
        allow_credentials=True,
        allow_methods=['*'],
        allow_headers=['*'],
    )

    # app.add_exception_handler(Exception, exception_handler)

    app.include_router(health_router, prefix='/v2')
    # app.include_router(example_router, prefix='/v2')
    app.include_router(ocr_router, prefix="/v2/ocr")

    return app


# For FastAPI cli and uvicorn
app = create_app()
