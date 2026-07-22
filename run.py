"""Entry point for Exitium."""

import sys
import os

# Ensure we're in the right directory
os.chdir(os.path.dirname(os.path.abspath(__file__)))

from app import main

if __name__ == "__main__":
    main()
