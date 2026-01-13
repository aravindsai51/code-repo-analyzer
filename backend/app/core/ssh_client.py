"""
SSH client for remote log access.

Provides secure access to remote log files on Linux servers.
"""

import logging
from typing import List, Optional, Tuple

import paramiko

from app.config import get_config

logger = logging.getLogger(__name__)


class SSHClient:
    """Client for SSH operations."""
    
    def __init__(
        self,
        host: str,
        port: int = 22,
        username: str = None,
        password: str = None,
        key_filename: str = None,
        timeout: int = None
    ):
        """
        Initialize SSH client.
        
        Args:
            host: Remote host address
            port: SSH port (default: 22)
            username: SSH username
            password: SSH password (or None for key auth)
            key_filename: Path to private key file
            timeout: Connection timeout in seconds
        """
        self.host = host
        self.port = port
        self.username = username
        self.password = password
        self.key_filename = key_filename
        self.timeout = timeout or get_config().log_analysis.ssh_timeout
        
        self._client: Optional[paramiko.SSHClient] = None
    
    def connect(self):
        """Establish SSH connection."""
        if self._client is not None:
            return
        
        self._client = paramiko.SSHClient()
        self._client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        
        logger.info(f"Connecting to {self.host}:{self.port} as {self.username}")
        
        try:
            if self.key_filename:
                self._client.connect(
                    hostname=self.host,
                    port=self.port,
                    username=self.username,
                    key_filename=self.key_filename,
                    timeout=self.timeout
                )
            else:
                self._client.connect(
                    hostname=self.host,
                    port=self.port,
                    username=self.username,
                    password=self.password,
                    timeout=self.timeout
                )
            
            logger.info("SSH connection established")
            
        except paramiko.AuthenticationException:
            logger.error("SSH authentication failed")
            raise
        except Exception as e:
            logger.error(f"SSH connection failed: {e}")
            raise
    
    def disconnect(self):
        """Close SSH connection."""
        if self._client:
            self._client.close()
            self._client = None
            logger.info("SSH connection closed")
    
    def execute(self, command: str) -> Tuple[str, str, int]:
        """
        Execute a command on the remote server.
        
        Args:
            command: Command to execute
            
        Returns:
            Tuple of (stdout, stderr, exit_code)
        """
        if self._client is None:
            self.connect()
        
        logger.debug(f"Executing: {command}")
        
        stdin, stdout, stderr = self._client.exec_command(command)
        
        exit_code = stdout.channel.recv_exit_status()
        stdout_text = stdout.read().decode('utf-8', errors='replace')
        stderr_text = stderr.read().decode('utf-8', errors='replace')
        
        return stdout_text, stderr_text, exit_code
    
    def read_file(self, file_path: str) -> str:
        """
        Read a file from the remote server.
        
        Args:
            file_path: Path to the file
            
        Returns:
            File content as string
        """
        stdout, stderr, code = self.execute(f"cat {file_path}")
        
        if code != 0:
            raise FileNotFoundError(f"File not found or not readable: {file_path}\n{stderr}")
        
        return stdout
    
    def read_log_lines(
        self,
        file_path: str,
        num_lines: int = 100,
        from_end: bool = True
    ) -> str:
        """
        Read lines from a log file.
        
        Args:
            file_path: Path to the log file
            num_lines: Number of lines to read
            from_end: If True, read last N lines; if False, read first N lines
            
        Returns:
            Log content as string
        """
        if from_end:
            command = f"tail -n {num_lines} {file_path}"
        else:
            command = f"head -n {num_lines} {file_path}"
        
        stdout, stderr, code = self.execute(command)
        
        if code != 0:
            raise RuntimeError(f"Failed to read log file: {stderr}")
        
        return stdout
    
    def grep_log(
        self,
        file_path: str,
        pattern: str,
        before_lines: int = 5,
        after_lines: int = 50,
        case_insensitive: bool = True
    ) -> str:
        """
        Search for pattern in log file with context.
        
        Args:
            file_path: Path to the log file
            pattern: Search pattern
            before_lines: Number of lines before match
            after_lines: Number of lines after match
            case_insensitive: If True, search is case-insensitive
            
        Returns:
            Matching log content with context
        """
        case_flag = "-i" if case_insensitive else ""
        command = f"grep {case_flag} -B {before_lines} -A {after_lines} '{pattern}' {file_path}"
        
        stdout, stderr, code = self.execute(command)
        
        if code == 1:
            # grep returns 1 if no matches found
            return ""
        elif code != 0:
            raise RuntimeError(f"Failed to search log file: {stderr}")
        
        return stdout
    
    def search_by_timestamp(
        self,
        file_path: str,
        timestamp: str,
        context_lines: int = 50
    ) -> str:
        """
        Search for log entries around a timestamp.
        
        Args:
            file_path: Path to the log file
            timestamp: Timestamp to search for (partial match supported)
            context_lines: Number of lines of context after match
            
        Returns:
            Log content around the timestamp
        """
        return self.grep_log(
            file_path,
            timestamp,
            before_lines=10,
            after_lines=context_lines
        )
    
    def list_log_files(
        self,
        directory: str,
        pattern: str = "*.log"
    ) -> List[str]:
        """
        List log files in a directory.
        
        Args:
            directory: Directory path
            pattern: File pattern (glob)
            
        Returns:
            List of file paths
        """
        command = f"find {directory} -name '{pattern}' -type f 2>/dev/null"
        
        stdout, stderr, code = self.execute(command)
        
        if code != 0:
            return []
        
        files = [f.strip() for f in stdout.split('\n') if f.strip()]
        return files
    
    def get_log_stats(self, file_path: str) -> dict:
        """
        Get statistics about a log file.
        
        Args:
            file_path: Path to the log file
            
        Returns:
            Dict with file stats
        """
        # Get file size
        stdout, _, _ = self.execute(f"stat -c '%s' {file_path} 2>/dev/null || stat -f '%z' {file_path}")
        size = int(stdout.strip()) if stdout.strip() else 0
        
        # Get line count (approximate for large files)
        stdout, _, _ = self.execute(f"wc -l < {file_path}")
        line_count = int(stdout.strip()) if stdout.strip() else 0
        
        # Get first and last timestamps
        stdout, _, _ = self.execute(f"head -1 {file_path}")
        first_line = stdout.strip()
        
        stdout, _, _ = self.execute(f"tail -1 {file_path}")
        last_line = stdout.strip()
        
        return {
            'file_path': file_path,
            'size_bytes': size,
            'line_count': line_count,
            'first_line': first_line[:200],
            'last_line': last_line[:200]
        }
    
    def __enter__(self):
        """Context manager entry."""
        self.connect()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.disconnect()
        return False
