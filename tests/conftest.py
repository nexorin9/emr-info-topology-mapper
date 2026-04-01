"""
pytest configuration for EMR-Info-Topology-Mapper tests
"""
import sys
import os

# Add src to path for package-style imports
src_path = os.path.join(os.path.dirname(__file__), '..', 'src')
if src_path not in sys.path:
    sys.path.insert(0, src_path)