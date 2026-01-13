"""
Oracle database client for schema extraction.

Connects to Oracle database to:
- Extract table schemas
- Get column definitions
- Identify primary and foreign keys
- Map to JPA entities
"""

import logging
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any

from app.config import get_config

logger = logging.getLogger(__name__)


@dataclass
class ColumnInfo:
    """Information about a database column."""
    name: str
    data_type: str
    nullable: bool = True
    is_primary_key: bool = False
    is_foreign_key: bool = False
    default_value: Optional[str] = None
    comments: Optional[str] = None


@dataclass
class TableSchema:
    """Schema information for a database table."""
    name: str
    schema: str
    columns: List[ColumnInfo] = field(default_factory=list)
    primary_keys: List[str] = field(default_factory=list)
    foreign_keys: List[Dict] = field(default_factory=list)
    indexes: List[str] = field(default_factory=list)
    comments: Optional[str] = None


class OracleClient:
    """Client for Oracle database operations."""
    
    def __init__(
        self,
        host: Optional[str] = None,
        port: Optional[int] = None,
        service_name: Optional[str] = None,
        username: Optional[str] = None,
        password: Optional[str] = None
    ):
        """
        Initialize Oracle client.
        
        If parameters are not provided, loads from config.
        """
        config = get_config().oracle
        
        self.host = host or config.host
        self.port = port or config.port
        self.service_name = service_name or config.service_name
        self.username = username or config.username
        self.password = password or config.password
        self.enabled = config.enabled
        
        self._connection = None
    
    @property
    def connection(self):
        """Get or create database connection."""
        if self._connection is None:
            self._connect()
        return self._connection
    
    def _connect(self):
        """Establish connection to Oracle database."""
        if not self.enabled:
            raise RuntimeError("Oracle connection is disabled in config")
        
        try:
            import oracledb
            
            dsn = f"{self.host}:{self.port}/{self.service_name}"
            logger.info(f"Connecting to Oracle: {dsn}")
            
            self._connection = oracledb.connect(
                user=self.username,
                password=self.password,
                dsn=dsn
            )
            
            logger.info("Connected to Oracle successfully")
            
        except ImportError:
            raise ImportError(
                "oracledb package not installed. "
                "Install with: pip install oracledb"
            )
        except Exception as e:
            logger.error(f"Failed to connect to Oracle: {e}")
            raise
    
    def close(self):
        """Close the database connection."""
        if self._connection:
            self._connection.close()
            self._connection = None
            logger.info("Oracle connection closed")
    
    def get_tables(self, schema: Optional[str] = None) -> List[str]:
        """
        Get list of all tables in the schema.
        
        Args:
            schema: Schema name. If None, uses current user's schema.
            
        Returns:
            List of table names.
        """
        cursor = self.connection.cursor()
        
        if schema:
            query = """
                SELECT table_name 
                FROM all_tables 
                WHERE owner = :schema
                ORDER BY table_name
            """
            cursor.execute(query, schema=schema.upper())
        else:
            query = """
                SELECT table_name 
                FROM user_tables 
                ORDER BY table_name
            """
            cursor.execute(query)
        
        tables = [row[0] for row in cursor.fetchall()]
        cursor.close()
        
        logger.info(f"Found {len(tables)} tables")
        return tables
    
    def get_table_schema(self, table_name: str, schema: Optional[str] = None) -> TableSchema:
        """
        Get detailed schema for a table.
        
        Args:
            table_name: Name of the table
            schema: Schema name
            
        Returns:
            TableSchema with full details
        """
        cursor = self.connection.cursor()
        
        table_schema = TableSchema(
            name=table_name,
            schema=schema or self.username.upper()
        )
        
        # Get columns
        if schema:
            columns_query = """
                SELECT column_name, data_type, nullable, data_default
                FROM all_tab_columns
                WHERE owner = :schema AND table_name = :table_name
                ORDER BY column_id
            """
            cursor.execute(columns_query, schema=schema.upper(), table_name=table_name.upper())
        else:
            columns_query = """
                SELECT column_name, data_type, nullable, data_default
                FROM user_tab_columns
                WHERE table_name = :table_name
                ORDER BY column_id
            """
            cursor.execute(columns_query, table_name=table_name.upper())
        
        for row in cursor.fetchall():
            col = ColumnInfo(
                name=row[0],
                data_type=row[1],
                nullable=row[2] == 'Y',
                default_value=row[3]
            )
            table_schema.columns.append(col)
        
        # Get primary keys
        pk_query = """
            SELECT cols.column_name
            FROM user_constraints cons
            JOIN user_cons_columns cols ON cons.constraint_name = cols.constraint_name
            WHERE cons.table_name = :table_name
            AND cons.constraint_type = 'P'
            ORDER BY cols.position
        """
        cursor.execute(pk_query, table_name=table_name.upper())
        table_schema.primary_keys = [row[0] for row in cursor.fetchall()]
        
        # Mark PK columns
        for col in table_schema.columns:
            if col.name in table_schema.primary_keys:
                col.is_primary_key = True
        
        # Get foreign keys
        fk_query = """
            SELECT 
                a.column_name,
                c_pk.table_name as ref_table,
                b.column_name as ref_column
            FROM user_cons_columns a
            JOIN user_constraints c ON a.constraint_name = c.constraint_name
            JOIN user_constraints c_pk ON c.r_constraint_name = c_pk.constraint_name
            JOIN user_cons_columns b ON c_pk.constraint_name = b.constraint_name
            WHERE c.constraint_type = 'R'
            AND c.table_name = :table_name
        """
        cursor.execute(fk_query, table_name=table_name.upper())
        
        for row in cursor.fetchall():
            table_schema.foreign_keys.append({
                'column': row[0],
                'ref_table': row[1],
                'ref_column': row[2]
            })
            
            # Mark FK columns
            for col in table_schema.columns:
                if col.name == row[0]:
                    col.is_foreign_key = True
        
        # Get table comment
        comment_query = """
            SELECT comments 
            FROM user_tab_comments 
            WHERE table_name = :table_name
        """
        cursor.execute(comment_query, table_name=table_name.upper())
        row = cursor.fetchone()
        if row and row[0]:
            table_schema.comments = row[0]
        
        cursor.close()
        return table_schema
    
    def get_all_schemas(self) -> Dict[str, TableSchema]:
        """
        Get schema information for all tables.
        
        Returns:
            Dict mapping table name to TableSchema
        """
        tables = self.get_tables()
        schemas = {}
        
        for table in tables:
            try:
                schemas[table] = self.get_table_schema(table)
            except Exception as e:
                logger.warning(f"Failed to get schema for {table}: {e}")
        
        return schemas
    
    def execute_query(self, query: str, params: Optional[Dict] = None) -> List[Dict]:
        """
        Execute a SQL query and return results.
        
        Args:
            query: SQL query
            params: Query parameters
            
        Returns:
            List of result rows as dictionaries
        """
        cursor = self.connection.cursor()
        
        if params:
            cursor.execute(query, params)
        else:
            cursor.execute(query)
        
        columns = [col[0] for col in cursor.description]
        results = []
        
        for row in cursor.fetchall():
            results.append(dict(zip(columns, row)))
        
        cursor.close()
        return results
    
    def test_connection(self) -> bool:
        """Test if the database connection works."""
        try:
            cursor = self.connection.cursor()
            cursor.execute("SELECT 1 FROM DUAL")
            cursor.close()
            return True
        except Exception as e:
            logger.error(f"Connection test failed: {e}")
            return False


def extract_schema_for_entities(
    oracle_client: OracleClient,
    entity_table_map: Dict[str, str]
) -> Dict[str, TableSchema]:
    """
    Extract database schema for JPA entities.
    
    Args:
        oracle_client: Oracle client instance
        entity_table_map: Mapping of entity name to table name
        
    Returns:
        Dict mapping entity name to TableSchema
    """
    result = {}
    
    for entity, table in entity_table_map.items():
        try:
            schema = oracle_client.get_table_schema(table)
            result[entity] = schema
            logger.info(f"Extracted schema for {entity} -> {table}")
        except Exception as e:
            logger.warning(f"Failed to get schema for {entity} ({table}): {e}")
    
    return result
