from pathlib import Path
root=Path(__file__).parent
ready="window.bounverse.getState().environment.nextgen.vegetation.grassReady&&window.bounverse.getState().environment.nextgen.meshes.every(m=>m.loaded)"
def adapt(text):
    return text.replace("path.resolve('qa_review/iteration_15b')","path.resolve('qa_review/iteration_16b')").replace("http://127.0.0.1:5173/?preview=1","http://127.0.0.1:5173/?nextgen=1").replace("page.click('#explore-preview')","page.click('#explore')").replace("window.bounverse.getState().reconstruction.splatVisible",ready)
for name,source in [('walking','moving-performance'),('performance','performance'),('geometry-proof','geometry-proof'),('inspection','inspection')]:
    s=adapt(Path(f'qa_review/iteration_15b/{source}.mjs').read_text(encoding='utf8'))
    if name=='performance':
        s=s.replace("['architectural','preview','brush-local-multiview']","['architectural','nextgen']").replace("v==='architectural'||v==='preview'","v==='architectural'||v==='nextgen'")
    if name=='geometry-proof':s=s.replace("['architectural','preview','comparison']","['architectural','nextgen','preview','comparison','architectural']")
    if name=='inspection':
        # Keep native failure/disposal checks in the established splat regression;
        # this test concentrates on the same physical stair routes in NextGen.
        a=s.index(" await inspect('world.native?.dispose()") if " await inspect('world.native?.dispose()" in s else -1
        if a>=0:
            b=s.index(' report.finished=',a);s=s[:a]+s[b:]
    (root/(name+'.mjs')).write_text(s,encoding='utf8')
s=(root/'rotations.mjs').read_text(encoding='utf8')
s=s.replace("page.goto('http://127.0.0.1:5173/?preview=1')","page.goto('http://127.0.0.1:5173/'+(process.argv[2]==='before'?'?preview=1':'?nextgen=1'))")
s=s.replace("await page.click('#explore-preview');", "await page.click(process.argv[2]==='before'?'#explore-preview':'#explore');if(process.argv[2]!=='before')await page.waitForFunction(()=>"+ready+",null,{timeout:120000});")
(root/'rotations.mjs').write_text(s,encoding='utf8')
print('NextGen matched cameras, traversal, performance and physical parity drivers ready')
