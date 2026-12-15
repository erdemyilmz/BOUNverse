from pathlib import Path
import hashlib, json, shutil
root=Path(__file__).parent
snapshot=root/'snapshot'
snapshot.mkdir(exist_ok=True)
for source in Path('frontend/src').glob('*'):
    if source.is_file(): shutil.copy2(source,snapshot/source.name)
for name in ['reconstruction-zones.json','reconstruction-assets/mesh-zones.json']:
    source=Path('frontend/public')/name
    target=snapshot/name;target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(source,target)
files=[Path('frontend/public/campus/campus.json'),*Path('frontend/public/campus/nextgen').rglob('*')]
ledger=[dict(file=str(p),sha256=hashlib.sha256(p.read_bytes()).hexdigest(),bytes=p.stat().st_size) for p in files if p.is_file()]
(root/'source-preservation.json').write_text(json.dumps(ledger,indent=2),encoding='utf8')
script=Path('qa_review/iteration_15b/rotations.mjs').read_text(encoding='utf8')
script=script.replace("path.resolve('qa_review/iteration_15b')","path.resolve('qa_review/iteration_16b')")
script=script.replace("+(process.argv[2]==='before'?'&legacyPhoto=1':'')",'')
script=script.replace("if(process.argv[2]==='before')await page.evaluate(()=>window.bounverse.selectPreviewVariant('brush-local-compact'));",'')
(root/'rotations.mjs').write_text(script,encoding='utf8')
print('Snapshot, preservation ledger and baseline script ready')
