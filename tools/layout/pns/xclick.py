# xclick.py x,y | r:x,y (right) | key:[shift+|ctrl+|alt+]<keysym> | sleep:<s> ...: click or press keys on DISPLAY via XTEST (no xdotool needed)
import sys, time
from Xlib import display, X, XK
from Xlib.ext import xtest
d = display.Display()
for a in sys.argv[1:]:
    if a.startswith('key:'):
        ks = a[4:].split('+'); mods = [d.keysym_to_keycode(XK.string_to_keysym({'shift': 'Shift_L', 'ctrl': 'Control_L', 'alt': 'Alt_L'}[m])) for m in ks[:-1]]
        kc = d.keysym_to_keycode(XK.string_to_keysym(ks[-1]))
        for m in mods: xtest.fake_input(d, X.KeyPress, m)
        xtest.fake_input(d, X.KeyPress, kc); xtest.fake_input(d, X.KeyRelease, kc)
        for m in mods: xtest.fake_input(d, X.KeyRelease, m)
    elif a.startswith('sleep:'):
        d.sync(); time.sleep(float(a[6:])); continue
    else:
        mv = a.startswith('m:'); btn = 3 if a.startswith('r:') else 1; a = a[2:] if a[:2] in ('r:', 'm:') else a
        x, y = map(int, a.split(','))
        xtest.fake_input(d, X.MotionNotify, x=x, y=y); d.sync(); time.sleep(0.1)
        if mv: continue
        xtest.fake_input(d, X.ButtonPress, btn); xtest.fake_input(d, X.ButtonRelease, btn)
    d.sync(); time.sleep(0.3)
