"""
PDF Vector Graphics and Text Extractor
Extracts vector graphics, text, and coordinates from PDF files using PyMuPDF
Handles all PyMuPDF object types properly for JSON serialization
"""

import os
import sys
import json
import subprocess
from pathlib import Path
from lxml import etree
import PyPDF2
from PyPDF2 import PdfReader
import fitz  # PyMuPDF for better PDF processing
import uuid

MIN_STROKE_WIDTH = "0.2"
DEFAULT_STROKE_COLOR = "black"

def convert_pymupdf_object(obj):
    """Convert any PyMuPDF object to JSON-serializable format"""
    
    # Handle Point objects
    if hasattr(obj, 'x') and hasattr(obj, 'y') and not hasattr(obj, 'x0'):
        return {'x': float(obj.x), 'y': float(obj.y)}
    
    # Handle Rect objects
    if hasattr(obj, 'x0') and hasattr(obj, 'y0') and hasattr(obj, 'x1') and hasattr(obj, 'y1'):
        return {
            'x0': float(obj.x0),
            'y0': float(obj.y0),
            'x1': float(obj.x1),
            'y1': float(obj.y1),
            'width': float(obj.x1 - obj.x0),
            'height': float(obj.y1 - obj.y0)
        }
    
    # Handle Matrix objects
    if hasattr(obj, 'a') and hasattr(obj, 'b') and hasattr(obj, 'c') and hasattr(obj, 'd'):
        return {
            'a': float(obj.a),
            'b': float(obj.b),
            'c': float(obj.c),
            'd': float(obj.d),
            'e': float(obj.e),
            'f': float(obj.f)
        }
    
    # Handle IRect objects (integer rectangles)
    if hasattr(obj, 'x0') and hasattr(obj, 'y0') and hasattr(obj, 'x1') and hasattr(obj, 'y1'):
        return {
            'x0': int(obj.x0),
            'y0': int(obj.y0),
            'x1': int(obj.x1),
            'y1': int(obj.y1)
        }
    
    # Handle Quad objects (quadrilaterals)
    if hasattr(obj, 'ul') and hasattr(obj, 'ur') and hasattr(obj, 'lr') and hasattr(obj, 'll'):
        return {
            'ul': convert_pymupdf_object(obj.ul),
            'ur': convert_pymupdf_object(obj.ur),
            'lr': convert_pymupdf_object(obj.lr),
            'll': convert_pymupdf_object(obj.ll)
        }
    
    # Handle lists and tuples
    if isinstance(obj, (list, tuple)):
        return [convert_pymupdf_object(item) for item in obj]
    
    # Handle dictionaries
    if isinstance(obj, dict):
        return {key: convert_pymupdf_object(value) for key, value in obj.items()}
    
    # Handle basic types that are already JSON serializable
    if isinstance(obj, (int, float, str, bool, type(None))):
        return obj
    
    # Handle bytes
    if isinstance(obj, bytes):
        try:
            return obj.decode('utf-8')
        except UnicodeDecodeError:
            return obj.hex()
    
    # For any other object, try to extract its attributes
    if hasattr(obj, '__dict__'):
        try:
            result = {}
            for key, value in obj.__dict__.items():
                if not key.startswith('_'):  # Skip private attributes
                    result[key] = convert_pymupdf_object(value)
            return result
        except:
            pass
    
    # Last resort: convert to string
    try:
        return str(obj)
    except:
        return f"<{type(obj).__name__} object>"

def serialize_drawing_items(items):
    """Convert drawing items to JSON-serializable format"""
    if not items:
        return []
    
    return convert_pymupdf_object(items)

class PDFVectorExtractor:
    """Extract vector graphics, text, and coordinates from PDF files"""
    
    def __init__(self, pdf_file, output_dir, full_conversion=False):
        self.pdf_file = pdf_file
        self.output_dir = output_dir
        self.full_conversion = full_conversion  # Flag for complete conversion without limits
        self.extracted_data = {
            'pages': [],
            'text_elements': [],
            'vector_elements': [],
            'coordinates': {}
        }

    def extract_pdf_data(self):
        """Extract comprehensive data from PDF using PyMuPDF"""
        try:
            doc = fitz.open(self.pdf_file)
            print(f"Processing PDF with {len(doc)} pages...")
            
            for page_num in range(len(doc)):
                print(f"Processing page {page_num + 1}/{len(doc)}...")
                page = doc.load_page(page_num)
                page_data = {
                    'page_number': page_num + 1,
                    'width': float(page.rect.width),
                    'height': float(page.rect.height),
                    'text_elements': [],
                    'vector_elements': [],
                    'images': []
                }
                
                # Extract text with coordinates
                print(f"  Extracting text from page {page_num + 1}...")
                text_dict = page.get_text("dict")
                text_count = 0
                
                for block in text_dict["blocks"]:
                    if "lines" in block:  # Text block
                        for line in block["lines"]:
                            for span in line["spans"]:
                                if span["text"].strip():  # Only process non-empty text
                                    text_element = {
                                        'text': span["text"],
                                        'bbox': convert_pymupdf_object(span["bbox"]),
                                        'font': span["font"],
                                        'size': float(span["size"]),
                                        'flags': int(span["flags"]),
                                        'color': int(span["color"])
                                    }
                                    page_data['text_elements'].append(text_element)
                                    self.extracted_data['text_elements'].append({
                                        'page': page_num + 1,
                                        **text_element
                                    })
                                    text_count += 1
                
                print(f"  Found {text_count} text elements")
                
                # Extract vector graphics (paths, lines, etc.)
                # Extract vector graphics (paths, lines, etc.)
                print(f"  Extracting vector graphics from page {page_num + 1}...")
                vector_count = 0

                # Set limits based on conversion mode
                if self.full_conversion:
                    max_vectors_per_page = None  # No limit for full conversion
                    min_vector_size = 0.1  # Include even smaller elements
                    print("  Full conversion mode: Processing ALL vector elements")
                else:
                    max_vectors_per_page = 50000  # Higher limit for normal mode
                    min_vector_size = 0.5  # Minimum size threshold for very small elements

                try:
                    paths = page.get_drawings()
                    print(f"  Found {len(paths)} drawing paths")

                    # Classify and prioritize vectors
                    classified_vectors = []

                    for i, path in enumerate(paths):
                        # Show progress for large datasets
                        if i > 0 and i % 10000 == 0:
                            print(f"    Analyzing vector {i}/{len(paths)}...")

                        # Calculate vector importance metrics
                        rect = path.get('rect', [0, 0, 0, 0])
                        if hasattr(rect, '__iter__') and len(rect) >= 4:
                            width = abs(rect[2] - rect[0]) if len(rect) > 2 else 0
                            height = abs(rect[3] - rect[1]) if len(rect) > 3 else 0
                            area = width * height
                        else:
                            area = 0
                            width = height = 0

                        # Vector classification
                        vector_class = self.classify_vector(path, area, width, height)

                        # Skip very small vectors only if we have limits and too many vectors
                        if (max_vectors_per_page is not None and
                            len(paths) > max_vectors_per_page and
                            area < min_vector_size):
                            continue

                        classified_vectors.append({
                            'path': path,
                            'area': area,
                            'width': width,
                            'height': height,
                            'class': vector_class,
                            'priority': self.get_vector_priority(vector_class, area)
                        })

                    # Sort by priority (higher priority first)
                    classified_vectors.sort(key=lambda x: x['priority'], reverse=True)

                    # Process vectors up to limit (or all if no limit)
                    if max_vectors_per_page is None:
                        vectors_to_process = len(classified_vectors)
                        print(f"  Processing ALL {len(classified_vectors)} vectors (full conversion mode)")
                    else:
                        vectors_to_process = min(len(classified_vectors), max_vectors_per_page)
                        if len(classified_vectors) > max_vectors_per_page:
                            print(f"  Processing top {max_vectors_per_page} priority vectors out of {len(classified_vectors)}")

                    for i, vector_info in enumerate(classified_vectors[:vectors_to_process]):
                        if i > 0 and i % 5000 == 0:
                            print(f"    Processed {i} vector elements...")

                        path = vector_info['path']

                        # Convert all path data to serializable format
                        vector_element = {
                            'type': 'path',
                            'items': convert_pymupdf_object(path.get('items', [])),
                            'rect': convert_pymupdf_object(path['rect']),
                            'fill': convert_pymupdf_object(path.get('fill', None)),
                            'stroke': convert_pymupdf_object(path.get('stroke', None)),
                            'width': float(path.get('width', 0)),
                            'lineCap': convert_pymupdf_object(path.get('lineCap', None)),
                            'lineJoin': convert_pymupdf_object(path.get('lineJoin', None)),
                            'dashes': convert_pymupdf_object(path.get('dashes', None))
                        }

                        page_data['vector_elements'].append(vector_element)
                        self.extracted_data['vector_elements'].append({
                            'page': page_num + 1,
                            **vector_element
                        })
                        vector_count += 1

                except Exception as e:
                    print(f"Warning: Could not extract vector graphics from page {page_num + 1}: {e}")

                print(f"  Found {vector_count} vector elements")

                # Extract images
                try:
                    image_list = page.get_images()
                    for img_index, img in enumerate(image_list):
                        image_element = {
                            'xref': int(img[0]),
                            'smask': int(img[1]),
                            'width': int(img[2]),
                            'height': int(img[3]),
                            'bpc': int(img[4]),
                            'colorspace': int(img[5]),
                            'alt': str(img[6]),
                            'name': str(img[7]),
                            'filter': str(img[8])
                        }
                        page_data['images'].append(image_element)
                except Exception as e:
                    print(f"Warning: Could not extract images from page {page_num + 1}: {e}")
                
                self.extracted_data['pages'].append(page_data)
                print(f"Page {page_num + 1} completed: {text_count} text, {vector_count} vectors, {len(page_data['images'])} images")
            
            doc.close()
            
            total_text = len(self.extracted_data['text_elements'])
            total_vectors = len(self.extracted_data['vector_elements'])
            print(f"PDF extraction completed: {total_text} text elements, {total_vectors} vector elements")
            
            return True
            
        except Exception as e:
            print(f"Error extracting PDF data: {e}")
            import traceback
            traceback.print_exc()
            return False
    
    def convert_to_svg(self):
        """Convert PDF pages to SVG format with vector preservation"""
        os.makedirs(self.output_dir, exist_ok=True)
        
        try:
            doc = fitz.open(self.pdf_file)
            
            for page_num in range(len(doc)):
                page = doc.load_page(page_num)
                svg_text = page.get_svg_image()
                
                svg_file = os.path.join(self.output_dir, f"page_{page_num + 1}.svg")
                with open(svg_file, 'w', encoding='utf-8') as f:
                    f.write(svg_text)
                
                # Patch the SVG for better visibility
                self.patch_svg(svg_file)
                print(f"Converted page {page_num + 1} to {svg_file}")
            
            doc.close()
            return True
            
        except Exception as e:
            print(f"Error converting to SVG: {e}")
            return False
    
    def patch_svg(self, svg_file):
        """Patch SVG file to ensure visibility of elements"""
        try:
            parser = etree.XMLParser(remove_blank_text=True)
            tree = etree.parse(svg_file, parser)
            root = tree.getroot()

            ns = {"svg": "http://www.w3.org/2000/svg"}
            
            # Patch paths and lines
            for elem in root.xpath("//*[local-name()='path' or local-name()='line']", namespaces=ns):
                stroke = elem.attrib.get("stroke", "").strip()
                stroke_width = elem.attrib.get("stroke-width", "").strip()

                if stroke in ["none", "", "white"]:
                    elem.attrib["stroke"] = DEFAULT_STROKE_COLOR
                if stroke_width in ["0", "0.0", ""]:
                    elem.attrib["stroke-width"] = MIN_STROKE_WIDTH
            
            # Patch text elements for visibility
            for elem in root.xpath("//*[local-name()='text']", namespaces=ns):
                fill = elem.attrib.get("fill", "").strip()
                if fill in ["none", "", "white"]:
                    elem.attrib["fill"] = DEFAULT_STROKE_COLOR

            tree.write(svg_file, pretty_print=True, xml_declaration=True, encoding="UTF-8")
            print(f"Patched: {svg_file}")
            
        except Exception as e:
            print(f"Error patching SVG {svg_file}: {e}")
    
    def save_extracted_data(self):
        """Save extracted data to JSON file"""
        output_file = os.path.join(self.output_dir, "extracted_pdf_data.json")
        try:
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump(self.extracted_data, f, indent=2, ensure_ascii=False)
            print(f"Saved extracted data to {output_file}")
        except Exception as e:
            print(f"Error saving extracted data: {e}")
            import traceback
            traceback.print_exc()
    
    def get_text_by_coordinates(self, x, y, tolerance=10):
        """Find text elements near given coordinates"""
        matching_texts = []
        for text_elem in self.extracted_data['text_elements']:
            bbox = text_elem['bbox']
            if isinstance(bbox, list) and len(bbox) >= 4:
                if (bbox[0] - tolerance <= x <= bbox[2] + tolerance and 
                    bbox[1] - tolerance <= y <= bbox[3] + tolerance):
                    matching_texts.append(text_elem)
        return matching_texts
    
    def get_vector_elements_in_area(self, x, y, width, height):
        """Get vector elements within a specified area"""
        matching_vectors = []
        for vector_elem in self.extracted_data['vector_elements']:
            rect = vector_elem['rect']
            if isinstance(rect, dict):
                if (rect.get('x0', 0) >= x and rect.get('y0', 0) >= y and 
                    rect.get('x1', 0) <= x + width and rect.get('y1', 0) <= y + height):
                    matching_vectors.append(vector_elem)
        return matching_vectors

    def classify_vector(self, path, area, width, height):
        """Classify vector elements by type and importance"""
        items = path.get('items', [])
        stroke = path.get('stroke', None)
        fill = path.get('fill', None)
        line_width = path.get('width', 0)

        # Analyze path items to determine type
        if not items:
            return 'empty'

        # Check for text-like elements (very small, thin lines)
        if area < 1.0 and line_width < 0.5:
            return 'detail'

        # Check for major structural elements
        if area > 100 or line_width > 2.0:
            return 'major'

        # Check for electrical symbols (medium size, specific patterns)
        if 5 < area < 100 and (stroke or fill):
            return 'symbol'

        # Check for connection lines (long and thin)
        if width > 20 or height > 20:
            if (width / height > 5) or (height / width > 5):
                return 'connection'

        # Default classification
        if area > 10:
            return 'component'
        else:
            return 'detail'

    def get_vector_priority(self, vector_class, area):
        """Assign priority scores to different vector classes"""
        priority_map = {
            'major': 1000,      # Highest priority - major structural elements
            'symbol': 800,      # High priority - electrical symbols
            'component': 600,   # Medium-high priority - component outlines
            'connection': 400,  # Medium priority - connection lines
            'detail': 200,      # Lower priority - detailed elements
            'empty': 0          # Lowest priority - empty elements
        }

        base_priority = priority_map.get(vector_class, 100)

        # Boost priority based on area (larger elements are more important)
        area_bonus = min(area * 2, 200)  # Cap the area bonus

        return base_priority + area_bonus

def convert_pdf_to_svgs_fallback(pdf_file, output_dir):
    """Fallback method using pdf2svg if available"""
    os.makedirs(output_dir, exist_ok=True)
    try:
        reader = PdfReader(pdf_file)
        page_count = len(reader.pages)

        for i in range(page_count):
            svg_file = os.path.join(output_dir, f"page_{i + 1}.svg")
            subprocess.run(["pdf2svg", pdf_file, svg_file, str(i + 1)], check=True)
            print(f"Converted page {i+1} to {svg_file}")
        return True
    except (subprocess.CalledProcessError, FileNotFoundError) as e:
        print(f"pdf2svg not available or failed: {e}")
        return False

def patch_svg_fallback(svg_file):
    """Fallback SVG patching method"""
    try:
        parser = etree.XMLParser(remove_blank_text=True)
        tree = etree.parse(svg_file, parser)
        root = tree.getroot()

        ns = {"svg": "http://www.w3.org/2000/svg"}
        for elem in root.xpath("//*[local-name()='path' or local-name()='line']", namespaces=ns):
            stroke = elem.attrib.get("stroke", "").strip()
            stroke_width = elem.attrib.get("stroke-width", "").strip()

            if stroke in ["none", "", "white"]:
                elem.attrib["stroke"] = DEFAULT_STROKE_COLOR
            if stroke_width in ["0", "0.0", ""]:
                elem.attrib["stroke-width"] = MIN_STROKE_WIDTH

        tree.write(svg_file, pretty_print=True, xml_declaration=True, encoding="UTF-8")
        print(f"Patched: {svg_file}")
    except Exception as e:
        print(f"Error patching SVG: {e}")

def patch_all_svgs(output_dir):
    """Patch all SVG files in the output directory"""
    for file in os.listdir(output_dir):
        if file.endswith(".svg"):
            patch_svg_fallback(os.path.join(output_dir, file))