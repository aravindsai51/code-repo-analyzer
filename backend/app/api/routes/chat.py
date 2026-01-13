"""
Chat API routes for Q&A about the codebase.
"""

import logging
from typing import Optional

from fastapi import APIRouter, HTTPException

from app.core.embeddings import EmbeddingsGenerator
from app.core.vector_store import VectorStore
from app.core.llm_client import LLMClient
from app.core.rag_pipeline import RAGPipeline
from app.models.schemas import (
    ChatRequest,
    ChatResponse,
    SourceInfo,
    FlowRequest,
    FlowResponse,
    FlowDiagram,
    FlowNode
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/chat", tags=["Chat"])

# Lazy-loaded components
_rag_pipeline: Optional[RAGPipeline] = None


def get_rag_pipeline() -> RAGPipeline:
    """Get or create the RAG pipeline."""
    global _rag_pipeline
    
    if _rag_pipeline is None:
        logger.info("Initializing RAG pipeline...")
        vector_store = VectorStore()
        
        # Check if we have embeddings
        count = vector_store.get_count()
        if count == 0:
            raise HTTPException(
                status_code=400,
                detail="No code embeddings found. Please analyze a repository first using POST /analysis/analyze"
            )
        
        embeddings = EmbeddingsGenerator()
        llm = LLMClient()
        
        _rag_pipeline = RAGPipeline(
            vector_store=vector_store,
            embeddings_generator=embeddings,
            llm_client=llm
        )
        logger.info("RAG pipeline initialized")
    
    return _rag_pipeline


@router.post("/ask", response_model=ChatResponse)
async def ask_question(request: ChatRequest):
    """
    Ask a question about the codebase.
    
    Uses RAG to find relevant code and generates an answer.
    """
    try:
        pipeline = get_rag_pipeline()
        
        result = pipeline.ask(
            question=request.question,
            n_results=request.n_results,
            filter_type=request.filter_type
        )
        
        return ChatResponse(
            answer=result['answer'],
            sources=[
                SourceInfo(
                    content=s['content'],
                    file_path=s['file_path'],
                    class_name=s.get('class_name', ''),
                    chunk_type=s.get('chunk_type', ''),
                    relevance_rank=s.get('relevance_rank', 0)
                )
                for s in result['sources']
            ],
            query=result['query']
        )
    
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Error processing question")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/flow", response_model=FlowResponse)
async def ask_about_flow(request: FlowRequest):
    """
    Ask about code flow and get a flow diagram.
    
    Returns answer with flow visualization data.
    """
    try:
        pipeline = get_rag_pipeline()
        
        result = pipeline.ask_about_flow(
            question=request.question,
            include_tables=request.include_tables
        )
        
        # Generate Mermaid diagram code
        mermaid_code = _generate_mermaid_diagram(result['flow'])
        
        return FlowResponse(
            answer=result['answer'],
            flow=FlowDiagram(
                nodes=[
                    FlowNode(
                        id=n['id'],
                        label=n['label'],
                        type=n['type'],
                        metadata={}
                    )
                    for n in result['flow']['nodes']
                ],
                edges=[],
                tables=result['flow'].get('tables', []),
                mermaid_code=mermaid_code
            ),
            sources=result.get('sources', [])
        )
    
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Error processing flow question")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/clear")
async def clear_conversation():
    """Clear conversation history."""
    global _rag_pipeline
    
    if _rag_pipeline:
        _rag_pipeline.clear_conversation()
    
    return {"message": "Conversation cleared"}


@router.get("/search")
async def search_code(
    query: str,
    n_results: int = 10,
    filter_type: Optional[str] = None
):
    """
    Search code without LLM response.
    
    Returns relevant code chunks based on semantic similarity.
    """
    try:
        vector_store = VectorStore()
        embeddings = EmbeddingsGenerator()
        
        # Build filter
        filter_metadata = None
        if filter_type:
            filter_map = {
                'entity': {'is_entity': True},
                'service': {'is_service': True},
                'repository': {'is_repository': True},
                'controller': {'is_controller': True}
            }
            filter_metadata = filter_map.get(filter_type)
        
        results = vector_store.search_by_text(
            query,
            embeddings,
            n_results=n_results,
            filter_metadata=filter_metadata
        )
        
        return {
            "query": query,
            "results": [
                {
                    "id": id,
                    "content": doc,
                    "metadata": meta,
                    "distance": dist
                }
                for id, doc, meta, dist in zip(
                    results['ids'],
                    results['documents'],
                    results['metadatas'],
                    results['distances']
                )
            ]
        }
    
    except Exception as e:
        logger.exception("Error searching code")
        raise HTTPException(status_code=500, detail=str(e))


def _generate_mermaid_diagram(flow_data: dict) -> str:
    """Generate Mermaid diagram code from flow data."""
    lines = ["flowchart TB"]
    
    # Define node styles
    style_map = {
        'controller': ':::controller',
        'service': ':::service',
        'repository': ':::repository',
        'entity': ':::entity',
        'table': ':::table'
    }
    
    # Add nodes
    seen_nodes = set()
    for node in flow_data.get('nodes', []):
        node_id = node['id'].replace('.', '_')
        if node_id not in seen_nodes:
            style = style_map.get(node['type'], '')
            if node['type'] == 'table':
                lines.append(f"    {node_id}[({node['label']})]")
            elif node['type'] == 'controller':
                lines.append(f"    {node_id}[/{node['label']}/]")
            else:
                lines.append(f"    {node_id}[{node['label']}]")
            seen_nodes.add(node_id)
    
    # Add tables if present
    for table in flow_data.get('tables', []):
        table_id = f"db_{table}"
        if table_id not in seen_nodes:
            lines.append(f"    {table_id}[({table})]:::table")
            seen_nodes.add(table_id)
    
    # Add style definitions
    lines.extend([
        "",
        "    classDef controller fill:#E1F5FE,stroke:#01579B",
        "    classDef service fill:#E8F5E9,stroke:#1B5E20",
        "    classDef repository fill:#FFF3E0,stroke:#E65100",
        "    classDef entity fill:#F3E5F5,stroke:#4A148C",
        "    classDef table fill:#FFEB3B,stroke:#F57F17"
    ])
    
    return "\n".join(lines)
