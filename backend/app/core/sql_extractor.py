"""
SQL extractor for identifying database tables and relationships from Java code.

Extracts tables from:
- JPA @Table annotations
- @Query annotations
- Native SQL in code
- MyBatis mappers
- Flyway/Liquibase migrations
"""

import logging
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

import xml.etree.ElementTree as ET

logger = logging.getLogger(__name__)


@dataclass
class TableInfo:
    """Information about a database table."""
    name: str
    entity_class: Optional[str] = None
    columns: List[str] = field(default_factory=list)
    primary_key: Optional[str] = None
    foreign_keys: List[Dict] = field(default_factory=list)
    source: str = "unknown"  # "entity", "sql", "migration", "mybatis"


@dataclass
class QueryInfo:
    """Information about a SQL query."""
    query: str
    query_type: str  # SELECT, INSERT, UPDATE, DELETE
    tables: List[str] = field(default_factory=list)
    source_file: Optional[str] = None
    source_method: Optional[str] = None


@dataclass  
class DatabaseSchema:
    """Extracted database schema information."""
    tables: Dict[str, TableInfo] = field(default_factory=dict)
    queries: List[QueryInfo] = field(default_factory=list)
    table_relationships: List[Dict] = field(default_factory=list)


class SQLExtractor:
    """Extract SQL and database schema from Java code."""
    
    # SQL keywords for query type detection
    QUERY_TYPES = ['SELECT', 'INSERT', 'UPDATE', 'DELETE', 'CREATE', 'ALTER', 'DROP']
    
    # Patterns for table extraction
    TABLE_PATTERNS = [
        # FROM clause
        r'\bFROM\s+([a-zA-Z_][a-zA-Z0-9_]*)',
        # JOIN clause  
        r'\bJOIN\s+([a-zA-Z_][a-zA-Z0-9_]*)',
        # INSERT INTO
        r'\bINSERT\s+INTO\s+([a-zA-Z_][a-zA-Z0-9_]*)',
        # UPDATE
        r'\bUPDATE\s+([a-zA-Z_][a-zA-Z0-9_]*)',
        # DELETE FROM
        r'\bDELETE\s+FROM\s+([a-zA-Z_][a-zA-Z0-9_]*)',
    ]
    
    def __init__(self):
        self.schema = DatabaseSchema()
    
    def extract_from_parsed_repo(self, parsed_repo) -> DatabaseSchema:
        """
        Extract database schema from a parsed repository.
        
        Args:
            parsed_repo: ParsedRepository from JavaParser
            
        Returns:
            DatabaseSchema with extracted information
        """
        self.schema = DatabaseSchema()
        
        # Extract from entities
        for entity in parsed_repo.entities:
            self._extract_from_entity(entity)
        
        # Extract from SQL queries
        for query_info in parsed_repo.sql_queries:
            self._process_sql_query(query_info['sql'], query_info.get('method'))
        
        # Build relationships from entity mappings
        for entity in parsed_repo.entities:
            for rel in entity.entity_relationships:
                self.schema.table_relationships.append({
                    'from_table': entity.table_name,
                    'to_entity': rel['target_type'],
                    'relationship': rel['type'],
                    'field': rel['field']
                })
        
        logger.info(f"Extracted {len(self.schema.tables)} tables")
        logger.info(f"Extracted {len(self.schema.queries)} queries")
        
        return self.schema
    
    def _extract_from_entity(self, entity):
        """Extract table info from a JPA entity."""
        table_name = entity.table_name
        if not table_name:
            return
        
        table_info = TableInfo(
            name=table_name,
            entity_class=f"{entity.package}.{entity.name}",
            source="entity"
        )
        
        # Extract columns from fields
        for field_info in entity.fields:
            column_name = None
            is_pk = False
            
            for ann in field_info.annotations:
                if ann.name == 'Column' and 'name' in ann.arguments:
                    column_name = ann.arguments['name'].strip('"\'')
                elif ann.name == 'Id':
                    is_pk = True
                elif ann.name == 'JoinColumn' and 'name' in ann.arguments:
                    column_name = ann.arguments['name'].strip('"\'')
                    table_info.foreign_keys.append({
                        'column': column_name,
                        'target_field': field_info.name,
                        'target_type': field_info.type
                    })
            
            if column_name is None:
                # Default: convert camelCase to SNAKE_CASE
                column_name = self._camel_to_snake(field_info.name).upper()
            
            table_info.columns.append(column_name)
            
            if is_pk:
                table_info.primary_key = column_name
        
        self.schema.tables[table_name] = table_info
    
    def _process_sql_query(self, sql: str, method: Optional[str] = None):
        """Process a SQL query to extract table information."""
        # Clean up the query
        sql_clean = ' '.join(sql.split())
        
        # Determine query type
        query_type = "UNKNOWN"
        sql_upper = sql_clean.upper()
        for qt in self.QUERY_TYPES:
            if qt in sql_upper:
                query_type = qt
                break
        
        # Extract table names
        tables = self._extract_tables_from_sql(sql_clean)
        
        query_info = QueryInfo(
            query=sql_clean,
            query_type=query_type,
            tables=list(tables),
            source_method=method
        )
        self.schema.queries.append(query_info)
        
        # Add discovered tables to schema
        for table in tables:
            if table not in self.schema.tables:
                self.schema.tables[table] = TableInfo(
                    name=table,
                    source="sql"
                )
    
    def _extract_tables_from_sql(self, sql: str) -> Set[str]:
        """Extract table names from a SQL query."""
        tables = set()
        
        for pattern in self.TABLE_PATTERNS:
            matches = re.findall(pattern, sql, re.IGNORECASE)
            for match in matches:
                # Filter out SQL keywords and common aliases
                if match.upper() not in ('SELECT', 'WHERE', 'AND', 'OR', 'AS', 'ON', 'SET'):
                    tables.add(match.upper())
        
        return tables
    
    def extract_from_mybatis(self, mapper_files: List[Path]) -> Dict[str, List[QueryInfo]]:
        """
        Extract SQL from MyBatis mapper XML files.
        
        Args:
            mapper_files: List of paths to mapper XML files
            
        Returns:
            Dict mapping mapper name to list of queries
        """
        mappers = {}
        
        for file_path in mapper_files:
            try:
                tree = ET.parse(file_path)
                root = tree.getroot()
                
                mapper_name = file_path.stem
                mappers[mapper_name] = []
                
                # Find all SQL statements
                for tag in ['select', 'insert', 'update', 'delete']:
                    for elem in root.findall(f'.//{tag}'):
                        sql = elem.text or ""
                        sql = ' '.join(sql.split())
                        
                        if sql:
                            tables = self._extract_tables_from_sql(sql)
                            query_info = QueryInfo(
                                query=sql,
                                query_type=tag.upper(),
                                tables=list(tables),
                                source_file=str(file_path)
                            )
                            mappers[mapper_name].append(query_info)
                            self.schema.queries.append(query_info)
                            
            except ET.ParseError as e:
                logger.warning(f"Failed to parse MyBatis mapper {file_path}: {e}")
            except Exception as e:
                logger.error(f"Error processing {file_path}: {e}")
        
        return mappers
    
    def extract_from_flyway(self, migration_files: List[Path]) -> List[QueryInfo]:
        """
        Extract SQL from Flyway migration files.
        
        Args:
            migration_files: List of paths to migration SQL files
            
        Returns:
            List of extracted queries
        """
        queries = []
        
        for file_path in migration_files:
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()
                
                # Split by semicolons to get individual statements
                statements = content.split(';')
                
                for stmt in statements:
                    stmt = stmt.strip()
                    if not stmt or stmt.startswith('--'):
                        continue
                    
                    # Determine query type
                    query_type = "UNKNOWN"
                    stmt_upper = stmt.upper()
                    for qt in self.QUERY_TYPES:
                        if stmt_upper.startswith(qt):
                            query_type = qt
                            break
                    
                    tables = self._extract_tables_from_sql(stmt)
                    
                    query_info = QueryInfo(
                        query=stmt,
                        query_type=query_type,
                        tables=list(tables),
                        source_file=str(file_path)
                    )
                    queries.append(query_info)
                    
                    # Handle CREATE TABLE specially
                    if query_type == 'CREATE':
                        match = re.search(r'CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?([a-zA-Z_][a-zA-Z0-9_]*)', stmt, re.IGNORECASE)
                        if match:
                            table_name = match.group(1).upper()
                            if table_name not in self.schema.tables:
                                self.schema.tables[table_name] = TableInfo(
                                    name=table_name,
                                    source="migration"
                                )
                            # Try to extract columns
                            self._extract_columns_from_create(stmt, table_name)
                            
            except Exception as e:
                logger.error(f"Error processing migration {file_path}: {e}")
        
        return queries
    
    def _extract_columns_from_create(self, create_stmt: str, table_name: str):
        """Extract column definitions from CREATE TABLE statement."""
        # Find the column definitions between parentheses
        match = re.search(r'\((.*)\)', create_stmt, re.DOTALL)
        if not match:
            return
        
        columns_str = match.group(1)
        
        # Split by commas (simplified - doesn't handle all cases)
        for line in columns_str.split(','):
            line = line.strip()
            if not line:
                continue
            
            # Skip constraints
            if line.upper().startswith(('PRIMARY', 'FOREIGN', 'UNIQUE', 'CHECK', 'CONSTRAINT')):
                continue
            
            # Extract column name (first word)
            parts = line.split()
            if parts:
                column_name = parts[0].upper()
                if table_name in self.schema.tables:
                    self.schema.tables[table_name].columns.append(column_name)
    
    @staticmethod
    def _camel_to_snake(name: str) -> str:
        """Convert camelCase to snake_case."""
        s1 = re.sub('(.)([A-Z][a-z]+)', r'\1_\2', name)
        return re.sub('([a-z0-9])([A-Z])', r'\1_\2', s1).lower()


def find_sql_files(repo_path: Path) -> Dict[str, List[Path]]:
    """
    Find SQL-related files in a repository.
    
    Returns:
        Dict with keys 'mybatis', 'flyway', 'liquibase' containing file lists
    """
    result = {
        'mybatis': [],
        'flyway': [],
        'liquibase': []
    }
    
    for root, dirs, files in os.walk(repo_path):
        # Skip excluded directories
        dirs[:] = [d for d in dirs if d not in ('target', 'build', '.git', 'node_modules')]
        
        for filename in files:
            file_path = Path(root) / filename
            
            # MyBatis mappers
            if filename.endswith('Mapper.xml') or 'mybatis' in str(root).lower():
                if filename.endswith('.xml'):
                    result['mybatis'].append(file_path)
            
            # Flyway migrations
            if 'flyway' in str(root).lower() or 'migration' in str(root).lower():
                if filename.endswith('.sql'):
                    result['flyway'].append(file_path)
            
            # Liquibase
            if 'liquibase' in str(root).lower():
                result['liquibase'].append(file_path)
    
    return result


# Fix: Import os at the top level for find_sql_files
import os
