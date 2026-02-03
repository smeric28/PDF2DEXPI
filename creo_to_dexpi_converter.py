import os
import sys
import json
import xml.etree.ElementTree as ET
from pathlib import Path
from lxml import etree
from datetime import datetime
import uuid

# Configuration
PDF_FILE = "Creoschematic 1.pdf"
XML_FILE = "CreoSchematic 1.xml"
OUTPUT_DIR = "dexpi_output"

class CreoToDEXPIConverter:
    """Converter class to transform Creo schematic data to DEXPI-like format."""
    
    def __init__(self, pdf_file, xml_file, output_dir):
        self.pdf_file = pdf_file
        self.xml_file = xml_file
        self.output_dir = output_dir
        self.components = []
        self.connections = []
        self.parameters = {}
        self.pdf_available = os.path.exists(pdf_file)
        
    def parse_creo_xml(self):
        """Parse the Creo XML file to extract components and connections."""
        if not os.path.exists(self.xml_file):
            print(f"Error: XML file '{self.xml_file}' not found.")
            return False
        
        try:
            print(f"Parsing {self.xml_file}...")
            tree = ET.parse(self.xml_file)
            root = tree.getroot()
            
            # Extract header information
            header = root.find('HEADER')
            if header is not None:
                self.parameters['header'] = dict(header.attrib)
                print(f"Document: {header.get('documentName', 'Unknown')}")
                print(f"Type: {header.get('diagramType', 'Unknown')}")
            
            # Extract components
            for component in root.findall('COMPONENT'):
                comp_data = {
                    'id': component.get('name', ''),
                    'refdes': component.get('REFDES', ''),
                    'type': component.get('type', ''),
                    'subtype': component.get('subType', ''),
                    'internally_connected': component.get('internallyConnected', 'FALSE'),
                    'context': component.get('context', 'NONE'),
                    'parameters': {},
                    'ports': [],
                    'sys_parameters': []
                }
                
                # Extract system parameters
                for sys_param in component.findall('SYS_PARAMETER'):
                    comp_data['sys_parameters'].append(sys_param.get('id', ''))
                
                # Extract parameters
                for param in component.findall('PARAMETER'):
                    comp_data['parameters'][param.get('name', '')] = param.get('value', '')
                
                # Extract ports
                for port in component.findall('PORT'):
                    port_data = {
                        'name': port.get('name', ''),
                        'parameters': {},
                        'sys_parameters': []
                    }
                    
                    # Port system parameters
                    for sys_param in port.findall('SYS_PARAMETER'):
                        port_data['sys_parameters'].append(sys_param.get('id', ''))
                    
                    # Port parameters
                    for param in port.findall('PARAMETER'):
                        port_data['parameters'][param.get('name', '')] = param.get('value', '')
                    
                    comp_data['ports'].append(port_data)
                
                self.components.append(comp_data)
            
            # Extract connections
            for connection in root.findall('CONNECTION'):
                conn_data = {
                    'id': connection.get('name', ''),
                    'type': connection.get('type', ''),
                    'subtype': connection.get('subType', ''),
                    'context': connection.get('context', 'NONE'),
                    'spool_id': connection.get('spoolID', ''),
                    'parameters': {},
                    'nodes': [],
                    'segments': [],
                    'sys_parameters': []
                }
                
                # Extract system parameters
                for sys_param in connection.findall('SYS_PARAMETER'):
                    conn_data['sys_parameters'].append(sys_param.get('id', ''))
                
                # Extract parameters
                for param in connection.findall('PARAMETER'):
                    conn_data['parameters'][param.get('name', '')] = param.get('value', '')
                
                # Extract nodes
                for node in connection.findall('NODE'):
                    node_data = {
                        'name': node.get('name', ''),
                        'type': node.get('type', ''),
                        'attach_to': {},
                        'sys_parameters': []
                    }
                    
                    # Node system parameters
                    for sys_param in node.findall('SYS_PARAMETER'):
                        node_data['sys_parameters'].append(sys_param.get('id', ''))
                    
                    # Attachment information
                    attach_to = node.find('ATTACH_TO')
                    if attach_to is not None:
                        node_data['attach_to'] = dict(attach_to.attrib)
                    
                    conn_data['nodes'].append(node_data)
                
                # Extract segments
                for segment in connection.findall('SEGMENT'):
                    segment_data = {
                        'name': segment.get('name', ''),
                        'attach': {}
                    }
                    attach = segment.find('ATTACH')
                    if attach is not None:
                        segment_data['attach'] = dict(attach.attrib)
                    conn_data['segments'].append(segment_data)
                
                self.connections.append(conn_data)
            
            print(f"Parsed {len(self.components)} components and {len(self.connections)} connections")
            return True
            
        except Exception as e:
            print(f"Error parsing XML: {e}")
            return False
    
    def create_dexpi_format(self):
        """Create a DEXPI-like format from the parsed data."""
        try:
            # Create main DEXPI structure
            dexpi_data = {
                "metadata": {
                    "format": "DEXPI-like Electrical Schematic",
                    "version": "1.0",
                    "created": datetime.now().isoformat(),
                    "source_xml": self.xml_file,
                    "source_pdf": self.pdf_file if self.pdf_available else "Not available",
                    "converter": "CreoToDEXPIConverter",
                    "description": "Converted from PTC Creo electrical schematic data"
                },
                "document_info": self.parameters.get('header', {}),
                "visual_representation": {
                    "pdf_file": self.pdf_file if self.pdf_available else None,
                    "note": "PDF conversion requires Poppler installation"
                },
                "electrical_components": self.components,
                "electrical_connections": self.connections,
                "statistics": {
                    "total_components": len(self.components),
                    "total_connections": len(self.connections),
                    "component_types": self.get_component_type_stats(),
                    "connection_types": self.get_connection_type_stats()
                }
            }
            
            # Save as JSON
            json_file = os.path.join(self.output_dir, "electrical_schematic_dexpi.json")
            with open(json_file, 'w', encoding='utf-8') as f:
                json.dump(dexpi_data, f, indent=2, ensure_ascii=False)
            
            print(f"Created DEXPI JSON format: {json_file}")
            
            # Also create XML format
            self.create_dexpi_xml(dexpi_data)
            
            return True
            
        except Exception as e:
            print(f"Error creating DEXPI format: {e}")
            return False
    
    def get_component_type_stats(self):
        """Get statistics about component types."""
        stats = {}
        for comp in self.components:
            comp_type = comp.get('type', 'Unknown')
            subtype = comp.get('subtype', '')
            key = f"{comp_type}_{subtype}" if subtype else comp_type
            stats[key] = stats.get(key, 0) + 1
        return stats
    
    def get_connection_type_stats(self):
        """Get statistics about connection types."""
        stats = {}
        for conn in self.connections:
            conn_type = conn.get('type', 'Unknown')
            subtype = conn.get('subtype', '')
            key = f"{conn_type}_{subtype}" if subtype else conn_type
            stats[key] = stats.get(key, 0) + 1
        return stats
    
    def create_dexpi_xml(self, dexpi_data):
        """Create DEXPI XML format."""
        try:
            # Create root element
            root = etree.Element("ElectricalSchematicDEXPI")
            root.set("version", "1.0")
            root.set("xmlns", "http://www.dexpi.org/electrical/1.0")
            root.set("created", dexpi_data["metadata"]["created"])
            
            # Add metadata
            metadata = etree.SubElement(root, "Metadata")
            for key, value in dexpi_data["metadata"].items():
                if key != "created":  # Already added as attribute
                    elem = etree.SubElement(metadata, key.replace("_", "").title())
                    elem.text = str(value)
            
            # Add document information
            if dexpi_data["document_info"]:
                doc_info = etree.SubElement(root, "DocumentInfo")
                for key, value in dexpi_data["document_info"].items():
                    doc_info.set(key, str(value))
            
            # Add visual representation info
            visual = etree.SubElement(root, "VisualRepresentation")
            if dexpi_data["visual_representation"]["pdf_file"]:
                pdf_elem = etree.SubElement(visual, "PDFFile")
                pdf_elem.text = dexpi_data["visual_representation"]["pdf_file"]
            note_elem = etree.SubElement(visual, "Note")
            note_elem.text = dexpi_data["visual_representation"]["note"]
            
            # Add electrical components
            components_elem = etree.SubElement(root, "ElectricalComponents")
            for comp in dexpi_data["electrical_components"]:
                comp_elem = etree.SubElement(components_elem, "Component")
                comp_elem.set("id", comp["id"])
                comp_elem.set("refdes", comp["refdes"])
                comp_elem.set("type", comp["type"])
                comp_elem.set("subtype", comp["subtype"])
                comp_elem.set("internallyConnected", comp["internally_connected"])
                comp_elem.set("context", comp["context"])
                
                # Add system parameters
                if comp["sys_parameters"]:
                    sys_params_elem = etree.SubElement(comp_elem, "SystemParameters")
                    for sys_param in comp["sys_parameters"]:
                        param_elem = etree.SubElement(sys_params_elem, "SystemParameter")
                        param_elem.set("id", sys_param)
                
                # Add parameters
                if comp["parameters"]:
                    params_elem = etree.SubElement(comp_elem, "Parameters")
                    for key, value in comp["parameters"].items():
                        param_elem = etree.SubElement(params_elem, "Parameter")
                        param_elem.set("name", key)
                        param_elem.set("value", str(value))
                
                # Add ports
                if comp["ports"]:
                    ports_elem = etree.SubElement(comp_elem, "Ports")
                    for port in comp["ports"]:
                        port_elem = etree.SubElement(ports_elem, "Port")
                        port_elem.set("name", port["name"])
                        
                        # Port system parameters
                        if port["sys_parameters"]:
                            port_sys_params = etree.SubElement(port_elem, "SystemParameters")
                            for sys_param in port["sys_parameters"]:
                                param_elem = etree.SubElement(port_sys_params, "SystemParameter")
                                param_elem.set("id", sys_param)
                        
                        # Port parameters
                        if port["parameters"]:
                            port_params = etree.SubElement(port_elem, "Parameters")
                            for key, value in port["parameters"].items():
                                param_elem = etree.SubElement(port_params, "Parameter")
                                param_elem.set("name", key)
                                param_elem.set("value", str(value))
            
            # Add electrical connections
            connections_elem = etree.SubElement(root, "ElectricalConnections")
            for conn in dexpi_data["electrical_connections"]:
                conn_elem = etree.SubElement(connections_elem, "Connection")
                conn_elem.set("id", conn["id"])
                conn_elem.set("type", conn["type"])
                conn_elem.set("subtype", conn["subtype"])
                conn_elem.set("context", conn["context"])
                if conn["spool_id"]:
                    conn_elem.set("spoolId", conn["spool_id"])
                
                # Add system parameters
                if conn["sys_parameters"]:
                    sys_params_elem = etree.SubElement(conn_elem, "SystemParameters")
                    for sys_param in conn["sys_parameters"]:
                        param_elem = etree.SubElement(sys_params_elem, "SystemParameter")
                        param_elem.set("id", sys_param)
                
                # Add parameters
                if conn["parameters"]:
                    params_elem = etree.SubElement(conn_elem, "Parameters")
                    for key, value in conn["parameters"].items():
                        param_elem = etree.SubElement(params_elem, "Parameter")
                        param_elem.set("name", key)
                        param_elem.set("value", str(value))
                
                # Add nodes
                if conn["nodes"]:
                    nodes_elem = etree.SubElement(conn_elem, "Nodes")
                    for node in conn["nodes"]:
                        node_elem = etree.SubElement(nodes_elem, "Node")
                        node_elem.set("name", node["name"])
                        node_elem.set("type", node["type"])
                        
                        # Node system parameters
                        if node["sys_parameters"]:
                            node_sys_params = etree.SubElement(node_elem, "SystemParameters")
                            for sys_param in node["sys_parameters"]:
                                param_elem = etree.SubElement(node_sys_params, "SystemParameter")
                                param_elem.set("id", sys_param)
                        
                        # Attachment information
                        if node["attach_to"]:
                            attach_elem = etree.SubElement(node_elem, "AttachTo")
                            for key, value in node["attach_to"].items():
                                attach_elem.set(key, str(value))
                
                # Add segments
                if conn["segments"]:
                    segments_elem = etree.SubElement(conn_elem, "Segments")
                    for segment in conn["segments"]:
                        segment_elem = etree.SubElement(segments_elem, "Segment")
                        segment_elem.set("name", segment["name"])
                        
                        if segment["attach"]:
                            attach_elem = etree.SubElement(segment_elem, "Attach")
                            for key, value in segment["attach"].items():
                                attach_elem.set(key, str(value))
            
            # Add statistics
            stats_elem = etree.SubElement(root, "Statistics")
            stats_elem.set("totalComponents", str(dexpi_data["statistics"]["total_components"]))
            stats_elem.set("totalConnections", str(dexpi_data["statistics"]["total_connections"]))
            
            # Component type statistics
            comp_types_elem = etree.SubElement(stats_elem, "ComponentTypes")
            for comp_type, count in dexpi_data["statistics"]["component_types"].items():
                type_elem = etree.SubElement(comp_types_elem, "Type")
                type_elem.set("name", comp_type)
                type_elem.set("count", str(count))
            
            # Connection type statistics
            conn_types_elem = etree.SubElement(stats_elem, "ConnectionTypes")
            for conn_type, count in dexpi_data["statistics"]["connection_types"].items():
                type_elem = etree.SubElement(conn_types_elem, "Type")
                type_elem.set("name", conn_type)
                type_elem.set("count", str(count))
            
            # Write XML file
            xml_file = os.path.join(self.output_dir, "electrical_schematic_dexpi.xml")
            tree = etree.ElementTree(root)
            tree.write(xml_file, pretty_print=True, xml_declaration=True, encoding="UTF-8")
            
            print(f"Created DEXPI XML format: {xml_file}")
            
        except Exception as e:
            print(f"Error creating DEXPI XML: {e}")
    
    def create_component_list(self):
        """Create a detailed component list."""
        try:
            csv_file = os.path.join(self.output_dir, "component_list.csv")
            
            with open(csv_file, 'w', encoding='utf-8') as f:
                # Write header
                f.write("ID,RefDes,Type,SubType,InternallyConnected,Context,Layer,Ports\n")
                
                # Write component data
                for comp in self.components:
                    layer = comp["parameters"].get("LAYER", "")
                    port_count = len(comp["ports"])
                    
                    f.write(f'"{comp["id"]}","{comp["refdes"]}","{comp["type"]}",')
                    f.write(f'"{comp["subtype"]}","{comp["internally_connected"]}",')
                    f.write(f'"{comp["context"]}","{layer}",{port_count}\n')
            
            print(f"Created component list: {csv_file}")
            
        except Exception as e:
            print(f"Error creating component list: {e}")
    
    def create_connection_list(self):
        """Create a detailed connection list."""
        try:
            csv_file = os.path.join(self.output_dir, "connection_list.csv")
            
            with open(csv_file, 'w', encoding='utf-8') as f:
                # Write header
                f.write("ID,Type,SubType,Context,Layer,Nodes,Segments\n")
                
                # Write connection data
                for conn in self.connections:
                    layer = conn["parameters"].get("LAYER", "")
                    node_count = len(conn["nodes"])
                    segment_count = len(conn["segments"])
                    
                    f.write(f'"{conn["id"]}","{conn["type"]}","{conn["subtype"]}",')
                    f.write(f'"{conn["context"]}","{layer}",{node_count},{segment_count}\n')
            
            print(f"Created connection list: {csv_file}")
            
        except Exception as e:
            print(f"Error creating connection list: {e}")
    
    def create_summary_report(self):
        """Create a summary report of the conversion."""
        try:
            report_file = os.path.join(self.output_dir, "conversion_report.txt")
            
            with open(report_file, 'w', encoding='utf-8') as f:
                f.write("CREO TO DEXPI CONVERSION REPORT\n")
                f.write("=" * 50 + "\n\n")
                
                f.write(f"Source Files:\n")
                f.write(f"  XML: {self.xml_file}\n")
                f.write(f"  PDF: {self.pdf_file} {'(Available)' if self.pdf_available else '(Not found)'}\n\n")
                
                f.write(f"Output Directory: {self.output_dir}\n\n")
                
                # Document information
                if self.parameters.get('header'):
                    f.write("Document Information:\n")
                    for key, value in self.parameters['header'].items():
                        f.write(f"  {key}: {value}\n")
                    f.write("\n")
                
                f.write(f"Conversion Results:\n")
                f.write(f"  Components extracted: {len(self.components)}\n")
                f.write(f"  Connections extracted: {len(self.connections)}\n\n")
                
                f.write(f"Output Files Created:\n")
                f.write(f"  - electrical_schematic_dexpi.json (JSON format)\n")
                f.write(f"  - electrical_schematic_dexpi.xml (XML format)\n")
                f.write(f"  - component_list.csv (Component details)\n")
                f.write(f"  - connection_list.csv (Connection details)\n")
                f.write(f"  - conversion_report.txt (This report)\n\n")
                
                # Component summary
                if self.components:
                    f.write("Component Types Summary:\n")
                    comp_stats = self.get_component_type_stats()
                    for comp_type, count in sorted(comp_stats.items()):
                        f.write(f"  {comp_type}: {count}\n")
                    f.write("\n")
                
                # Connection summary
                if self.connections:
                    f.write("Connection Types Summary:\n")
                    conn_stats = self.get_connection_type_stats()
                    for conn_type, count in sorted(conn_stats.items()):
                        f.write(f"  {conn_type}: {count}\n")
                    f.write("\n")
                
                # Sample components
                f.write("Sample Components (first 5):\n")
                for i, comp in enumerate(self.components[:5]):
                    f.write(f"  {i+1}. {comp['id']} ({comp['type']}) - RefDes: {comp['refdes']}\n")
                if len(self.components) > 5:
                    f.write(f"  ... and {len(self.components) - 5} more\n")
                f.write("\n")
                
                # Sample connections
                f.write("Sample Connections (first 5):\n")
                for i, conn in enumerate(self.connections[:5]):
                    f.write(f"  {i+1}. {conn['id']} ({conn['type']}) - {len(conn['nodes'])} nodes\n")
                if len(self.connections) > 5:
                    f.write(f"  ... and {len(self.connections) - 5} more\n")
                f.write("\n")
                
                f.write("Conversion completed successfully!\n")
                f.write("\nNote: This creates a DEXPI-like format for electrical schematics.\n")
                f.write("For PDF visual representation, install Poppler and run the full converter.\n")
            
            print(f"Created conversion report: {report_file}")
            
        except Exception as e:
            print(f"Error creating summary report: {e}")
    
    def convert(self):
        """Main conversion method."""
        print("=== CREO TO DEXPI CONVERTER ===")
        print()
        
        # Create output directory
        os.makedirs(self.output_dir, exist_ok=True)
        
        # Step 1: Parse XML data
        print("Step 1: Parsing XML data...")
        if not self.parse_creo_xml():
            return False
        
        # Step 2: Create DEXPI format
        print("\nStep 2: Creating DEXPI format...")
        if not self.create_dexpi_format():
            return False
        
        # Step 3: Create component and connection lists
        print("\nStep 3: Creating detailed lists...")
        self.create_component_list()
        self.create_connection_list()
        
        # Step 4: Create summary report
        print("\nStep 4: Creating summary report...")
        self.create_summary_report()
        
        print("\n=== CONVERSION COMPLETE ===")
        print(f"Output files are available in: {self.output_dir}/")
        print("Files created:")
        print("  - electrical_schematic_dexpi.json (JSON format)")
        print("  - electrical_schematic_dexpi.xml (XML format)")
        print("  - component_list.csv (Component details)")
        print("  - connection_list.csv (Connection details)")
        print("  - conversion_report.txt (Summary report)")
        
        if not self.pdf_available:
            print("\nNote: PDF file not found. Visual representation not included.")
            print("To include PDF conversion, ensure Poppler is installed and PDF file exists.")
        
        return True

def main():
    """Main execution function."""
    converter = CreoToDEXPIConverter(PDF_FILE, XML_FILE, OUTPUT_DIR)
    success = converter.convert()
    
    if not success:
        print("\nConversion failed. Please check the error messages above.")
        sys.exit(1)

if __name__ == "__main__":
    main()