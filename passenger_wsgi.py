import sys
import os

# Adds the current directory to python path
sys.path.insert(0, os.path.dirname(__file__))

from run import app as application
