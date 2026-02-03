"""
DEXPI RDF/XML Generator
Creates proper DEXPI format conforming to ISO 15926 standards
"""

import os
from datetime import datetime
import uuid

try:
    from lxml import etree
    LXML_AVAILABLE = True
except ImportError:
    LXML_AVAILABLE = False

class DEXPIRDFGenerator:
    """Generate proper DEXPI RDF/XML format conforming to ISO 15926"""
    
    def __init__(self):
        self.namespaces = {
            'rdf': 'http://www.w3.org/1999/02/22-rdf-syntax-ns#',
            'rdfs': 'http://www.w3.org/2000/01/rdf-schema#',
            'owl': 'http://www.w3.org/2002/07/owl#',
            'dexpi': 'http://sandbox.dexpi.org/rdl/',
            'iso15926': 'http://standards.iso.org/iso/15926/-2/2003/data#',
            'xsd': 'http://www.w3.org/2001/XMLSchema#',
            'dc': 'http://purl.org/dc/elements/1.1/',
            'dcterms': 'http://purl.org/dc/terms/'
        }
        
        # DEXPI/ISO 15926 class URIs
        self.dexpi_classes = {
            'Equipment': 'dexpi:Equipment',
            'Instrument': 'dexpi:Instrument', 
            'PipingComponent': 'dexpi:PipingComponent',
            'ProcessInstrument': 'dexpi:ProcessInstrument',
            'ElectricalComponent': 'dexpi:ElectricalComponent',
            'Connection': 'dexpi:Connection',
            'Nozzle': 'dexpi:Nozzle',
            'Port': 'dexpi:Port',
            'Signal': 'dexpi:Signal',
            'Document': 'dexpi:Document',
            'DrawingSheet': 'dexpi:DrawingSheet',
            'GraphicalElement': 'dexpi:GraphicalElement',
            'Position': 'dexpi:Position',
            'Coordinate': 'dexpi:Coordinate'
        }
        
        # DEXPI properties
        self.dexpi_properties = {
            'hasTag': 'dexpi:hasTag',
            'hasDescription': 'dexpi:hasDescription',
            'hasPosition': 'dexpi:hasPosition',
            'hasConnection': 'dexpi:hasConnection',
            'hasPort': 'dexpi:hasPort',
            'hasCoordinate': 'dexpi:hasCoordinate',
            'xCoordinate': 'dexpi:xCoordinate',
            'yCoordinate': 'dexpi:yCoordinate',
            'hasGraphicalRepresentation': 'dexpi:hasGraphicalRepresentation',
            'connectsTo': 'dexpi:connectsTo',
            'partOf': 'dexpi:partOf'
        }
    
    def create_dexpi_rdf(self, dexpi_data, output_file):
        """Create proper DEXPI RDF/XML document"""
        if not LXML_AVAILABLE:
            print("Warning: lxml not available, cannot generate proper DEXPI RDF/XML")
            return False
        
        # Create root RDF element with all namespaces
        rdf_root = etree.Element(
            etree.QName(self.namespaces['rdf'], 'RDF'),
            nsmap=self.namespaces
        )
        
        # Add document metadata
        self._add_document_metadata(rdf_root, dexpi_data)
        
        # Add drawing sheet information
        self._add_drawing_sheet(rdf_root, dexpi_data)
        
        # Add electrical components as DEXPI equipment/instruments
        self._add_electrical_components(rdf_root, dexpi_data)
        
        # Add connections as DEXPI signals/connections
        self._add_electrical_connections(rdf_root, dexpi_data)
        
        # Add visual elements as graphical representations
        self._add_visual_elements(rdf_root, dexpi_data)
        
        # Write the RDF/XML file
        tree = etree.ElementTree(rdf_root)
        tree.write(
            output_file,
            pretty_print=True,
            xml_declaration=True,
            encoding="UTF-8"
        )
        
        print(f"DEXPI RDF/XML saved to: {output_file}")
        return True
    
    def _add_document_metadata(self, root, dexpi_data):
        """Add document-level metadata"""
        doc_uri = f"urn:dexpi:document:{uuid.uuid4()}"
        
        # Document description
        doc_elem = etree.SubElement(root, etree.QName(self.namespaces['rdf'], 'Description'))
        doc_elem.set(etree.QName(self.namespaces['rdf'], 'about'), doc_uri)
        
        # RDF type
        type_elem = etree.SubElement(doc_elem, etree.QName(self.namespaces['rdf'], 'type'))
        type_elem.set(etree.QName(self.namespaces['rdf'], 'resource'), self.dexpi_classes['Document'])
        
        # Dublin Core metadata
        title_elem = etree.SubElement(doc_elem, etree.QName(self.namespaces['dc'], 'title'))
        title_elem.text = dexpi_data['document_info'].get('drawing_name', 'Electrical Schematic')
        
        creator_elem = etree.SubElement(doc_elem, etree.QName(self.namespaces['dc'], 'creator'))
        creator_elem.text = dexpi_data['document_info'].get('author', 'Enhanced DEXPI Converter')
        
        created_elem = etree.SubElement(doc_elem, etree.QName(self.namespaces['dcterms'], 'created'))
        created_elem.set(etree.QName(self.namespaces['rdf'], 'datatype'), self.namespaces['xsd'] + 'dateTime')
        created_elem.text = dexpi_data['metadata']['created']
        
        # Drawing number
        if dexpi_data['document_info'].get('drawing_number'):
            number_elem = etree.SubElement(doc_elem, etree.QName(self.namespaces['dexpi'], 'drawingNumber'))
            number_elem.text = dexpi_data['document_info']['drawing_number']
        
        # Revision
        if dexpi_data['document_info'].get('revision'):
            rev_elem = etree.SubElement(doc_elem, etree.QName(self.namespaces['dexpi'], 'revision'))
            rev_elem.text = dexpi_data['document_info']['revision']
    
    def _add_drawing_sheet(self, root, dexpi_data):
        """Add drawing sheet information"""
        sheet_uri = f"urn:dexpi:sheet:{uuid.uuid4()}"
        
        sheet_elem = etree.SubElement(root, etree.QName(self.namespaces['rdf'], 'Description'))
        sheet_elem.set(etree.QName(self.namespaces['rdf'], 'about'), sheet_uri)
        
        # RDF type
        type_elem = etree.SubElement(sheet_elem, etree.QName(self.namespaces['rdf'], 'type'))
        type_elem.set(etree.QName(self.namespaces['rdf'], 'resource'), self.dexpi_classes['DrawingSheet'])
        
        # Sheet dimensions (if available from PDF)
        if dexpi_data['visual_representation']['pages']:
            page = dexpi_data['visual_representation']['pages'][0]
            
            width_elem = etree.SubElement(sheet_elem, etree.QName(self.namespaces['dexpi'], 'width'))
            width_elem.set(etree.QName(self.namespaces['rdf'], 'datatype'), self.namespaces['xsd'] + 'double')
            width_elem.text = str(page['width'])
            
            height_elem = etree.SubElement(sheet_elem, etree.QName(self.namespaces['dexpi'], 'height'))
            height_elem.set(etree.QName(self.namespaces['rdf'], 'datatype'), self.namespaces['xsd'] + 'double')
            height_elem.text = str(page['height'])
    
    def _add_electrical_components(self, root, dexpi_data):
        """Add electrical components as DEXPI equipment/instruments"""
        for component in dexpi_data['electrical_components']['components']:
            comp_uri = f"urn:dexpi:component:{component['id']}"
            
            comp_elem = etree.SubElement(root, etree.QName(self.namespaces['rdf'], 'Description'))
            comp_elem.set(etree.QName(self.namespaces['rdf'], 'about'), comp_uri)
            
            # Determine DEXPI class based on component type
            dexpi_class = self._get_dexpi_class_for_component(component['type'])
            type_elem = etree.SubElement(comp_elem, etree.QName(self.namespaces['rdf'], 'type'))
            type_elem.set(etree.QName(self.namespaces['rdf'], 'resource'), dexpi_class)
            
            # Tag (RefDes)
            tag_elem = etree.SubElement(comp_elem, etree.QName(self.namespaces['dexpi'], 'hasTag'))
            tag_elem.text = component['ref_des']
            
            # Description
            if component.get('properties', {}).get('DESCRIPTION'):
                desc_elem = etree.SubElement(comp_elem, etree.QName(self.namespaces['dexpi'], 'hasDescription'))
                desc_elem.text = component['properties']['DESCRIPTION']
            
            # Position/Coordinates
            if component['coordinates'] and (component['coordinates'].get('x') or component['coordinates'].get('y')):
                pos_uri = f"urn:dexpi:position:{component['id']}"
                self._add_position(root, pos_uri, component['coordinates'])
                
                # Link component to position
                pos_elem = etree.SubElement(comp_elem, etree.QName(self.namespaces['dexpi'], 'hasPosition'))
                pos_elem.set(etree.QName(self.namespaces['rdf'], 'resource'), pos_uri)
            
            # Ports
            for port in component.get('ports', []):
                port_uri = f"urn:dexpi:port:{component['id']}:{port['id']}"
                self._add_port(root, port_uri, port)
                
                # Link component to port
                port_elem = etree.SubElement(comp_elem, etree.QName(self.namespaces['dexpi'], 'hasPort'))
                port_elem.set(etree.QName(self.namespaces['rdf'], 'resource'), port_uri)
            
            # Visual elements
            for visual_id in component.get('visual_elements', []):
                visual_elem = etree.SubElement(comp_elem, etree.QName(self.namespaces['dexpi'], 'hasGraphicalRepresentation'))
                visual_elem.set(etree.QName(self.namespaces['rdf'], 'resource'), f"urn:dexpi:visual:{visual_id}")
    
    def _add_electrical_connections(self, root, dexpi_data):
        """Add electrical connections as DEXPI signals/connections"""
        for connection in dexpi_data['electrical_connections']['connections']:
            conn_uri = f"urn:dexpi:connection:{connection['id']}"
            
            conn_elem = etree.SubElement(root, etree.QName(self.namespaces['rdf'], 'Description'))
            conn_elem.set(etree.QName(self.namespaces['rdf'], 'about'), conn_uri)
            
            # RDF type - use Signal for electrical connections
            type_elem = etree.SubElement(conn_elem, etree.QName(self.namespaces['rdf'], 'type'))
            type_elem.set(etree.QName(self.namespaces['rdf'], 'resource'), self.dexpi_classes['Signal'])
            
            # Connection name/tag
            tag_elem = etree.SubElement(conn_elem, etree.QName(self.namespaces['dexpi'], 'hasTag'))
            tag_elem.text = connection['name']
            
            # Connection nodes (endpoints)
            for i, node in enumerate(connection.get('nodes', [])):
                if node.get('component_ref'):
                    # Create connection to component port
                    connects_elem = etree.SubElement(conn_elem, etree.QName(self.namespaces['dexpi'], 'connectsTo'))
                    
                    if node.get('port_ref'):
                        port_uri = f"urn:dexpi:port:{node['component_ref']}:{node['port_ref']}"
                    else:
                        port_uri = f"urn:dexpi:component:{node['component_ref']}"
                    
                    connects_elem.set(etree.QName(self.namespaces['rdf'], 'resource'), port_uri)
            
            # Visual path
            for visual_id in connection.get('visual_path', []):
                visual_elem = etree.SubElement(conn_elem, etree.QName(self.namespaces['dexpi'], 'hasGraphicalRepresentation'))
                visual_elem.set(etree.QName(self.namespaces['rdf'], 'resource'), f"urn:dexpi:visual:{visual_id}")
    
    def _add_visual_elements(self, root, dexpi_data):
        """Add visual elements as graphical representations"""
        for visual_elem in dexpi_data['visual_representation']['visual_elements']:
            visual_uri = f"urn:dexpi:visual:{visual_elem['id']}"
            
            visual_rdf = etree.SubElement(root, etree.QName(self.namespaces['rdf'], 'Description'))
            visual_rdf.set(etree.QName(self.namespaces['rdf'], 'about'), visual_uri)
            
            # RDF type
            type_elem = etree.SubElement(visual_rdf, etree.QName(self.namespaces['rdf'], 'type'))
            type_elem.set(etree.QName(self.namespaces['rdf'], 'resource'), self.dexpi_classes['GraphicalElement'])
            
            # Element type
            elem_type = etree.SubElement(visual_rdf, etree.QName(self.namespaces['dexpi'], 'elementType'))
            elem_type.text = visual_elem['type']
            
            # Page reference
            page_elem = etree.SubElement(visual_rdf, etree.QName(self.namespaces['dexpi'], 'onPage'))
            page_elem.set(etree.QName(self.namespaces['rdf'], 'datatype'), self.namespaces['xsd'] + 'integer')
            page_elem.text = str(visual_elem['page'])
            
            # Position for text elements
            if visual_elem['type'] == 'text' and 'coordinates' in visual_elem:
                coords = visual_elem['coordinates']
                pos_uri = f"urn:dexpi:position:{visual_elem['id']}"
                self._add_position(root, pos_uri, coords)
                
                pos_elem = etree.SubElement(visual_rdf, etree.QName(self.namespaces['dexpi'], 'hasPosition'))
                pos_elem.set(etree.QName(self.namespaces['rdf'], 'resource'), pos_uri)
                
                # Text content
                if 'content' in visual_elem:
                    content_elem = etree.SubElement(visual_rdf, etree.QName(self.namespaces['dexpi'], 'textContent'))
                    content_elem.text = visual_elem['content']
    
    def _add_position(self, root, pos_uri, coordinates):
        """Add position/coordinate information"""
        pos_elem = etree.SubElement(root, etree.QName(self.namespaces['rdf'], 'Description'))
        pos_elem.set(etree.QName(self.namespaces['rdf'], 'about'), pos_uri)
        
        # RDF type
        type_elem = etree.SubElement(pos_elem, etree.QName(self.namespaces['rdf'], 'type'))
        type_elem.set(etree.QName(self.namespaces['rdf'], 'resource'), self.dexpi_classes['Position'])
        
        # X coordinate
        if coordinates.get('x') is not None:
            x_elem = etree.SubElement(pos_elem, etree.QName(self.namespaces['dexpi'], 'xCoordinate'))
            x_elem.set(etree.QName(self.namespaces['rdf'], 'datatype'), self.namespaces['xsd'] + 'double')
            x_elem.text = str(coordinates['x'])
        
        # Y coordinate  
        if coordinates.get('y') is not None:
            y_elem = etree.SubElement(pos_elem, etree.QName(self.namespaces['dexpi'], 'yCoordinate'))
            y_elem.set(etree.QName(self.namespaces['rdf'], 'datatype'), self.namespaces['xsd'] + 'double')
            y_elem.text = str(coordinates['y'])
        
        # Page reference
        if coordinates.get('page'):
            page_elem = etree.SubElement(pos_elem, etree.QName(self.namespaces['dexpi'], 'onPage'))
            page_elem.set(etree.QName(self.namespaces['rdf'], 'datatype'), self.namespaces['xsd'] + 'integer')
            page_elem.text = str(coordinates['page'])
    
    def _add_port(self, root, port_uri, port_data):
        """Add port/nozzle information"""
        port_elem = etree.SubElement(root, etree.QName(self.namespaces['rdf'], 'Description'))
        port_elem.set(etree.QName(self.namespaces['rdf'], 'about'), port_uri)
        
        # RDF type
        type_elem = etree.SubElement(port_elem, etree.QName(self.namespaces['rdf'], 'type'))
        type_elem.set(etree.QName(self.namespaces['rdf'], 'resource'), self.dexpi_classes['Port'])
        
        # Port name
        name_elem = etree.SubElement(port_elem, etree.QName(self.namespaces['dexpi'], 'hasTag'))
        name_elem.text = port_data['name']
        
        # Port type
        if port_data.get('type'):
            ptype_elem = etree.SubElement(port_elem, etree.QName(self.namespaces['dexpi'], 'portType'))
            ptype_elem.text = port_data['type']
        
        # Direction
        if port_data.get('direction'):
            dir_elem = etree.SubElement(port_elem, etree.QName(self.namespaces['dexpi'], 'flowDirection'))
            dir_elem.text = port_data['direction']
    
    def _get_dexpi_class_for_component(self, component_type):
        """Map component type to appropriate DEXPI class"""
        type_mapping = {
            'COMPONENT': self.dexpi_classes['ElectricalComponent'],
            'TERMINAL_BLOCK': self.dexpi_classes['ElectricalComponent'],
            'CONNECTOR': self.dexpi_classes['ElectricalComponent'],
            'INSTRUMENT': self.dexpi_classes['ProcessInstrument'],
            'DEVICE': self.dexpi_classes['Equipment'],
            'FUSEBLOCK': self.dexpi_classes['ElectricalComponent'],
            'CIRCUIT_BREAKER': self.dexpi_classes['ElectricalComponent'],
            'PHASE_MONITOR': self.dexpi_classes['ProcessInstrument']
        }
        
        # Try exact match first
        if component_type.upper() in type_mapping:
            return type_mapping[component_type.upper()]
        
        # Try partial matches
        for key, value in type_mapping.items():
            if key in component_type.upper():
                return value
        
        # Default to ElectricalComponent
        return self.dexpi_classes['ElectricalComponent']