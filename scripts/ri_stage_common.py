"""Authenticated source readers and zero-aware directional stage comparisons."""
import csv,collections,hashlib,io,math,urllib.request
def get(rec,name,sha,size):
    url='https://zenodo.org/api/records/'+str(rec)+'/files/'+name+'/content'
    with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'BALANCE-source-audit/1.0'}),timeout=40) as r:b=r.read(size+1)
    if len(b)!=size or hashlib.sha256(b).hexdigest()!=sha:raise ValueError('source byte mismatch')
    return list(csv.DictReader(io.StringIO(b.decode('utf-8-sig'),newline='')))
def group(a,key):
    g=collections.defaultdict(list)
    for r in a:g[key(r)].append(r)
    return dict(g)
def num(v,integer=True):
    if v is None or v.strip().lower() in ('','na','nan','n/a'):return None
    x=float(v)
    if not math.isfinite(x) or x<0 or integer and int(x)!=x:raise ValueError('bad number '+str(v))
    return int(x) if integer else x
def sgn(a,b,tol=1e-12):
    return int(a>b+tol)-int(b>a+tol)
def lnratio(a,b):
    return math.log(a/b) if a>0 and b>0 else None
def contrast(a,b):
    # a,b = standardized upstream and conditional downstream responses.
    u,v=a;U,V=b
    y,z=u*v,U*V
    p,q,r=sgn(u,U),sgn(v,V),sgn(y,z)
    l1,l2,lt=lnratio(u,U),lnratio(v,V),lnratio(y,z)
    return {'relative_upstream_A':u,'relative_upstream_B':U,'relative_conditional_A':v,'relative_conditional_B':V,
      'relative_cumulative_A':y,'relative_cumulative_B':z,'upstream_sign':p,'conditional_sign':q,'cumulative_sign':r,
      'opposing_components':p*q<0,'cumulative_reversal':p*r<0,
      'conditional_zero_either':min(v,V)==0,'cumulative_zero_either':min(y,z)==0,
      'log_upstream':l1,'log_conditional':l2,'log_cumulative':lt,
      'mean_relative_cumulative':(y+z)/2,'absolute_cumulative_difference':abs(y-z),
      'relative_cumulative_asymmetry':abs(y-z)/(y+z) if y+z>0 else None}
