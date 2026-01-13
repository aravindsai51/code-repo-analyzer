"""
Tests for the Java parser module.
"""

import pytest
from app.core.java_parser import JavaParser, ClassInfo, extract_sql_from_code


# Sample Java code for testing
SAMPLE_ENTITY = '''
package com.example.demo.entity;

import javax.persistence.*;
import java.util.List;

@Entity
@Table(name = "USERS")
public class User {
    
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;
    
    @Column(name = "USERNAME")
    private String username;
    
    @Column(name = "EMAIL")
    private String email;
    
    @OneToMany(mappedBy = "user")
    private List<Order> orders;
    
    public Long getId() {
        return id;
    }
    
    public void setId(Long id) {
        this.id = id;
    }
    
    public String getUsername() {
        return username;
    }
}
'''

SAMPLE_SERVICE = '''
package com.example.demo.service;

import org.springframework.stereotype.Service;
import org.springframework.beans.factory.annotation.Autowired;

@Service
public class UserService {
    
    @Autowired
    private UserRepository userRepository;
    
    public User findById(Long id) {
        return userRepository.findById(id).orElse(null);
    }
    
    public List<User> findAll() {
        return userRepository.findAll();
    }
}
'''

SAMPLE_REPOSITORY = '''
package com.example.demo.repository;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.stereotype.Repository;

@Repository
public interface UserRepository extends JpaRepository<User, Long> {
    
    @Query("SELECT u FROM User u WHERE u.username = :username")
    User findByUsername(String username);
    
    @Query(value = "SELECT * FROM USERS WHERE EMAIL = ?1", nativeQuery = true)
    User findByEmail(String email);
}
'''

SAMPLE_CONTROLLER = '''
package com.example.demo.controller;

import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/users")
public class UserController {
    
    @GetMapping("/{id}")
    public User getUser(@PathVariable Long id) {
        return userService.findById(id);
    }
    
    @PostMapping
    public User createUser(@RequestBody User user) {
        return userService.save(user);
    }
}
'''


class TestJavaParser:
    """Tests for JavaParser class."""
    
    def test_parse_entity(self):
        """Test parsing a JPA entity."""
        parser = JavaParser()
        from pathlib import Path
        
        class_info = parser.parse_file(Path("User.java"), SAMPLE_ENTITY)
        
        assert class_info is not None
        assert class_info.name == "User"
        assert class_info.package == "com.example.demo.entity"
        assert class_info.is_entity == True
        assert class_info.table_name == "USERS"
        assert len(class_info.fields) > 0
        assert len(class_info.methods) > 0
    
    def test_parse_service(self):
        """Test parsing a Spring service."""
        parser = JavaParser()
        from pathlib import Path
        
        class_info = parser.parse_file(Path("UserService.java"), SAMPLE_SERVICE)
        
        assert class_info is not None
        assert class_info.name == "UserService"
        assert class_info.is_service == True
        assert class_info.is_entity == False
    
    def test_parse_repository(self):
        """Test parsing a Spring repository."""
        parser = JavaParser()
        from pathlib import Path
        
        class_info = parser.parse_file(Path("UserRepository.java"), SAMPLE_REPOSITORY)
        
        assert class_info is not None
        assert class_info.name == "UserRepository"
        assert class_info.is_repository == True
        assert class_info.class_type == "interface"
    
    def test_parse_controller(self):
        """Test parsing a REST controller."""
        parser = JavaParser()
        from pathlib import Path
        
        class_info = parser.parse_file(Path("UserController.java"), SAMPLE_CONTROLLER)
        
        assert class_info is not None
        assert class_info.name == "UserController"
        assert class_info.is_rest_controller == True
    
    def test_extract_entity_relationships(self):
        """Test extraction of JPA relationships."""
        parser = JavaParser()
        from pathlib import Path
        
        class_info = parser.parse_file(Path("User.java"), SAMPLE_ENTITY)
        
        assert len(class_info.entity_relationships) > 0
        rel = class_info.entity_relationships[0]
        assert rel['type'] == 'OneToMany'
        assert rel['field'] == 'orders'
    
    def test_extract_sql_from_query_annotation(self):
        """Test extraction of SQL from @Query annotations."""
        parser = JavaParser()
        from pathlib import Path
        
        class_info = parser.parse_file(Path("UserRepository.java"), SAMPLE_REPOSITORY)
        
        # Check that SQL queries were extracted
        assert len(parser.parsed_repo.sql_queries) > 0


class TestSQLExtraction:
    """Tests for SQL extraction."""
    
    def test_extract_sql_from_code(self):
        """Test extraction of raw SQL from code."""
        code = '''
        String sql = "SELECT * FROM USERS WHERE id = ?";
        String insert = "INSERT INTO ORDERS (user_id, amount) VALUES (?, ?)";
        '''
        
        queries = extract_sql_from_code(code)
        
        assert len(queries) >= 2
        assert any("SELECT" in q for q in queries)
        assert any("INSERT" in q for q in queries)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
