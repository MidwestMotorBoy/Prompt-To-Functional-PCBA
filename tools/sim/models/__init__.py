"""Averaged converter models. Each module has NAME, PARAMS (what it needs, with units), validity(p, op) and
deck(p, analysis) -> ngspice deck text. analysis 'loop' writes loop.txt (freq, re T, im T) and prints the operating
point as RESULT lines; 'startup' runs a large-signal start from 0 V and prints peaks."""
