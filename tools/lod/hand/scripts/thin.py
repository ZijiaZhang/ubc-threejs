"""The far version of the tool without the backs of its thin plates: thin.py -- <far.glb> <far.glb> <out.glb>"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from far4 import *

b = Building()
b.thin()
b.save()
