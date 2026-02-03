#!/usr/bin/env python3
"""
Setup script for PDF to SVG conversion environment.
Creates a virtual environment and installs all necessary dependencies.
"""

import os
import sys
import subprocess
import venv
from pathlib import Path

def create_virtual_environment():
    """Create a virtual environment in the current directory."""
    venv_path = Path("venv")
    
    if venv_path.exists():
        print("Virtual environment already exists. Removing old one...")
        import shutil
        shutil.rmtree(venv_path)
    
    print("Creating virtual environment...")
    venv.create(venv_path, with_pip=True)
    
    return venv_path

def get_pip_executable(venv_path):
    """Get the pip executable path for the virtual environment."""
    if os.name == 'nt':  # Windows
        return venv_path / "Scripts" / "pip.exe"
    else:  # Unix-like systems
        return venv_path / "bin" / "pip"

def get_python_executable(venv_path):
    """Get the python executable path for the virtual environment."""
    if os.name == 'nt':  # Windows
        return venv_path / "Scripts" / "python.exe"
    else:  # Unix-like systems
        return venv_path / "bin" / "python"

def install_packages(python_executable):
    """Install required Python packages."""
    packages = [
        "lxml",
        "PyPDF2",
        "pdf2image",  # Alternative to pdf2svg
        "cairosvg",   # For SVG processing
        "pillow",     # Image processing
        "reportlab",  # PDF generation/manipulation
    ]
    
    # Try to upgrade pip using python -m pip instead of direct pip call
    print("Upgrading pip...")
    try:
        subprocess.run([str(python_executable), "-m", "pip", "install", "--upgrade", "pip"], check=True)
    except subprocess.CalledProcessError:
        print("Warning: Could not upgrade pip, continuing with current version...")
    
    print("Installing required packages...")
    for package in packages:
        print(f"Installing {package}...")
        subprocess.run([str(python_executable), "-m", "pip", "install", package], check=True)

def create_activation_scripts(venv_path):
    """Create convenient activation scripts."""
    
    # Windows batch file
    activate_bat = Path("activate_env.bat")
    with open(activate_bat, 'w') as f:
        f.write(f'@echo off\n')
        f.write(f'call "{venv_path}\\Scripts\\activate.bat"\n')
        f.write(f'echo Virtual environment activated!\n')
        f.write(f'echo Run "python Main.py" to execute the PDF converter\n')
    
    # PowerShell script
    activate_ps1 = Path("activate_env.ps1")
    with open(activate_ps1, 'w') as f:
        f.write(f'& "{venv_path}\\Scripts\\Activate.ps1"\n')
        f.write(f'Write-Host "Virtual environment activated!" -ForegroundColor Green\n')
        f.write(f'Write-Host "Run \'python Main.py\' to execute the PDF converter" -ForegroundColor Yellow\n')
    
    # Unix shell script
    activate_sh = Path("activate_env.sh")
    with open(activate_sh, 'w') as f:
        f.write(f'#!/bin/bash\n')
        f.write(f'source "{venv_path}/bin/activate"\n')
        f.write(f'echo "Virtual environment activated!"\n')
        f.write(f'echo "Run \'python Main.py\' to execute the PDF converter"\n')
    
    # Make shell script executable on Unix-like systems
    if os.name != 'nt':
        os.chmod(activate_sh, 0o755)
    
    print(f"Created activation scripts:")
    print(f"  - Windows: activate_env.bat")
    print(f"  - PowerShell: activate_env.ps1")
    print(f"  - Unix/Linux: activate_env.sh")

def create_requirements_file():
    """Create a requirements.txt file for future reference."""
    requirements = [
        "lxml>=4.9.0",
        "PyPDF2>=3.0.0",
        "pdf2image>=1.16.0",
        "cairosvg>=2.5.0",
        "pillow>=9.0.0",
        "reportlab>=3.6.0",
    ]
    
    with open("requirements.txt", 'w') as f:
        for req in requirements:
            f.write(f"{req}\n")
    
    print("Created requirements.txt file")

def main():
    """Main setup function."""
    print("=== PDF to SVG Converter Environment Setup ===")
    print()
    
    try:
        # Create virtual environment
        venv_path = create_virtual_environment()
        
        # Get executables
        python_exe = get_python_executable(venv_path)
        
        # Install packages
        install_packages(python_exe)
        
        # Create activation scripts
        create_activation_scripts(venv_path)
        
        # Create requirements file
        create_requirements_file()
        
        print()
        print("=== Setup Complete! ===")
        print()
        print("To use the environment:")
        print("1. Activate the virtual environment:")
        if os.name == 'nt':  # Windows
            print("   - PowerShell: .\\activate_env.ps1")
            print("   - Command Prompt: activate_env.bat")
        else:
            print("   - source activate_env.sh")
        print()
        print("2. Run the PDF converter:")
        print("   python Main.py")
        print()
        print("Note: The Main.py script has been updated to work without pdf2svg")
        
    except subprocess.CalledProcessError as e:
        print(f"Error during setup: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"Unexpected error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()