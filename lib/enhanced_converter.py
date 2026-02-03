"""
Enhanced Creo to DEXPI Converter
Combines PDF vector graphics and text with XML electrical data into DEXPI format
"""

import os
import sys
import json
import xml.etree.ElementTree as ET
from datetime import datetime
import uuid
from pathlib import Path

# Import the PDF extractor
from .pdf_extractor import PDFVectorExtractor

# Import the DEXPI RDF generator
from .dexpi_rdf_generator import DEXPIRDFGenerator

try:
    from lxml import etree
    LXML_AVAILABLE = True
except ImportError:
    LXML_AVAILABLE = False
    print("Warning: lxml not available, XML output will be limited")

class EnhancedCreoToDEXPIConverter:
    """Enhanced converter that combines PDF vector graphics/text with XML data"""
    
    def __init__(self, pdf_file, xml_file, output_dir, full_conversion=False):
        self.pdf_file = pdf_file
        self.xml_file = xml_file
        self.output_dir = output_dir
        self.full_conversion = full_conversion  # Flag for complete vector conversion

        # Ensure output directory exists
        os.makedirs(output_dir, exist_ok=True)

        # Initialize data containers
        self.components = []
        self.connections = []
        self.parameters = {}
        self.pdf_data = None
        self.visual_elements = []

        # Check if PDF file exists
        self.pdf_available = os.path.exists(pdf_file) if pdf_file else False
        self.coordinate_mapping = {}
        
        # Ensure output directory exists
        os.makedirs(output_dir, exist_ok=True)
    
    def extract_pdf_data(self):
        """Extract vector graphics and text from PDF"""
        if not self.pdf_available:
            print("PDF file not available, skipping PDF data extraction")
            return False
        
        try:
            print("Extracting vector graphics and text from PDF...")
            extractor = PDFVectorExtractor(
                self.pdf_file,
                os.path.join(self.output_dir, "svg_pages"),
                full_conversion=self.full_conversion
            )

            if extractor.extract_pdf_data():
                self.pdf_data = extractor.extracted_data
                extractor.save_extracted_data()

                # Convert to SVG for visual representation
                extractor.convert_to_svg()

                # Process PDF data for DEXPI integration
                self.process_pdf_for_dexpi()
                return True
            else:
                print("Failed to extract PDF data")
                return False
                
        except Exception as e:
            print(f"Error extracting PDF data: {e}")
            return False
    
    def process_pdf_for_dexpi(self):
        """Process PDF data for integration with DEXPI format"""
        if not self.pdf_data:
            return
        
        print("Processing PDF data for DEXPI integration...")
        
        # Process text elements
        for text_elem in self.pdf_data['text_elements']:
            visual_element = {
                'id': str(uuid.uuid4()),
                'type': 'text',
                'page': text_elem['page'],
                'content': text_elem['text'],
                'coordinates': {
                    'x': float(text_elem['bbox'][0]),
                    'y': float(text_elem['bbox'][1]),
                    'width': float(text_elem['bbox'][2] - text_elem['bbox'][0]),
                    'height': float(text_elem['bbox'][3] - text_elem['bbox'][1])
                },
                'style': {
                    'font': text_elem['font'],
                    'size': float(text_elem['size']),
                    'color': int(text_elem['color'])
                }
            }
            self.visual_elements.append(visual_element)
        
        # Process vector elements
        for vector_elem in self.pdf_data['vector_elements']:
            rect = vector_elem['rect']
            visual_element = {
                'id': str(uuid.uuid4()),
                'type': 'vector',
                'page': vector_elem['page'],
                'geometry': {
                    'type': vector_elem['type'],
                    'items': vector_elem['items'],
                    'rect': rect
                },
                'style': {
                    'fill': vector_elem.get('fill'),
                    'stroke': vector_elem.get('stroke'),
                    'width': float(vector_elem.get('width', 0))
                }
            }
            self.visual_elements.append(visual_element)
        
        print(f"Processed {len(self.visual_elements)} visual elements from PDF")
    
    def parse_creo_xml(self):
        """Parse Creo XML file to extract components and connections"""
        if not os.path.exists(self.xml_file):
            print(f"XML file {self.xml_file} not found")
            return False
        
        try:
            print(f"Parsing XML file: {self.xml_file}")
            tree = ET.parse(self.xml_file)
            root = tree.getroot()
            
            # Extract header information
            self.extract_header_info(root)
            
            # Extract components
            self.extract_components(root)
            
            # Extract connections
            self.extract_connections(root)
            
            print(f"Extracted {len(self.components)} components and {len(self.connections)} connections")
            return True
            
        except Exception as e:
            print(f"Error parsing XML: {e}")
            return False
    
    def extract_header_info(self, root):
        """Extract header information from XML"""
        # Extract various header parameters
        for elem in root.iter():
            if elem.tag in ['DRAWING_NAME', 'DRAWING_NUMBER', 'REVISION', 'DATE', 'AUTHOR']:
                self.parameters[elem.tag.lower()] = elem.text or ""
            
            # Extract attributes that might contain metadata
            for attr_name, attr_value in elem.attrib.items():
                if attr_name.upper() in ['NAME', 'VALUE', 'DESCRIPTION']:
                    param_key = f"{elem.tag}_{attr_name}".lower()
                    self.parameters[param_key] = attr_value
    
    def extract_components(self, root):
        """Extract electrical components from XML"""
        component_id = 1
        
        # Look for various component types
        component_tags = [
            'TERMINAL_BLOCK', 'CONNECTOR', 'COMPONENT', 'DEVICE', 
            'SYMBOL', 'PART', 'ELEMENT', 'ITEM'
        ]
        
        for tag in component_tags:
            for elem in root.iter(tag):
                component = self.create_component_from_element(elem, component_id)
                if component:
                    self.components.append(component)
                    component_id += 1
        
        # Also look for elements with specific attributes
        for elem in root.iter():
            if self.is_component_element(elem):
                component = self.create_component_from_element(elem, component_id)
                if component and not self.is_duplicate_component(component):
                    self.components.append(component)
                    component_id += 1
    
    def create_component_from_element(self, elem, component_id):
        """Create a component dictionary from XML element"""
        try:
            # Extract basic information
            ref_des = (elem.attrib.get('REFDES') or 
                      elem.attrib.get('RefDes') or 
                      elem.attrib.get('ref_des') or 
                      elem.attrib.get('name') or 
                      f"COMP_{component_id}")
            
            component_type = (elem.attrib.get('TYPE') or 
                            elem.attrib.get('Type') or 
                            elem.attrib.get('type') or 
                            elem.tag)
            
            # Try to find coordinates from PDF data
            coordinates = self.find_component_coordinates(ref_des, elem)
            
            # Extract ports/pins
            ports = self.extract_component_ports(elem)
            
            # Extract additional properties
            properties = {}
            for attr_name, attr_value in elem.attrib.items():
                if attr_name not in ['REFDES', 'RefDes', 'ref_des', 'TYPE', 'Type', 'type']:
                    properties[attr_name] = attr_value
            
            # Look for child elements with additional properties
            for child in elem:
                if child.text and child.text.strip():
                    properties[child.tag] = child.text.strip()
            
            component = {
                'id': f"COMP_{component_id}",
                'ref_des': ref_des,
                'type': component_type,
                'ports': ports,
                'properties': properties,
                'coordinates': coordinates,
                'visual_elements': self.find_related_visual_elements(ref_des, coordinates)
            }
            
            return component
            
        except Exception as e:
            print(f"Error creating component from element {elem.tag}: {e}")
            return None
    
    def find_component_coordinates(self, ref_des, elem):
        """Find component coordinates from PDF data or XML attributes"""
        coordinates = {'x': 0, 'y': 0, 'page': 1}
        
        # First try to get from XML attributes
        x = elem.attrib.get('X') or elem.attrib.get('x') or elem.attrib.get('POS_X')
        y = elem.attrib.get('Y') or elem.attrib.get('y') or elem.attrib.get('POS_Y')
        
        if x and y:
            try:
                coordinates['x'] = float(x)
                coordinates['y'] = float(y)
            except ValueError:
                pass
        
        # Try to find in PDF text data
        if self.pdf_data and ref_des:
            for text_elem in self.pdf_data['text_elements']:
                if ref_des in text_elem['text']:
                    coordinates = {
                        'x': text_elem['bbox'][0],
                        'y': text_elem['bbox'][1],
                        'page': text_elem['page']
                    }
                    break
        
        return coordinates
    
    def find_related_visual_elements(self, ref_des, coordinates):
        """Find visual elements related to a component"""
        related_elements = []
        
        if not self.pdf_data or not coordinates:
            return related_elements
        
        # Look for visual elements near the component coordinates
        tolerance = 50  # pixels
        x, y = coordinates['x'], coordinates['y']
        page = coordinates.get('page', 1)
        
        for visual_elem in self.visual_elements:
            if visual_elem['page'] != page:
                continue
            
            if visual_elem['type'] == 'text':
                elem_x = visual_elem['coordinates']['x']
                elem_y = visual_elem['coordinates']['y']
                
                if (abs(elem_x - x) <= tolerance and abs(elem_y - y) <= tolerance):
                    related_elements.append(visual_elem['id'])
            
            elif visual_elem['type'] == 'vector':
                rect = visual_elem['geometry']['rect']
                # Handle both dict and list formats for rect
                if isinstance(rect, dict):
                    rect_x0, rect_y0 = rect.get('x0', 0), rect.get('y0', 0)
                    rect_x1, rect_y1 = rect.get('x1', 0), rect.get('y1', 0)
                else:
                    rect_x0, rect_y0, rect_x1, rect_y1 = rect[0], rect[1], rect[2], rect[3]

                if (rect_x0 <= x <= rect_x1 and rect_y0 <= y <= rect_y1):
                    related_elements.append(visual_elem['id'])

        return related_elements
    
    def extract_component_ports(self, elem):
        """Extract ports/pins from component element"""
        ports = []
        port_id = 1
        
        # Look for port-related child elements
        port_tags = ['PORT', 'PIN', 'TERMINAL', 'CONNECTION_POINT']
        
        for tag in port_tags:
            for port_elem in elem.iter(tag):
                port = {
                    'id': f"PORT_{port_id}",
                    'name': port_elem.attrib.get('NAME') or port_elem.attrib.get('name') or f"Port_{port_id}",
                    'type': port_elem.attrib.get('TYPE') or port_elem.attrib.get('type') or 'ELECTRICAL',
                    'direction': port_elem.attrib.get('DIRECTION') or 'BIDIRECTIONAL'
                }
                ports.append(port)
                port_id += 1
        
        # If no explicit ports found, create default ports based on component type
        if not ports:
            component_type = elem.attrib.get('TYPE', '').upper()
            if 'TERMINAL' in component_type:
                ports = [
                    {'id': 'PORT_1', 'name': 'Terminal_1', 'type': 'ELECTRICAL', 'direction': 'BIDIRECTIONAL'},
                    {'id': 'PORT_2', 'name': 'Terminal_2', 'type': 'ELECTRICAL', 'direction': 'BIDIRECTIONAL'}
                ]
            elif 'CONNECTOR' in component_type:
                # Create multiple ports for connectors
                for i in range(1, 5):  # Assume up to 4 pins
                    ports.append({
                        'id': f'PORT_{i}',
                        'name': f'Pin_{i}',
                        'type': 'ELECTRICAL',
                        'direction': 'BIDIRECTIONAL'
                    })
        
        return ports
    
    def is_component_element(self, elem):
        """Check if an element represents a component"""
        # Check for component-like attributes
        component_attrs = ['REFDES', 'RefDes', 'ref_des', 'TYPE', 'Type', 'type']
        return any(attr in elem.attrib for attr in component_attrs)
    
    def is_duplicate_component(self, new_component):
        """Check if component is already in the list"""
        for existing in self.components:
            if existing['ref_des'] == new_component['ref_des']:
                return True
        return False
    
    def extract_connections(self, root):
        """Extract electrical connections from XML"""
        connection_id = 1
        
        # Look for various connection types
        connection_tags = [
            'WIRE', 'CONNECTION', 'NET', 'SIGNAL', 'CABLE', 'HARNESS'
        ]
        
        for tag in connection_tags:
            for elem in root.iter(tag):
                connection = self.create_connection_from_element(elem, connection_id)
                if connection:
                    self.connections.append(connection)
                    connection_id += 1
        
        # Look for elements that might represent connections
        for elem in root.iter():
            if self.is_connection_element(elem):
                connection = self.create_connection_from_element(elem, connection_id)
                if connection and not self.is_duplicate_connection(connection):
                    self.connections.append(connection)
                    connection_id += 1
    
    def create_connection_from_element(self, elem, connection_id):
        """Create a connection dictionary from XML element"""
        try:
            # Extract connection information
            name = (elem.attrib.get('NAME') or 
                   elem.attrib.get('name') or 
                   elem.attrib.get('NET_NAME') or 
                   f"CONN_{connection_id}")
            
            connection_type = (elem.attrib.get('TYPE') or 
                             elem.attrib.get('type') or 
                             elem.tag)
            
            # Extract connected components/nodes
            nodes = self.extract_connection_nodes(elem)
            
            # Find visual representation in PDF
            visual_path = self.find_connection_visual_path(name, nodes)
            
            # Extract additional properties
            properties = {}
            for attr_name, attr_value in elem.attrib.items():
                if attr_name not in ['NAME', 'name', 'TYPE', 'type', 'NET_NAME']:
                    properties[attr_name] = attr_value
            
            connection = {
                'id': f"CONN_{connection_id}",
                'name': name,
                'type': connection_type,
                'nodes': nodes,
                'properties': properties,
                'visual_path': visual_path
            }
            
            return connection
            
        except Exception as e:
            print(f"Error creating connection from element {elem.tag}: {e}")
            return None
    
    def extract_connection_nodes(self, elem):
        """Extract connection nodes (endpoints) from connection element"""
        nodes = []
        
        # Look for node-related child elements
        node_tags = ['NODE', 'ENDPOINT', 'FROM', 'TO', 'START', 'END']
        
        for tag in node_tags:
            for node_elem in elem.iter(tag):
                node = {
                    'component_ref': node_elem.attrib.get('COMPONENT') or node_elem.attrib.get('component'),
                    'port_ref': node_elem.attrib.get('PORT') or node_elem.attrib.get('port'),
                    'coordinates': {
                        'x': float(node_elem.attrib.get('X', 0)),
                        'y': float(node_elem.attrib.get('Y', 0))
                    }
                }
                nodes.append(node)
        
        # If no explicit nodes, try to infer from attributes
        if not nodes:
            from_comp = elem.attrib.get('FROM_COMPONENT') or elem.attrib.get('from')
            to_comp = elem.attrib.get('TO_COMPONENT') or elem.attrib.get('to')
            
            if from_comp:
                nodes.append({
                    'component_ref': from_comp,
                    'port_ref': elem.attrib.get('FROM_PORT'),
                    'coordinates': {'x': 0, 'y': 0}
                })
            
            if to_comp:
                nodes.append({
                    'component_ref': to_comp,
                    'port_ref': elem.attrib.get('TO_PORT'),
                    'coordinates': {'x': 0, 'y': 0}
                })
        
        return nodes
    
    def find_connection_visual_path(self, connection_name, nodes):
        """Find visual path representation of connection in PDF"""
        if not self.pdf_data:
            return None
        
        # Look for vector elements that might represent this connection
        # This is a simplified approach - in practice, you'd need more sophisticated
        # geometric analysis to match connections to visual paths
        
        connection_paths = []
        
        for visual_elem in self.visual_elements:
            if visual_elem['type'] == 'vector':
                # Check if this vector element could be part of the connection
                # This would require more sophisticated geometric analysis
                connection_paths.append(visual_elem['id'])
        
        return connection_paths[:5]  # Limit to first 5 potential paths
    
    def is_connection_element(self, elem):
        """Check if an element represents a connection"""
        connection_attrs = ['NET_NAME', 'FROM_COMPONENT', 'TO_COMPONENT', 'WIRE_NAME']
        return any(attr in elem.attrib for attr in connection_attrs)
    
    def is_duplicate_connection(self, new_connection):
        """Check if connection is already in the list"""
        for existing in self.connections:
            if existing['name'] == new_connection['name']:
                return True
        return False
    
    def create_enhanced_dexpi_format(self):
        """Create enhanced DEXPI format with PDF visual data"""
        print("Creating enhanced DEXPI format with visual data...")
        
        # Get statistics
        component_stats = self.get_component_type_stats()
        connection_stats = self.get_connection_type_stats()
        
        dexpi_data = {
            "metadata": {
                "format": "DEXPI-like Enhanced",
                "version": "1.0",
                "created": datetime.now().isoformat(),
                "source_files": {
                    "pdf": self.pdf_file if self.pdf_available else None,
                    "xml": self.xml_file
                },
                "converter": "Enhanced Creo to DEXPI Converter",
                "description": "Enhanced electrical schematic data with vector graphics and text from PDF"
            },
            "document_info": {
                "drawing_name": self.parameters.get('drawing_name', 'Unknown'),
                "drawing_number": self.parameters.get('drawing_number', 'Unknown'),
                "revision": self.parameters.get('revision', 'Unknown'),
                "date": self.parameters.get('date', 'Unknown'),
                "author": self.parameters.get('author', 'Unknown'),
                "parameters": self.parameters
            },
            "visual_representation": {
                "pdf_available": self.pdf_available,
                "pages": self.pdf_data['pages'] if self.pdf_data else [],
                "visual_elements": self.visual_elements,
                "svg_files": [f"page_{i+1}.svg" for i in range(len(self.pdf_data['pages']))] if self.pdf_data else []
            },
            "electrical_components": {
                "count": len(self.components),
                "components": self.components
            },
            "electrical_connections": {
                "count": len(self.connections),
                "connections": self.connections
            },
            "statistics": {
                "total_components": len(self.components),
                "total_connections": len(self.connections),
                "total_visual_elements": len(self.visual_elements),
                "component_types": component_stats,
                "connection_types": connection_stats,
                "pages_processed": len(self.pdf_data['pages']) if self.pdf_data else 0
            }
        }
        
        # Save to JSON file
        output_file = os.path.join(self.output_dir, "enhanced_electrical_schematic_dexpi.json")
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(dexpi_data, f, indent=2, ensure_ascii=False)
        
        print(f"Enhanced DEXPI JSON saved to: {output_file}")
        
        # Create XML version if lxml is available
        if LXML_AVAILABLE:
            self.create_enhanced_dexpi_xml(dexpi_data)

        # Create proper DEXPI RDF/XML format
        print("Creating DEXPI RDF/XML format conforming to ISO 15926...")
        dexpi_rdf_generator = DEXPIRDFGenerator()
        dexpi_rdf_file = os.path.join(self.output_dir, "electrical_schematic_dexpi.rdf")

        if dexpi_rdf_generator.create_dexpi_rdf(dexpi_data, dexpi_rdf_file):
            print(f"DEXPI RDF/XML saved to: {dexpi_rdf_file}")
        else:
            print("Warning: Could not generate DEXPI RDF/XML format")

        return dexpi_data

    def get_component_type_stats(self):
        """Get statistics on component types"""
        stats = {}
        for component in self.components:
            comp_type = component['type']
            stats[comp_type] = stats.get(comp_type, 0) + 1
        return stats
    
    def get_connection_type_stats(self):
        """Get statistics on connection types"""
        stats = {}
        for connection in self.connections:
            conn_type = connection['type']
            stats[conn_type] = stats.get(conn_type, 0) + 1
        return stats
    
    def create_enhanced_dexpi_xml(self, dexpi_data):
        """Create enhanced DEXPI XML format"""
        print("Creating enhanced DEXPI XML format...")
        
        # Create root element
        root = etree.Element("EnhancedDEXPIDocument")
        
        # Add metadata
        metadata = etree.SubElement(root, "Metadata")
        for key, value in dexpi_data["metadata"].items():
            if isinstance(value, dict):
                sub_elem = etree.SubElement(metadata, key.title().replace('_', ''))
                for sub_key, sub_value in value.items():
                    etree.SubElement(sub_elem, sub_key.title().replace('_', '')).text = str(sub_value) if sub_value else ""
            else:
                etree.SubElement(metadata, key.title().replace('_', '')).text = str(value) if value else ""
        
        # Add document info
        doc_info = etree.SubElement(root, "DocumentInfo")
        for key, value in dexpi_data["document_info"].items():
            if key != "parameters":
                etree.SubElement(doc_info, key.title().replace('_', '')).text = str(value) if value else ""
        
        # Add parameters
        if dexpi_data["document_info"]["parameters"]:
            params = etree.SubElement(doc_info, "Parameters")
            for key, value in dexpi_data["document_info"]["parameters"].items():
                param = etree.SubElement(params, "Parameter")
                param.set("name", key)
                param.set("value", str(value))
        
        # Add visual representation
        visual = etree.SubElement(root, "VisualRepresentation")
        visual.set("pdf_available", str(dexpi_data["visual_representation"]["pdf_available"]))
        
        # Add visual elements
        if dexpi_data["visual_representation"]["visual_elements"]:
            visual_elements = etree.SubElement(visual, "VisualElements")
            for elem in dexpi_data["visual_representation"]["visual_elements"]:
                visual_elem = etree.SubElement(visual_elements, "VisualElement")
                visual_elem.set("id", elem["id"])
                visual_elem.set("type", elem["type"])
                visual_elem.set("page", str(elem["page"]))
                
                if elem["type"] == "text":
                    visual_elem.set("content", elem["content"])
                    coords = etree.SubElement(visual_elem, "Coordinates")
                    coords.set("x", str(elem["coordinates"]["x"]))
                    coords.set("y", str(elem["coordinates"]["y"]))
                    coords.set("width", str(elem["coordinates"]["width"]))
                    coords.set("height", str(elem["coordinates"]["height"]))
                elif elem["type"] == "vector":
                    geometry = etree.SubElement(visual_elem, "Geometry")
                    geometry.set("type", elem["geometry"]["type"])
        
        # Add electrical components
        components = etree.SubElement(root, "ElectricalComponents")
        components.set("count", str(dexpi_data["electrical_components"]["count"]))
        
        for component in dexpi_data["electrical_components"]["components"]:
            comp_elem = etree.SubElement(components, "Component")
            comp_elem.set("id", component["id"])
            comp_elem.set("ref_des", component["ref_des"])
            comp_elem.set("type", component["type"])
            
            # Add coordinates
            if component["coordinates"]:
                coords = etree.SubElement(comp_elem, "Coordinates")
                coords.set("x", str(component["coordinates"]["x"]))
                coords.set("y", str(component["coordinates"]["y"]))
                coords.set("page", str(component["coordinates"]["page"]))
            
            # Add ports
            if component["ports"]:
                ports = etree.SubElement(comp_elem, "Ports")
                for port in component["ports"]:
                    port_elem = etree.SubElement(ports, "Port")
                    port_elem.set("id", port["id"])
                    port_elem.set("name", port["name"])
                    port_elem.set("type", port["type"])
                    port_elem.set("direction", port["direction"])
            
            # Add properties
            if component["properties"]:
                props = etree.SubElement(comp_elem, "Properties")
                for key, value in component["properties"].items():
                    prop = etree.SubElement(props, "Property")
                    prop.set("name", key)
                    prop.set("value", str(value))
        
        # Add electrical connections
        connections = etree.SubElement(root, "ElectricalConnections")
        connections.set("count", str(dexpi_data["electrical_connections"]["count"]))
        
        for connection in dexpi_data["electrical_connections"]["connections"]:
            conn_elem = etree.SubElement(connections, "Connection")
            conn_elem.set("id", connection["id"])
            conn_elem.set("name", connection["name"])
            conn_elem.set("type", connection["type"])
            
            # Add nodes
            if connection["nodes"]:
                nodes = etree.SubElement(conn_elem, "Nodes")
                for node in connection["nodes"]:
                    node_elem = etree.SubElement(nodes, "Node")
                    if node["component_ref"]:
                        node_elem.set("component_ref", node["component_ref"])
                    if node["port_ref"]:
                        node_elem.set("port_ref", node["port_ref"])
                    
                    coords = etree.SubElement(node_elem, "Coordinates")
                    coords.set("x", str(node["coordinates"]["x"]))
                    coords.set("y", str(node["coordinates"]["y"]))
        
        # Add statistics
        stats = etree.SubElement(root, "Statistics")
        for key, value in dexpi_data["statistics"].items():
            if isinstance(value, dict):
                sub_elem = etree.SubElement(stats, key.title().replace('_', ''))
                for sub_key, sub_value in value.items():
                    stat_elem = etree.SubElement(sub_elem, "Item")
                    stat_elem.set("type", sub_key)
                    stat_elem.set("count", str(sub_value))
            else:
                etree.SubElement(stats, key.title().replace('_', '')).text = str(value)
        
        # Write XML file
        output_file = os.path.join(self.output_dir, "enhanced_electrical_schematic_dexpi.xml")
        tree = etree.ElementTree(root)
        tree.write(output_file, pretty_print=True, xml_declaration=True, encoding="UTF-8")
        
        print(f"Enhanced DEXPI XML saved to: {output_file}")
    
    def create_enhanced_reports(self):
        """Create enhanced reports with visual data"""
        # Component list with visual elements
        self.create_enhanced_component_list()
        
        # Connection list with visual paths
        self.create_enhanced_connection_list()
        
        # Visual elements report
        self.create_visual_elements_report()
        
        # Summary report
        self.create_enhanced_summary_report()
    
    def create_enhanced_component_list(self):
        """Create enhanced component list CSV with visual data"""
        output_file = os.path.join(self.output_dir, "enhanced_component_list.csv")
        
        with open(output_file, 'w', newline='', encoding='utf-8') as csvfile:
            import csv
            fieldnames = [
                'ID', 'RefDes', 'Type', 'X', 'Y', 'Page', 'Ports', 
                'Properties', 'VisualElements', 'HasCoordinates'
            ]
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            writer.writeheader()
            
            for component in self.components:
                coords = component.get('coordinates', {})
                writer.writerow({
                    'ID': component['id'],
                    'RefDes': component['ref_des'],
                    'Type': component['type'],
                    'X': coords.get('x', 0),
                    'Y': coords.get('y', 0),
                    'Page': coords.get('page', 1),
                    'Ports': len(component['ports']),
                    'Properties': len(component['properties']),
                    'VisualElements': len(component.get('visual_elements', [])),
                    'HasCoordinates': bool(coords.get('x') or coords.get('y'))
                })
        
        print(f"Enhanced component list saved to: {output_file}")
    
    def create_enhanced_connection_list(self):
        """Create enhanced connection list CSV with visual data"""
        output_file = os.path.join(self.output_dir, "enhanced_connection_list.csv")
        
        with open(output_file, 'w', newline='', encoding='utf-8') as csvfile:
            import csv
            fieldnames = [
                'ID', 'Name', 'Type', 'Nodes', 'Properties', 
                'VisualPaths', 'HasVisualRepresentation'
            ]
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            writer.writeheader()
            
            for connection in self.connections:
                visual_paths = connection.get('visual_path', [])
                writer.writerow({
                    'ID': connection['id'],
                    'Name': connection['name'],
                    'Type': connection['type'],
                    'Nodes': len(connection['nodes']),
                    'Properties': len(connection['properties']),
                    'VisualPaths': len(visual_paths) if visual_paths else 0,
                    'HasVisualRepresentation': bool(visual_paths)
                })
        
        print(f"Enhanced connection list saved to: {output_file}")
    
    def create_visual_elements_report(self):
        """Create report of visual elements extracted from PDF"""
        output_file = os.path.join(self.output_dir, "visual_elements_report.csv")
        
        with open(output_file, 'w', newline='', encoding='utf-8') as csvfile:
            import csv
            fieldnames = [
                'ID', 'Type', 'Page', 'Content', 'X', 'Y', 'Width', 'Height',
                'Font', 'Size', 'Color', 'GeometryType'
            ]
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            writer.writeheader()
            
            for elem in self.visual_elements:
                row = {
                    'ID': elem['id'],
                    'Type': elem['type'],
                    'Page': elem['page']
                }
                
                if elem['type'] == 'text':
                    row.update({
                        'Content': elem['content'],
                        'X': elem['coordinates']['x'],
                        'Y': elem['coordinates']['y'],
                        'Width': elem['coordinates']['width'],
                        'Height': elem['coordinates']['height'],
                        'Font': elem['style']['font'],
                        'Size': elem['style']['size'],
                        'Color': elem['style']['color']
                    })
                elif elem['type'] == 'vector':
                    rect = elem['geometry']['rect']
                    if isinstance(rect, dict):
                        row.update({
                            'X': rect.get('x0', 0),
                            'Y': rect.get('y0', 0),
                            'Width': rect.get('x1', 0) - rect.get('x0', 0),
                            'Height': rect.get('y1', 0) - rect.get('y0', 0),
                            'GeometryType': elem['geometry']['type']
                        })
                
                writer.writerow(row)
        
        print(f"Visual elements report saved to: {output_file}")
    
    def create_enhanced_summary_report(self):
        """Create enhanced summary report"""
        output_file = os.path.join(self.output_dir, "enhanced_conversion_report.txt")
        
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write("ENHANCED CREO TO DEXPI CONVERSION REPORT\n")
            f.write("=" * 50 + "\n\n")
            
            f.write(f"Conversion Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write(f"PDF File: {self.pdf_file} ({'Available' if self.pdf_available else 'Not Available'})\n")
            f.write(f"XML File: {self.xml_file}\n")
            f.write(f"Output Directory: {self.output_dir}\n\n")
            
            # PDF Processing Results
            f.write("PDF PROCESSING RESULTS:\n")
            f.write("-" * 25 + "\n")
            if self.pdf_data:
                f.write(f"Pages Processed: {len(self.pdf_data['pages'])}\n")
                f.write(f"Text Elements Extracted: {len(self.pdf_data['text_elements'])}\n")
                f.write(f"Vector Elements Extracted: {len(self.pdf_data['vector_elements'])}\n")
                f.write(f"Total Visual Elements: {len(self.visual_elements)}\n")
            else:
                f.write("No PDF data processed\n")
            f.write("\n")
            
            # XML Processing Results
            f.write("XML PROCESSING RESULTS:\n")
            f.write("-" * 25 + "\n")
            f.write(f"Components Extracted: {len(self.components)}\n")
            f.write(f"Connections Extracted: {len(self.connections)}\n")
            f.write(f"Parameters Extracted: {len(self.parameters)}\n\n")
            
            # Component Statistics
            f.write("COMPONENT STATISTICS:\n")
            f.write("-" * 20 + "\n")
            component_stats = self.get_component_type_stats()
            for comp_type, count in component_stats.items():
                f.write(f"  {comp_type}: {count}\n")
            f.write("\n")
            
            # Connection Statistics
            f.write("CONNECTION STATISTICS:\n")
            f.write("-" * 20 + "\n")
            connection_stats = self.get_connection_type_stats()
            for conn_type, count in connection_stats.items():
                f.write(f"  {conn_type}: {count}\n")
            f.write("\n")
            
            # Visual Integration Statistics
            f.write("VISUAL INTEGRATION STATISTICS:\n")
            f.write("-" * 30 + "\n")
            components_with_coords = sum(1 for c in self.components if c['coordinates'].get('x') or c['coordinates'].get('y'))
            components_with_visual = sum(1 for c in self.components if c.get('visual_elements'))
            connections_with_visual = sum(1 for c in self.connections if c.get('visual_path'))
            
            f.write(f"Components with Coordinates: {components_with_coords}/{len(self.components)}\n")
            f.write(f"Components with Visual Elements: {components_with_visual}/{len(self.components)}\n")
            f.write(f"Connections with Visual Paths: {connections_with_visual}/{len(self.connections)}\n\n")
            
            # Output Files
            f.write("OUTPUT FILES GENERATED:\n")
            f.write("-" * 22 + "\n")
            f.write("- enhanced_electrical_schematic_dexpi.json\n")
            if LXML_AVAILABLE:
                f.write("- enhanced_electrical_schematic_dexpi.xml\n")
            f.write("- enhanced_component_list.csv\n")
            f.write("- enhanced_connection_list.csv\n")
            f.write("- visual_elements_report.csv\n")
            f.write("- enhanced_conversion_report.txt\n")
            if self.pdf_data:
                f.write("- svg_pages/ (directory with SVG files)\n")
                f.write("- svg_pages/extracted_pdf_data.json\n")
        
        print(f"Enhanced summary report saved to: {output_file}")
    
    def convert(self):
        """Execute the complete enhanced conversion process"""
        print("Starting enhanced Creo to DEXPI conversion...")
        
        try:
            # Step 1: Extract PDF data
            if self.pdf_available:
                if not self.extract_pdf_data():
                    print("Warning: PDF data extraction failed, continuing with XML only")
            
            # Step 2: Parse XML data
            if not self.parse_creo_xml():
                print("Error: XML parsing failed")
                return False
            
            # Step 3: Create enhanced DEXPI format
            self.create_enhanced_dexpi_format()
            
            # Step 4: Create enhanced reports
            self.create_enhanced_reports()
            
            print("\nEnhanced conversion completed successfully!")
            print(f"Output files saved to: {self.output_dir}")
            
            return True
            
        except Exception as e:
            print(f"Error during conversion: {e}")
            return False