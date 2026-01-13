"""
Analysis API routes for repository cloning and code analysis.
"""

import logging
from typing import Optional

from fastapi import APIRouter, HTTPException, BackgroundTasks
from fastapi.responses import JSONResponse

from app.config import get_config, reload_config
from app.core.git_client import GitClient
from app.core.java_parser import JavaParser
from app.core.sql_extractor import SQLExtractor
from app.core.embeddings import EmbeddingsGenerator
from app.core.vector_store import VectorStore, store_parsed_repository
from app.models.schemas import (
    AnalyzeRequest,
    AnalysisStatus,
    RepositorySummary,
    ClassSummary,
    TableSummary
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/analysis", tags=["Analysis"])

# Global state for analysis status
_analysis_status = AnalysisStatus(status="not_started")
_parsed_repo = None
_database_schema = None


def _class_to_summary(class_info) -> ClassSummary:
    """Convert ClassInfo to ClassSummary."""
    return ClassSummary(
        name=class_info.name,
        package=class_info.package,
        type=class_info.class_type,
        annotations=[a.name for a in class_info.annotations],
        is_entity=class_info.is_entity,
        is_service=class_info.is_service,
        is_repository=class_info.is_repository,
        is_controller=class_info.is_controller or class_info.is_rest_controller,
        table_name=class_info.table_name,
        method_count=len(class_info.methods),
        field_count=len(class_info.fields)
    )


@router.get("/status", response_model=AnalysisStatus)
async def get_analysis_status():
    """Get current analysis status."""
    return _analysis_status


@router.post("/analyze")
async def analyze_repository(
    request: AnalyzeRequest,
    background_tasks: BackgroundTasks
):
    """
    Start repository analysis.
    
    This will:
    1. Clone the GitLab repository
    2. Parse all Java files
    3. Extract database information
    4. Generate embeddings
    5. Store in vector database
    """
    global _analysis_status
    
    if _analysis_status.status in ("cloning", "parsing", "embedding"):
        raise HTTPException(
            status_code=409,
            detail="Analysis already in progress"
        )
    
    # Start analysis in background
    background_tasks.add_task(
        _run_analysis,
        force_reclone=request.force_reclone,
        force_reindex=request.force_reindex
    )
    
    _analysis_status = AnalysisStatus(
        status="cloning",
        progress=0.0,
        message="Starting repository clone..."
    )
    
    return {"message": "Analysis started", "status": _analysis_status}


async def _run_analysis(force_reclone: bool = False, force_reindex: bool = False):
    """Run the full analysis pipeline."""
    global _analysis_status, _parsed_repo, _database_schema
    
    try:
        config = get_config()
        
        # Step 1: Clone repository
        _analysis_status = AnalysisStatus(
            status="cloning",
            progress=10.0,
            message=f"Cloning repository from {config.gitlab.clone_url}..."
        )
        
        git_client = GitClient()
        git_client.clone(force=force_reclone)
        
        # Step 2: Parse Java files
        _analysis_status.status = "parsing"
        _analysis_status.progress = 30.0
        _analysis_status.message = "Parsing Java files..."
        
        java_files = git_client.get_java_files()
        logger.info(f"Found {len(java_files)} Java files")
        
        parser = JavaParser()
        _parsed_repo = parser.parse_repository(java_files)
        
        _analysis_status.classes_parsed = len(_parsed_repo.classes)
        _analysis_status.entities_found = len(_parsed_repo.entities)
        _analysis_status.services_found = len(_parsed_repo.services)
        _analysis_status.repositories_found = len(_parsed_repo.repositories)
        _analysis_status.controllers_found = len(_parsed_repo.controllers)
        _analysis_status.tables_found = len(_parsed_repo.tables)
        _analysis_status.progress = 50.0
        
        # Step 3: Extract SQL and database info
        _analysis_status.message = "Extracting database information..."
        
        sql_extractor = SQLExtractor()
        _database_schema = sql_extractor.extract_from_parsed_repo(_parsed_repo)
        
        _analysis_status.progress = 60.0
        
        # Step 4: Generate embeddings
        _analysis_status.status = "embedding"
        _analysis_status.message = "Generating code embeddings..."
        _analysis_status.progress = 70.0
        
        embeddings_gen = EmbeddingsGenerator()
        vector_store = VectorStore()
        
        # Check if we need to reindex
        existing_count = vector_store.get_count()
        if existing_count > 0 and not force_reindex:
            logger.info(f"Using existing {existing_count} embeddings")
            _analysis_status.embeddings_stored = existing_count
        else:
            if force_reindex and existing_count > 0:
                logger.info("Force reindex: deleting existing embeddings")
                vector_store.delete_collection()
                vector_store = VectorStore()  # Recreate
            
            count = store_parsed_repository(_parsed_repo, embeddings_gen, vector_store)
            _analysis_status.embeddings_stored = count
        
        # Complete
        _analysis_status.status = "complete"
        _analysis_status.progress = 100.0
        _analysis_status.message = "Analysis complete!"
        
        logger.info("Repository analysis complete")
        
    except Exception as e:
        logger.exception("Analysis failed")
        _analysis_status.status = "error"
        _analysis_status.message = str(e)


@router.get("/summary", response_model=RepositorySummary)
async def get_repository_summary():
    """Get summary of analyzed repository."""
    global _parsed_repo, _database_schema
    
    if _parsed_repo is None:
        raise HTTPException(
            status_code=404,
            detail="Repository not analyzed yet. Call POST /analysis/analyze first."
        )
    
    config = get_config()
    
    return RepositorySummary(
        clone_url=config.gitlab.clone_url,
        branch=config.gitlab.branch,
        total_classes=len(_parsed_repo.classes),
        entities=[_class_to_summary(c) for c in _parsed_repo.entities],
        services=[_class_to_summary(c) for c in _parsed_repo.services],
        repositories=[_class_to_summary(c) for c in _parsed_repo.repositories],
        controllers=[_class_to_summary(c) for c in _parsed_repo.controllers],
        tables=[
            TableSummary(
                name=name,
                entity_class=info.entity_class,
                column_count=len(info.columns),
                source=info.source
            )
            for name, info in _database_schema.tables.items()
        ] if _database_schema else []
    )


@router.post("/reload-config")
async def reload_configuration():
    """Reload configuration from file."""
    try:
        reload_config()
        return {"message": "Configuration reloaded successfully"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/classes")
async def list_classes(
    type_filter: Optional[str] = None,
    limit: int = 100,
    offset: int = 0
):
    """List all parsed classes with optional filtering."""
    global _parsed_repo
    
    if _parsed_repo is None:
        raise HTTPException(status_code=404, detail="Repository not analyzed yet")
    
    classes = _parsed_repo.classes
    
    # Apply filter
    if type_filter:
        filter_map = {
            'entity': lambda c: c.is_entity,
            'service': lambda c: c.is_service,
            'repository': lambda c: c.is_repository,
            'controller': lambda c: c.is_controller or c.is_rest_controller
        }
        if type_filter in filter_map:
            classes = [c for c in classes if filter_map[type_filter](c)]
    
    # Paginate
    total = len(classes)
    classes = classes[offset:offset + limit]
    
    return {
        "total": total,
        "offset": offset,
        "limit": limit,
        "classes": [_class_to_summary(c) for c in classes]
    }


@router.get("/tables")
async def list_tables():
    """List all discovered database tables."""
    global _database_schema
    
    if _database_schema is None:
        raise HTTPException(status_code=404, detail="Repository not analyzed yet")
    
    return {
        "total": len(_database_schema.tables),
        "tables": [
            {
                "name": name,
                "entity_class": info.entity_class,
                "columns": info.columns,
                "primary_key": info.primary_key,
                "foreign_keys": info.foreign_keys,
                "source": info.source
            }
            for name, info in _database_schema.tables.items()
        ]
    }
