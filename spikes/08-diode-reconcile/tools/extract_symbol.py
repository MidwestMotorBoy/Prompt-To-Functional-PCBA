"""Write one KiCad symbol (extends resolved) as a single-symbol .kicad_sym file for a Zener Symbol(library=...).
usage: extract_symbol.py <Lib> <Name> <out.kicad_sym>   (SYMBOL_DIRS as for spike 01)"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../01-blocks-as-code/design"))
import symlib
from draw import dump
lib, name, out = sys.argv[1:4]
s = symlib.flat(lib, name)
open(out, "w").write('(kicad_symbol_lib (version 20241209) (generator "spike08_extract")\n' + dump(s) + "\n)\n")
