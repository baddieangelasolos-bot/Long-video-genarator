// Watermark listing in the Apps Script (apps-script/Code.gs): newest-image candidates of the 'Watermark' folder, images only.
const vm=require('vm'),fs=require('fs'); let pass=0,tot=0; const chk=(n,c)=>{tot++; if(c)pass++; console.log((c?'PASS ':'FAIL ')+n)};
const it=a=>{let i=0;return{hasNext:()=>i<a.length,next:()=>a[i++]}};
const file=(id,name,mime,size,mod)=>({getId:()=>id,getName:()=>name,getMimeType:()=>mime,getSize:()=>size,getLastUpdated:()=>({getTime:()=>mod})});
const folder=(name,kids=[],files=[])=>({getName:()=>name,getFolders:()=>it(kids),getFiles:()=>it(files),getFoldersByName:n=>it(kids.filter(k=>k.getName()===n)),createFolder:n=>folder(n),setSharing(){}});
const wm=folder('Watermark ',[],[file('w1','shot.jpg','image/jpeg',112467,5),file('w2','notes.txt','text/plain',5,9),file('w3','clip.mp4','video/mp4',99,10)]);
const root=folder('yt video generate',[folder('resources'),wm]);
const ctx={Logger:{log(){}},PropertiesService:{getScriptProperties:()=>({getProperty:()=>null,setProperty(){}})},DriveApp:{getRootFolder:()=>({getFoldersByName:n=>it(n==='yt video generate'?[root]:[])}),Access:{ANYONE_WITH_LINK:1},Permission:{VIEW:1}},
 ContentService:{createTextOutput:t=>({t,setMimeType(){return this}}),MimeType:{JSON:1}},MailApp:{},Session:{},CacheService:{},ScriptApp:{},Utilities:{},UrlFetchApp:{}};
vm.createContext(ctx); vm.runInContext(fs.readFileSync(__dirname+'/../apps-script/Code.gs','utf8'),ctx);
const r=JSON.parse(JSON.stringify(ctx.listWatermark_()));
chk('folder found by trimmed name, pictures and videos only',r.length===2&&r[0].id==='w1'&&r[0].size===112467&&r[0].modified===5&&r[0].mime==='image/jpeg');
root.getFolders=()=>it([folder('resources')]);
chk('no Watermark folder -> empty list',JSON.parse(JSON.stringify(ctx.listWatermark_())).length===0);
console.log(`\n${pass}/${tot} passed`); process.exit(pass===tot?0:1);
