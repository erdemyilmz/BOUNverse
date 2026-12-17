import fs from 'node:fs';
import path from 'node:path';
const q=import.meta.dirname;
let html=`<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Anderson Hall · Field study 20B</title>
<style>
:root{color-scheme:dark;--gold:#f1c48b;--muted:#b3c3ce;--hair:#314452}
*{box-sizing:border-box}body{margin:auto;background:#101922;color:#f3efdf;font:16px/1.55 system-ui;max-width:1840px;padding:3vw 4vw}
a{color:var(--gold);text-decoration:none}a:hover{text-decoration:underline}img,video{display:block;width:100%;background:#0d141a}img{cursor:zoom-in}small,figcaption,nav{font:12px/1.55 ui-monospace,monospace;letter-spacing:.08em;text-transform:uppercase}small{color:var(--gold)}
h1,h2{font-family:Georgia,serif;font-weight:400;line-height:1.12}h1{font-size:clamp(50px,6.8vw,126px);letter-spacing:-.055em;margin:18px 0}h2{font-size:clamp(30px,3vw,54px);letter-spacing:-.035em;margin:16px 0}
header{padding:3vh 0 5vh}p{max-width:880px;color:var(--muted)}header p{font-size:clamp(16px,1.3vw,23px)}nav{display:flex;gap:24px;flex-wrap:wrap;margin-top:32px}
section{border-top:1px solid var(--hair);padding:30px 0 54px}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(360px,100%),1fr));gap:16px}figure{margin:12px 0 0}figcaption{margin-bottom:9px;color:var(--muted)}
footer{color:var(--muted);border-top:1px solid var(--hair);padding:28px 0}.clips{display:grid;grid-template-columns:2fr 1fr;gap:16px}.clips video{max-height:70vh}.clips aside{display:grid;gap:12px}
@media(max-width:850px){.clips{display:block}.grid{grid-template-columns:1fr}aside{margin-top:24px}}
</style><header><small>BOUNverse &nbsp; / &nbsp; Güney Meydan &nbsp; / &nbsp; 20B &nbsp; · &nbsp; 17 December 2026</small><h1>Anderson Hall</h1>
<p>The view from the lawn, the climb to the two entrances and the return toward Hamlin and Washburn. Select a frame to inspect the original capture.</p>
<nav><a href="#evening">After dusk</a><a href="#day">Daylight</a><a href="#walk">Watch the ascent</a><a href="#square">Paving and support</a><a href="http://127.0.0.1:5173/?production=night&dev=1&view=anderson">Open photo view ↗</a></nav></header>`;
function section(id,no,title,description,items){
 html+=`<section id="${id}"><small>${no}</small><h2>${title}</h2><p>${description}</p><div class="grid">`;
 for(const [caption,url] of items){
  html+=`<figure><figcaption>${caption}</figcaption><a href="${url}"><img loading="lazy" src="${url}" alt="${caption}"></a></figure>`;
 }
 html+='</div></section>';
}
const pair=(name)=>[['19A publication','legacy/'+name+'.png'],['20A publication','finish/'+name+'.png']];
section('evening','01 / Owner reference','From the lower path','The owner’s portrait and two gameplay captures use the same approximate field of view. The camera fit is 84 m from the front wall. The central garden, stair light pools, path surface and foreground trees still differ from the photograph.',[['Owner photograph','../../data/references/anderson20/owner_night_lower_approach.jpg'],['Production daylight','finish/photo.png'],['Experimental evening','finish/evening.png']]);
section('day','02 / Fixed lens','The paired bays','The older model has shallow triangular gables. The updated front has shaped parapets, projecting arches and banded masonry. Both captures use the same environment, including the terrace planting.',pair('photo'));
section('normal','03 / Pedestrian camera','What the player sees','At 16:9 the ordinary 62° vertical view includes 93.8° horizontally. In the portrait above the horizontal angle is 31.7°. Both viewpoints look toward the same front wall.',pair('default'));
section('close','04 / Daylight approach','Stone, trim and openings','The additional daytime photograph is a visual guide. Its original lens is unknown. The two gameplay images share a level camera roll and the same approach.',[['Daytime reference','file:///C:/Users/serha/Downloads/imassges.jpg'],...pair('day')]);
section('material','05 / North flight','At the upper landing','Compare the depth of the jambs, material scale and window surrounds at the same camera.',pair('detail'));
section('light','06 / Lower approach','Two lighting setups','Only a few panes receive a warm interior contribution. Evening uses a blue sky, a row of warm spotlights and localized path lights. The daytime indirect maps are disabled.',pair('evening'));
section('washburn','07 / Cedar square','Washburn from the west','The revised building has a more legible corner tower and a stronger trim pattern. The broad plaza still lacks the photographic density of small details.',[['19A publication','review/square.png'],['20A publication','final/square.png']]);
html+=`<section id="walk"><small>08 / Ultra · QHD</small><h2>From the lawn to the north entrance</h2><p>Normal walking controls, two full turns and recorded environmental audio. The videos hold actual captured frames on a 15 Hz timeline. See the report for uncaptured rendering performance.</p><div class="clips"><video controls preload="none" poster="finish/default.png" src="hall20/walk.mp4"></video><aside><video controls preload="none" poster="hall20/walking-recorded/rotation-360-2.png" src="hall20/rotation-1.mp4"></video><video controls preload="none" poster="hall20/walking-recorded/rotation-360-10.png" src="hall20/rotation-2.mp4"></video></aside></div></section>`;
for(const [i,name,title,text] of [[9,'square','The cedar benches','The side panels have given way to open slats on iron legs. The darker lines across the setts are reduced.'],[10,'west','The west approach','The walking grade is continuous through more of the junction. A raised edge near the entrance still needs source work.'],[11,'foot','Looking uphill','The lower transition is graded. The angular bank along the flight and the upper paving lip are still visible.'],[12,'terrace','Beyond the terrace','Inferred tree silhouettes give the court a backdrop. The distant shore remains approximate.']]){
 section(name,i+' / Ground and surroundings',title,text,[['Before','before/'+name+'.png'],['Updated','final/'+name+'.png']]);
}
html+='<footer>Camera matching uses the publisher’s 20A pose estimate. No photo was used as a game texture. <a href="QA_REPORT.md">Open the technical report</a></footer></html>';
fs.writeFileSync(path.join(q,'index.html'),html);

