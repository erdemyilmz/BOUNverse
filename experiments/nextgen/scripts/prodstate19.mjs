import {chromium} from '../../../frontend/node_modules/@playwright/test/index.mjs';
const b=await chromium.launch({executablePath:'C:/Users/serha/Documents/ChatGPT/bogazici openworld/qa_review/.browser-cache/chromium-1259/chrome-win64/chrome.exe',args:['--use-angle=d3d11']});
const p=await b.newPage(); const logs=[]; p.on('console',m=>{if(/error|warn|production/i.test(m.type()+m.text()))logs.push(m.type()+': '+m.text().slice(0,300))});
await p.goto('http://127.0.0.1:5173/?dev&production=baked'); await p.waitForFunction(()=>window.bounverse?.getState().grounded,null,{timeout:300000}); await p.waitForTimeout(8000);
await p.waitForTimeout(20000); const s=await p.evaluate(()=>document.getElementById('source')?.textContent);
console.log(s); console.log(logs.slice(0,15).join('\n')); await b.close();
