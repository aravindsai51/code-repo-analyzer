"""
Code embeddings generator for semantic search.

Uses sentence-transformers to generate embeddings for code chunks.
Embeddings are stored in ChromaDB for efficient similarity search.
"""

import hashlib
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional

from sentence_transformers import SentenceTransformer

from app.config import get_config

logger = logging.getLogger(__name__)


@dataclass
class CodeChunk:
    """A chunk of code to be embedded."""
    id: str
    content: str
    file_path: str
    chunk_type: str  # "class", "method", "file"
    metadata: dict
    
    @classmethod
    def create_id(cls, file_path: str, chunk_type: str, name: str) -> str:
        """Create a unique ID for a code chunk."""
        raw = f"{file_path}:{chunk_type}:{name}"
        return hashlib.md5(raw.encode()).hexdigest()


class EmbeddingsGenerator:
    """Generate embeddings for code chunks."""
    
    # Model optimized for code understanding
    DEFAULT_MODEL = "all-MiniLM-L6-v2"
    CODE_MODEL = "microsoft/codebert-base"  # Alternative for pure code
    
    def __init__(self, model_name: Optional[str] = None):
        """
        Initialize the embeddings generator.
        
        Args:
            model_name: Sentence transformer model name. If None, uses default.
        """
        self.model_name = model_name or self.DEFAULT_MODEL
        self._model: Optional[SentenceTransformer] = None
        
    @property
    def model(self) -> SentenceTransformer:
        """Lazy load the model."""
        if self._model is None:
            logger.info(f"Loading embedding model: {self.model_name}")
            self._model = SentenceTransformer(self.model_name)
            logger.info("Embedding model loaded")
        return self._model
    
    def generate_embedding(self, text: str) -> List[float]:
        """
        Generate embedding for a single text.
        
        Args:
            text: Text to embed
            
        Returns:
            Embedding vector as list of floats
        """
        embedding = self.model.encode(text, convert_to_numpy=True)
        return embedding.tolist()
    
    def generate_embeddings_batch(self, texts: List[str]) -> List[List[float]]:
        """
        Generate embeddings for multiple texts.
        
        Args:
            texts: List of texts to embed
            
        Returns:
            List of embedding vectors
        """
        embeddings = self.model.encode(texts, convert_to_numpy=True, show_progress_bar=True)
        return [emb.tolist() for emb in embeddings]
    
    def create_chunks_from_class(self, class_info) -> List[CodeChunk]:
        """
        Create code chunks from a ClassInfo object.
        
        Args:
            class_info: ClassInfo from JavaParser
            
        Returns:
            List of CodeChunk objects
        """
        chunks = []
        
        # Create chunk for the class itself
        class_content = self._format_class_for_embedding(class_info)
        chunks.append(CodeChunk(
            id=CodeChunk.create_id(class_info.file_path, "class", class_info.name),
            content=class_content,
            file_path=class_info.file_path,
            chunk_type="class",
            metadata={
                "class_name": class_info.name,
                "package": class_info.package,
                "is_entity": class_info.is_entity,
                "is_service": class_info.is_service,
                "is_repository": class_info.is_repository,
                "is_controller": class_info.is_controller or class_info.is_rest_controller,
                "table_name": class_info.table_name,
            }
        ))
        
        # Create chunks for each method
        for method in class_info.methods:
            method_content = self._format_method_for_embedding(class_info, method)
            chunks.append(CodeChunk(
                id=CodeChunk.create_id(class_info.file_path, "method", f"{class_info.name}.{method.name}"),
                content=method_content,
                file_path=class_info.file_path,
                chunk_type="method",
                metadata={
                    "class_name": class_info.name,
                    "method_name": method.name,
                    "return_type": method.return_type,
                    "has_sql": len(method.sql_queries) > 0,
                    "annotations": [a.name for a in method.annotations]
                }
            ))
        
        return chunks
    
    def _format_class_for_embedding(self, class_info) -> str:
        """Format a class for embedding."""
        parts = [
            f"Java {class_info.class_type}: {class_info.name}",
            f"Package: {class_info.package}",
        ]
        
        # Add annotations
        annotations = [a.name for a in class_info.annotations]
        if annotations:
            parts.append(f"Annotations: {', '.join(annotations)}")
        
        # Add Spring type
        spring_types = []
        if class_info.is_entity:
            spring_types.append("JPA Entity")
            if class_info.table_name:
                spring_types.append(f"Table: {class_info.table_name}")
        if class_info.is_service:
            spring_types.append("Spring Service")
        if class_info.is_repository:
            spring_types.append("Spring Repository")
        if class_info.is_controller:
            spring_types.append("Spring Controller")
        if class_info.is_rest_controller:
            spring_types.append("REST Controller")
        
        if spring_types:
            parts.append(f"Type: {', '.join(spring_types)}")
        
        # Add inheritance
        if class_info.extends:
            parts.append(f"Extends: {class_info.extends}")
        if class_info.implements:
            parts.append(f"Implements: {', '.join(class_info.implements)}")
        
        # Add fields summary
        if class_info.fields:
            field_names = [f.name for f in class_info.fields[:10]]
            parts.append(f"Fields: {', '.join(field_names)}")
        
        # Add methods summary
        if class_info.methods:
            method_names = [m.name for m in class_info.methods[:10]]
            parts.append(f"Methods: {', '.join(method_names)}")
        
        # Add relationships
        if class_info.entity_relationships:
            rels = [f"{r['type']} -> {r['target_type']}" for r in class_info.entity_relationships]
            parts.append(f"Relationships: {', '.join(rels)}")
        
        return "\n".join(parts)
    
    def _format_method_for_embedding(self, class_info, method) -> str:
        """Format a method for embedding."""
        parts = [
            f"Method: {class_info.name}.{method.name}",
            f"Return type: {method.return_type}",
        ]
        
        # Add parameters
        if method.parameters:
            params = [f"{t} {n}" for t, n in method.parameters]
            parts.append(f"Parameters: {', '.join(params)}")
        
        # Add annotations
        annotations = [a.name for a in method.annotations]
        if annotations:
            parts.append(f"Annotations: {', '.join(annotations)}")
        
        # Add SQL queries
        if method.sql_queries:
            parts.append(f"SQL Queries: {'; '.join(method.sql_queries[:3])}")
        
        # Add context about the containing class
        if class_info.is_service:
            parts.append("Context: Part of a Spring Service")
        if class_info.is_repository:
            parts.append("Context: Part of a Spring Repository (Data Access)")
        if class_info.is_controller:
            parts.append("Context: Part of a Controller (HTTP Endpoint)")
        
        return "\n".join(parts)
    
    def embed_repository(self, parsed_repo) -> List[tuple]:
        """
        Generate embeddings for an entire parsed repository.
        
        Args:
            parsed_repo: ParsedRepository from JavaParser
            
        Returns:
            List of (CodeChunk, embedding) tuples
        """
        all_chunks = []
        
        for class_info in parsed_repo.classes:
            chunks = self.create_chunks_from_class(class_info)
            all_chunks.extend(chunks)
        
        logger.info(f"Created {len(all_chunks)} code chunks")
        
        # Generate embeddings in batches
        texts = [chunk.content for chunk in all_chunks]
        embeddings = self.generate_embeddings_batch(texts)
        
        return list(zip(all_chunks, embeddings))
