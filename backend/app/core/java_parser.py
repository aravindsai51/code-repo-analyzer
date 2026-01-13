"""
Java code parser for extracting structure, annotations, and relationships.

Uses javalang for AST parsing to extract:
- Classes, interfaces, enums
- Methods and fields
- Spring annotations (@Entity, @Service, @Repository, @Controller, etc.)
- JPA annotations (@Table, @Column, @ManyToOne, etc.)
- SQL queries from @Query annotations
"""

import logging
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

import javalang
from javalang.tree import (
    ClassDeclaration,
    InterfaceDeclaration,
    MethodDeclaration,
    FieldDeclaration,
    Annotation,
    CompilationUnit,
)

logger = logging.getLogger(__name__)


@dataclass
class AnnotationInfo:
    """Information about a Java annotation."""
    name: str
    arguments: Dict[str, str] = field(default_factory=dict)


@dataclass
class FieldInfo:
    """Information about a Java field."""
    name: str
    type: str
    annotations: List[AnnotationInfo] = field(default_factory=list)
    is_collection: bool = False
    generic_type: Optional[str] = None


@dataclass
class MethodInfo:
    """Information about a Java method."""
    name: str
    return_type: str
    parameters: List[Tuple[str, str]] = field(default_factory=list)  # (type, name)
    annotations: List[AnnotationInfo] = field(default_factory=list)
    body_summary: str = ""
    sql_queries: List[str] = field(default_factory=list)


@dataclass
class ClassInfo:
    """Information about a Java class or interface."""
    name: str
    package: str
    file_path: str
    class_type: str  # "class", "interface", "enum"
    annotations: List[AnnotationInfo] = field(default_factory=list)
    extends: Optional[str] = None
    implements: List[str] = field(default_factory=list)
    fields: List[FieldInfo] = field(default_factory=list)
    methods: List[MethodInfo] = field(default_factory=list)
    imports: List[str] = field(default_factory=list)
    
    # Spring-specific
    is_entity: bool = False
    is_service: bool = False
    is_repository: bool = False
    is_controller: bool = False
    is_rest_controller: bool = False
    is_component: bool = False
    
    # JPA-specific
    table_name: Optional[str] = None
    entity_relationships: List[Dict] = field(default_factory=list)


@dataclass
class ParsedRepository:
    """Complete parsed repository information."""
    classes: List[ClassInfo] = field(default_factory=list)
    entities: List[ClassInfo] = field(default_factory=list)
    services: List[ClassInfo] = field(default_factory=list)
    repositories: List[ClassInfo] = field(default_factory=list)
    controllers: List[ClassInfo] = field(default_factory=list)
    tables: Set[str] = field(default_factory=set)
    sql_queries: List[Dict] = field(default_factory=list)


class JavaParser:
    """Parser for Java source files."""
    
    # Spring annotations to detect
    SPRING_ANNOTATIONS = {
        'Entity': 'is_entity',
        'Table': 'is_entity',
        'Service': 'is_service',
        'Repository': 'is_repository',
        'Controller': 'is_controller',
        'RestController': 'is_rest_controller',
        'Component': 'is_component',
    }
    
    # JPA relationship annotations
    JPA_RELATIONSHIPS = {'OneToOne', 'OneToMany', 'ManyToOne', 'ManyToMany'}
    
    def __init__(self):
        self.parsed_repo = ParsedRepository()
    
    def parse_file(self, file_path: Path, content: Optional[str] = None) -> Optional[ClassInfo]:
        """
        Parse a single Java file.
        
        Args:
            file_path: Path to the Java file.
            content: Optional file content. If None, reads from file_path.
            
        Returns:
            ClassInfo object or None if parsing failed.
        """
        try:
            if content is None:
                with open(file_path, 'r', encoding='utf-8', errors='replace') as f:
                    content = f.read()
            
            tree = javalang.parse.parse(content)
            return self._extract_class_info(tree, file_path, content)
            
        except javalang.parser.JavaSyntaxError as e:
            logger.warning(f"Syntax error in {file_path}: {e}")
            return None
        except Exception as e:
            logger.error(f"Failed to parse {file_path}: {e}")
            return None
    
    def parse_repository(self, java_files: List[Path]) -> ParsedRepository:
        """
        Parse all Java files in a repository.
        
        Args:
            java_files: List of Java file paths.
            
        Returns:
            ParsedRepository with all extracted information.
        """
        self.parsed_repo = ParsedRepository()
        
        for file_path in java_files:
            class_info = self.parse_file(file_path)
            if class_info:
                self._categorize_class(class_info)
        
        logger.info(f"Parsed {len(self.parsed_repo.classes)} classes")
        logger.info(f"Found {len(self.parsed_repo.entities)} entities")
        logger.info(f"Found {len(self.parsed_repo.services)} services")
        logger.info(f"Found {len(self.parsed_repo.repositories)} repositories")
        logger.info(f"Found {len(self.parsed_repo.controllers)} controllers")
        logger.info(f"Found {len(self.parsed_repo.tables)} tables")
        
        return self.parsed_repo
    
    def _extract_class_info(
        self, 
        tree: CompilationUnit, 
        file_path: Path,
        content: str
    ) -> Optional[ClassInfo]:
        """Extract information from a parsed Java AST."""
        package = tree.package.name if tree.package else ""
        imports = [imp.path for imp in tree.imports] if tree.imports else []
        
        # Find the main class/interface declaration
        for path, node in tree.filter(ClassDeclaration):
            return self._process_class(node, package, imports, file_path, content, "class")
        
        for path, node in tree.filter(InterfaceDeclaration):
            return self._process_class(node, package, imports, file_path, content, "interface")
        
        return None
    
    def _process_class(
        self,
        node,
        package: str,
        imports: List[str],
        file_path: Path,
        content: str,
        class_type: str
    ) -> ClassInfo:
        """Process a class or interface declaration."""
        class_info = ClassInfo(
            name=node.name,
            package=package,
            file_path=str(file_path),
            class_type=class_type,
            imports=imports
        )
        
        # Extract inheritance
        if hasattr(node, 'extends') and node.extends:
            if isinstance(node.extends, list):
                class_info.implements = [e.name for e in node.extends]
            else:
                class_info.extends = node.extends.name
        
        if hasattr(node, 'implements') and node.implements:
            class_info.implements = [i.name for i in node.implements]
        
        # Extract annotations
        if node.annotations:
            for ann in node.annotations:
                ann_info = self._extract_annotation(ann)
                class_info.annotations.append(ann_info)
                
                # Check for Spring annotations
                if ann_info.name in self.SPRING_ANNOTATIONS:
                    setattr(class_info, self.SPRING_ANNOTATIONS[ann_info.name], True)
                
                # Extract table name from @Table annotation
                if ann_info.name == 'Table' and 'name' in ann_info.arguments:
                    class_info.table_name = ann_info.arguments['name'].strip('"\'')
                    self.parsed_repo.tables.add(class_info.table_name)
        
        # If @Entity but no @Table, use class name as table
        if class_info.is_entity and not class_info.table_name:
            class_info.table_name = self._camel_to_snake(node.name).upper()
            self.parsed_repo.tables.add(class_info.table_name)
        
        # Extract fields
        if hasattr(node, 'body') and node.body:
            for member in node.body:
                if isinstance(member, FieldDeclaration):
                    field_info = self._extract_field(member)
                    if field_info:
                        class_info.fields.append(field_info)
                        
                        # Check for JPA relationships
                        for ann in field_info.annotations:
                            if ann.name in self.JPA_RELATIONSHIPS:
                                class_info.entity_relationships.append({
                                    'type': ann.name,
                                    'field': field_info.name,
                                    'target_type': field_info.generic_type or field_info.type
                                })
                
                elif isinstance(member, MethodDeclaration):
                    method_info = self._extract_method(member, content)
                    if method_info:
                        class_info.methods.append(method_info)
        
        return class_info
    
    def _extract_annotation(self, ann: Annotation) -> AnnotationInfo:
        """Extract annotation information."""
        ann_info = AnnotationInfo(name=ann.name)
        
        if ann.element:
            if isinstance(ann.element, list):
                for elem in ann.element:
                    if hasattr(elem, 'name') and hasattr(elem, 'value'):
                        ann_info.arguments[elem.name] = str(elem.value)
            else:
                ann_info.arguments['value'] = str(ann.element)
        
        return ann_info
    
    def _extract_field(self, field_decl: FieldDeclaration) -> Optional[FieldInfo]:
        """Extract field information."""
        if not field_decl.declarators:
            return None
        
        declarator = field_decl.declarators[0]
        field_type = field_decl.type.name if hasattr(field_decl.type, 'name') else str(field_decl.type)
        
        field_info = FieldInfo(
            name=declarator.name,
            type=field_type
        )
        
        # Check if it's a collection type
        if hasattr(field_decl.type, 'arguments') and field_decl.type.arguments:
            field_info.is_collection = field_type in ('List', 'Set', 'Collection')
            if field_decl.type.arguments:
                field_info.generic_type = field_decl.type.arguments[0].type.name
        
        # Extract annotations
        if field_decl.annotations:
            for ann in field_decl.annotations:
                field_info.annotations.append(self._extract_annotation(ann))
        
        return field_info
    
    def _extract_method(self, method: MethodDeclaration, content: str) -> Optional[MethodInfo]:
        """Extract method information."""
        return_type = method.return_type.name if method.return_type else "void"
        
        method_info = MethodInfo(
            name=method.name,
            return_type=return_type
        )
        
        # Extract parameters
        if method.parameters:
            for param in method.parameters:
                param_type = param.type.name if hasattr(param.type, 'name') else str(param.type)
                method_info.parameters.append((param_type, param.name))
        
        # Extract annotations
        if method.annotations:
            for ann in method.annotations:
                ann_info = self._extract_annotation(ann)
                method_info.annotations.append(ann_info)
                
                # Extract SQL from @Query annotation
                if ann_info.name == 'Query' and 'value' in ann_info.arguments:
                    sql = ann_info.arguments['value']
                    method_info.sql_queries.append(sql)
                    self.parsed_repo.sql_queries.append({
                        'method': method.name,
                        'sql': sql
                    })
        
        return method_info
    
    def _categorize_class(self, class_info: ClassInfo):
        """Categorize a class and add to appropriate lists."""
        self.parsed_repo.classes.append(class_info)
        
        if class_info.is_entity:
            self.parsed_repo.entities.append(class_info)
        if class_info.is_service:
            self.parsed_repo.services.append(class_info)
        if class_info.is_repository:
            self.parsed_repo.repositories.append(class_info)
        if class_info.is_controller or class_info.is_rest_controller:
            self.parsed_repo.controllers.append(class_info)
    
    @staticmethod
    def _camel_to_snake(name: str) -> str:
        """Convert CamelCase to snake_case."""
        s1 = re.sub('(.)([A-Z][a-z]+)', r'\1_\2', name)
        return re.sub('([a-z0-9])([A-Z])', r'\1_\2', s1).lower()


def extract_sql_from_code(content: str) -> List[str]:
    """
    Extract raw SQL queries from Java code.
    
    Looks for:
    - Strings containing SELECT, INSERT, UPDATE, DELETE
    - Native queries in annotations
    - JDBC template queries
    """
    sql_patterns = [
        r'"([^"]*(?:SELECT|INSERT|UPDATE|DELETE)[^"]*)"',
        r'"""([^"]*(?:SELECT|INSERT|UPDATE|DELETE)[^"]*)"""',
        r"'([^']*(?:SELECT|INSERT|UPDATE|DELETE)[^']*)'",
    ]
    
    queries = []
    content_upper = content.upper()
    
    for pattern in sql_patterns:
        matches = re.findall(pattern, content, re.IGNORECASE | re.DOTALL)
        for match in matches:
            # Clean up the query
            query = ' '.join(match.split())
            if len(query) > 10:  # Filter out short matches
                queries.append(query)
    
    return queries
