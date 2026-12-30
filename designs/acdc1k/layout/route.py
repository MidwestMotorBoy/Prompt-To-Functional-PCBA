"""route.py: the kit's router (tools/layout/route/eroute.py, same arguments) with three changes for this large board: the slow swap and knot steps
are skipped (the rip-up negotiation closes the nets), nets of route_order.json go first, and tracks may not cross the power pours."""
import sys,runpy,re
import os; HERE=os.path.dirname(os.path.abspath(__file__)); P=os.path.join(HERE,"../../../tools/layout/route/")
sys.path.insert(0,P); s=open(P+'eroute.py').read()
s=s.replace("    for rnd in range(2):\n        for n in list(failed):\n            if swap(","    for rnd in range(0):\n        for n in list(failed):\n            if swap(")
s=s.replace("    for n in list(failed):\n        if n not in failed or W.pieces(n)[2] < 2: continue\n        left = knot","    for n in []:\n        left = knot")
s=s.replace("    seen = set()\n    for n in list(failed):","    seen = set()\n    for n in []:",1)
# hard list order: nets in ORDER first
s=s.replace("    nets.sort(key=key)\n","    nets.sort(key=key)\n    import json as _j; _o=_j.load(open('ORDERFILE')); nets.sort(key=lambda n:_o.index(W.netname[n]) if W.netname[n] in _o else 999)\n",1)
s=s.replace("    W.stair_on = any(","    W.hard_nets = {W.netid[x] for x in 'LEG_A LEG_C PFC_SW VRECT LINE_NEG SEC_1 SEC_2 SEC_MID RECT_P RECT_N VOUT CLAMP L_IN L_F L_1 L_2 L_3 N N_1 N_2'.split() if x in W.netid}; print('hard pours:', len(W.hard_nets))\n    W.stair_on = any(",1)
s=s.replace("ORDERFILE",os.path.join(HERE,"route_order.json")); sys.argv[0]=P+"eroute.py"
exec(compile(s,P+'eroute.py','exec'),{'__name__':'__main__','__file__':P+'eroute.py'})
