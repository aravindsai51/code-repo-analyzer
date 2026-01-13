"""
Vector store using ChromaDB for code embeddings storage and retrieval.

Provides:
- Persistent storage of code embeddings
- Semantic similarity search
- Metadata filtering
"""

import logging
from pathlib import Path
from typing import Dict, List, Optional, Any

import chromadb
from chromadb.config import Settings

from app.config import get_config

logger = logging.getLogger(__name__)


class VectorStore:
    """Vector database using ChromaDB for code embeddings."""
    
    def __init__(
        self,
        persist_directory: Optional[str] = None,
        collection_name: Optional[str] = None
    ):
        """
        Initialize the vector store.
        
        Args:
            persist_directory: Directory to store ChromaDB data
            collection_name: Name of the collection to use
        """
        config = get_config().vector_db
        
        self.persist_directory = persist_directory or config.persist_directory
        self.collection_name = collection_name or config.collection_name
        
        # Create persist directory if needed
        persist_path = Path(__file__).parent.parent.parent / self.persist_directory
        persist_path.mkdir(parents=True, exist_ok=True)
        
        # Initialize ChromaDB client with persistence
        self.client = chromadb.PersistentClient(
            path=str(persist_path),
            settings=Settings(
                anonymized_telemetry=False,
                allow_reset=True
            )
        )
        
        self._collection = None
        logger.info(f"ChromaDB initialized at {persist_path}")
    
    @property
    def collection(self):
        """Get or create the collection."""
        if self._collection is None:
            self._collection = self.client.get_or_create_collection(
                name=self.collection_name,
                metadata={"hnsw:space": "cosine"}  # Use cosine similarity
            )
        return self._collection
    
    def add_embeddings(
        self,
        ids: List[str],
        embeddings: List[List[float]],
        documents: List[str],
        metadatas: Optional[List[Dict]] = None
    ) -> None:
        """
        Add embeddings to the vector store.
        
        Args:
            ids: Unique identifiers for each embedding
            embeddings: List of embedding vectors
            documents: Original text documents
            metadatas: Optional metadata for each document
        """
        if not ids:
            logger.warning("No embeddings to add")
            return
        
        logger.info(f"Adding {len(ids)} embeddings to collection '{self.collection_name}'")
        
        # ChromaDB has a batch limit, process in chunks
        batch_size = 5000
        for i in range(0, len(ids), batch_size):
            batch_ids = ids[i:i + batch_size]
            batch_embeddings = embeddings[i:i + batch_size]
            batch_documents = documents[i:i + batch_size]
            batch_metadatas = metadatas[i:i + batch_size] if metadatas else None
            
            self.collection.upsert(
                ids=batch_ids,
                embeddings=batch_embeddings,
                documents=batch_documents,
                metadatas=batch_metadatas
            )
        
        logger.info(f"Successfully added {len(ids)} embeddings")
    
    def search(
        self,
        query_embedding: List[float],
        n_results: int = 10,
        filter_metadata: Optional[Dict] = None
    ) -> Dict[str, Any]:
        """
        Search for similar embeddings.
        
        Args:
            query_embedding: Query embedding vector
            n_results: Number of results to return
            filter_metadata: Optional metadata filter
            
        Returns:
            Dict with ids, documents, metadatas, and distances
        """
        results = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=n_results,
            where=filter_metadata
        )
        
        return {
            'ids': results['ids'][0] if results['ids'] else [],
            'documents': results['documents'][0] if results['documents'] else [],
            'metadatas': results['metadatas'][0] if results['metadatas'] else [],
            'distances': results['distances'][0] if results['distances'] else []
        }
    
    def search_by_text(
        self,
        query_text: str,
        embeddings_generator,
        n_results: int = 10,
        filter_metadata: Optional[Dict] = None
    ) -> Dict[str, Any]:
        """
        Search using text query (generates embedding automatically).
        
        Args:
            query_text: Text query
            embeddings_generator: EmbeddingsGenerator instance
            n_results: Number of results to return
            filter_metadata: Optional metadata filter
            
        Returns:
            Search results
        """
        query_embedding = embeddings_generator.generate_embedding(query_text)
        return self.search(query_embedding, n_results, filter_metadata)
    
    def get_by_id(self, id: str) -> Optional[Dict]:
        """Get a single document by ID."""
        result = self.collection.get(ids=[id])
        
        if result['ids']:
            return {
                'id': result['ids'][0],
                'document': result['documents'][0] if result['documents'] else None,
                'metadata': result['metadatas'][0] if result['metadatas'] else None
            }
        return None
    
    def delete_by_id(self, ids: List[str]) -> None:
        """Delete documents by IDs."""
        self.collection.delete(ids=ids)
        logger.info(f"Deleted {len(ids)} documents")
    
    def delete_collection(self) -> None:
        """Delete the entire collection."""
        self.client.delete_collection(self.collection_name)
        self._collection = None
        logger.info(f"Deleted collection '{self.collection_name}'")
    
    def get_count(self) -> int:
        """Get the number of documents in the collection."""
        return self.collection.count()
    
    def search_entities(
        self,
        query_embedding: List[float],
        n_results: int = 5
    ) -> Dict[str, Any]:
        """Search only entity classes."""
        return self.search(
            query_embedding,
            n_results,
            filter_metadata={"is_entity": True}
        )
    
    def search_services(
        self,
        query_embedding: List[float],
        n_results: int = 5
    ) -> Dict[str, Any]:
        """Search only service classes."""
        return self.search(
            query_embedding,
            n_results,
            filter_metadata={"is_service": True}
        )
    
    def search_repositories(
        self,
        query_embedding: List[float],
        n_results: int = 5
    ) -> Dict[str, Any]:
        """Search only repository classes."""
        return self.search(
            query_embedding,
            n_results,
            filter_metadata={"is_repository": True}
        )
    
    def search_controllers(
        self,
        query_embedding: List[float],
        n_results: int = 5
    ) -> Dict[str, Any]:
        """Search only controller classes."""
        return self.search(
            query_embedding,
            n_results,
            filter_metadata={"is_controller": True}
        )


def store_parsed_repository(parsed_repo, embeddings_generator, vector_store: VectorStore) -> int:
    """
    Store a parsed repository in the vector store.
    
    Args:
        parsed_repo: ParsedRepository from JavaParser
        embeddings_generator: EmbeddingsGenerator instance
        vector_store: VectorStore instance
        
    Returns:
        Number of chunks stored
    """
    from app.core.embeddings import EmbeddingsGenerator
    
    # Generate all embeddings
    chunk_embeddings = embeddings_generator.embed_repository(parsed_repo)
    
    if not chunk_embeddings:
        logger.warning("No embeddings generated")
        return 0
    
    # Prepare for storage
    ids = []
    embeddings = []
    documents = []
    metadatas = []
    
    for chunk, embedding in chunk_embeddings:
        ids.append(chunk.id)
        embeddings.append(embedding)
        documents.append(chunk.content)
        
        # Clean metadata for ChromaDB (only supports str, int, float, bool)
        clean_metadata = {}
        for key, value in chunk.metadata.items():
            if value is None:
                clean_metadata[key] = ""
            elif isinstance(value, (list, tuple)):
                clean_metadata[key] = ", ".join(str(v) for v in value)
            else:
                clean_metadata[key] = value
        
        clean_metadata['file_path'] = chunk.file_path
        clean_metadata['chunk_type'] = chunk.chunk_type
        metadatas.append(clean_metadata)
    
    # Store in vector database
    vector_store.add_embeddings(ids, embeddings, documents, metadatas)
    
    return len(ids)
