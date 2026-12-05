"""Expected boot trees are derived before admitting installation from qualified objects."""
import hashlib,json
FIELDS=('Path','Mode','UID','GID','Links','Bytes','Content','Target','Attrs')
def tree_hash(tree):
    digest=hashlib.sha256()
    for path in sorted(tree):
        obj=tree[path]
        if obj['Path']!=path or set(obj)!=set(FIELDS):raise ValueError('unexpected tree record')
        line=json.dumps({k:obj[k] for k in FIELDS},separators=(',',':'),ensure_ascii=False)
        for source,escaped in (('&','\\u0026'),('<','\\u003c'),('>','\\u003e'),('\u2028','\\u2028'),('\u2029','\\u2029')):
            line=line.replace(source,escaped)
        digest.update(line.encode()+b'\n')
    return digest.digest()
def post_tree(base,rules,body,config):
    tree=base.copy()
    for path,rule in rules.items():
        value=rule['expected']
        if value is None:del tree[path]
        elif isinstance(value,dict):tree[path]=value
        else:
            if (value,path)==('generated-body','var/www/s22-apt-server/retained.txt'):data=body
            elif (value,path)==('generated-config','etc/lighttpd/lighttpd.conf'):data=config
            else:raise ValueError('unbound generated object')
            tree[path]=dict(Path=path,Mode=0o100644,UID=0,GID=0,Links=1,Bytes=len(data),Content=hashlib.sha256(data).hexdigest(),Target='',Attrs='')
    return tree_hash(tree)
