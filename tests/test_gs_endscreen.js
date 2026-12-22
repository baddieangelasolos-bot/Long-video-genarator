// End screen listing in the Apps Script copy (docs/Code_v2_upload.gs): subfolders by name, videos only, trailing space in 'End screen ' ok.
const vm=require('vm'),fs=require('fs'); let pass=0,tot=0; const chk=(n,c)=>{tot++; if(c)pass++; console.log((c?'PASS ':'FAIL ')+n)};
const it=a=>{let i=0;return{hasNext:()=>i<a.length,next:()=>a[i++]}};
const file=(id,name,mime,size,mod)=>({getId:()=>id,getName:()=>name,getMimeType:()=>mime,getSize:()=>size,getLastUpdated:()=>({getTime:()=>mod})});
const shared=[]; const folder=(name,kids=[],files=[])=>({getName:()=>name,getFolders:()=>it(kids),getFiles:()=>it(files),getFoldersByName:n=>it(kids.filter(k=>k.getName()===n)),
 createFolder:n=>folder(n),setSharing:(a,p)=>shared.push(name)});
const subs=[folder('Messi',[],[file('m1','messi.mp4','video/mp4',100,5),file('m2','readme.txt','text/plain',5,9)]),folder('Default or other player',[],[file('d1','d.mov','video/quicktime',50,1)]),folder('Neymar')];
const es=folder('End screen ',subs); const resources=folder('resources'); const root=folder('yt video generate',[resources,es]);
const ctx={Logger:{log(){}},PropertiesService:{getScriptProperties:()=>({getProperty:()=>null,setProperty(){}})},DriveApp:{getRootFolder:()=>({getFoldersByName:n=>it(n==='yt video generate'?[root]:[])}),Access:{ANYONE_WITH_LINK:1},Permission:{VIEW:1}},
 ContentService:{createTextOutput:t=>({t,setMimeType(){return this}}),MimeType:{JSON:1}},MailApp:{},Session:{},CacheService:{},ScriptApp:{},Utilities:{},UrlFetchApp:{}};
vm.createContext(ctx); vm.runInContext(fs.readFileSync(__dirname+'/../docs/Code_v2_upload.gs','utf8'),ctx);
const r=JSON.parse(JSON.stringify(ctx.listEndScreens_()));
chk('folders found by trimmed name',Object.keys(r).join()==='Messi,Default or other player,Neymar');
chk('only video files listed',r['Messi'].length===1&&r['Messi'][0].id==='m1'&&r['Messi'][0].size===100&&r['Messi'][0].modified===5);
chk('empty player folder is an empty list',Array.isArray(r['Neymar'])&&r['Neymar'].length===0);
chk('no End screen folder -> empty object',Object.keys(JSON.parse(JSON.stringify((()=>{root.getFolders=()=>it([resources]);return ctx.listEndScreens_()})()))).length===0);
root.getFolders=()=>it([resources,es]);
console.log(`\n${pass}/${tot} passed`); process.exit(pass===tot?0:1);
