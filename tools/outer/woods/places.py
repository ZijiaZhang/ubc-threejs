"""Folders, zones and lines shared by the tools of the outer woods."""
import json,os
from pathlib import Path
import numpy as np
S=os.environ.get('SCRATCH',str(Path(__file__).resolve().parents[5])).replace('\\','/')+'/'
os.environ.setdefault('SHORE',S+'shore') # where the tools of the beach woods find their leaf sheet
OUT=S+'outer/b/'; PAGE='D:/UBC/ubc-threejs/public/'; WEB=str(Path(__file__).resolve().parents[3]).replace('\\','/')+'/'
if not os.path.exists(WEB+'public/outer'): WEB=S+'outer/web/'
X0,Z0,NX,NZ=200,-1536,2104,4864 # 1 m grid of the outer map
