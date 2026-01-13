"""
Code Repository Analyzer - FastAPI Application

Main entry point for the backend API.
"""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import analysis, chat, logs, diagrams
from app.models.schemas import HealthResponse

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan handler."""
    logger.info("Starting Code Repository Analyzer...")
    yield
    logger.info("Shutting down Code Repository Analyzer...")


# Create FastAPI application
app = FastAPI(
    title="Code Repository Analyzer",
    description="""
    A production-grade service for analyzing Java/Spring Boot repositories.
    
    ## Features
    
    - **Repository Analysis**: Clone and parse Java repositories
    - **Code Q&A**: Ask natural language questions about the codebase
    - **Flow Diagrams**: Generate visual representations of code flows
    - **Log Analysis**: Analyze error logs and trace back to code
    
    ## Getting Started
    
    1. Configure your repository in `config/repo_config.yaml`
    2. Call `POST /analysis/analyze` to start analysis
    3. Use `POST /chat/ask` to ask questions about the code
    """,
    version="1.0.0",
    lifespan=lifespan
)

# Configure CORS for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(analysis.router)
app.include_router(chat.router)
app.include_router(logs.router)
app.include_router(diagrams.router)


@app.get("/", response_model=HealthResponse)
async def root():
    """Health check endpoint."""
    from app.core.vector_store import VectorStore
    
    try:
        vector_store = VectorStore()
        embeddings_count = vector_store.get_count()
        repository_analyzed = embeddings_count > 0
    except Exception:
        embeddings_count = 0
        repository_analyzed = False
    
    return HealthResponse(
        status="ok",
        version="1.0.0",
        repository_analyzed=repository_analyzed,
        embeddings_count=embeddings_count,
        llm_loaded=False  # LLM is lazy-loaded
    )


@app.get("/health")
async def health_check():
    """Simple health check."""
    return {"status": "healthy"}


@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    """Global exception handler."""
    logger.exception(f"Unhandled exception: {exc}")
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error", "error": str(exc)}
    )


if __name__ == "__main__":
    import uvicorn
    from app.config import get_config
    
    try:
        config = get_config()
        uvicorn.run(
            "app.main:app",
            host=config.server.host,
            port=config.server.port,
            reload=config.server.reload
        )
    except FileNotFoundError as e:
        logger.error(f"Configuration error: {e}")
        logger.error("Please create backend/config/repo_config.yaml from the example file.")
