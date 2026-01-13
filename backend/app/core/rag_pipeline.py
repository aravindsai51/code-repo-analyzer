"""
RAG (Retrieval Augmented Generation) pipeline for code Q&A.

Combines:
- Vector store search for relevant code
- LLM for natural language responses
- Context management
"""

import logging
from typing import List, Optional, Dict, Any

from app.core.embeddings import EmbeddingsGenerator
from app.core.vector_store import VectorStore
from app.core.llm_client import LLMClient, ConversationMemory

logger = logging.getLogger(__name__)


class RAGPipeline:
    """RAG pipeline for code-aware question answering."""
    
    def __init__(
        self,
        vector_store: Optional[VectorStore] = None,
        embeddings_generator: Optional[EmbeddingsGenerator] = None,
        llm_client: Optional[LLMClient] = None
    ):
        """
        Initialize the RAG pipeline.
        
        Args:
            vector_store: Vector store for code search
            embeddings_generator: Embeddings generator
            llm_client: LLM client for responses
        """
        self.vector_store = vector_store or VectorStore()
        self.embeddings = embeddings_generator or EmbeddingsGenerator()
        self.llm = llm_client or LLMClient()
        self.memory = ConversationMemory()
        
        # Set default system prompt
        self.memory.set_system_prompt(
            """You are an expert Java developer assistant. You have access to a codebase and can 
answer questions about it. Always be specific and reference actual class names, method names, 
and database tables when relevant. If you're not sure about something, say so."""
        )
    
    def ask(
        self,
        question: str,
        n_results: int = 5,
        filter_type: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Ask a question about the codebase.
        
        Args:
            question: User's question
            n_results: Number of code chunks to retrieve
            filter_type: Optional filter for code type ('entity', 'service', 'repository', 'controller')
            
        Returns:
            Dict with answer and relevant sources
        """
        logger.info(f"Processing question: {question[:100]}...")
        
        # Build metadata filter
        filter_metadata = None
        if filter_type:
            filter_map = {
                'entity': {'is_entity': True},
                'service': {'is_service': True},
                'repository': {'is_repository': True},
                'controller': {'is_controller': True}
            }
            filter_metadata = filter_map.get(filter_type)
        
        # Search for relevant code
        search_results = self.vector_store.search_by_text(
            question,
            self.embeddings,
            n_results=n_results,
            filter_metadata=filter_metadata
        )
        
        # Extract context from search results
        context = search_results['documents']
        sources = []
        
        for i, (doc, metadata) in enumerate(zip(
            search_results['documents'],
            search_results['metadatas']
        )):
            sources.append({
                'content': doc,
                'file_path': metadata.get('file_path', ''),
                'class_name': metadata.get('class_name', ''),
                'chunk_type': metadata.get('chunk_type', ''),
                'relevance_rank': i + 1
            })
        
        # Add to conversation memory
        self.memory.add_message("user", question)
        
        # Generate answer with context
        if context:
            answer = self.llm.answer_with_context(question, context)
        else:
            answer = "I couldn't find relevant code in the repository to answer your question. " \
                     "Please make sure the repository has been analyzed."
        
        self.memory.add_message("assistant", answer)
        
        return {
            'answer': answer,
            'sources': sources,
            'query': question
        }
    
    def ask_about_flow(
        self,
        question: str,
        include_tables: bool = True
    ) -> Dict[str, Any]:
        """
        Ask about code flow and get a structured response with diagram data.
        
        Args:
            question: Question about code flow
            include_tables: Include database tables in the flow
            
        Returns:
            Dict with answer, flow data, and sources
        """
        # Search across different component types
        all_results = []
        
        for component_type in ['controller', 'service', 'repository', 'entity']:
            results = self.vector_store.search_by_text(
                question,
                self.embeddings,
                n_results=3,
                filter_metadata={f'is_{component_type}': True} if component_type != 'entity' 
                                else {'is_entity': True}
            )
            for doc, metadata in zip(results['documents'], results['metadatas']):
                all_results.append({
                    'content': doc,
                    'metadata': metadata,
                    'type': component_type
                })
        
        # Build flow information
        flow_nodes = []
        flow_edges = []
        tables_involved = set()
        
        for result in all_results:
            metadata = result['metadata']
            node = {
                'id': metadata.get('class_name', 'Unknown'),
                'type': result['type'],
                'label': metadata.get('class_name', 'Unknown')
            }
            flow_nodes.append(node)
            
            # Track tables
            if metadata.get('table_name'):
                tables_involved.add(metadata['table_name'])
        
        # Generate LLM explanation
        context = [r['content'] for r in all_results]
        
        flow_prompt = question + "\n\nPlease also describe the data flow between components."
        if tables_involved:
            flow_prompt += f"\n\nDatabase tables involved: {', '.join(tables_involved)}"
        
        answer = self.llm.answer_with_context(flow_prompt, context)
        
        return {
            'answer': answer,
            'flow': {
                'nodes': flow_nodes,
                'edges': flow_edges,
                'tables': list(tables_involved)
            },
            'sources': all_results
        }
    
    def analyze_error(
        self,
        error_log: str,
        context_lines: int = 50
    ) -> Dict[str, Any]:
        """
        Analyze an error log and find related code.
        
        Args:
            error_log: Error log content
            context_lines: Number of context lines around error
            
        Returns:
            Dict with analysis, related code, and affected tables
        """
        # Extract key information from error log
        error_info = self._parse_error_log(error_log)
        
        # Search for related code based on error content
        search_query = f"error exception {error_info.get('exception_type', '')} {error_info.get('class_name', '')}"
        
        search_results = self.vector_store.search_by_text(
            search_query,
            self.embeddings,
            n_results=5
        )
        
        related_code = search_results['documents']
        related_tables = set()
        
        for metadata in search_results['metadatas']:
            if metadata.get('table_name'):
                related_tables.add(metadata['table_name'])
        
        # Generate analysis
        analysis = self.llm.explain_error(
            error_log,
            related_code,
            list(related_tables)
        )
        
        return {
            'analysis': analysis,
            'error_info': error_info,
            'related_code': [
                {
                    'content': doc,
                    'metadata': meta
                }
                for doc, meta in zip(
                    search_results['documents'],
                    search_results['metadatas']
                )
            ],
            'affected_tables': list(related_tables)
        }
    
    def _parse_error_log(self, error_log: str) -> Dict[str, str]:
        """Extract key information from error log."""
        import re
        
        info = {}
        
        # Extract exception type
        exception_match = re.search(r'(\w+Exception|\w+Error):', error_log)
        if exception_match:
            info['exception_type'] = exception_match.group(1)
        
        # Extract class name from stack trace
        class_match = re.search(r'at\s+([\w.]+)\.([\w]+)\(([\w.]+):(\d+)\)', error_log)
        if class_match:
            info['package'] = class_match.group(1)
            info['method'] = class_match.group(2)
            info['file'] = class_match.group(3)
            info['line'] = class_match.group(4)
            # Extract class name from package
            parts = class_match.group(1).split('.')
            if parts:
                info['class_name'] = parts[-1]
        
        # Extract message
        message_match = re.search(r'(?:Exception|Error):\s*(.+?)(?:\n|$)', error_log)
        if message_match:
            info['message'] = message_match.group(1).strip()
        
        return info
    
    def clear_conversation(self):
        """Clear conversation memory."""
        self.memory.clear()
