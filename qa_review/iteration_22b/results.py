"""Format verified walk evidence without changing captures."""
import json
from pathlib import Path
q = Path(__file__).parent
def read(path):
    return json.loads((q/path).read_bytes())

out = ['','## Continuous exploration', '',
'Ultra daylight, 2560 × 1440. The scripted browser supplied key and mouse inputs after preloading, timing animation-frame intervals during the walks. The square route includes the Hamlin–Washburn passage. Still captures and the separate court visit are excluded from the timing arrays. These are single runs on the same machine at different times. The first geographic pass used the 21A campus with draft 22A scenery. The live pass includes the published 22A Hamlin Hall, revised geographic data, the crown exclusion and indexed instancing. Background load, cache state and changing frame counts limit attribution.', '',
'[Step 21B and live 22A](live-metrics.json) · [First geographic pass](geo-metrics.json) · [North](hall-live/walking-interactive.json) · [South](south-live/walking-interactive.json) · [Square](square-live/walking-interactive.json)', '',
'| Route | Version | FPS | p50 ms | p95 ms | p99 ms | Worst ms | Frames >50 ms | Peak sampled JS heap MB |',
'|---|---|---:|---:|---:|---:|---:|---:|---:|']
a,b = read('geo-metrics.json'), read('live-metrics.json')
groups = [(a,'21','21B'), (a,'22','22B initial geography'),(b,'22','22B live 22A')]
routes = {'hall':'Anderson north','south':'Anderson south','square':'Square'}
for key,route in routes.items():
    for i,leg in enumerate(['out','return']):
        for result,version,name in groups:
            row = result[key+version]
            assert not row['errors'] and not row['console'] and not row['failures']
            n,fps,p50,p95,p99,worst,slow,samples,air,heap=row['walks'][i]
            assert not air
            out.append(f'| {route} {leg} | {name} | {fps} | {p50} | {p95} | {p99} | {worst} | {slow} | {heap} |')
out.extend(['','| Series | Repeated hashes | Approx. repeated MB | Texture preparations | Assets prepared | Max upload ms | Sum of compile waits s |',
'|---|---:|---:|---:|---:|---:|---:|'])
for result,version,name in groups:
    rows = [result[k+version] for k in routes]
    prep=[r['preparation'] for r in rows]
    data=[sum(r['duplicateCount'] for r in rows),sum(r['duplicateMB'] for r in rows),sum(p['textures'] for p in prep),sum(p['prepared'] for p in prep),round(max(p['maxUploadMs'] for p in prep),1),round(sum(p['compileMs'] for p in prep)/1000,2)]
    out.append('| '+name+' | '+' | '.join(map(str,data))+' |')
    print(name,data,'samples',sum(w[7] for r in rows for w in r['walks']),'hits',sum(r.get(s,{}).get('hits',0) for r in rows for s in ['building','library']))
    print([r.get('turns') for r in rows],rows[-1]['court'])
out.extend(['','Each route starts in a separate page. Repeated hashes count requests after the first occurrence in that route, even when served from browser cache. MB totals sum rounded per-route asset lengths. These are indicators of repeated processing, not network transfer measurements. Upload maxima cover preparation across the session. Compilation waits can overlap and include scheduling. Neither directly identifies the cause of an individual slow frame.', ''])
(q/'walk-table.md').write_text('\n'.join(out),encoding='utf-8')
