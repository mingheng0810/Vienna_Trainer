"""Publish a complete pair only after both build jobs have succeeded."""
from pathlib import Path
import ast,hashlib,json,os,sys,urllib.request,urllib.error
root=Path(__file__).resolve().parents[1]
tree=ast.parse((root/'main.py').read_text(encoding='utf-8'))
version=next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='VERSION' for t in n.targets))
tag=version if os.environ.get('GITHUB_EVENT_NAME')=='workflow_dispatch' else os.environ['GITHUB_REF_NAME']
if tag.lower()!=version.lower():raise SystemExit('Tag must match application VERSION')
repository=os.environ['GITHUB_REPOSITORY'];token=os.environ['GH_TOKEN']
headers={'Authorization':'Bearer '+token,'Accept':'application/vnd.github+json','X-GitHub-Api-Version':'2022-11-28'}
def api(url,method='GET',data=None,content_type='application/json'):
    payload=json.dumps(data).encode() if isinstance(data,dict) else data
    req=urllib.request.Request(url,method=method,data=payload,headers={**headers,'Content-Type':content_type})
    with urllib.request.urlopen(req,timeout=120) as response:return json.load(response)
base=f'https://api.github.com/repos/{repository}/releases'
files=sorted((root/'release-assets').rglob('*'))
files=[f for f in files if f.is_file()]
expected={f'Vienna_Trainer_MH_{version}.exe',f'Vienna_Trainer_MH_{version}_macOS_Intel.zip'}
if {f.name for f in files}!=expected:raise SystemExit('Expected exactly the Windows executable and Intel Mac zip')
checksum=root/'release-assets'/'SHA256SUMS.txt'
checksum.write_text(''.join(f'{hashlib.sha256(f.read_bytes()).hexdigest()}  {f.name}\n' for f in files),encoding='utf-8')
files.append(checksum)
notes=(root/'RELEASE_NOTES.md').read_text(encoding='utf-8')
try:
    release=api(base+'/tags/'+tag)
    if not release['draft']:raise SystemExit('This release is already published; use a new version tag')
except urllib.error.HTTPError as error:
    if error.code!=404:raise
    release=api(base,'POST',{'tag_name':tag,'name':f'MH Vienna Trainer {version} — Windows / Intel Mac','body':notes,'draft':True,'prerelease':False,'target_commitish':os.environ['GITHUB_SHA']})
existing={a['name']:a for a in api(release['assets_url'])}
for f in files:
    content=f.read_bytes();digest='sha256:'+hashlib.sha256(content).hexdigest()
    if f.name in existing:
        if existing[f.name].get('digest')!=digest:raise SystemExit('Draft asset differs: '+f.name)
        continue
    upload=release['upload_url'].split('{')[0]+'?name='+f.name
    api(upload,'POST',content,'application/octet-stream')
published=api(base+'/'+str(release['id']),'PATCH',{'draft':False,'make_latest':'true','body':notes})
print(published['html_url'])
