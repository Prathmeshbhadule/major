"""
Pytest configuration file. Adds project root to sys.path for test discovery.
"""

import sys
import os

sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))
