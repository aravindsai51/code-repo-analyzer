"""
Local LLM client using llama-cpp-python.

Provides:
- Model loading and management
- Text generation with RAG context
- Conversation memory
"""

import logging
import os
from pathlib import Path
from typing import List, Optional, Dict, Any

from huggingface_hub import hf_hub_download

from app.config import get_config

logger = logging.getLogger(__name__)


class LLMClient:
    """Client for local LLM inference using llama-cpp-python."""
    
    def __init__(
        self,
        model_name: Optional[str] = None,
        model_file: Optional[str] = None,
        context_size: Optional[int] = None,
        n_threads: Optional[int] = None,
        n_gpu_layers: Optional[int] = None
    ):
        """
        Initialize the LLM client.
        
        Args:
            model_name: Hugging Face model name
            model_file: GGUF model filename
            context_size: Context window size
            n_threads: Number of CPU threads
            n_gpu_layers: Number of GPU layers to offload
        """
        config = get_config().llm
        
        self.model_name = model_name or config.model_name
        self.model_file = model_file or config.model_file
        self.context_size = context_size or config.context_size
        self.n_threads = n_threads or config.n_threads
        self.n_gpu_layers = n_gpu_layers or config.n_gpu_layers
        
        self._model = None
        self._model_path = None
        
        # Set up models directory
        self.models_dir = Path(__file__).parent.parent.parent / "models"
        self.models_dir.mkdir(parents=True, exist_ok=True)
    
    @property
    def model(self):
        """Lazy load the model."""
        if self._model is None:
            self._load_model()
        return self._model
    
    def _download_model(self) -> Path:
        """Download the model from Hugging Face if not present."""
        model_path = self.models_dir / self.model_file
        
        if model_path.exists():
            logger.info(f"Model already exists at {model_path}")
            return model_path
        
        logger.info(f"Downloading model {self.model_name}/{self.model_file}...")
        logger.info("This may take a while (model is ~4GB)")
        
        try:
            downloaded_path = hf_hub_download(
                repo_id=self.model_name,
                filename=self.model_file,
                local_dir=self.models_dir,
                local_dir_use_symlinks=False
            )
            logger.info(f"Model downloaded to {downloaded_path}")
            return Path(downloaded_path)
        except Exception as e:
            logger.error(f"Failed to download model: {e}")
            raise
    
    def _load_model(self):
        """Load the LLM model."""
        try:
            from llama_cpp import Llama
        except ImportError:
            raise ImportError(
                "llama-cpp-python not installed. "
                "Install with: pip install llama-cpp-python"
            )
        
        # Download model if needed
        model_path = self._download_model()
        self._model_path = model_path
        
        logger.info(f"Loading model from {model_path}...")
        logger.info(f"Context size: {self.context_size}, Threads: {self.n_threads or 'auto'}")
        
        self._model = Llama(
            model_path=str(model_path),
            n_ctx=self.context_size,
            n_threads=self.n_threads if self.n_threads > 0 else None,
            n_gpu_layers=self.n_gpu_layers,
            verbose=False
        )
        
        logger.info("Model loaded successfully")
    
    def generate(
        self,
        prompt: str,
        max_tokens: int = 512,
        temperature: float = 0.7,
        stop: Optional[List[str]] = None
    ) -> str:
        """
        Generate text completion.
        
        Args:
            prompt: Input prompt
            max_tokens: Maximum tokens to generate
            temperature: Sampling temperature
            stop: Stop sequences
            
        Returns:
            Generated text
        """
        response = self.model(
            prompt,
            max_tokens=max_tokens,
            temperature=temperature,
            stop=stop or ["</s>", "[/INST]", "Human:", "User:"]
        )
        
        return response['choices'][0]['text'].strip()
    
    def chat(
        self,
        messages: List[Dict[str, str]],
        max_tokens: int = 512,
        temperature: float = 0.7
    ) -> str:
        """
        Generate a chat response.
        
        Args:
            messages: List of message dicts with 'role' and 'content'
            max_tokens: Maximum tokens to generate
            temperature: Sampling temperature
            
        Returns:
            Assistant's response
        """
        # Format messages for Mistral instruct format
        prompt = self._format_chat_prompt(messages)
        return self.generate(prompt, max_tokens, temperature)
    
    def _format_chat_prompt(self, messages: List[Dict[str, str]]) -> str:
        """Format messages for Mistral instruct model."""
        prompt_parts = []
        
        for msg in messages:
            role = msg['role']
            content = msg['content']
            
            if role == 'system':
                prompt_parts.append(f"<s>[INST] {content}")
            elif role == 'user':
                if prompt_parts:
                    prompt_parts.append(f" {content} [/INST]")
                else:
                    prompt_parts.append(f"<s>[INST] {content} [/INST]")
            elif role == 'assistant':
                prompt_parts.append(f" {content}</s>")
        
        return "".join(prompt_parts)
    
    def answer_with_context(
        self,
        question: str,
        context: List[str],
        max_tokens: int = 1024
    ) -> str:
        """
        Answer a question using provided code context (RAG).
        
        Args:
            question: User's question
            context: List of relevant code snippets
            max_tokens: Maximum tokens to generate
            
        Returns:
            Answer based on the context
        """
        system_prompt = """You are an expert Java developer assistant analyzing a codebase. 
Answer questions based on the provided code context. Be specific and reference actual class names, 
method names, and table names from the context. If the context doesn't contain enough information 
to fully answer the question, say so clearly."""

        context_text = "\n\n---\n\n".join(context[:5])  # Limit context size
        
        user_prompt = f"""Based on the following code context:

{context_text}

Question: {question}

Please provide a detailed answer based on the code context above."""

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ]
        
        return self.chat(messages, max_tokens=max_tokens)
    
    def explain_error(
        self,
        error_log: str,
        related_code: List[str],
        tables: List[str] = None
    ) -> str:
        """
        Explain an error based on log and related code.
        
        Args:
            error_log: Error log content
            related_code: Related code snippets
            tables: Related database tables
            
        Returns:
            Error explanation with root cause analysis
        """
        system_prompt = """You are an expert Java developer debugging an application error.
Analyze the error log and related code to:
1. Identify the root cause
2. Explain which code paths are involved
3. List any database tables that might be affected
4. Suggest potential fixes"""

        code_context = "\n\n---\n\n".join(related_code[:3])
        tables_info = f"\nRelated tables: {', '.join(tables)}" if tables else ""
        
        user_prompt = f"""Error Log:
{error_log}

Related Code:
{code_context}
{tables_info}

Please analyze this error and provide:
1. Root cause
2. Code paths involved
3. Database tables affected
4. Suggested fixes"""

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ]
        
        return self.chat(messages, max_tokens=1024)


class ConversationMemory:
    """Manages conversation history for the chat interface."""
    
    def __init__(self, max_messages: int = 10):
        """
        Initialize conversation memory.
        
        Args:
            max_messages: Maximum messages to retain
        """
        self.max_messages = max_messages
        self.messages: List[Dict[str, str]] = []
    
    def add_message(self, role: str, content: str):
        """Add a message to the conversation."""
        self.messages.append({"role": role, "content": content})
        
        # Trim to max messages (keep system message if present)
        if len(self.messages) > self.max_messages:
            if self.messages[0].get('role') == 'system':
                self.messages = [self.messages[0]] + self.messages[-(self.max_messages-1):]
            else:
                self.messages = self.messages[-self.max_messages:]
    
    def set_system_prompt(self, content: str):
        """Set or update the system prompt."""
        if self.messages and self.messages[0].get('role') == 'system':
            self.messages[0]['content'] = content
        else:
            self.messages.insert(0, {"role": "system", "content": content})
    
    def get_messages(self) -> List[Dict[str, str]]:
        """Get all messages."""
        return self.messages.copy()
    
    def clear(self):
        """Clear conversation history."""
        self.messages = []
