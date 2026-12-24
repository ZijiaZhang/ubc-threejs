"""Where the work folder is: the environment variable SHORE, else the nearest folder above this file that holds the height map a/height.npy"""
import os,sys
def home(p=os.path.dirname(os.path.abspath(__file__))):
    if os.environ.get('SHORE'): return os.environ['SHORE'].replace(os.sep,'/')
    while not os.path.exists(p+'/a/height.npy'):
        if os.path.dirname(p)==p: sys.exit('set SHORE to the work folder')
        p=os.path.dirname(p)
    return p.replace(os.sep,'/')
