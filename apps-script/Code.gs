// VIDEO PIPELINE v3 - Drive setup + authenticated alert webhook + Drive resumable-upload initiator (Google Apps Script)
// v2 adds events: notice, upload_init, upload_done. v3 adds list_sources (the runner reads your Drive folders every run) + shareResourceFolders (run once). After pasting v2: Deploy > Manage deployments > Edit > New version.
// FIRST USE: pick initialSetup in the toolbar dropdown, click Run, copy the token from the Execution log.
// Then: Deploy > New deployment > Web app (Execute as: Me, Who has access: Anyone).
// Every POST must contain the right "token" in its JSON body, otherwise it is rejected.

var ROOT_NAME = 'yt video generate';
var TREE = ['resources/source video', 'resources/audio file', 'resources/effects', 'resources/reference videos', 'outputs'];
var MAX_BODY = 20000;
var MAX_MSG = 4000;
var MAX_EMAILS_PER_10MIN = 20;
var MAX_UPLOAD_BYTES = 2147483648;
var UPLOAD_NAME_RE = /^[^\/\\\x00-\x1f\x7f.][^\/\\\x00-\x1f\x7f]{0,195}\.mp4$/;

// "Player + Song.mp4"; if that name is already in the outputs folder: "Player + Song 2.mp4", 3, ... A branch name goes last.
function freeName_(folderId, title, suffix) {
  var folder = DriveApp.getFolderById(folderId), tail = (suffix ? ' ' + suffix : '') + '.mp4';
  for (var n = 1; n <= 500; n++) {
    var name = title + (n > 1 ? ' ' + n : '') + tail, it = folder.getFilesByName(name), used = false;
    while (it.hasNext()) { if (!it.next().isTrashed()) { used = true; } }
    if (!used) { return name; }
  }
  return title + ' ' + new Date().getTime() + tail;
}

function props_() { return PropertiesService.getScriptProperties(); }

// ---------- one-time setup (run from the editor) ----------
function initialSetup() {
  var root = ensureTree_();
  var token = props_().getProperty('WEBHOOK_TOKEN');
  var fresh = !token;
  if (fresh) { token = newToken_(); props_().setProperty('WEBHOOK_TOKEN', token); }
  props_().setProperty('ROOT_ID', root.getId());
  if (!props_().getProperty('OUTPUTS_ID')) { props_().setProperty('OUTPUTS_ID', ensureFolder_(root, 'outputs').getId()); }
  Logger.log('==============================================');
  Logger.log((fresh ? 'NEW ' : 'EXISTING ') + 'WEBHOOK_TOKEN (copy it): ' + token);
  Logger.log('Drive folder: ' + root.getUrl());
  Logger.log('Alerts go to: ' + alertTo_());
  Logger.log('NEXT: Deploy > New deployment > Web app (Execute as: Me, Who has access: Anyone)');
  Logger.log('==============================================');
  sendMail_('[Video pipeline] Setup complete', 'Folder tree verified/created.\nToken saved in Script Properties (not emailed).\n\nDrive: ' + root.getUrl());
}
function showToken() { Logger.log('WEBHOOK_TOKEN: ' + (props_().getProperty('WEBHOOK_TOKEN') || '(none - run initialSetup)')); }
function rotateToken() {
  var t = newToken_();
  props_().setProperty('WEBHOOK_TOKEN', t);
  Logger.log('NEW WEBHOOK_TOKEN: ' + t);
}
// Optional: pin the export folder to a specific Drive folder id (must be a folder you own).
function setOutputsFolder(folderId) {
  var f = DriveApp.getFolderById(folderId);
  props_().setProperty('OUTPUTS_ID', f.getId());
  Logger.log('Export folder set to: ' + f.getName() + ' (' + f.getId() + ')');
}
function showOutputsFolder() { Logger.log('OUTPUTS_ID: ' + props_().getProperty('OUTPUTS_ID')); }
function testEmail() { sendMail_('[Video pipeline] Test', 'Email path works.'); Logger.log('sent to ' + alertTo_()); }

// ---------- helpers ----------
function newToken_() { return Utilities.getUuid().replace(/-/g, '') + Utilities.getUuid().replace(/-/g, ''); }
function alertTo_() { return props_().getProperty('ALERT_EMAIL') || Session.getEffectiveUser().getEmail(); }
function clean_(s, n) { return String(s == null ? '' : s).replace(/[\r\n]+/g, ' ').substring(0, n); }
function ensureFolder_(parent, name) {
  var it = parent.getFoldersByName(name);
  return it.hasNext() ? it.next() : parent.createFolder(name);
}
function ensureTree_() {
  var root = ensureFolder_(DriveApp.getRootFolder(), ROOT_NAME);
  for (var i = 0; i < TREE.length; i++) {
    var parts = TREE[i].split('/'), f = root;
    for (var j = 0; j < parts.length; j++) { f = ensureFolder_(f, parts[j]); }
  }
  return root;
}
function safeEqual_(a, b) {
  var diff = a.length ^ b.length;
  var n = Math.max(a.length, b.length);
  for (var i = 0; i < n; i++) { diff |= (a.charCodeAt(i) || 0) ^ (b.charCodeAt(i) || 0); }
  return diff === 0;
}
function rateOk_() {
  try {
    var c = CacheService.getScriptCache();
    var n = Number(c.get('mails') || 0);
    if (n >= MAX_EMAILS_PER_10MIN) { return false; }
    c.put('mails', String(n + 1), 600);
    return true;
  } catch (e) { return true; }
}
function sendMail_(subject, body) { MailApp.sendEmail(alertTo_(), clean_(subject, 200), body); }
function json_(o) { return ContentService.createTextOutput(JSON.stringify(o)).setMimeType(ContentService.MimeType.JSON); }

// ---------- alerts ----------
function sendFailureEmail(stepName, errorMessage) {
  sendMail_('[Video pipeline] FAILED at ' + clean_(stepName, 80), 'Step: ' + clean_(stepName, 200) + '\n\nError / stack trace:\n' + String(errorMessage || '').substring(0, MAX_MSG));
}
function sendSuccessEmail(title, message, fileUrl) {
  sendMail_('[Video pipeline] ' + clean_(title, 100), String(message || '').substring(0, MAX_MSG) + '\n\nOutput: ' + clean_(fileUrl, 500));
}
function verifyFolders() {
  var it = DriveApp.getRootFolder().getFoldersByName(ROOT_NAME);
  if (!it.hasNext()) { return { ok: false, missing: [ROOT_NAME] }; }
  var root = it.next(), missing = [], files = {};
  for (var i = 0; i < TREE.length; i++) {
    var parts = TREE[i].split('/'), f = root, found = true;
    for (var j = 0; j < parts.length && found; j++) {
      var sub = f.getFoldersByName(parts[j]);
      if (sub.hasNext()) { f = sub.next(); } else { found = false; missing.push(TREE[i]); }
    }
    if (found) {
      var fl = f.getFiles(), c = 0;
      while (fl.hasNext()) { fl.next(); c++; }
      files[TREE[i]] = c;
    }
  }
  return { ok: missing.length === 0, missing: missing, fileCounts: files };
}

// ---------- Drive export (resumable upload session) ----------
// The runner uploads the bytes straight to Google; this script only creates the session as the Drive owner.
function uploadInit_(b) {
  var outId = props_().getProperty('OUTPUTS_ID');
  if (!outId) { return { ok: false, error: 'OUTPUTS_ID not set: run initialSetup' }; }
  var name = String(b.name || '');
  var size = Number(b.size);
  if (b.title) { name = freeName_(outId, String(b.title).substring(0, 150), String(b.suffix || '').substring(0, 40)); }
  if (!UPLOAD_NAME_RE.test(name)) { return { ok: false, error: 'bad file name' }; }
  if (!(size > 0) || size > MAX_UPLOAD_BYTES || Math.floor(size) !== size) { return { ok: false, error: 'bad size' }; }
  var resp = UrlFetchApp.fetch('https://www.googleapis.com/upload/drive/v3/files?uploadType=resumable', {
    method: 'post',
    contentType: 'application/json; charset=UTF-8',
    headers: { 'Authorization': 'Bearer ' + ScriptApp.getOAuthToken(), 'X-Upload-Content-Type': 'video/mp4', 'X-Upload-Content-Length': String(size) },
    payload: JSON.stringify({ name: name, parents: [outId], mimeType: 'video/mp4' }),
    followRedirects: false,
    muteHttpExceptions: true
  });
  var code = resp.getResponseCode();
  var h = resp.getAllHeaders();
  var loc = h['Location'] || h['location'];
  if (code !== 200 || !loc) { Logger.log('upload_init failed: ' + code + ' ' + String(resp.getContentText()).substring(0, 300)); return { ok: false, error: 'drive refused session (' + code + ')' }; }
  return { ok: true, session: String(loc), name: name };
}
function uploadDone_(b) {
  var id = String(b.fileId || '');
  if (!/^[A-Za-z0-9_-]{10,100}$/.test(id)) { return { ok: false, error: 'bad file id' }; }
  var f;
  try { f = DriveApp.getFileById(id); } catch (x) { return { ok: false, error: 'file not found' }; }
  var inOut = false, parents = f.getParents(), outId = props_().getProperty('OUTPUTS_ID');
  while (parents.hasNext()) { if (parents.next().getId() === outId) { inOut = true; } }
  if (!inOut) { return { ok: false, error: 'file is not in the outputs folder' }; }
  var size = f.getSize();
  if (b.size && Number(b.size) !== size) { return { ok: false, error: 'size mismatch', driveSize: size }; }
  return { ok: true, url: f.getUrl(), size: size, name: f.getName() };
}


// ---------- source discovery (v3) ----------
// The runner calls list_sources every run, so whatever videos / music / reference you put in these folders is what gets used.
function folderAt_(rel) {
  var f = ensureTree_(), parts = rel.split('/');
  for (var i = 0; i < parts.length; i++) { f = ensureFolder_(f, parts[i]); }
  return f;
}
function listFolder_(rel) {
  var out = [], it = folderAt_(rel).getFiles(), n = 0;
  while (it.hasNext() && n < 200) {
    var f = it.next(); n++;
    var mime = String(f.getMimeType());
    if (mime.indexOf('application/vnd.google-apps') === 0) { continue; }
    var access = '';
    try { access = String(f.getSharingAccess()); } catch (e) { access = 'unknown'; }
    out.push({ id: f.getId(), name: f.getName(), size: f.getSize(), mime: mime, modified: f.getLastUpdated().getTime(), access: access });
  }
  return out;
}
// End screens (23 Dec 2026): the folder 'End screen' next to 'resources' holds one subfolder per player (Ronaldo, Neymar, Messi,
// Lamine Yamal, 'Default or other player'). The runner picks the subfolder of the video's player and adds its newest clip after the music.
function endScreenRoot_() {
  var it = ensureTree_().getFolders();
  while (it.hasNext()) {
    var f = it.next();
    if (String(f.getName()).trim().toLowerCase() === 'end screen') { return f; }
  }
  return null;
}
function listEndScreens_() {
  var out = {}, base = endScreenRoot_();
  if (!base) { return out; }
  var subs = base.getFolders();
  while (subs.hasNext()) {
    var sub = subs.next(), files = [], it = sub.getFiles(), n = 0;
    while (it.hasNext() && n < 50) {
      var f = it.next(); n++;
      var mime = String(f.getMimeType());
      if (mime.indexOf('video/') !== 0) { continue; }
      files.push({ id: f.getId(), name: f.getName(), size: f.getSize(), mime: mime, modified: f.getLastUpdated().getTime() });
    }
    out[String(sub.getName()).trim()] = files;
  }
  return out;
}
// Watermark (26 Dec 2026): the folder 'Watermark' next to 'resources' holds the green-screen watermark image. The runner downloads the
// newest image, keys the green out and overlays it (Overlay blend, 70 percent) on every clip of the video except the end screen.
function watermarkRoot_() {
  var it = ensureTree_().getFolders();
  while (it.hasNext()) {
    var f = it.next();
    if (String(f.getName()).trim().toLowerCase() === 'watermark') { return f; }
  }
  return null;
}
function listWatermark_() {
  var out = [], base = watermarkRoot_();
  if (!base) { return out; }
  var it = base.getFiles(), n = 0;
  while (it.hasNext() && n < 50) {
    var f = it.next(); n++;
    var mime = String(f.getMimeType());
    if (mime.indexOf('image/') !== 0 && mime.indexOf('video/') !== 0) { continue; }
    out.push({ id: f.getId(), name: f.getName(), size: f.getSize(), mime: mime, modified: f.getLastUpdated().getTime() });
  }
  return out;
}
function listSources_() {
  return { ok: true, video: listFolder_('resources/source video'), audio: listFolder_('resources/audio file'), reference: listFolder_('resources/reference videos'), endscreen: listEndScreens_(), watermark: listWatermark_() };
}
function testListSources() { Logger.log(JSON.stringify(listSources_(), null, 1)); }
// RUN THIS ONCE from the editor (it asks for your permission): lets the runner DOWNLOAD the three resource folders and the End screen folder by link.
// "Anyone with the link can view" on these three folders only. Files you add later inherit it. outputs/ is never shared.
function shareResourceFolders() {
  var rels = ['resources/source video', 'resources/audio file', 'resources/reference videos'];
  for (var i = 0; i < rels.length; i++) {
    folderAt_(rels[i]).setSharing(DriveApp.Access.ANYONE_WITH_LINK, DriveApp.Permission.VIEW);
    Logger.log('shared by link (view only): ' + rels[i]);
  }
  var es = endScreenRoot_();      // the 'End screen' folder and its player subfolders (view only)
  if (es) {
    es.setSharing(DriveApp.Access.ANYONE_WITH_LINK, DriveApp.Permission.VIEW);
    var subs = es.getFolders();
    while (subs.hasNext()) {
      var sub = subs.next();
      sub.setSharing(DriveApp.Access.ANYONE_WITH_LINK, DriveApp.Permission.VIEW);
      Logger.log('shared by link (view only): End screen/' + sub.getName());
    }
  } else { Logger.log('no End screen folder found next to resources: end screens will be skipped'); }
  var wm = watermarkRoot_();      // the 'Watermark' folder (view only)
  if (wm) {
    wm.setSharing(DriveApp.Access.ANYONE_WITH_LINK, DriveApp.Permission.VIEW);
    var wf = wm.getFiles();
    while (wf.hasNext()) { var w = wf.next(); w.setSharing(DriveApp.Access.ANYONE_WITH_LINK, DriveApp.Permission.VIEW); Logger.log('shared by link (view only): Watermark/' + w.getName()); }
  } else { Logger.log('no Watermark folder found next to resources: the video gets no watermark'); }
}

// ---------- web app ----------
function doGet() { return json_({ ok: true, service: 'video-pipeline', note: 'POST JSON with token' }); }

// POST JSON: {token, event: ping | verify | list_sources | success | failure | notice | upload_init | upload_done, step, message, url}
function doPost(e) {
  try {
    var raw = e && e.postData && e.postData.contents;
    if (!raw) { return json_({ ok: false, error: 'empty body' }); }
    if (raw.length > MAX_BODY) { return json_({ ok: false, error: 'body too large' }); }
    var b;
    try { b = JSON.parse(raw); } catch (x) { return json_({ ok: false, error: 'bad json' }); }
    var expected = props_().getProperty('WEBHOOK_TOKEN');
    if (!expected) { return json_({ ok: false, error: 'not initialised: run initialSetup' }); }
    if (typeof b.token !== 'string' || !safeEqual_(b.token, expected)) {
      Logger.log('rejected request: bad token');
      return json_({ ok: false, error: 'unauthorized' });
    }
    switch (b.event) {
      case 'ping':
        return json_({ ok: true, pong: true, time: new Date().toISOString() });
      case 'verify':
        return json_(verifyFolders());
      case 'failure':
      case 'success':
        if (!rateOk_()) { return json_({ ok: false, error: 'rate limited' }); }
        if (b.event === 'failure') { sendFailureEmail(b.step, b.message); }
        else { sendSuccessEmail(b.step || 'Render complete', b.message, b.url); }
        return json_({ ok: true });
      case 'notice':
        if (!rateOk_()) { return json_({ ok: false, error: 'rate limited' }); }
        sendSuccessEmail(b.step || 'Notice', b.message, b.url);
        return json_({ ok: true });
      case 'list_sources':
        return json_(listSources_());
      case 'upload_init':
        return json_(uploadInit_(b));
      case 'upload_done':
        return json_(uploadDone_(b));
      default:
        return json_({ ok: false, error: 'unknown event' });
    }
  } catch (err) {
    Logger.log('server error: ' + String(err));
    return json_({ ok: false, error: 'server error' });
  }
}
