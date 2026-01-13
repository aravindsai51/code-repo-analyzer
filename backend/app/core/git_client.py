"""
Git client for cloning and managing GitLab repositories.
"""

import logging
import os
from pathlib import Path
from typing import List, Optional
from urllib.parse import urlparse, urlunparse

from git import Repo, GitCommandError
from git.exc import InvalidGitRepositoryError

from app.config import GitLabConfig, get_config

logger = logging.getLogger(__name__)


class GitClient:
    """Client for Git operations on GitLab repositories."""
    
    def __init__(self, config: Optional[GitLabConfig] = None):
        """
        Initialize the Git client.
        
        Args:
            config: GitLab configuration. If None, loads from app config.
        """
        self.config = config or get_config().gitlab
        self.repo: Optional[Repo] = None
        self._base_path = Path(__file__).parent.parent.parent  # backend/
        
    @property
    def local_path(self) -> Path:
        """Get the local repository path."""
        return self._base_path / self.config.local_path
    
    def _get_authenticated_url(self) -> str:
        """
        Create an authenticated clone URL with embedded credentials.
        
        Returns:
            URL with username:password embedded for HTTPS clone.
        """
        parsed = urlparse(self.config.clone_url)
        
        # Embed credentials in URL
        netloc = f"{self.config.username}:{self.config.password}@{parsed.hostname}"
        if parsed.port:
            netloc += f":{parsed.port}"
        
        authenticated_url = urlunparse((
            parsed.scheme,
            netloc,
            parsed.path,
            parsed.params,
            parsed.query,
            parsed.fragment
        ))
        
        return authenticated_url
    
    def clone(self, force: bool = False) -> Repo:
        """
        Clone the repository to local path.
        
        Args:
            force: If True, delete existing repo and re-clone.
            
        Returns:
            The cloned repository object.
            
        Raises:
            GitCommandError: If clone fails.
        """
        local_path = self.local_path
        
        if local_path.exists():
            if force:
                logger.info(f"Force flag set, removing existing repo at {local_path}")
                import shutil
                shutil.rmtree(local_path)
            else:
                # Check if it's a valid git repo
                try:
                    self.repo = Repo(local_path)
                    logger.info(f"Repository already exists at {local_path}")
                    return self.repo
                except InvalidGitRepositoryError:
                    logger.warning(f"Invalid repo at {local_path}, removing and re-cloning")
                    import shutil
                    shutil.rmtree(local_path)
        
        # Create parent directories
        local_path.parent.mkdir(parents=True, exist_ok=True)
        
        logger.info(f"Cloning repository from {self.config.clone_url} to {local_path}")
        logger.info(f"Branch: {self.config.branch}")
        
        try:
            authenticated_url = self._get_authenticated_url()
            self.repo = Repo.clone_from(
                authenticated_url,
                local_path,
                branch=self.config.branch,
                depth=None,  # Full clone for complete history
                progress=GitProgressPrinter()
            )
            logger.info(f"Successfully cloned repository to {local_path}")
            return self.repo
            
        except GitCommandError as e:
            logger.error(f"Failed to clone repository: {e}")
            raise
    
    def pull(self) -> bool:
        """
        Pull latest changes from remote.
        
        Returns:
            True if pull was successful.
            
        Raises:
            ValueError: If repository not cloned yet.
        """
        if self.repo is None:
            if self.local_path.exists():
                self.repo = Repo(self.local_path)
            else:
                raise ValueError("Repository not cloned yet. Call clone() first.")
        
        logger.info("Pulling latest changes...")
        
        try:
            origin = self.repo.remotes.origin
            origin.pull()
            logger.info("Successfully pulled latest changes")
            return True
        except GitCommandError as e:
            logger.error(f"Failed to pull: {e}")
            raise
    
    def checkout_branch(self, branch: str) -> bool:
        """
        Checkout a different branch.
        
        Args:
            branch: Branch name to checkout.
            
        Returns:
            True if checkout was successful.
        """
        if self.repo is None:
            raise ValueError("Repository not cloned yet.")
        
        logger.info(f"Checking out branch: {branch}")
        
        try:
            self.repo.git.checkout(branch)
            logger.info(f"Successfully checked out {branch}")
            return True
        except GitCommandError as e:
            logger.error(f"Failed to checkout {branch}: {e}")
            raise
    
    def get_all_files(self, extensions: Optional[List[str]] = None) -> List[Path]:
        """
        Get all files in the repository.
        
        Args:
            extensions: Optional list of file extensions to filter (e.g., ['.java', '.xml'])
            
        Returns:
            List of file paths relative to repository root.
        """
        if not self.local_path.exists():
            raise ValueError("Repository not cloned yet.")
        
        config = get_config().analysis
        exclude_dirs = set(config.exclude_dirs)
        
        if extensions is None:
            extensions = config.include_extensions
        
        files = []
        
        for root, dirs, filenames in os.walk(self.local_path):
            # Remove excluded directories
            dirs[:] = [d for d in dirs if d not in exclude_dirs]
            
            for filename in filenames:
                file_path = Path(root) / filename
                
                # Filter by extension
                if extensions and file_path.suffix not in extensions:
                    continue
                
                # Filter by file size
                try:
                    size_kb = file_path.stat().st_size / 1024
                    if size_kb > config.max_file_size_kb:
                        logger.debug(f"Skipping large file: {file_path} ({size_kb:.1f} KB)")
                        continue
                except OSError:
                    continue
                
                files.append(file_path)
        
        logger.info(f"Found {len(files)} files matching criteria")
        return files
    
    def get_java_files(self) -> List[Path]:
        """Get all Java files in the repository."""
        return self.get_all_files(extensions=['.java'])
    
    def get_file_content(self, file_path: Path) -> str:
        """
        Read the content of a file.
        
        Args:
            file_path: Path to the file.
            
        Returns:
            File content as string.
        """
        with open(file_path, 'r', encoding='utf-8', errors='replace') as f:
            return f.read()
    
    def get_relative_path(self, file_path: Path) -> Path:
        """Get path relative to repository root."""
        return file_path.relative_to(self.local_path)


class GitProgressPrinter:
    """Progress printer for git operations."""
    
    def __call__(self, op_code, cur_count, max_count=None, message=''):
        """Print progress during git operations."""
        if max_count:
            percentage = (cur_count / max_count) * 100
            logger.debug(f"Git progress: {percentage:.1f}% - {message}")
