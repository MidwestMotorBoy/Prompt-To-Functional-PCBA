"""drcdiff.py <before_drc.json> <after_drc.json> : what the cleanup added (errors, unconnected, dangling)"""
import sys, json, collections
a, b = (json.load(open(f)) for f in sys.argv[1:3])
def summ(d):
    return dict(errors=sum(1 for v in d['violations'] if v['severity'] == 'error'), unconnected=len(d.get('unconnected_items', [])),
                types=collections.Counter(v['type'] for v in d['violations'] if v['severity'] == 'error' or v['type'] in ('track_dangling', 'via_dangling', 'connection_width')))
sa, sb = summ(a), summ(b)
print('before', sa['errors'], 'errors', sa['unconnected'], 'unconnected', dict(sa['types']))
print('after ', sb['errors'], 'errors', sb['unconnected'], 'unconnected', dict(sb['types']))
