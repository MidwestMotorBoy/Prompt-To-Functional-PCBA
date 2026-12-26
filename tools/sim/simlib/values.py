"""Part values from netlist.json value strings: '10.2k', '47n 50V', '33u 2.6A', '47m 1%', '4.7R', '1M', '100u 35V'."""
import re

_MULT = {"f": 1e-15, "p": 1e-12, "n": 1e-9, "u": 1e-6, "µ": 1e-6, "m": 1e-3, "": 1.0, "R": 1.0, "r": 1.0,
         "k": 1e3, "K": 1e3, "M": 1e6, "Meg": 1e6, "G": 1e9}
_NUM = re.compile(r"^\s*([0-9]*\.?[0-9]+)\s*(Meg|[fpnuµmRrkKMG]?)([0-9]*)")


def parse(value):
    """First token of a value string -> float in base units. '4k7' and '4R7' style is accepted. Raises ValueError."""
    if isinstance(value, (int, float)):
        return float(value)
    tok = str(value).strip().split()[0]
    m = re.match(r"^([0-9]+)(Meg|[fpnuµmRrkKMG])([0-9]+)$", tok)          # 4k7, 4R7
    if m:
        return float(m.group(1) + "." + m.group(3)) * _MULT[m.group(2)]
    m = _NUM.match(tok)
    if not m or m.group(3):
        raise ValueError("cannot read a value from %r" % value)
    rest = tok[m.end():]
    if rest and not re.match(r"^(F|H|Ohm|ohm|Ω|V|A|W|%)?$", rest):
        raise ValueError("cannot read a value from %r" % value)
    return float(m.group(1)) * _MULT[m.group(2)]


def spice(x):
    """Float -> a SPICE number that ngspice reads exactly (plain exponent form)."""
    return "%.6g" % x
