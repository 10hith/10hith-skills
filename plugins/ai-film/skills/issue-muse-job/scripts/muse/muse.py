import json,subprocess,sys
r=subprocess.run(['agent-desktop','snapshot','--app','Muse','--compact','--timeout-ms','20000'],capture_output=True,text=True).stdout
d=json.loads(r)
out=[]
def w(n,k=0):
    a=n.get('name') or '';v=n.get('value');v='' if v is None or str(v)==a else ' = '+str(v)[:120]
    if a or v or n.get('ref_id'): out.append(' '*(k//3)+n.get('role','')+' '+(n.get('ref_id') or '')+' '+a[:1500]+v)
    for c in n.get('children',[]): w(c,k+1)
if d['ok']:
    w(d['data']['tree']); print('\n'.join(out[-int(sys.argv[1]) if len(sys.argv)>1 else -80:]))
else: print(r)
