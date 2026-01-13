"""
Tests for the Git client module.
"""

import pytest
import tempfile
import shutil
from pathlib import Path
from unittest.mock import Mock, patch

from app.core.git_client import GitClient
from app.config import GitLabConfig


class TestGitClient:
    """Tests for GitClient class."""
    
    @pytest.fixture
    def mock_config(self):
        """Create a mock GitLab config."""
        return GitLabConfig(
            clone_url="https://github.com/spring-projects/spring-petclinic.git",
            branch="main",
            username="test",
            password="test",
            local_path="repos/test-repo"
        )
    
    def test_authenticated_url_generation(self, mock_config):
        """Test that authenticated URL is generated correctly."""
        client = GitClient(mock_config)
        url = client._get_authenticated_url()
        
        assert "test:test@" in url
        assert "github.com" in url
    
    def test_local_path(self, mock_config):
        """Test local path property."""
        client = GitClient(mock_config)
        
        assert "repos/test-repo" in str(client.local_path)
    
    @pytest.mark.skip(reason="Requires network access")
    def test_clone_public_repo(self):
        """Test cloning a public repository."""
        config = GitLabConfig(
            clone_url="https://github.com/spring-projects/spring-petclinic.git",
            branch="main",
            username="",
            password="",
            local_path="repos/petclinic-test"
        )
        
        client = GitClient(config)
        
        try:
            repo = client.clone()
            assert repo is not None
            assert client.local_path.exists()
            
            # Check that Java files exist
            java_files = client.get_java_files()
            assert len(java_files) > 0
            
        finally:
            # Cleanup
            if client.local_path.exists():
                shutil.rmtree(client.local_path)
    
    def test_get_all_files_with_extension_filter(self, mock_config):
        """Test file filtering by extension."""
        client = GitClient(mock_config)
        
        # Create a temporary directory structure
        with tempfile.TemporaryDirectory() as tmpdir:
            tmppath = Path(tmpdir)
            
            # Create test files
            (tmppath / "Test.java").write_text("public class Test {}")
            (tmppath / "config.xml").write_text("<config/>")
            (tmppath / "readme.txt").write_text("readme")
            
            # Mock the local_path
            client._base_path = tmppath.parent
            client.config.local_path = tmppath.name
            
            # Test with extension filter
            java_files = client.get_all_files(extensions=[".java"])
            assert len(java_files) == 1
            assert java_files[0].suffix == ".java"
            
            xml_files = client.get_all_files(extensions=[".xml"])
            assert len(xml_files) == 1


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
