#!/usr/bin/env python3
"""產生 F40 near (Start-16.bin) + far (Mesh-3.bin) 的整合暫存封裝並驗證；絕不寫入 repo 共用檔。"""
import argparse, hashlib, json, struct, subprocess, tempfile
from pathlib import Path
import numpy as np
from build_f40 import ROOT, REPO, NAMES, BASE, decode, sha

def base(name):
    return subprocess.check_output(['git', '-C', str(REPO), 'show', f'{BASE}:{name}'])

def require(ok, msg):
    if not ok:
        raise SystemExit('驗證失敗：' + msg)

def encode_length(out, n):
    while n >= 255:
        out.append(255); n -= 255
    out.append(n)

def pack(data):
    n, c = struct.unpack_from('<II', data, 0)
    stride = int((len(data) - 20 - 12 * n) / c)
    assert stride in (2, 4)
    raw = np.frombuffer(data, np.uint8)
    lanes = bytearray(data[:20])
    for start, count, width in [(20, n, 12), (20 + 12 * n, c, stride)]:
        block = np.array(raw[start:start + count * width]).reshape(count, width).copy()
        if width != 12:
            prev = np.zeros_like(block); prev[1:] = block[:-1]
            block = (block.astype(np.int16) - prev.astype(np.int16)).astype(np.uint8)
        lanes.extend(block.T.copy().tobytes())
    lanes = bytes(lanes)
    out = bytearray(); table = {}; i = 0; literal = 0; size = len(lanes)
    while i + 4 <= size:
        key = lanes[i:i + 4]; prev = table.get(key, -1); table[key] = i
        if prev >= 0 and 0 < i - prev <= 65535:
            length = 4
            while i + length < size and lanes[prev + length] == lanes[i + length]:
                length += 1
            lit = lanes[literal:i]; ll = len(lit); ml = length - 4
            out.append((min(ll, 15) << 4) | min(ml, 15))
            if ll >= 15: encode_length(out, ll - 15)
            out.extend(lit)
            offset = i - prev
            out.extend((offset & 255, offset >> 8))
            if ml >= 15: encode_length(out, ml - 15)
            i += length; literal = i
        else:
            i += 1
    if literal < size:
        lit = lanes[literal:]
        out.append(min(len(lit), 15) << 4)
        if len(lit) >= 15: encode_length(out, len(lit) - 15)
        out.extend(lit)
    h = 2166136261
    for b in data:
        h = ((h ^ b) * 16777619) & 0xffffffff
    return bytes(out), [len(data), h]

def parse_obj(s, name):
    start = s.index(name + '=') + len(name) + 1
    obj, end = json.JSONDecoder().raw_decode(s[start:])
    return obj, start, start + end

def replace_entry(s, objname, key, value):
    obj, a, b = parse_obj(s, objname)
    section = s[a:b]
    token = json.dumps(key, ensure_ascii=False) + ':'
    assert section.count(token) == 1, (objname, key)
    i = section.index(token) + len(token)
    _, end = json.JSONDecoder().raw_decode(section[i:])
    section = section[:i] + json.dumps(value, ensure_ascii=False, separators=(',', ':')) + section[i + end:]
    return s[:a] + section + s[b:]

VERIFY_JS = r"""
const fs=require('fs'),vm=require('vm'),path=require('path'),crypto=require('crypto');
const dir=process.argv[1];
const s=fs.readFileSync(path.join(dir,'packages.js'),'utf8');
function obj(name){const m=new RegExp('(?:const |,)'+name+'=').exec(s);if(!m)throw Error(name);
 const a=m.index+m[0].length;let d=0;
 for(let i=a;i<s.length;i++){if(s[i]==='{')d++;else if(s[i]==='}'&&--d===0)return JSON.parse(s.slice(a,i+1));}
 throw Error(name);}
const manifest=obj('manifest'),records=obj('meshRecords'),versions=obj('versions');
const a=s.indexOf('function unpackMesh('),b=s.indexOf('// Keep packed geometry',a);
const unpack=vm.runInNewContext(s.slice(a,b)+';unpackMesh');
const out={};
for(const packName of ['Start-16.bin','Mesh-3.bin']){
 const bundle=fs.readFileSync(path.join(dir,packName));
 const entries=Object.entries(manifest).filter(([k,v])=>v[0]===packName).sort((x,y)=>x[1][1]-y[1][1]);
 let cursor=0;out[packName]={};
 for(const [k,[f,o,n]] of entries){
  if(o!==cursor||n<=0||o+n>bundle.length)throw Error('偏移或長度錯誤 '+k);
  const packed=bundle.subarray(o,o+n);cursor=o+n;
  const raw=records[k]?Buffer.from(unpack(new Uint8Array(packed),...records[k])):packed;
  out[packName][k]={offset:o,packedBytes:n,decodedBytes:raw.length,
   packedSha256:crypto.createHash('sha256').update(packed).digest('hex'),
   decodedSha256:crypto.createHash('sha256').update(raw).digest('hex')};
 }
 if(cursor!==bundle.length)throw Error(packName+' 總長度與 manifest 不符');
 const bv=crypto.createHash('sha256').update(bundle).digest('hex').slice(0,16);
 if(versions[packName]!==packName+'?v='+bv)throw Error(packName+' 快取版本不符');
}
const index=fs.readFileSync(path.join(dir,'index.html'),'utf8');
const pv=crypto.createHash('sha256').update(s).digest('hex').slice(0,16);
if(!index.includes('packages.js?v='+pv))throw Error('index.html packages.js 版本不符');
console.log(JSON.stringify(out));
"""

def verify(d):
    p = subprocess.run(['node', '-e', VERIFY_JS, str(d)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    require(p.returncode == 0, p.stderr.strip() or '解碼失敗')
    return json.loads(p.stdout)

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--out', type=Path, help='repo 以外、尚不存在或空的輸出目錄')
    ap.add_argument('--source', type=Path, help='整合時讀取的目錄；省略則讀取基準 6f4e82f')
    args = ap.parse_args()
    if args.out:
        out = args.out.resolve()
        require(out != REPO.resolve() and REPO.resolve() not in out.parents, '輸出目錄不可位於 repo 內')
        require(not out.exists() or (out.is_dir() and not any(out.iterdir())), '輸出目錄必須尚不存在或為空')
        out.mkdir(parents=True, exist_ok=True)
    else:
        out = Path(tempfile.mkdtemp(prefix='f40-integration-')).resolve()

    names = ['Start-16.bin', 'Mesh-3.bin', 'packages.js', 'index.html']
    src = {n: ((args.source / n).read_bytes() if args.source else base(n)) for n in names}
    before_dir = out / 'source'; before_dir.mkdir()
    for n, b in src.items():
        (before_dir / n).write_bytes(b)
    before = verify(before_dir)

    packages = src['packages.js'].decode()
    index = src['index.html'].decode()
    outputs = {}
    summary = {}

    for lod, pack_name, key in [('near', 'Start-16.bin', 'media/car16.bin'), ('far', 'Mesh-3.bin', 'media/far16.bin')]:
        manifest = parse_obj(packages, 'manifest')[0]
        records = parse_obj(packages, 'meshRecords')[0]
        folder, offset, length = manifest[key]
        require(folder == pack_name, f'{key} 不在 {pack_name}')
        candidate = (ROOT / 'media' / NAMES[lod]).read_bytes()
        if key in records:
            encoded, record = pack(candidate)
            packages = replace_entry(packages, 'meshRecords', key, record)
        else:
            encoded, record = candidate, None
        delta = len(encoded) - length
        bundle = src[pack_name]
        rebuilt = bundle[:offset] + encoded + bundle[offset + length:]
        for k, val in manifest.items():
            if val[0] != pack_name:
                continue
            nv = list(val)
            if k == key:
                nv[2] = len(encoded)
            elif val[1] > offset:
                nv[1] = val[1] + delta
            if nv != val:
                packages = replace_entry(packages, 'manifest', k, nv)
        packages = replace_entry(packages, 'versions', pack_name, pack_name + '?v=' + sha(rebuilt)[:16])
        outputs[pack_name] = rebuilt
        summary[lod] = dict(
            package=pack_name, key=key, offset=offset, delta=delta,
            originalPackedBytes=length, originalPackedSha256=before[pack_name][key]['packedSha256'],
            originalDecodedBytes=before[pack_name][key]['decodedBytes'], originalDecodedSha256=before[pack_name][key]['decodedSha256'],
            newPackedBytes=len(encoded), newPackedSha256=sha(encoded),
            newDecodedBytes=len(candidate), newDecodedSha256=sha(candidate),
            meshRecord=record,
            originalBundleBytes=len(bundle), originalBundleSha256=sha(bundle),
            newBundleBytes=len(rebuilt), newBundleSha256=sha(rebuilt),
        )

    oldver = sha(src['packages.js'])[:16]
    newver = sha(packages.encode())[:16]
    require(index.count('packages.js?v=' + oldver) == 1, 'index.html 找不到唯一 packages.js 版本')
    index = index.replace('packages.js?v=' + oldver, 'packages.js?v=' + newver)
    outputs['packages.js'] = packages.encode()
    outputs['index.html'] = index.encode()

    staged = out / 'staged'; staged.mkdir()
    for n, b in outputs.items():
        (staged / (n + '.tmp')).write_bytes(b)
        (staged / (n + '.tmp')).rename(staged / n)
    after = verify(staged)

    for pack_name, key, lod in [('Start-16.bin', 'media/car16.bin', 'near'), ('Mesh-3.bin', 'media/far16.bin', 'far')]:
        require(set(before[pack_name]) == set(after[pack_name]), f'{pack_name} 條目集合改變')
        require(after[pack_name][key]['decodedSha256'] == sha((ROOT / 'media' / NAMES[lod]).read_bytes()), f'{key} 解出不符')
        for k in before[pack_name]:
            if k == key:
                continue
            require(before[pack_name][k]['packedSha256'] == after[pack_name][k]['packedSha256'], f'{pack_name} 其他條目改變：{k}')

    meta = dict(
        base=BASE, summary=summary,
        entriesBefore=before, entriesAfter=after,
        packagesSha256=dict(before=sha(src['packages.js']), after=sha(outputs['packages.js'])),
        indexSha256=dict(before=sha(src['index.html']), after=sha(outputs['index.html'])),
    )
    (out / 'integration.json').write_text(json.dumps(meta, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print('整合暫存檔已驗證：' + str(staged))

if __name__ == '__main__':
    main()
