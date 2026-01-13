"""
Diagram generation API routes.
"""

import logging
from typing import List, Optional

from fastapi import APIRouter, HTTPException

from app.api.routes.analysis import _parsed_repo, _database_schema

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/diagrams", tags=["Diagrams"])


@router.get("/entity-relationship")
async def get_entity_relationship_diagram():
    """
    Generate an entity-relationship diagram for all JPA entities.
    
    Returns Mermaid diagram code.
    """
    if _parsed_repo is None:
        raise HTTPException(status_code=404, detail="Repository not analyzed yet")
    
    mermaid_lines = ["erDiagram"]
    
    # Map entity class names to table names
    entity_tables = {}
    for entity in _parsed_repo.entities:
        if entity.table_name:
            entity_tables[entity.name] = entity.table_name
    
    # Add entities and their fields
    for entity in _parsed_repo.entities:
        table_name = entity.table_name or entity.name
        
        # Add entity with fields
        mermaid_lines.append(f"    {table_name} {{")
        
        for field in entity.fields[:10]:  # Limit fields
            field_type = _simplify_type(field.type)
            pk_marker = "PK" if any(a.name == 'Id' for a in field.annotations) else ""
            fk_marker = "FK" if any(a.name in ('ManyToOne', 'OneToOne', 'JoinColumn') for a in field.annotations) else ""
            marker = pk_marker or fk_marker
            mermaid_lines.append(f"        {field_type} {field.name} {marker}".rstrip())
        
        mermaid_lines.append("    }")
    
    # Add relationships
    for entity in _parsed_repo.entities:
        table_name = entity.table_name or entity.name
        
        for rel in entity.entity_relationships:
            target = rel['target_type']
            target_table = entity_tables.get(target, target)
            rel_type = rel['type']
            
            if rel_type == 'OneToOne':
                mermaid_lines.append(f"    {table_name} ||--|| {target_table} : \"{rel['field']}\"")
            elif rel_type == 'OneToMany':
                mermaid_lines.append(f"    {table_name} ||--o{{ {target_table} : \"{rel['field']}\"")
            elif rel_type == 'ManyToOne':
                mermaid_lines.append(f"    {table_name} }}o--|| {target_table} : \"{rel['field']}\"")
            elif rel_type == 'ManyToMany':
                mermaid_lines.append(f"    {table_name} }}o--o{{ {target_table} : \"{rel['field']}\"")
    
    return {
        "diagram_type": "entity-relationship",
        "mermaid_code": "\n".join(mermaid_lines),
        "entities": [e.name for e in _parsed_repo.entities],
        "relationships": [
            {
                "from": e.name,
                "to": r['target_type'],
                "type": r['type']
            }
            for e in _parsed_repo.entities
            for r in e.entity_relationships
        ]
    }


@router.get("/component-diagram")
async def get_component_diagram():
    """
    Generate a component diagram showing controllers, services, and repositories.
    
    Returns Mermaid diagram code.
    """
    if _parsed_repo is None:
        raise HTTPException(status_code=404, detail="Repository not analyzed yet")
    
    mermaid_lines = ["flowchart TB"]
    
    # Add subgraphs for each layer
    mermaid_lines.append("    subgraph Controllers")
    for ctrl in _parsed_repo.controllers[:10]:  # Limit for readability
        ctrl_id = _sanitize_id(ctrl.name)
        mermaid_lines.append(f"        {ctrl_id}[/{ctrl.name}/]")
    mermaid_lines.append("    end")
    
    mermaid_lines.append("    subgraph Services")
    for svc in _parsed_repo.services[:10]:
        svc_id = _sanitize_id(svc.name)
        mermaid_lines.append(f"        {svc_id}[{svc.name}]")
    mermaid_lines.append("    end")
    
    mermaid_lines.append("    subgraph Repositories")
    for repo in _parsed_repo.repositories[:10]:
        repo_id = _sanitize_id(repo.name)
        mermaid_lines.append(f"        {repo_id}[{repo.name}]")
    mermaid_lines.append("    end")
    
    mermaid_lines.append("    subgraph Database")
    for table in list(_parsed_repo.tables)[:10]:
        table_id = _sanitize_id(f"db_{table}")
        mermaid_lines.append(f"        {table_id}[({table})]")
    mermaid_lines.append("    end")
    
    # Add layer connections (simplified)
    mermaid_lines.append("")
    mermaid_lines.append("    Controllers --> Services")
    mermaid_lines.append("    Services --> Repositories")
    mermaid_lines.append("    Repositories --> Database")
    
    # Add styles
    mermaid_lines.extend([
        "",
        "    style Controllers fill:#E3F2FD,stroke:#1565C0",
        "    style Services fill:#E8F5E9,stroke:#2E7D32",
        "    style Repositories fill:#FFF3E0,stroke:#EF6C00",
        "    style Database fill:#FCE4EC,stroke:#C2185B"
    ])
    
    return {
        "diagram_type": "component",
        "mermaid_code": "\n".join(mermaid_lines),
        "components": {
            "controllers": [c.name for c in _parsed_repo.controllers],
            "services": [s.name for s in _parsed_repo.services],
            "repositories": [r.name for r in _parsed_repo.repositories],
            "tables": list(_parsed_repo.tables)
        }
    }


@router.get("/class-diagram/{class_name}")
async def get_class_diagram(class_name: str):
    """
    Generate a class diagram for a specific class.
    
    Shows the class with its fields, methods, and relationships.
    """
    if _parsed_repo is None:
        raise HTTPException(status_code=404, detail="Repository not analyzed yet")
    
    # Find the class
    target_class = None
    for cls in _parsed_repo.classes:
        if cls.name == class_name:
            target_class = cls
            break
    
    if target_class is None:
        raise HTTPException(status_code=404, detail=f"Class '{class_name}' not found")
    
    mermaid_lines = ["classDiagram"]
    
    # Add the main class
    mermaid_lines.append(f"    class {class_name} {{")
    
    # Add annotations as stereotype
    if target_class.annotations:
        ann_str = ", ".join(a.name for a in target_class.annotations[:3])
        mermaid_lines.append(f"        <<{ann_str}>>")
    
    # Add fields
    for field in target_class.fields[:15]:
        visibility = "+"  # Public by default
        mermaid_lines.append(f"        {visibility}{field.type} {field.name}")
    
    # Add methods
    for method in target_class.methods[:15]:
        visibility = "+"
        params = ", ".join(f"{t} {n}" for t, n in method.parameters[:3])
        mermaid_lines.append(f"        {visibility}{method.name}({params}) {method.return_type}")
    
    mermaid_lines.append("    }")
    
    # Add inheritance
    if target_class.extends:
        mermaid_lines.append(f"    {target_class.extends} <|-- {class_name}")
    
    for impl in target_class.implements:
        mermaid_lines.append(f"    {impl} <|.. {class_name}")
    
    # Add relationships from entity mappings
    for rel in target_class.entity_relationships:
        target = rel['target_type']
        rel_type = rel['type']
        
        if rel_type == 'OneToOne':
            mermaid_lines.append(f"    {class_name} \"1\" --> \"1\" {target}")
        elif rel_type == 'OneToMany':
            mermaid_lines.append(f"    {class_name} \"1\" --> \"*\" {target}")
        elif rel_type == 'ManyToOne':
            mermaid_lines.append(f"    {class_name} \"*\" --> \"1\" {target}")
        elif rel_type == 'ManyToMany':
            mermaid_lines.append(f"    {class_name} \"*\" --> \"*\" {target}")
    
    return {
        "diagram_type": "class",
        "class_name": class_name,
        "mermaid_code": "\n".join(mermaid_lines),
        "class_info": {
            "name": target_class.name,
            "package": target_class.package,
            "type": target_class.class_type,
            "field_count": len(target_class.fields),
            "method_count": len(target_class.methods),
            "relationships": target_class.entity_relationships
        }
    }


@router.get("/sequence/{endpoint}")
async def get_sequence_diagram(endpoint: str):
    """
    Generate a sequence diagram for an API endpoint flow.
    
    Shows the call flow from controller through service to repository.
    """
    if _parsed_repo is None:
        raise HTTPException(status_code=404, detail="Repository not analyzed yet")
    
    # Find methods matching the endpoint
    matching_methods = []
    
    for ctrl in _parsed_repo.controllers:
        for method in ctrl.methods:
            # Check if method has endpoint annotations
            for ann in method.annotations:
                if ann.name in ('GetMapping', 'PostMapping', 'PutMapping', 'DeleteMapping', 'RequestMapping'):
                    path = ann.arguments.get('value', '')
                    if endpoint.lower() in path.lower() or endpoint.lower() in method.name.lower():
                        matching_methods.append({
                            'controller': ctrl.name,
                            'method': method.name,
                            'http_method': ann.name.replace('Mapping', '').upper(),
                            'path': path
                        })
    
    if not matching_methods:
        # Return a generic template
        mermaid_lines = [
            "sequenceDiagram",
            "    participant Client",
            "    participant Controller",
            "    participant Service",
            "    participant Repository",
            "    participant Database",
            "",
            "    Client->>Controller: HTTP Request",
            "    Controller->>Service: Process Request",
            "    Service->>Repository: Data Operation",
            "    Repository->>Database: SQL Query",
            "    Database-->>Repository: Result",
            "    Repository-->>Service: Entity",
            "    Service-->>Controller: Response DTO",
            "    Controller-->>Client: HTTP Response"
        ]
    else:
        match = matching_methods[0]
        mermaid_lines = [
            "sequenceDiagram",
            "    participant Client",
            f"    participant {match['controller']}",
            "    participant Service",
            "    participant Repository",
            "    participant Database",
            "",
            f"    Client->>{match['controller']}: {match['http_method']} {match['path']}",
            f"    {match['controller']}->>Service: {match['method']}()",
            "    Service->>Repository: findBy...()",
            "    Repository->>Database: SELECT ...",
            "    Database-->>Repository: ResultSet",
            "    Repository-->>Service: Entity",
            f"    Service-->>{match['controller']}: Response",
            f"    {match['controller']}-->>Client: HTTP 200"
        ]
    
    return {
        "diagram_type": "sequence",
        "endpoint": endpoint,
        "mermaid_code": "\n".join(mermaid_lines),
        "matching_methods": matching_methods
    }


def _sanitize_id(name: str) -> str:
    """Sanitize a name for use as a Mermaid node ID."""
    return name.replace('.', '_').replace('-', '_').replace(' ', '_')


def _simplify_type(type_name: str) -> str:
    """Simplify a Java type name for display."""
    # Remove package names
    if '.' in type_name:
        type_name = type_name.split('.')[-1]
    return type_name
