"""
Diagram generator for creating Mermaid diagrams from code analysis.
"""

import logging
from typing import List, Dict, Any, Optional

logger = logging.getLogger(__name__)


class DiagramGenerator:
    """Generate Mermaid diagrams from code analysis results."""
    
    def generate_flow_diagram(
        self,
        nodes: List[Dict],
        edges: List[Dict],
        title: str = "Code Flow"
    ) -> str:
        """
        Generate a flowchart diagram.
        
        Args:
            nodes: List of node dicts with 'id', 'label', 'type'
            edges: List of edge dicts with 'from', 'to', 'label'
            title: Diagram title
            
        Returns:
            Mermaid diagram code
        """
        lines = [f"flowchart TB"]
        
        # Add title as comment
        lines.append(f"    %% {title}")
        lines.append("")
        
        # Node shapes by type
        shape_map = {
            'controller': ('[/', '/]'),    # Parallelogram
            'service': ('[', ']'),          # Rectangle
            'repository': ('[(', ')]'),     # Cylinder
            'entity': ('{{', '}}'),         # Hexagon
            'table': ('([', '])'),          # Stadium
            'default': ('[', ']')
        }
        
        # Add nodes
        seen_nodes = set()
        for node in nodes:
            node_id = self._sanitize_id(node['id'])
            if node_id in seen_nodes:
                continue
            seen_nodes.add(node_id)
            
            node_type = node.get('type', 'default')
            left, right = shape_map.get(node_type, shape_map['default'])
            label = node.get('label', node['id'])
            
            lines.append(f"    {node_id}{left}{label}{right}")
        
        lines.append("")
        
        # Add edges
        for edge in edges:
            from_id = self._sanitize_id(edge['from'])
            to_id = self._sanitize_id(edge['to'])
            label = edge.get('label', '')
            
            if label:
                lines.append(f"    {from_id} -->|{label}| {to_id}")
            else:
                lines.append(f"    {from_id} --> {to_id}")
        
        # Add styles
        lines.extend([
            "",
            "    classDef controller fill:#E3F2FD,stroke:#1565C0,stroke-width:2px",
            "    classDef service fill:#E8F5E9,stroke:#2E7D32,stroke-width:2px",
            "    classDef repository fill:#FFF3E0,stroke:#EF6C00,stroke-width:2px",
            "    classDef entity fill:#F3E5F5,stroke:#7B1FA2,stroke-width:2px",
            "    classDef table fill:#FFFDE7,stroke:#F9A825,stroke-width:2px"
        ])
        
        return "\n".join(lines)
    
    def generate_er_diagram(
        self,
        entities: List[Dict],
        relationships: List[Dict]
    ) -> str:
        """
        Generate an entity-relationship diagram.
        
        Args:
            entities: List of entity dicts with 'name', 'fields'
            relationships: List of relationship dicts with 'from', 'to', 'type'
            
        Returns:
            Mermaid ER diagram code
        """
        lines = ["erDiagram"]
        
        # Add entities
        for entity in entities:
            lines.append(f"    {entity['name']} {{")
            
            for field in entity.get('fields', [])[:10]:
                field_type = field.get('type', 'string')
                field_name = field.get('name', 'unknown')
                markers = []
                
                if field.get('is_pk'):
                    markers.append('PK')
                if field.get('is_fk'):
                    markers.append('FK')
                
                marker_str = ' '.join(markers)
                lines.append(f"        {field_type} {field_name} {marker_str}".rstrip())
            
            lines.append("    }")
        
        # Add relationships
        for rel in relationships:
            rel_type = rel.get('type', 'OneToMany')
            from_entity = rel['from']
            to_entity = rel['to']
            
            if rel_type == 'OneToOne':
                lines.append(f"    {from_entity} ||--|| {to_entity} : \"\"")
            elif rel_type == 'OneToMany':
                lines.append(f"    {from_entity} ||--o{{ {to_entity} : \"\"")
            elif rel_type == 'ManyToOne':
                lines.append(f"    {from_entity} }}o--|| {to_entity} : \"\"")
            elif rel_type == 'ManyToMany':
                lines.append(f"    {from_entity} }}o--o{{ {to_entity} : \"\"")
        
        return "\n".join(lines)
    
    def generate_class_diagram(
        self,
        class_info: Dict
    ) -> str:
        """
        Generate a class diagram for a single class.
        
        Args:
            class_info: Dict with class details
            
        Returns:
            Mermaid class diagram code
        """
        lines = ["classDiagram"]
        
        class_name = class_info['name']
        lines.append(f"    class {class_name} {{")
        
        # Add stereotype
        if class_info.get('annotations'):
            ann_str = ", ".join(class_info['annotations'][:3])
            lines.append(f"        <<{ann_str}>>")
        
        # Add fields
        for field in class_info.get('fields', [])[:15]:
            visibility = "+"
            lines.append(f"        {visibility}{field['type']} {field['name']}")
        
        # Add methods
        for method in class_info.get('methods', [])[:15]:
            visibility = "+"
            params = ", ".join(method.get('parameters', [])[:3])
            lines.append(f"        {visibility}{method['name']}({params}) {method.get('return_type', 'void')}")
        
        lines.append("    }")
        
        # Add relationships
        if class_info.get('extends'):
            lines.append(f"    {class_info['extends']} <|-- {class_name}")
        
        for impl in class_info.get('implements', []):
            lines.append(f"    {impl} <|.. {class_name}")
        
        return "\n".join(lines)
    
    def generate_sequence_diagram(
        self,
        participants: List[str],
        calls: List[Dict]
    ) -> str:
        """
        Generate a sequence diagram.
        
        Args:
            participants: List of participant names
            calls: List of call dicts with 'from', 'to', 'message', 'return'
            
        Returns:
            Mermaid sequence diagram code
        """
        lines = ["sequenceDiagram"]
        
        # Add participants
        for p in participants:
            lines.append(f"    participant {self._sanitize_id(p)}")
        
        lines.append("")
        
        # Add calls
        for call in calls:
            from_p = self._sanitize_id(call['from'])
            to_p = self._sanitize_id(call['to'])
            message = call.get('message', '')
            
            if call.get('return'):
                lines.append(f"    {from_p}->>+{to_p}: {message}")
                lines.append(f"    {to_p}-->>-{from_p}: {call['return']}")
            else:
                lines.append(f"    {from_p}->>{to_p}: {message}")
        
        return "\n".join(lines)
    
    def generate_component_diagram(
        self,
        layers: Dict[str, List[str]]
    ) -> str:
        """
        Generate a component/layer diagram.
        
        Args:
            layers: Dict mapping layer name to list of component names
            
        Returns:
            Mermaid diagram code
        """
        lines = ["flowchart TB"]
        
        # Add subgraphs for each layer
        for layer_name, components in layers.items():
            lines.append(f"    subgraph {layer_name}")
            
            for comp in components[:10]:
                comp_id = self._sanitize_id(comp)
                lines.append(f"        {comp_id}[{comp}]")
            
            lines.append("    end")
            lines.append("")
        
        # Add layer connections
        layer_names = list(layers.keys())
        for i in range(len(layer_names) - 1):
            lines.append(f"    {layer_names[i]} --> {layer_names[i+1]}")
        
        return "\n".join(lines)
    
    def _sanitize_id(self, name: str) -> str:
        """Sanitize a name for use as a Mermaid node ID."""
        return name.replace('.', '_').replace('-', '_').replace(' ', '_').replace('$', '_')
