"""
pytest configuration and fixtures.
"""

import pytest
import sys
from pathlib import Path

# Add the backend directory to the path
backend_dir = Path(__file__).parent.parent
sys.path.insert(0, str(backend_dir))


@pytest.fixture(scope="session")
def test_config():
    """Create a test configuration."""
    import os
    os.environ["CONFIG_PATH"] = str(Path(__file__).parent / "test_config.yaml")
    
    from app.config import AppConfig, GitLabConfig
    
    return AppConfig(
        gitlab=GitLabConfig(
            clone_url="https://github.com/example/test.git",
            branch="main",
            username="test",
            password="test",
            local_path="repos/test"
        )
    )


@pytest.fixture
def sample_java_code():
    """Provide sample Java code for testing."""
    return {
        'entity': '''
package com.example.entity;

import javax.persistence.*;

@Entity
@Table(name = "USERS")
public class User {
    @Id
    private Long id;
    
    @Column(name = "NAME")
    private String name;
}
''',
        'service': '''
package com.example.service;

import org.springframework.stereotype.Service;

@Service
public class UserService {
    public User findById(Long id) {
        return null;
    }
}
''',
        'repository': '''
package com.example.repository;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.stereotype.Repository;

@Repository
public interface UserRepository extends JpaRepository<User, Long> {
}
''',
        'controller': '''
package com.example.controller;

import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/users")
public class UserController {
    @GetMapping("/{id}")
    public User getUser(@PathVariable Long id) {
        return null;
    }
}
'''
    }
