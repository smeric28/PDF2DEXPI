#!/usr/bin/env python3
"""
Main entry point for the Enhanced PDF + XML to DEXPI Converter
Combines vector graphics and text from PDF with electrical data from XML
"""

import os
import sys
from pathlib import Path

# Add the current directory to Python path for imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def main():
    """Main function to run the enhanced PDF + XML to DEXPI converter"""

    # Configuration
    PDF_FILE = "Creoschematic 1.pdf"
    XML_FILE = "CreoSchematic 1.xml"
    OUTPUT_DIR = "dexpi_output"
    FULL_CONVERSION = True  # Enable full vector conversion (no limits)

    print("=" * 60)
    print("ENHANCED PDF + XML TO DEXPI CONVERTER")
    print("=" * 60)
    print("This tool extracts vector graphics and text from PDF files")
    print("and combines them with electrical data from XML files")
    print("to create a comprehensive DEXPI format output.")
    print()

    # Check file availability
    pdf_available = os.path.exists(PDF_FILE)
    xml_available = os.path.exists(XML_FILE)

    print("FILE STATUS:")
    print(f"PDF File ({PDF_FILE}): {'✓ Found' if pdf_available else '✗ Not Found'}")
    print(f"XML File ({XML_FILE}): {'✓ Found' if xml_available else '✗ Not Found'}")
    print()

    if not xml_available:
        print("Error: XML file is required for conversion")
        return 1

    if FULL_CONVERSION:
        print("⚠️  FULL CONVERSION MODE ENABLED")
        print("   This will process ALL vector elements (may take longer)")
        print()

    print("Starting enhanced conversion process...")
    print()

    try:
        # Import the enhanced converter
        from lib.enhanced_converter import EnhancedCreoToDEXPIConverter

        # Create enhanced converter with full conversion enabled
        converter = EnhancedCreoToDEXPIConverter(
            PDF_FILE if pdf_available else None,
            XML_FILE,
            OUTPUT_DIR,
            full_conversion=FULL_CONVERSION
        )

        if converter.convert():
            print()
            print("="*60)
            print("CONVERSION COMPLETED SUCCESSFULLY!")
            print("="*60)
            print()
            print("OUTPUT FILES GENERATED:")
            print("- electrical_schematic_dexpi.rdf (ISO 15926 DEXPI RDF/XML)")
            print("- enhanced_electrical_schematic_dexpi.json (Enhanced DEXPI JSON)")
            print("- enhanced_electrical_schematic_dexpi.xml (Enhanced DEXPI XML)")
            print("- enhanced_component_list.csv (Component details)")
            print("- enhanced_connection_list.csv (Connection details)")
            print("- visual_elements_report.csv (PDF visual elements)")
            print("- enhanced_conversion_report.txt (Summary report)")
            if pdf_available:
                print("- svg_pages/ (SVG files from PDF)")
                print("- svg_pages/extracted_pdf_data.json (Raw PDF data)")
            print()
            print("All files are saved in the 'dexpi_output' directory.")
            print()
            print("The enhanced DEXPI format includes:")
            print("✓ ISO 15926 compliant DEXPI RDF/XML format")
            print("✓ Electrical components with coordinates")
            print("✓ Electrical connections with visual paths")
            print("✓ Vector graphics from PDF")
            print("✓ Text elements with positioning")
            print("✓ Cross-referenced visual and electrical data")
            return 0
        else:
            print("Conversion failed!")
            return 1

    except Exception as e:
        print(f"Unexpected error: {e}")
        return 1

if __name__ == "__main__":
    sys.exit(main())