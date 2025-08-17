from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from config.settings import settings
from config.logging import setup_logging

# Setup logging
logger = setup_logging()

# Create FastAPI application
app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    debug=settings.debug
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Import and include routers
from backend.routers import (
    auth_router,
    orders_router,
    vendors_router,
    clients_router,
    documents_router,
    dashboard_router,
)

app.include_router(auth_router)
app.include_router(orders_router)
app.include_router(vendors_router)
app.include_router(clients_router)
app.include_router(documents_router)
app.include_router(dashboard_router)

@app.get("/")
async def root():
    return {"message": "Export Software Suite API", "version": settings.app_version}

@app.get("/health")
async def health_check():
    return {"status": "healthy", "timestamp": "2024-01-01T00:00:00Z"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.debug,
        log_level=settings.log_level.lower()
    )