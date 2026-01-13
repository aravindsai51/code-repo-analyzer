"""
Configuration management for Code Repository Analyzer.

Loads configuration from YAML files with environment variable overrides.
"""

import os
from pathlib import Path
from typing import List, Optional
import yaml
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings


class GitLabConfig(BaseModel):
    """GitLab repository configuration."""
    clone_url: str = Field(..., description="HTTPS clone URL of the repository")
    branch: str = Field(default="main", description="Branch to analyze")
    username: str = Field(..., description="GitLab username")
    password: str = Field(..., description="GitLab password or access token")
    local_path: str = Field(default="repos/analyzed-repo", description="Local clone path")


class OracleConfig(BaseModel):
    """Oracle database configuration."""
    enabled: bool = Field(default=False, description="Enable Oracle connection")
    host: str = Field(default="localhost", description="Oracle host")
    port: int = Field(default=1521, description="Oracle port")
    service_name: str = Field(default="ORCL", description="Oracle service name")
    username: str = Field(default="", description="Database username")
    password: str = Field(default="", description="Database password")


class AnalysisConfig(BaseModel):
    """Code analysis configuration."""
    include_extensions: List[str] = Field(
        default=[".java", ".xml", ".yaml", ".yml", ".properties"],
        description="File extensions to analyze"
    )
    exclude_dirs: List[str] = Field(
        default=["target", "build", ".git", ".idea", "node_modules"],
        description="Directories to exclude"
    )
    max_file_size_kb: int = Field(default=500, description="Max file size in KB")


class LLMConfig(BaseModel):
    """Local LLM configuration."""
    model_name: str = Field(
        default="TheBloke/Mistral-7B-Instruct-v0.2-GGUF",
        description="Hugging Face model name"
    )
    model_file: str = Field(
        default="mistral-7b-instruct-v0.2.Q4_K_M.gguf",
        description="GGUF model filename"
    )
    context_size: int = Field(default=4096, description="Context window size")
    n_threads: int = Field(default=0, description="CPU threads (0=auto)")
    n_gpu_layers: int = Field(default=0, description="GPU layers to offload")


class VectorDBConfig(BaseModel):
    """Vector database configuration."""
    persist_directory: str = Field(default="chroma_data", description="ChromaDB data directory")
    collection_name: str = Field(default="code_embeddings", description="Collection name")


class ServerConfig(BaseModel):
    """Server configuration."""
    host: str = Field(default="127.0.0.1", description="Server host")
    port: int = Field(default=8000, description="Server port")
    reload: bool = Field(default=True, description="Auto-reload on changes")


class LogAnalysisConfig(BaseModel):
    """Log analysis configuration."""
    ssh_timeout: int = Field(default=30, description="SSH timeout in seconds")
    max_log_lines: int = Field(default=10000, description="Max log lines to fetch")
    log_pattern: str = Field(
        default="%d{yyyy-MM-dd HH:mm:ss} %-5level %logger{36} - %msg%n",
        description="Log4j pattern"
    )


class AppConfig(BaseModel):
    """Main application configuration."""
    gitlab: GitLabConfig
    oracle: OracleConfig = Field(default_factory=OracleConfig)
    analysis: AnalysisConfig = Field(default_factory=AnalysisConfig)
    llm: LLMConfig = Field(default_factory=LLMConfig)
    vector_db: VectorDBConfig = Field(default_factory=VectorDBConfig)
    server: ServerConfig = Field(default_factory=ServerConfig)
    log_analysis: LogAnalysisConfig = Field(default_factory=LogAnalysisConfig)


def get_config_path() -> Path:
    """Get the configuration file path."""
    # Check for environment variable override
    config_path = os.environ.get("CONFIG_PATH")
    if config_path:
        return Path(config_path)
    
    # Default: backend/config/repo_config.yaml
    backend_dir = Path(__file__).parent.parent
    return backend_dir / "config" / "repo_config.yaml"


def load_config() -> AppConfig:
    """Load configuration from YAML file."""
    config_path = get_config_path()
    
    if not config_path.exists():
        # Check for example config
        example_path = config_path.parent / "repo_config.example.yaml"
        if example_path.exists():
            raise FileNotFoundError(
                f"Configuration file not found: {config_path}\n"
                f"Please copy {example_path} to {config_path} and fill in your values."
            )
        raise FileNotFoundError(f"Configuration file not found: {config_path}")
    
    with open(config_path, 'r', encoding='utf-8') as f:
        config_data = yaml.safe_load(f)
    
    # Override with environment variables if present
    config_data = _apply_env_overrides(config_data)
    
    return AppConfig(**config_data)


def _apply_env_overrides(config: dict) -> dict:
    """Apply environment variable overrides to configuration."""
    # GitLab overrides
    if os.environ.get("GITLAB_URL"):
        config.setdefault("gitlab", {})["clone_url"] = os.environ["GITLAB_URL"]
    if os.environ.get("GITLAB_BRANCH"):
        config.setdefault("gitlab", {})["branch"] = os.environ["GITLAB_BRANCH"]
    if os.environ.get("GITLAB_USERNAME"):
        config.setdefault("gitlab", {})["username"] = os.environ["GITLAB_USERNAME"]
    if os.environ.get("GITLAB_PASSWORD"):
        config.setdefault("gitlab", {})["password"] = os.environ["GITLAB_PASSWORD"]
    
    # Oracle overrides
    if os.environ.get("ORACLE_HOST"):
        config.setdefault("oracle", {})["host"] = os.environ["ORACLE_HOST"]
    if os.environ.get("ORACLE_USERNAME"):
        config.setdefault("oracle", {})["username"] = os.environ["ORACLE_USERNAME"]
    if os.environ.get("ORACLE_PASSWORD"):
        config.setdefault("oracle", {})["password"] = os.environ["ORACLE_PASSWORD"]
    
    return config


# Singleton config instance
_config: Optional[AppConfig] = None


def get_config() -> AppConfig:
    """Get the application configuration (singleton)."""
    global _config
    if _config is None:
        _config = load_config()
    return _config


def reload_config() -> AppConfig:
    """Reload configuration from file."""
    global _config
    _config = load_config()
    return _config
