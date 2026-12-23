"""Discover bounded, declarative controls, never execute mod-supplied code."""
import hashlib
import json
import math
import re
import struct
from collections import defaultdict
from decimal import Decimal
from pathlib import Path, PurePosixPath
from catalog import C, INDEX, slot
from tags import props

LIMIT = 256_000
MOD_ID = re.compile(r"^[A-Za-z0-9_.%+-]{1,100}$")
IDENT = re.compile(r"^[A-Za-z0-9_.-]{1,100}$")
HASH = re.compile(r"^[0-9a-f]{64}$")
MAX_CONTROLS = 64
MAX_DISCOVERED = 200
# Deliberately exclude engine infrastructure and item lists, even if a manifest asks.
PROTECTED = ('backpackrail', 'astrocorpse', 't2printeritemlist', 'basegameinitialknownitemlist',
             'printer_breadboards', 'megaxplatform', 'expandedcanisters', '/integrator/', '/maps/')
def require(ok, msg):
    if not ok: raise ValueError(msg)
def hash_bytes(data): return hashlib.sha256(data).hexdigest()
def valid_id(mid):
    return isinstance(mid, str) and MOD_ID.fullmatch(mid) and '..' not in mid and mid not in ('.','..')
def safe_relative(path):
    return isinstance(path, str) and len(path) < 300 and not any(c in path for c in '\\:\x00') and all(p not in ('','.','..') for p in path.split('/'))
def inside(root, relative):
    require(safe_relative(relative), 'unsafe relative path')
    root=Path(root).resolve(); current=root
    for name in relative.split('/'):
        current=current/name
        require(not current.is_symlink() and current.resolve().is_relative_to(root), 'linked or escaped target')
    return current
def no_duplicates(pairs):
    result={}
    for key,value in pairs:
        if key in result: raise ValueError('duplicate JSON key')
        result[key]=value
    return result
def strict_json(raw):
    require(len(raw)<=LIMIT, 'JSON exceeds size limit')
    return json.loads(raw.decode('utf-8-sig'), object_pairs_hook=no_duplicates,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError('non-finite JSON number')))
def load(path):
    require(path.is_file() and path.stat().st_size<=LIMIT, 'missing or oversized JSON')
    return strict_json(path.read_bytes())
def number(v):
    require(type(v) in (int,float) and math.isfinite(v) and abs(v)<=1_000_000,'invalid numeric range')
    return Decimal(str(v))
def control(mid, identity, label, typ, cur, low=None, high=None, step=None):
    require(typ in ('boolean','integer','number'),'only boolean, integer and number are supported')
    require(isinstance(label,str) and 0<len(label)<=80 and all(ord(c)>=32 and ord(c)<127 for c in label),'use a short printable ASCII label')
    if typ=='boolean':
        require(type(cur) is bool,'boolean value expected')
        cur,low,high,step=int(cur),0,1,1
        label=(label+' (0 off, 1 on)')[:100]
    else:
        if typ=='integer':require(type(cur) is int and all(type(v) is int for v in (low,high,step)), 'integer value and limits expected')
        a,b,s,x=map(number,(low,high,step,cur))
        require(a<b and a<=x<=b and s>=Decimal('.01') and s<=b-a,'invalid bounds or step')
        require(all(v%s==0 for v in (a,b,x)),'bounds and current value must align to the slider step')
        require(s==s.quantize(Decimal('.01')),'steps finer than two decimal places are unsupported')
        require(max(abs(a),abs(b))*Decimal(2)**-23 <= s/2,'range/step cannot be represented by native float sliders')
    # Include the contract in the identity so old selections cannot silently apply to changed bounds.
    key='external:'+hash_bytes(json.dumps([mid,identity,typ,low,high,step,cur],sort_keys=True).encode())
    return C(key,label,cur,low,high,step)
def json_display_controls(mid, config, schema, filename):
    """Support an intentionally small JSON Schema subset; no refs, conditions or composed schemas."""
    require(isinstance(schema,dict) and schema.get('type')=='object' and isinstance(config,dict),'config/schema must be an object')
    results=[]
    def visit(value, spec, path, depth):
        require(depth<=8 and isinstance(spec,dict),'invalid schema node')
        typ=spec.get('type')
        annotations={'$schema','title','description','default','examples','comment','$comment'}
        if typ=='object':
            allowed=annotations|{'type','properties','required','additionalProperties'}
            require(not set(spec)-allowed,'schema has unsupported conditional or cross-field constraints')
            require(isinstance(value,dict) and isinstance(spec.get('properties'),dict),'object schema expected')
            for k,child in spec['properties'].items():
                if k in value and isinstance(k,str) and IDENT.fullmatch(k):
                    visit(value[k],child,path+[k],depth+1)
            return
        # Unsupported field types don't become invented controls.
        if typ not in ('boolean','integer','number'):return
        allowed=annotations|{'type','minimum','maximum','multipleOf'}
        if set(spec)-allowed:return
        try:
            step=spec.get('multipleOf',1 if typ=='integer' else None)
            if typ!='boolean' and ('minimum' not in spec or 'maximum' not in spec or step is None):return
            c=control(mid,[filename,path],spec.get('title',path[-1] if path else 'Value'),typ,value,
                      spec.get('minimum'),spec.get('maximum'),step)
        except ValueError:return
        results.append((c,dict(kind='json',pointer=path,type=typ)))
    visit(config,schema,[],0)
    require(len(results)<=MAX_CONTROLS,'too many controls')
    return results
def lookup(doc,pointer):
    require(pointer and all(isinstance(k,str) and IDENT.fullmatch(k) for k in pointer),'invalid config pointer')
    cursor=doc
    for k in pointer[:-1]:
        require(isinstance(cursor,dict) and k in cursor,'config pointer missing')
        cursor=cursor[k]
    require(isinstance(cursor,dict) and pointer[-1] in cursor,'config pointer missing')
    return cursor,pointer[-1]
def write_config(original, rules, selected, controls):
    data=strict_json(original); changed=False
    for key,r in rules.items():
        if key not in selected:continue
        c=controls[key]; current=selected[key]; container,field=lookup(data,r['pointer'])
        typ=r['type']; new=bool(current) if typ=='boolean' else int(current) if typ=='integer' else float(current)
        if float(current)!=float(c.initial):
            container[field]=new; changed=True
    if not changed:return original
    return (json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False)+'\n').encode('utf-8')
def safe_asset(path):
    return safe_relative(path) and path.startswith('Astro/Content/') and path.endswith('.uasset') and not any(s in path.casefold() for s in PROTECTED)
def pak_rules(mid, version, manifest, source, read, work, contents):
    """A declarative manifest identifies exact existing tagged properties and payload hashes.
    Never accepts offsets, commands, binary patches, arbitrary asset paths or executable scripts.
    """
    require(isinstance(manifest,dict) and set(manifest)=={'schema_version','mod_id','mod_version','settings'},'unexpected adapter fields')
    require(manifest['schema_version']==1 and manifest['mod_id']==mid and manifest['mod_version']==version and bool(version),'adapter identity/version mismatch')
    specs=manifest['settings']; require(isinstance(specs,list) and 0<len(specs)<=MAX_CONTROLS,'invalid adapter settings')
    result=[];seen=set();seen_keys=set();current_paths={}
    for a in specs:
        requires={'key','label','type','min','max','step','default','asset','uasset_sha256','uexp_sha256','property','count'}
        require(isinstance(a,dict) and set(a)==requires,'unexpected setting fields')
        key,path,prop,typ=a['key'],a['asset'],a['property'],a['type']
        require(isinstance(key,str) and IDENT.fullmatch(key) and isinstance(prop,str) and IDENT.fullmatch(prop),'invalid setting or property')
        require(key not in seen_keys and (path,prop) not in seen,'duplicate target');seen.add((path,prop));seen_keys.add(key)
        require(safe_asset(path) and typ in ('integer','number') and type(a['count']) is int and 1<=a['count']<=64,'unsupported asset, type or match count')
        exp=path[:-7]+'.uexp'
        require(path in contents[source] and exp in contents[source],'target asset not in its own mod')
        require(not any(path[:-7]+x in contents[source] for x in ('.ubulk','.uptnl')),'bulk asset unsupported')
        require(not any({path.casefold(),exp.casefold()}&{f.casefold() for f in files} for name,files in contents.items() if name!=source),'asset override conflict')
        pair=(a['uasset_sha256'],a['uexp_sha256'])
        require(all(isinstance(h,str) and HASH.fullmatch(h) for h in pair),'invalid asset fingerprints')
        if path in current_paths:require(current_paths[path][1]==pair,'contradictory fingerprints')
        else:
            raw1,raw2=read(source,path),read(source,exp)
            require(hash_bytes(raw1)==pair[0] and hash_bytes(raw2)==pair[1],'asset fingerprint mismatch')
            local=work/hash_bytes(path.encode())[:12]/'asset.uasset';local.parent.mkdir(parents=True,exist_ok=True)
            local.write_bytes(raw1);local.with_suffix('.uexp').write_bytes(raw2);current_paths[path]=(list(props(local)),pair)
        expected=a['default'];c=control(mid,[key,path,prop,pair],a['label'],typ,expected,a['min'],a['max'],a['step'])
        fmt='i' if typ=='integer' else 'f'; found=[v for n,o,f,v in current_paths[path][0] if n==prop and f==fmt]
        require(len(found)==a['count'] and all(abs(v-expected)<1e-4 for v in found),'tagged property count/default mismatch')
        result.append((c,dict(kind='pak',source=source,asset=path,property=prop,fmt=fmt,count=a['count'],default=expected,hashes=list(pair))))
    return result
def discover(game, registered, native, active, contents, metadata, read, adapter_dir, work):
    """Return new pages, rules, and concise skip reasons. Only registered mod IDs eligible."""
    pages={};rules={};skips={}
    game=Path(game).resolve()
    roots=('Astro/Binaries/Win64/ue4ss/Mods','Astro/Content/Paks/LogicMods/UE4SS')
    occupied=set(registered)&(set(native)|set(active))
    by_id=defaultdict(list)
    for name,m in metadata.items():
        if isinstance(m,dict) and valid_id(m.get('mod_id')):by_id[m['mod_id']].append((name,m))
    aliases=defaultdict(int)
    for mid in registered:
        if valid_id(mid):aliases[mid.casefold()]+=1
    for mid in sorted(m for m in registered if valid_id(m)):
        if mid in occupied:continue
        if aliases[mid.casefold()]>1:skips[mid]='ambiguous case-insensitive mod ID';continue
        try:
            pairs=[]
            # Only direct registered-mod folders and documented exact filenames.
            for relroot in roots:
                root=inside(game,relroot+'/'+mid)
                if not root.is_dir():continue
                for file in ('options.json','config.json'):
                    actual=inside(root,file);schema=inside(root,file[:-5]+'.schema.json')
                    if actual.is_file() and schema.is_file():
                        raw=actual.read_bytes() if actual.stat().st_size<=LIMIT else b''
                        found=json_display_controls(mid,strict_json(raw),load(schema),str(actual.relative_to(game).as_posix()))
                        for c,r in found:
                            r.update(file=actual.relative_to(game).as_posix(),source_sha=hash_bytes(raw))
                            pairs.append((c,r))
            archives=by_id.get(mid,[])
            require(len(archives)<=1,'duplicate mod archives')
            if archives:
                name,m=archives[0];embedded='native_mod_options.json' in contents[name]
                ext=inside(adapter_dir,mid+'.json') if adapter_dir.is_dir() else None
                external=ext is not None and ext.is_file()
                require(not (embedded and external),'two adapter manifests; remove duplicate')
                if embedded or external:
                    manifest=strict_json(read(name,'native_mod_options.json')) if embedded else load(ext)
                    pairs+=pak_rules(mid,m.get('version'),manifest,name,read,work/hash_bytes(mid.encode())[:12],contents)
            require(len(pairs)<=MAX_CONTROLS,'too many controls for one page')
            used=set(rules)|set(INDEX)
            require(all(c.key not in used for c,r in pairs) and len({c.key for c,r in pairs})==len(pairs),'duplicate control identity')
            proposed=[c for c,r in pairs]
            require(len({slot(c) for c in proposed}|{slot(c) for _,c in INDEX.values()}|{slot(c) for cs in pages.values() for c in cs})==len(proposed)+len(INDEX)+len(rules),'save slot collision')
            require(len(rules)+len(pairs)<=MAX_DISCOVERED,'discovery control limit reached')
            if pairs:
                pages[mid]=proposed;rules.update((c.key,r) for c,r in pairs)
            else:skips[mid]='no supported bounded schema or verified adapter'
        except (ValueError,RuntimeError,OSError,TypeError,KeyError,struct.error,IndexError,OverflowError) as e:
            skips[mid]='discovery rejected: '+str(e)[:250]
    return pages,rules,skips
def patch_asset(raw, prop_list, rules, selected):
    result=bytearray(raw); report={}
    for key,r in rules.items():
        if key not in selected:continue
        matches=[(offset,old) for name,offset,fmt,old in prop_list if name==r['property'] and fmt==r['fmt']]
        require(len(matches)==r['count'] and all(abs(old-r['default'])<1e-4 for offset,old in matches),'verified property changed')
        for offset,old in matches:
            require(0<=offset<=len(raw)-4,'property outside asset')
            val=int(selected[key]) if r['fmt']=='i' else float(selected[key])
            result[offset:offset+4]=struct.pack('<'+r['fmt'],val)
        report[key]=len(matches)
    return bytes(result),report
