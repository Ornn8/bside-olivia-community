from pathlib import Path
import os
import shutil
import subprocess

import pytest

from original_client_settings_ui import BOOTSTRAP_JAVASCRIPT

SHIM = Path(__file__).resolve().parents[1].joinpath("js_shim", "olivia_i18n_shim.js").read_text(encoding="utf-8")


def composer_document():
    source=BOOTSTRAP_JAVASCRIPT
    composer='const proactiveState={busy:false};\n'+source[source.index('  const composerCovers ='):source.index('  const mountVideoReplySetting')]
    composer+=source[source.index('  const mountMusicSettings ='):source.index('  const mountDiagnosticExport =')]
    wave=source[source.index('  function letterWave('):source.index('  const coverApi=')]
    return (Path(__file__).parents[1]/'fixtures/cover_composer.html').read_text(encoding='utf-8').replace('/* COMPOSER */',composer).replace('/* WAVE */',wave).replace('<script>','<script data-shim>'+SHIM+'</script><script>',1)


@pytest.mark.parametrize('asr,width,provider', [('ready',1200,'suno'),('missing',700,'suno'),('failed',1200,'suno'),('ready',1200,'legacy')])
def test_inline_cover_composer_preserves_drafts_and_submission(tmp_path,asr,width,provider):
    browser=shutil.which('google-chrome') or shutil.which('chromium')
    if os.name=='nt':
        browser=next((str(p) for p in [Path('C:/Program Files/Google/Chrome/Application/chrome.exe'),Path('C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe')] if p.is_file()),None)
    if not browser:pytest.skip('Headless Chromium unavailable')
    page=tmp_path/'composer.html';page.write_text(composer_document(),encoding='utf-8')
    result=subprocess.run([browser,'--headless','--disable-gpu','--no-first-run','--no-default-browser-check','--disable-background-networking','--disable-component-update','--disable-extensions',f'--user-data-dir={tmp_path / "profile"}',f'--window-size={width},960','--virtual-time-budget=1500','--dump-dom',page.as_uri()+f'?verify&asr={asr}&provider={provider}'],capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=90)
    assert result.returncode==0,result.stderr[-1500:]
    assert '<pre id="acceptance">PASS</pre>' in result.stdout,result.stdout.split('<pre id="acceptance">', 1)[-1][:500]


@pytest.mark.parametrize('mode', ['cover', 'original'])
@pytest.mark.parametrize('phase', ['preview', 'quote'])
def test_music_output_changed_during_preflight_requires_new_confirmation(tmp_path, mode, phase):
    browser = Path('C:/Program Files/Google/Chrome/Application/chrome.exe')
    if not browser.is_file():
        pytest.skip('Headless Chromium unavailable')
    document = composer_document().replace('const routeRequest=', 'const fixtureRouteRequest=').replace(
        'const requestSetup=', 'const fixtureRequestSetup=')
    document = document.replace('<script>', '''<script>
let releasePreview,holdPreview=true;
const phase=new URLSearchParams(location.search).get('phase');
const routeRequest=async(...args)=>{
 if(holdPreview&&phase==='preview')await new Promise(resolve=>releasePreview=resolve);
 return fixtureRouteRequest(...args);
};
const requestSetup=async(path,body)=>{
 if(holdPreview&&phase==='quote'&&body?.action==='billing_quote')await new Promise(resolve=>releasePreview=resolve);
 return fixtureRequestSetup(path,body);
};
''')
    document = document.replace('</script></html>', '''
(async()=>{
 const check=(ok,message)=>{if(!ok)throw Error(message)};
 const mode=new URLSearchParams(location.search).get('mode'),state=composerCovers.get(input);
 state.select(mode);if(mode==='cover')await testFile();else await new Promise(resolve=>setTimeout(resolve,0));
 paid=true;approvePayment=true;
 const config={url:'/toy/letter/send',data:{content:input.value}};
 const pending=window.__oliviaPrepareLetterRoute(config);
 await new Promise(resolve=>setTimeout(resolve,0));
 document.querySelector('.olivia-compose-'+mode+' .olivia-cover-options button:last-child').click();
 releasePreview();
 let canceled=false;try{await pending}catch(error){canceled=error.__CANCEL__===true}
 check(canceled,'stale audio submission accepted after video selected');
 check(!config.data.material,'canceled submission mutated the request');
 check(state.materialForSend()[mode==='cover'?'cover_output':'original_output']==='video','video selection lost');
 holdPreview=false;
 const prepared=await window.__oliviaPrepareLetterRoute({url:'/toy/letter/send',data:{content:input.value}});
 check(prepared.data.material[mode==='cover'?'cover_output':'original_output']==='video','resend did not use video');
 check(paymentMessage==='','no charge question before a video letter goes out');
 document.querySelector('.olivia-compose-'+mode+' .olivia-cover-options button').click();
 const audio=await window.__oliviaPrepareLetterRoute({url:'/toy/letter/send',data:{content:input.value}});
 check(paymentMessage===''&&audio.data.material[mode==='cover'?'cover_output':'original_output']==='audio','audio letter goes out as chosen, no charge question');
 document.getElementById('acceptance').textContent='PASS';
})().catch(error=>document.getElementById('acceptance').textContent='FAIL:'+error.message);
</script></html>''')
    page = tmp_path / 'selection.html'
    page.write_text(document, encoding='utf-8')
    result = subprocess.run([str(browser), '--headless', '--disable-gpu', '--no-first-run',
        '--disable-background-networking', '--disable-component-update',
        f'--user-data-dir={tmp_path / "profile"}', '--virtual-time-budget=1500',
        '--dump-dom', page.as_uri() + '?mode=' + mode + '&phase=' + phase], capture_output=True,
        text=True, encoding='utf-8', errors='replace', timeout=45)
    assert result.returncode == 0, result.stderr[-1500:]
    assert '<pre id="acceptance">PASS</pre>' in result.stdout, result.stdout.split('<pre id="acceptance">')[-1][:500]


def test_letter_pictures_upload_send_with_an_ordinary_letter_and_leave_once_sent(tmp_path):
    browser = Path('C:/Program Files/Google/Chrome/Application/chrome.exe')
    if not browser.is_file():
        pytest.skip('Headless Chromium unavailable')
    document = composer_document().replace('</script></html>', '''
const fixtureFetch=window.fetch;let uploads=0,holdUpload=false,releaseUpload=null;
const pictureId=n=>String(n).padStart(32,'0');
window.fetch=async(url,request)=>{
 if(new URL(url).pathname!=='/toy/letter/image/upload')return fixtureFetch(url,request);
 if(holdUpload)await new Promise(resolve=>releaseUpload=resolve);
 const n=++uploads;
 return {ok:true,json:async()=>({code:0,data:{image_id:pictureId(n),url:'http://127.0.0.1:8899/toy/media/letter-image-'+pictureId(n)+'.png'}})};
};
(async()=>{
 const check=(ok,message)=>{if(!ok)throw Error(message)};
 const wait=ms=>new Promise(resolve=>setTimeout(resolve,ms));
 const state=composerCovers.get(input),strip=document.querySelector('.olivia-compose-pictures');
 const pictureInput=document.querySelector('.olivia-compose-grid>input[type=file]');
 const choose=async(...names)=>{const dt=new DataTransfer();for(const name of names)dt.items.add(new File([new Uint8Array(8)],name,{type:'image/png'}));pictureInput.files=dt.files;await pictureInput.onchange()};
 const prepare=()=>window.__oliviaPrepareLetterRoute({url:'/toy/letter/send',data:{content:input.value}});
 const add=[...strip.querySelectorAll('button')].find(node=>node.textContent==='添加图片');
 check(add&&!strip.hidden&&strip.closest('.olivia-compose-navigation'),'picture button beside the letter tabs');
 check(document.querySelector('input[type=file]').accept.includes('.wav'),'the song file stays the first file input');
 await choose('a.png','b.JPG','notes.txt');
 check(state.images.length===2&&strip.querySelectorAll('.olivia-compose-picture img').length===2,'two pictures, text refused');
 check(strip.textContent.includes('PNG'),'type hint shown');
 let config=await prepare();
 check(JSON.stringify(config.data.material.image_ids)===JSON.stringify([pictureId(1),pictureId(2)]),'pictures named in the letter');
 check(!('cover_source_id' in config.data.material)&&config.data.content==='今晚想听你唱一首歌。','ordinary letter otherwise');
 check(!('cover_source_id' in calls.filter(item=>item.path==='/toy/letter/route-preview').pop().body),'preview asks no cover');
 strip.querySelector('.olivia-compose-picture button').click();
 check(state.images.length===1&&state.images[0].image_id===pictureId(2),'one removed');
 await choose('c.webp','d.png','e.jpeg','f.png');
 check(state.images.length===4&&add.hidden&&strip.textContent.includes('4'),'at most four');
 state.select('cover');check(strip.hidden,'song pages hide the pictures');
 await testFile();config=await prepare();check(!config.data.material.image_ids&&config.data.material.cover_source_id,'a cover carries no pictures');
 state.select('letter');check(!strip.hidden&&state.images.length===4,'pictures kept across tabs');
 state.clearPictures();holdUpload=true;const pending=choose('g.png');await wait(0);
 check(add.disabled,'busy while uploading');
 let blocked='';try{await prepare()}catch(error){blocked=error.message}
 check(blocked.includes('图片还在添加'),'no send while a picture uploads');
 releaseUpload();await pending;holdUpload=false;
 config=await prepare();check(config.data.material.image_ids.length===1,'uploaded picture sent');
 await wait(600);check(state.images.length===1,'kept while the send is under way');
 input.value='';await wait(300);check(state.images.length===1,'kept until the server accepts the send');
 for(const fn of (Array.isArray(config.transformResponse)?config.transformResponse:[]))fn.call(config,{code:0,data:{letter_id:'sent-pic'}},{},200);
 check(state.images.length===0,'gone once the server accepts the letter');
 input.value='另一封信';await choose('h.png');document.getElementById('clear').click();
 check(state.images.length===0,'clear empties the pictures too');
 document.getElementById('acceptance').textContent='PASS';
})().catch(error=>document.getElementById('acceptance').textContent='FAIL:'+error.message);
</script></html>''')
    page = tmp_path / 'pictures.html'
    page.write_text(document, encoding='utf-8')
    result = subprocess.run([str(browser), '--headless', '--disable-gpu', '--no-first-run',
        '--disable-background-networking', '--disable-component-update',
        f'--user-data-dir={tmp_path / "profile"}', '--virtual-time-budget=5000',
        '--dump-dom', page.as_uri()], capture_output=True,
        text=True, encoding='utf-8', errors='replace', timeout=45)
    assert result.returncode == 0, result.stderr[-1500:]
    assert '<pre id="acceptance">PASS</pre>' in result.stdout, result.stdout.split('<pre id="acceptance">')[-1][:500]


def test_audio_collection_reuses_existing_waveform_and_stays_outside_paper():
    source = BOOTSTRAP_JAVASCRIPT
    assert "collect.className='olivia-wave-style'" in source
    assert "toolbar.append(collect)" in source
    assert "if(paper)paper.before(toolbar);else this.before(toolbar)" in source
    assert "this.waveCleanup=letterWave(wave,seek,audio,url)" in source
    assert "'/toy/local-songs/from-letter'" in source
    assert "cancelAnimationFrame(placementFrame);toolbar.remove()" in source


def test_world_main_navigation_lifecycle(tmp_path):
    browser=Path('C:/Program Files/Google/Chrome/Application/chrome.exe')
    if not browser.is_file():pytest.skip('Headless Chromium unavailable')
    source=BOOTSTRAP_JAVASCRIPT
    nav=source[source.index('  const WORLD_ROUTE ='):source.index('  const finishInitialSetup =')]
    page=tmp_path/'world.html'
    page.write_text('''<!doctype html><meta charset="utf-8"><pre id="acceptance"></pre><script>'''+SHIM+'''</script><script>
const text=(tag,copy)=>{const n=document.createElement(tag);n.textContent=copy;return n};
const button=(copy,fn)=>{const n=text('button',copy);n.onclick=fn;return n};
const STATUS_PATH='/status';let reads=0;
const requestJson=async()=>{reads++;return {capabilities:{private_world:{state:'available'}}}};
const renderPrivateWorldPanel=async(panel)=>panel.append(text('p','真实接口内容'));
const openDialog=()=>{};
let routeRecord,pushes=[];
window.__oliviaNativeView={h:(tag)=>document.createElement(tag),router:{hasRoute:()=>!!routeRecord,addRoute:r=>routeRecord=r,push:path=>pushes.push(path)}};
''' + nav + '''
(async()=>{const check=(ok,msg)=>{if(!ok)throw Error(msg)};
installNativeWorldRoute();check(routeRecord.path==='/world','independent native route');
location.hash=WORLD_ROUTE;mountMainNavigation();
const view=routeRecord.component,el=view.render();document.body.append(el);view.mounted.call({$el:el});await Promise.resolve();
const links=[...document.querySelectorAll('nav a')];check(links.map(n=>n.textContent).join(',')==='信箱,世界,物品栏,曲库','navigation order');
const navigationLeft=document.querySelector('nav').style.left;
check(links[1].getAttribute('aria-current')==='page','world selected');check(document.querySelector('main [data-world-main]'),'world main mounted');
mountMainNavigation();check(reads===1,'does not reload on DOM changes');
links[3].click();check(pushes[0]==='/studio','navigation uses native router');
view.beforeUnmount.call({$el:el});el.remove();location.hash='#/studio';mountMainNavigation();check(!document.querySelector('[data-olivia-world-page]'),'world removed');check(links[3].getAttribute('aria-current')==='page','studio selected');check(document.querySelector('nav').style.left===navigationLeft,'navigation stays in place');
location.hash='#/collection';mountMainNavigation();check(links[0].getAttribute('aria-current')==='page','mailbox selected');
document.getElementById('acceptance').textContent='PASS';
})().catch(e=>document.getElementById('acceptance').textContent='FAIL:'+e.message);
</script>''',encoding='utf-8')
    result=subprocess.run([str(browser),'--headless','--disable-gpu','--no-first-run','--no-default-browser-check','--disable-background-networking','--disable-component-update',f'--user-data-dir={tmp_path / "profile"}','--virtual-time-budget=1000','--dump-dom',page.as_uri()],capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=90)
    assert '<pre id="acceptance">PASS</pre>' in result.stdout,result.stdout[-1800:]


def test_letter_pictures_can_be_pasted_into_an_ordinary_letter(tmp_path):
    browser = Path('C:/Program Files/Google/Chrome/Application/chrome.exe')
    if not browser.is_file():
        pytest.skip('Headless Chromium unavailable')
    document = composer_document().replace('</script></html>', '''
const fixtureFetch=window.fetch;let uploads=0;
window.fetch=async(url,request)=>{
 if(new URL(url).pathname!=='/toy/letter/image/upload')return fixtureFetch(url,request);
 const n=String(++uploads).padStart(32,'0');
 return {ok:true,json:async()=>({code:0,data:{image_id:n,url:'http://127.0.0.1:8899/toy/media/letter-image-'+n+'.png'}})};
};
(async()=>{
 const check=(ok,message)=>{if(!ok)throw Error(message)};
 const wait=ms=>new Promise(resolve=>setTimeout(resolve,ms));
 const state=composerCovers.get(input);
 // A copied picture often has no file name; pasting it adds it, and text pasted with it still goes in.
 const paste=dt=>{const event=new ClipboardEvent('paste',{bubbles:true,cancelable:true,clipboardData:dt});input.dispatchEvent(event);return event};
 let dt=new DataTransfer();dt.items.add(new File([new Uint8Array(8)],'',{type:'image/png'}));
 check(paste(dt).defaultPrevented,'a pasted picture alone is taken');
 await wait(50);check(state.images.length===1,'pasted picture added');
 dt=new DataTransfer();dt.items.add(new File([new Uint8Array(8)],'',{type:'image/jpeg'}));dt.setData('text/plain','看这个');
 check(!paste(dt).defaultPrevented,'text pasted with a picture still goes in');
 await wait(50);check(state.images.length===2,'picture pasted with text added');
 dt=new DataTransfer();dt.items.add(new File([new Uint8Array(8)],'notes.txt',{type:'text/plain'}));
 paste(dt);await wait(50);check(state.images.length===2,'a pasted text file is refused');
 state.select('cover');dt=new DataTransfer();dt.items.add(new File([new Uint8Array(8)],'c.png',{type:'image/png'}));
 check(!paste(dt).defaultPrevented,'song pages ignore pasted pictures');
 await wait(50);state.select('letter');check(state.images.length===2,'nothing added on a song page');
 document.getElementById('acceptance').textContent='PASS';
})().catch(error=>document.getElementById('acceptance').textContent='FAIL:'+error.message);
</script></html>''')
    page = tmp_path / 'drop.html'
    page.write_text(document, encoding='utf-8')
    result = subprocess.run([str(browser), '--headless', '--disable-gpu', '--no-first-run',
        '--disable-background-networking', '--disable-component-update',
        f'--user-data-dir={tmp_path / "profile"}', '--virtual-time-budget=5000',
        '--dump-dom', page.as_uri()], capture_output=True,
        text=True, encoding='utf-8', errors='replace', timeout=45)
    assert result.returncode == 0, result.stderr[-1500:]
    assert '<pre id="acceptance">PASS</pre>' in result.stdout, result.stdout.split('<pre id="acceptance">')[-1][:500]


def _headless_browser():
    browser = shutil.which('google-chrome') or shutil.which('chromium')
    if os.name == 'nt':
        browser = next((str(p) for p in [
            Path('C:/Program Files/Google/Chrome/Application/chrome.exe'),
            Path('C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'),
        ] if p.is_file()), None)
    if not browser:
        pytest.skip('Headless Chromium unavailable')
    return browser


def _run_composer_script(tmp_path, script, *, name='case.html', budget=3500, use_real_i18n=False, lang=None, prelude=''):
    from runtime.ui_i18n import I18N_JAVASCRIPT
    browser = _headless_browser()
    document = composer_document()
    if use_real_i18n:
        lang_setup = f'localStorage.setItem("olivia.ui.language",{lang!r});' if lang else ''
        document = document.replace(
            '<script data-shim>' + SHIM + '</script>',
            '<script>' + lang_setup + I18N_JAVASCRIPT + '\nconst t=(zh,vars)=>window.oliviaI18n.t(zh,vars);</script>',
            1,
        )
    if prelude:
        document = document.replace('const routeRequest=', 'const fixtureRouteRequest=').replace(
            'const requestSetup=', 'const fixtureRequestSetup=').replace('<script>', '<script>\n' + prelude + '\n', 1)
    document = document.replace(
        "const input=document.querySelector('.mail-box-write-dialog-content-textarea');",
        "const BACK=document.getElementById('backdrop').innerHTML;\n"
        "const input=document.querySelector('.mail-box-write-dialog-content-textarea');",
        1,
    )
    helpers = r'''
const makeWavBytes = (samples = 800) => {
  const bytes = new Uint8Array(44 + samples * 2);
  const view = new DataView(bytes.buffer);
  const str = (off, s) => { for (let i = 0; i < s.length; i++) bytes[off + i] = s.charCodeAt(i); };
  str(0, 'RIFF'); view.setUint32(4, 36 + samples * 2, true); str(8, 'WAVE');
  str(12, 'fmt '); view.setUint32(16, 16, true); view.setUint16(20, 1, true); view.setUint16(22, 1, true);
  view.setUint32(24, 8000, true); view.setUint32(28, 16000, true); view.setUint16(32, 2, true); view.setUint16(34, 16, true);
  str(36, 'data'); view.setUint32(40, samples * 2, true);
  return bytes;
};
const chooseWav = async (name = '晴天.wav') => {
  const dt = new DataTransfer();
  dt.items.add(new File([makeWavBytes()], name, {type: 'audio/wav'}));
  const fileInput = document.querySelector('.olivia-compose-cover input[type=file]');
  fileInput.files = dt.files;
  await fileInput.onchange();
};
const rebuildComposer = (value) => {
  document.getElementById('backdrop').innerHTML = BACK;
  const nextInput = document.querySelector('.mail-box-write-dialog-content-textarea');
  const nextSend = document.getElementById('send');
  nextInput.addEventListener('input', () => { nextSend.disabled = !nextInput.value.trim(); });
  nextInput.value = value;
  nextSend.disabled = !nextInput.value.trim();
  mountCoverComposer(nextInput);
  return {input: nextInput, send: nextSend, state: composerCovers.get(nextInput)};
};
const axiosDefaultTransform = (data) => {
  if (typeof data === 'string') {
    try { return JSON.parse(data); } catch (_) { return data; }
  }
  return data;
};
const prepareAxiosSend = (el) => window.__oliviaPrepareLetterRoute({
  url: '/toy/letter/send',
  data: {content: el.value},
  transformResponse: [axiosDefaultTransform],
});
const deliverAxiosResponse = (config, status, payload) => {
  const fns = Array.isArray(config.transformResponse)
    ? config.transformResponse
    : typeof config.transformResponse === 'function'
      ? [config.transformResponse]
      : [];
  let data = typeof payload === 'string' ? payload : JSON.stringify(payload);
  for (const fn of fns) {
    data = status === undefined ? fn.call(config, data, {}) : fn.call(config, data, {}, status);
  }
  return data;
};
'''
    document = document.replace('</script></html>', helpers + script + '\n</script></html>')
    page = tmp_path / name
    page.write_text(document, encoding='utf-8')
    result = subprocess.run([
        browser, '--headless', '--disable-gpu', '--no-first-run', '--no-default-browser-check',
        '--disable-background-networking', '--disable-component-update', '--disable-extensions',
        '--autoplay-policy=no-user-gesture-required',
        f'--user-data-dir={tmp_path / "profile"}', f'--virtual-time-budget={budget}',
        '--dump-dom', page.as_uri(),
    ], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=60)
    assert result.returncode == 0, result.stderr[-1500:]
    assert '<pre id="acceptance">PASS</pre>' in result.stdout, result.stdout.split('<pre id="acceptance">')[-1][:1500]


def test_cover_draft_survives_composer_rebuild_and_sing_tab_returns_to_cover(tmp_path):
    _run_composer_script(tmp_path, r'''
const origFetch = window.fetch;
let sourceFetches = 0, sourceStatus = 200;
window.fetch = async (url, req) => {
  const path = new URL(url).pathname;
  if (path === '/toy/cover/lyrics') {
    return {ok: true, json: async () => ({code: 0, data: {lyrics: '识别出的原始歌词', language: 'ja'}})};
  }
  if (path.startsWith('/toy/cover/source/')) {
    sourceFetches++;
    if (sourceStatus !== 200) return {ok: false, status: sourceStatus};
    return {ok: true, blob: async () => new Blob([makeWavBytes()], {type: 'audio/wav'})};
  }
  return origFetch(url, req);
};
(async () => {
  const check = (ok, msg) => { if (!ok) throw Error(msg); };
  const send = (el) => window.__oliviaPrepareLetterRoute({url: '/toy/letter/send', data: {content: el.value}});

  // Step 1: choose song, edit lyrics/arrangement, select video, send in one go.
  const s1 = composerCovers.get(input);
  s1.select('cover');
  await chooseWav('晴天.wav');
  document.querySelector('[aria-label="翻唱歌词"]').value = '我自己填的歌词';
  document.querySelector('[aria-label="编曲风格"]').value = '  古风，二胡和竹笛 ';
  document.querySelector('.olivia-compose-cover .olivia-cover-options button:last-child').click();
  const c1 = await send(input);
  check(c1.data.content === '请翻唱《晴天》。', 'step1 content');
  check(c1.data.material.cover_source_id === 'a'.repeat(32), 'step1 source');
  check(c1.data.material.cover_lyrics === '我自己填的歌词', 'step1 lyrics');
  check(c1.data.material.cover_language === 'ja', 'step1 language');
  check(c1.data.material.cover_options.arrangement === '古风，二胡和竹笛', 'step1 arrangement');
  check(c1.data.material.cover_output === 'video', 'step1 video');
  check(!c1.data.material.original_output, 'step1 not original');
  const firstObjectUrl = s1.objectUrl;
  check(typeof firstObjectUrl === 'string' && firstObjectUrl.startsWith('blob:'), 'step1 blob url');

  // Step 2: leave mailbox (rebuild textarea with native kept draft) and come back.
  const keep = input.value;
  const r2 = rebuildComposer(keep);
  check(r2.state.mode === 'cover', 'step2 stayed on cover tab');
  check(!document.querySelector('.olivia-compose-cover').hidden, 'step2 cover panel visible');
  check(document.querySelector('.olivia-cover-name').textContent === '晴天.wav', 'step2 filename');
  check(document.querySelector('[aria-label="翻唱歌词"]').value === '我自己填的歌词', 'step2 lyrics');
  check(document.querySelector('[aria-label="编曲风格"]').value === '  古风，二胡和竹笛 ', 'step2 arrangement');
  check(document.querySelector('.olivia-compose-cover .olivia-cover-options button:last-child').getAttribute('aria-pressed') === 'true', 'step2 video pressed');
  check(document.querySelector('.olivia-cover-wave canvas') !== null, 'step2 waveform canvas');
  check(!document.querySelector('.olivia-cover-play').closest('.olivia-cover-row').hidden, 'step2 player visible');
  check(r2.state.objectUrl === firstObjectUrl, 'step2 reuses existing playable blob url');
  const c2 = await send(r2.input);
  check(c2.data.material.cover_source_id === 'a'.repeat(32), 'step2 send keeps song');
  check(c2.data.material.cover_lyrics === '我自己填的歌词', 'step2 send keeps lyrics');
  check(c2.data.material.cover_language === 'ja', 'step2 send keeps language');
  check(c2.data.material.cover_options.arrangement === '古风，二胡和竹笛', 'step2 send keeps arrangement');
  check(c2.data.material.cover_output === 'video' && !c2.data.material.original_output, 'step2 send keeps video');

  // Step 3: click "演唱与翻唱" (both directly and after switching to 普通信件 & rebuilding) stays/returns to cover.
  const singBtn = () => [...document.querySelectorAll('.olivia-compose-navigation button')].find(x => x.textContent === '演唱与翻唱');
  singBtn().click();
  await new Promise(r => setTimeout(r, 0));
  check(r2.state.mode === 'cover', 'step3a sing button stays on cover');
  const c3a = await send(r2.input);
  check(c3a.data.material.cover_source_id === 'a'.repeat(32) && c3a.data.material.cover_output === 'video' && !c3a.data.material.original_output, 'step3a direct send keeps cover');

  r2.state.select('letter');
  const r3 = rebuildComposer(r2.input.value);
  check(r3.state.mode === 'letter', 'step3b returned to letter tab');
  singBtn().click();
  await new Promise(r => setTimeout(r, 0));
  check(r3.state.mode === 'cover', 'step3b sing button returns to last music tab (cover)');
  const c3b = await send(r3.input);
  check(c3b.data.material.cover_source_id === 'a'.repeat(32) && c3b.data.material.cover_lyrics === '我自己填的歌词' && c3b.data.material.cover_output === 'video', 'step3b send after returning keeps cover');

  // Audio preview: playable directly, reloads from coverFile or /toy/cover/source/<id>.wav on failure, never loses song.
  const origPlay = HTMLMediaElement.prototype.play;
  let playCalls = 0, failUntil = 0;
  HTMLMediaElement.prototype.play = function () {
    playCalls++;
    if (playCalls <= failUntil) return Promise.reject(new Error('stale blob'));
    return Promise.resolve();
  };
  try {
    // 1) Reused blob plays directly without refetching server.
    document.querySelector('.olivia-cover-play').click();
    await new Promise(r => setTimeout(r, 20));
    check(playCalls === 1 && sourceFetches === 0, 'direct playback reuses existing blob');

    // 2) First play fails -> reloads from coverFile (new blob url) and plays.
    playCalls = 0; failUntil = 1;
    const beforeReload = r3.state.objectUrl;
    document.querySelector('.olivia-cover-play').click();
    await new Promise(r => setTimeout(r, 20));
    check(playCalls === 2 && r3.state.objectUrl !== beforeReload && sourceFetches === 0, 'reloaded from local coverFile');

    // 3) No objectUrl and no coverFile -> rebuild & play reloads from /toy/cover/source/<id>.wav.
    r3.state.objectUrl = null; r3.state.coverFile = null;
    const r4 = rebuildComposer(r3.input.value);
    playCalls = 0; failUntil = 0;
    document.querySelector('.olivia-cover-play').click();
    await new Promise(r => setTimeout(r, 20));
    check(sourceFetches === 1 && playCalls === 1 && r4.state.objectUrl?.startsWith('blob:'), 'reloaded from local server cover source');

    // 4) Even if playback & reload completely fail, song and lyrics are never dropped.
    r4.state.objectUrl = null; r4.state.coverFile = null; sourceStatus = 404;
    const r5 = rebuildComposer(r4.input.value);
    playCalls = 0; failUntil = 99;
    document.querySelector('.olivia-cover-play').click();
    await new Promise(r => setTimeout(r, 20));
    check(document.querySelector('.olivia-compose-cover [role=status]').textContent.includes('无法播放'), 'playback failure reported');
    check(r5.state.material?.cover_source_id === 'a'.repeat(32), 'playback failure did not drop song');
    check(document.querySelector('[aria-label="翻唱歌词"]').value === '我自己填的歌词', 'playback failure did not drop lyrics');
    const c5 = await send(r5.input);
    check(c5.data.material.cover_source_id === 'a'.repeat(32) && c5.data.material.cover_output === 'video', 'song still sendable after preview error');
  } finally {
    HTMLMediaElement.prototype.play = origPlay;
  }
  document.getElementById('acceptance').textContent = 'PASS';
})().catch(e => document.getElementById('acceptance').textContent = 'FAIL:' + e.message + ' ' + e.stack);
''', name='repro3.html')


def test_cover_send_failure_retains_draft_for_retry_across_rebuild(tmp_path):
    _run_composer_script(tmp_path, r'''
(async () => {
  const check = (ok, msg) => { if (!ok) throw Error(msg); };
  const wait = ms => new Promise(r => setTimeout(r, ms));
  const send = el => window.__oliviaPrepareLetterRoute({url: '/toy/letter/send', data: {content: el.value}});

  const st = composerCovers.get(input);
  st.select('cover');
  await chooseWav('晴天.wav');
  document.querySelector('[aria-label="翻唱歌词"]').value = '失败后保留的歌词';
  document.querySelector('[aria-label="编曲风格"]').value = '民谣吉他';
  document.querySelector('.olivia-compose-cover .olivia-cover-options button:last-child').click();

  // Failure 1: route-preview fails before send -> everything stays intact for retry.
  failRoute = true;
  let caught = '';
  try { await send(input); } catch (e) { caught = e.message; }
  check(caught.includes('LLM_TIMEOUT'), 'preflight error surfaced');
  failRoute = false;

  // Failure 2: preflight succeeds (sets pendingSend), then HTTP /send fails so native keeps input.value.
  const prepared1 = await send(input);
  check(prepared1.data.material.cover_source_id === 'a'.repeat(32) && prepared1.data.material.cover_output === 'video', 'first prepared payload');
  await wait(400);
  check(st.material?.cover_source_id === 'a'.repeat(32), 'kept while dialog open after failed HTTP send');

  // User leaves mailbox and comes back while native still holds draft -> still intact and retryable.
  const r2 = rebuildComposer(input.value);
  check(r2.state.mode === 'cover', 'still on cover tab after failed send + rebuild');
  check(r2.state.material?.cover_source_id === 'a'.repeat(32), 'song retained across failed send + rebuild');
  check(document.querySelector('[aria-label="翻唱歌词"]').value === '失败后保留的歌词', 'lyrics retained');
  check(document.querySelector('[aria-label="编曲风格"]').value === '民谣吉他', 'arrangement retained');
  const retry = await send(r2.input);
  check(retry.data.material.cover_source_id === 'a'.repeat(32), 'retry carries song');
  check(retry.data.material.cover_lyrics === '失败后保留的歌词', 'retry carries lyrics');
  check(retry.data.material.cover_options.arrangement === '民谣吉他', 'retry carries arrangement');
  check(retry.data.material.cover_output === 'video', 'retry carries video');
  document.getElementById('acceptance').textContent = 'PASS';
})().catch(e => document.getElementById('acceptance').textContent = 'FAIL:' + e.message);
''', name='send-fail.html', prelude='''
let failRoute = false;
const routeRequest = async (path, body) => {
  if (failRoute) throw new Error('LLM_TIMEOUT');
  return fixtureRouteRequest(path, body);
};
const requestSetup = (...args) => fixtureRequestSetup(...args);
''')


def test_cover_send_success_clears_song_and_lyrics_for_next_letter(tmp_path):
    _run_composer_script(tmp_path, r'''
(async () => {
  const check = (ok, msg) => { if (!ok) throw Error(msg); };
  const wait = ms => new Promise(r => setTimeout(r, ms));
  const send = el => window.__oliviaPrepareLetterRoute({url: '/toy/letter/send', data: {content: el.value}});

  // Path A: send succeeds, dialog closes immediately, next letter opens with empty native draft.
  const st = composerCovers.get(input);
  st.select('cover');
  await chooseWav('晴天.wav');
  document.querySelector('[aria-label="翻唱歌词"]').value = '第一封歌词';
  document.querySelector('[aria-label="编曲风格"]').value = '弦乐';
  document.querySelector('.olivia-compose-cover .olivia-cover-options button:last-child').click();
  const c1 = await prepareAxiosSend(input);
  check(c1.data.material.cover_source_id === 'a'.repeat(32) && c1.data.material.cover_output === 'video', 'first cover sent');
  deliverAxiosResponse(c1, 200, {code: 0, data: {letter_id: 'cover-1', status: 'PENDING'}});

  const r2 = rebuildComposer('');
  check(r2.state.mode === 'letter' && r2.input.value === '', 'next letter starts clean on ordinary tab');
  check(r2.state.material === null, 'previous cover song cleared');
  const sing = [...document.querySelectorAll('.olivia-compose-navigation button')].find(x => x.textContent === '演唱与翻唱');
  sing.click();
  check(r2.state.mode === 'cover', 'sing button remembers cover sub-tab');
  check(document.querySelector('.olivia-cover-name').textContent === '未选择原曲', 'filename reset');
  check(document.querySelector('[aria-label="翻唱歌词"]').value === '', 'lyrics cleared');
  check(document.querySelector('[aria-label="编曲风格"]').value === '', 'arrangement cleared');
  check(document.querySelector('.olivia-compose-cover .olivia-cover-options button').getAttribute('aria-pressed') === 'true', 'output reset to audio');
  check(r2.send.disabled, 'empty cover cannot send');

  // Path B: dialog stays open while server accepts send.
  await chooseWav('稻香.wav');
  document.querySelector('[aria-label="翻唱歌词"]').value = '第二封歌词';
  const c2 = await prepareAxiosSend(r2.input);
  deliverAxiosResponse(c2, 200, {code: 0, data: {letter_id: 'cover-2', status: 'PENDING'}});
  check(r2.state.material === null && r2.state.mode === 'letter', 'in-place server accept resets cover state');
  check(document.querySelector('[aria-label="翻唱歌词"]').value === '', 'in-place lyrics cleared');
  document.getElementById('acceptance').textContent = 'PASS';
})().catch(e => document.getElementById('acceptance').textContent = 'FAIL:' + e.message);
''', name='send-success.html')


def test_cover_leave_mid_selection_and_mid_upload_preserves_state(tmp_path):
    _run_composer_script(tmp_path, r'''
const origFetch = window.fetch;
let holdUpload = false, releaseUpload = null, holdLyrics = false, releaseLyrics = null;
window.fetch = async (url, req) => {
  const path = new URL(url).pathname;
  if (path === '/toy/cover/upload') {
    if (holdUpload) await new Promise(r => { releaseUpload = r; });
    return {ok: true, json: async () => ({code: 0, data: {source_id: 'b'.repeat(32), asr_available: true}})};
  }
  if (path === '/toy/cover/lyrics') {
    if (holdLyrics) await new Promise(r => { releaseLyrics = r; });
    return {ok: true, json: async () => ({code: 0, data: {lyrics: '途中识别出的歌词', language: 'zh'}})};
  }
  return origFetch(url, req);
};
(async () => {
  const check = (ok, msg) => { if (!ok) throw Error(msg); };
  const wait = ms => new Promise(r => setTimeout(r, ms));
  const send = el => window.__oliviaPrepareLetterRoute({url: '/toy/letter/send', data: {content: el.value}});

  // Case 1: switch to cover tab, leave BEFORE picking a song, come back -> stays on cover tab.
  composerCovers.get(input).select('cover');
  const r1 = rebuildComposer('');
  check(r1.state.mode === 'cover' && r1.state.material === null && r1.send.disabled, 'left before picking file stays on cover');

  // Case 2: pick song -> leave WHILE upload in flight -> come back while still uploading -> leave during ASR -> ASR finishes while away -> come back.
  holdUpload = true; holdLyrics = true;
  const uploading = chooseWav('夜曲.wav');
  await wait(0);
  check(r1.state.busy === true, 'upload started');
  const r2 = rebuildComposer('');
  check(r2.state.mode === 'cover' && r2.state.busy === true, 'still busy on cover after returning mid-upload');
  check(document.querySelector('.olivia-compose-cover .olivia-cover-row button').disabled, 'choose disabled while uploading');

  releaseUpload();
  await wait(20);
  check(r2.state.material?.cover_source_id === 'b'.repeat(32) && r2.state.busy === true, 'uploaded and transcribing');
  check(r2.input.value === '请翻唱《夜曲》。', 'input synced after upload finished on rebuilt view');

  const keepDuringAsr = r2.input.value;
  document.getElementById('backdrop').innerHTML = BACK;
  releaseLyrics();
  await uploading;
  await wait(10);

  const r3 = rebuildComposer(keepDuringAsr);
  check(r3.state.mode === 'cover' && r3.state.busy === false, 'ASR finished cleanly while away');
  check(document.querySelector('.olivia-cover-name').textContent === '夜曲.wav', 'filename hydrated');
  check(document.querySelector('[aria-label="翻唱歌词"]').value === '途中识别出的歌词', 'lyrics hydrated after away-ASR');
  check(r3.state.material.cover_language === 'zh', 'language hydrated after away-ASR');
  const prepared = await send(r3.input);
  check(prepared.data.content === '请翻唱《夜曲》。', 'send content matches');
  check(prepared.data.material.cover_source_id === 'b'.repeat(32), 'send carries uploaded song');
  check(prepared.data.material.cover_lyrics === '途中识别出的歌词', 'send carries recognized lyrics');
  document.getElementById('acceptance').textContent = 'PASS';
})().catch(e => document.getElementById('acceptance').textContent = 'FAIL:' + e.message + ' ' + e.stack);
''', name='mid-upload.html')


def test_cover_switch_song_replaces_old_and_survives_rebuild(tmp_path):
    _run_composer_script(tmp_path, r'''
const origFetch = window.fetch;
let seq = 0;
window.fetch = async (url, req) => {
  const path = new URL(url).pathname;
  if (path === '/toy/cover/upload') {
    if (uploadFails) return {ok: false, json: async () => ({code: 400})};
    seq++;
    return {ok: true, json: async () => ({code: 0, data: {source_id: String(seq).repeat(32), asr_available: true}})};
  }
  if (path === '/toy/cover/lyrics') {
    const body = JSON.parse(req.body);
    if (body.source_id === '1'.repeat(32)) return {ok: true, json: async () => ({code: 0, data: {lyrics: '第一首歌词', language: 'zh'}})};
    return {ok: true, json: async () => ({code: 0, data: {lyrics: '第二首歌词', language: 'en'}})};
  }
  return origFetch(url, req);
};
(async () => {
  const check = (ok, msg) => { if (!ok) throw Error(msg); };
  const send = el => window.__oliviaPrepareLetterRoute({url: '/toy/letter/send', data: {content: el.value}});

  const st = composerCovers.get(input);
  st.select('cover');
  await chooseWav('第一首.wav');
  document.querySelector('[aria-label="编曲风格"]').value = '钢琴抒情';
  document.querySelector('.olivia-compose-cover .olivia-cover-options button:last-child').click();
  const url1 = st.objectUrl;

  uploadFails = true;
  await chooseWav('坏文件.wav');
  uploadFails = false;
  check(st.material.cover_source_id === '1'.repeat(32) && document.querySelector('[aria-label="翻唱歌词"]').value === '第一首歌词', 'failed swap preserves first song');

  await chooseWav('第二首.wav');
  check(st.material.cover_source_id === '2'.repeat(32) && st.objectUrl !== url1, 'swapped to second song');
  check(input.value === '请翻唱《第二首》。', 'content updated to second song');

  const r2 = rebuildComposer(input.value);
  check(r2.state.mode === 'cover', 'stayed on cover');
  check(document.querySelector('.olivia-cover-name').textContent === '第二首.wav', 'second filename preserved');
  check(document.querySelector('[aria-label="翻唱歌词"]').value === '第二首歌词', 'second lyrics preserved');
  check(document.querySelector('[aria-label="编曲风格"]').value === '钢琴抒情', 'arrangement preserved across swap');
  const prepared = await send(r2.input);
  check(prepared.data.content === '请翻唱《第二首》。', 'send content is second song');
  check(prepared.data.material.cover_source_id === '2'.repeat(32), 'send source is second song');
  check(prepared.data.material.cover_lyrics === '第二首歌词', 'send lyrics are second song');
  check(prepared.data.material.cover_language === 'en', 'send language is second song');
  check(prepared.data.material.cover_output === 'video', 'send output stays video');
  document.getElementById('acceptance').textContent = 'PASS';
})().catch(e => document.getElementById('acceptance').textContent = 'FAIL:' + e.message);
''', name='switch-song.html')


def test_original_composer_draft_survives_rebuild(tmp_path):
    _run_composer_script(tmp_path, r'''
(async () => {
  const check = (ok, msg) => { if (!ok) throw Error(msg); };
  const wait = ms => new Promise(r => setTimeout(r, ms));
  const send = el => window.__oliviaPrepareLetterRoute({url: '/toy/letter/send', data: {content: el.value}});

  const st = composerCovers.get(input);
  st.select('original');
  await wait(20);
  const intent = document.querySelector('.olivia-original-intent textarea');
  intent.value = '秋天的晚风';
  intent.dispatchEvent(new Event('input'));
  document.querySelector('[name=caption]').value = '温暖的钢琴民谣';
  document.querySelector('[name=title]').value = '晚风';
  document.querySelector('[name=duration]').value = '210';
  document.querySelector('[name=negative_tags]').value = '重金属';
  document.querySelector('[name=style_weight]').value = '0.75';
  document.querySelector('[name=weirdness_constraint]').value = '0.25';
  document.querySelector('.olivia-compose-original .olivia-cover-options button:last-child').click();

  const r2 = rebuildComposer(input.value);
  await wait(30);
  check(r2.state.mode === 'original', 'rebuilt back onto original tab');
  check(document.querySelector('.olivia-original-intent textarea').value === '秋天的晚风', 'original intent preserved');
  check(document.querySelector('[name=caption]').value === '温暖的钢琴民谣', 'caption preserved');
  check(document.querySelector('[name=title]').value === '晚风', 'title preserved');
  check(document.querySelector('[name=duration]').value === '210', 'duration preserved');
  check(document.querySelector('[name=negative_tags]').value === '重金属', 'negative_tags preserved');
  check(document.querySelector('[name=style_weight]').value === '0.75', 'style_weight preserved');
  check(document.querySelector('[name=weirdness_constraint]').value === '0.25', 'weirdness_constraint preserved');
  check(document.querySelector('.olivia-compose-original .olivia-cover-options button:last-child').getAttribute('aria-pressed') === 'true', 'original video pressed');

  const prepared = await send(r2.input);
  check(prepared.data.content === '请为我原创演唱一首歌曲。秋天的晚风', 'original content preserved');
  check(prepared.data.material.original_output === 'video', 'original video sent');
  check(prepared.data.material.music_options.caption === '温暖的钢琴民谣', 'caption sent');
  check(prepared.data.material.music_options.title === '晚风', 'title sent');
  check(prepared.data.material.music_options.duration === 210, 'duration sent');
  check(prepared.data.material.music_options.negative_tags === '重金属', 'negative_tags sent');
  check(prepared.data.material.music_options.style_weight === 0.75, 'style_weight sent');
  check(prepared.data.material.music_options.weirdness_constraint === 0.25, 'weirdness_constraint sent');
  check(!prepared.data.material.cover_source_id, 'original carries no cover');

  r2.state.select('letter');
  const r3 = rebuildComposer(r2.input.value);
  await wait(20);
  check(r3.state.mode === 'letter', 'on letter tab');
  [...document.querySelectorAll('.olivia-compose-navigation button')].find(x => x.textContent === '演唱与翻唱').click();
  await wait(20);
  check(r3.state.mode === 'original', 'sing button returns to original');
  check(document.querySelector('.olivia-original-intent textarea').value === '秋天的晚风', 'intent still intact');

  const cOrig = await prepareAxiosSend(r3.input);
  deliverAxiosResponse(cOrig, 200, {code: 0, data: {letter_id: 'orig-sent', status: 'PENDING'}});
  const r4 = rebuildComposer('');
  await wait(20);
  check(r4.state.mode === 'letter', 'clean next letter after original send');
  [...document.querySelectorAll('.olivia-compose-navigation button')].find(x => x.textContent === '演唱与翻唱').click();
  await wait(20);
  check(r4.state.mode === 'original' && document.querySelector('.olivia-original-intent textarea').value === '', 'original intent cleared after send');
  check(document.querySelector('[name=caption]').value === '', 'caption cleared after send');
  check(document.querySelector('.olivia-compose-original .olivia-cover-options button').getAttribute('aria-pressed') === 'true', 'original output reset to audio');
  document.getElementById('acceptance').textContent = 'PASS';
})().catch(e => document.getElementById('acceptance').textContent = 'FAIL:' + e.message + ' ' + e.stack);
''', name='original-rebuild.html')


@pytest.mark.parametrize('lang,expected_msg', [
    ('zh-cn', '请先选好要翻唱的歌，再寄出'),
    ('en', 'Please choose the song you want covered before sending.'),
])
def test_cover_placeholder_without_song_blocked_on_frontend_zh_and_en(tmp_path, lang, expected_msg):
    _run_composer_script(tmp_path, f'''
(async () => {{
  const check = (ok, msg) => {{ if (!ok) throw Error(msg); }};
  const send = text => window.__oliviaPrepareLetterRoute({{url: '/toy/letter/send', data: {{content: text}}}});
  const state = composerCovers.get(input);

  for (const placeholder of ['请翻唱《晴天》。', 'Please cover “Sunny Day”.']) {{
    state.select('letter');
    input.value = placeholder;
    const beforeCalls = calls.length, beforeBilling = billingCalls;
    let blocked = null;
    try {{ await send(placeholder); }} catch (e) {{ blocked = e; }}
    check(blocked && blocked.message === {expected_msg!r}, 'blocked message for ' + placeholder + ': ' + blocked?.message);
    check(state.mode === 'cover', 'switched to cover tab for ' + placeholder);
    check(document.querySelector('.olivia-compose-cover [role=status]').textContent === {expected_msg!r}, 'status hint shown');
    check(calls.length === beforeCalls && billingCalls === beforeBilling, 'no route-preview or billing call when blocked');
  }}

  // Ordinary letters written by the user are never blocked.
  state.select('letter');
  for (const ordinary of [
    '今晚想听你唱一首歌。',
    '今天想听你翻唱晴天',
    '林离，请翻唱《晴天》。',
    '请翻唱《晴天》和《稻香》。',
    '请翻唱《晴天》',
    'Please cover Sunny Day.',
    'Please cover "Sunny Day".',
  ]) {{
    input.value = ordinary;
    const ok = await send(ordinary);
    check(ok.data.content === ordinary && !ok.data.material.cover_source_id, 'ordinary letter allowed: ' + ordinary);
  }}
  document.getElementById('acceptance').textContent = 'PASS';
}})().catch(e => document.getElementById('acceptance').textContent = 'FAIL:' + e.message);
''', name=f'guard-{lang}.html', use_real_i18n=True, lang=lang, prelude='''
let billingCalls = 0;
const routeRequest = (...args) => fixtureRouteRequest(...args);
const requestSetup = async (path, body) => {
  if (body?.action === 'billing_quote') billingCalls++;
  return fixtureRequestSetup(path, body);
};
''')


def _write_test_wav(path: Path):
    import wave
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), 'wb') as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(16000)
        wav.writeframes(b'\0\0' * 1600)


def test_cover_placeholder_without_song_blocked_on_server_and_old_page(tmp_path, monkeypatch):
    import asyncio
    from aiohttp import web
    from aiohttp.test_utils import TestClient, TestServer
    import local_server as server
    from letter_triage import TriageResult
    from runtime.video_reply_settings import VideoReplySettingsStore, REPLY_ROUTES

    settings = VideoReplySettingsStore.initialize(tmp_path)
    settings.mutate_tier('video_reply_setting:guard', 'audio')
    monkeypatch.setattr(server, 'video_reply_settings_store', settings)
    monkeypatch.setattr(server.store, 'letters', [])
    monkeypatch.setattr(server.store, 'request_keys', {})
    monkeypatch.setattr(server, '_reply_route_previews', {})
    monkeypatch.setattr(server, '_persist_store_state', lambda: None)
    monkeypatch.setattr(server, '_schedule_reply_job', lambda *a, **k: None)
    monkeypatch.setattr(server, '_missing_memory_component', lambda: None)
    monkeypatch.setattr(server, '_video_reply_dependencies_ready', lambda: True)
    monkeypatch.setattr(server, '_route_readiness', lambda *a, **k: dict.fromkeys(REPLY_ROUTES, True))
    monkeypatch.setenv('OLIVIA_LOCAL_DATA_ROOT', str(tmp_path))

    classified = []
    async def classify(content, routes):
        classified.append(content)
        return TriageResult('normal', 'text_letter', 'ordinary', 'completed', False)
    monkeypatch.setattr(server, '_classify_managed_route', classify)

    async def scenario():
        previews_for_old_page = {}
        for placeholder in ('请翻唱《晴天》。', 'Please cover “Sunny Day”.'):
            preview = await server.route('POST', '/toy/letter/route-preview', {'content': placeholder}, {})
            assert preview['code'] == 0, preview
            assert preview['data']['requires_cover_audio'] is True
            assert preview['data']['requested_route'] is None
            assert classified == []
            previews_for_old_page[placeholder] = preview['data']

            for extra_material in ({}, {'original_output': 'audio'}):
                refused = await server.route(
                    'POST', '/toy/letter/send',
                    {'content': placeholder, 'material': extra_material}, {}, defer_reply=True,
                )
                assert refused['code'] == 400, refused
                assert refused['message'] == 'COVER_SOURCE_REQUIRED'
                assert refused['data']['error_code'] == 'COVER_SOURCE_REQUIRED'
                assert refused['data']['requires_cover_audio'] is True
                assert server.store.letters == []
                assert classified == []

        for ordinary in (
            '今天想听你翻唱晴天',
            '林离，请翻唱《晴天》。',
            '请翻唱《晴天》和《稻香》。',
            'Please cover Sunny Day.',
        ):
            preview = await server.route('POST', '/toy/letter/route-preview', {'content': ordinary}, {})
            assert preview['code'] == 0 and preview['data']['requires_cover_audio'] is False
            sent = await server.route(
                'POST', '/toy/letter/send',
                {'content': ordinary, 'material': {'route_preview_token': preview['data']['token']}},
                {}, defer_reply=True,
            )
            assert sent['code'] == 0, sent
            server.store.letters[0]['letter_status'] = 'COMPLETED'
        assert len(classified) == 4
        assert len(server.store.letters) == 4

        source_id = 'c' * 32
        wav_path = tmp_path / 'cover-inputs' / source_id / 'source.wav'
        _write_test_wav(wav_path)
        app = web.Application()
        app.router.add_route('*', '/{tail:.*}', server.handler)
        async with TestClient(TestServer(app)) as client:
            confirm = {'X-Olivia-Companion-Action': 'confirmed'}
            assert (await client.get(f'/toy/cover/source/{source_id}.wav')).status == 403
            ok_resp = await client.get(f'/toy/cover/source/{source_id}.wav', headers=confirm)
            assert ok_resp.status == 200
            assert ok_resp.content_type == 'audio/wav'
            assert await ok_resp.read() == wav_path.read_bytes()
            assert (await client.get('/toy/cover/source/' + ('d' * 32) + '.wav', headers=confirm)).status == 404
            assert (await client.get('/toy/cover/source/not-a-valid-id.wav', headers=confirm)).status == 404
            assert (await client.get('/toy/cover/source/' + source_id + '.mp3', headers=confirm)).status == 404
        return previews_for_old_page

    previews_for_old_page = asyncio.run(scenario())

    # Old 2.5.30 page paired with new local_server.py: even without client-side template matching,
    # preview.requires_cover_audio from local_server switches to cover and cancels before billing/send.
    node = shutil.which('node')
    if node:
        import json
        script = r'''
const assert = require('node:assert/strict');
const previews = ''' + json.dumps(previews_for_old_page, ensure_ascii=False) + r''';
(async () => {
  for (const [content, preview] of Object.entries(previews)) {
    let tab = 'letter', billed = false;
    const editor = { select(mode) { tab = mode; } };
    const config = { url: '/toy/letter/send', data: { content } };
    const runOld2530Gate = async () => {
      const material = { route_preview_token: preview.token };
      if (preview.requires_cover_audio && !material.cover_source_id) {
        editor.select('cover');
        throw Object.assign(new Error('请在翻唱页选择原曲并确认歌词，再点击寄出。'), { config, code: 'ERR_CANCELED', __CANCEL__: true });
      }
      billed = true;
      return config;
    };
    await assert.rejects(() => runOld2530Gate(), err => err.__CANCEL__ === true);
    assert.equal(tab, 'cover');
    assert.equal(billed, false);
  }
})().catch(e => { console.error(e); process.exitCode = 1; });
'''
        p = tmp_path / 'old-page-new-server.cjs'
        p.write_text(script, encoding='utf-8')
        res = subprocess.run([node, str(p)], capture_output=True, text=True, timeout=15)
        assert res.returncode == 0, res.stderr


@pytest.mark.parametrize('tier', ['audio', 'video'])
@pytest.mark.parametrize('cover_output', ['video', 'audio'])
def test_resend_cover_letter_preserves_song_and_video_choice(tmp_path, monkeypatch, tier, cover_output):
    import asyncio
    import local_server as server
    from runtime.video_reply_settings import VideoReplySettingsStore, REPLY_ROUTES

    settings = VideoReplySettingsStore.initialize(tmp_path)
    settings.mutate_tier('video_reply_setting:resend-cover', tier)
    monkeypatch.setattr(server, 'video_reply_settings_store', settings)
    monkeypatch.setattr(server.store, 'request_keys', {})
    monkeypatch.setattr(server, '_reply_route_previews', {})
    monkeypatch.setattr(server, '_persist_store_state', lambda: None)
    monkeypatch.setattr(server, '_schedule_reply_job', lambda *a, **k: None)
    monkeypatch.setattr(server, '_missing_memory_component', lambda: None)
    monkeypatch.setattr(server, '_video_reply_dependencies_ready', lambda: True)
    monkeypatch.setattr(server, '_route_readiness', lambda *a, **k: dict.fromkeys(REPLY_ROUTES, True))
    monkeypatch.setattr(server, '_classify_managed_route', lambda *a: pytest.fail('cover resend must not classify as ordinary/original'))
    monkeypatch.setenv('OLIVIA_LOCAL_DATA_ROOT', str(tmp_path))

    source_id = 'e' * 32
    _write_test_wav(tmp_path / 'cover-inputs' / source_id / 'source.wav')
    original = {
        'letter_id': 'failed-cover',
        'letter_status': 'FAILED',
        'content': '请翻唱《晴天》。',
        'music_provider': 'ace_step_xl_cover',
        'material': {
            'cover_source_id': source_id,
            'cover_output': cover_output,
            'cover_lyrics': '重寄保留的歌词',
            'cover_language': 'zh',
            'cover_options': {'engine': 'yue2', 'arrangement': '古风'},
        },
        'error_code': 'GPU_CONNECTION_TIMEOUT',
    }
    monkeypatch.setattr(server.store, 'letters', [original])

    async def scenario():
        preview = await server.route('POST', '/toy/letter/route-preview', {'letter_id': 'failed-cover'}, {})
        assert preview['code'] == 0, preview
        pdata = preview['data']
        assert pdata['requires_cover_audio'] is True
        assert pdata['requested_route'] == 'singing_video'
        assert pdata['video_enabled'] is (cover_output == 'video')
        override = {'route_preview_token': pdata['token']}
        if pdata['needs_confirmation']:
            override['route_allow_once'] = 'singing_video'
        if pdata['needs_video_confirmation']:
            override['route_video_once'] = 'singing_video'
        resent = await server.route('POST', '/toy/letter/resend', {'letter_id': 'failed-cover', 'material': override}, {}, defer_reply=True)
        assert resent['code'] == 0, resent
        replacement = next(row for row in server.store.letters if row['letter_id'] != 'failed-cover')
        assert original['superseded_by'] == replacement['letter_id']
        assert replacement['music_provider'] == 'ace_step_xl_cover'
        assert replacement['material']['cover_source_id'] == source_id
        assert replacement['material']['cover_output'] == cover_output
        assert replacement['material']['cover_lyrics'] == '重寄保留的歌词'
        assert replacement['material']['cover_language'] == 'zh'
        assert replacement['material']['cover_options'] == {'engine': 'yue2', 'arrangement': '古风'}
        assert replacement['reply_route_videos']['singing_video'] is (cover_output == 'video')
        assert replacement['route_preflight']['music_intent'] == 'adapt'

    asyncio.run(scenario())


def test_resend_cover_letter_when_song_missing_rejects_clearly_without_becoming_original(tmp_path, monkeypatch):
    import asyncio
    import local_server as server
    from runtime.video_reply_settings import VideoReplySettingsStore, REPLY_ROUTES

    settings = VideoReplySettingsStore.initialize(tmp_path)
    settings.mutate_tier('video_reply_setting:resend-missing', 'video')
    monkeypatch.setattr(server, 'video_reply_settings_store', settings)
    monkeypatch.setattr(server.store, 'request_keys', {})
    monkeypatch.setattr(server, '_reply_route_previews', {})
    monkeypatch.setattr(server, '_persist_store_state', lambda: None)
    monkeypatch.setattr(server, '_schedule_reply_job', lambda *a, **k: pytest.fail('missing cover must not schedule reply'))
    monkeypatch.setattr(server, '_missing_memory_component', lambda: None)
    monkeypatch.setattr(server, '_video_reply_dependencies_ready', lambda: True)
    monkeypatch.setattr(server, '_route_readiness', lambda *a, **k: dict.fromkeys(REPLY_ROUTES, True))
    monkeypatch.setattr(server, '_classify_managed_route', lambda *a: pytest.fail('missing cover resend must not classify as original'))
    monkeypatch.setenv('OLIVIA_LOCAL_DATA_ROOT', str(tmp_path))

    missing_cases = [
        {
            'letter_id': 'deleted-audio-file',
            'letter_status': 'FAILED',
            'content': '请翻唱《晴天》。',
            'music_provider': 'ace_step_xl_cover',
            'material': {'cover_source_id': 'f' * 32, 'cover_output': 'video', 'cover_lyrics': '歌词'},
        },
        {
            'letter_id': 'missing-id-zh',
            'letter_status': 'FAILED',
            'content': '请翻唱《晴天》。',
            'material': {},
        },
        {
            'letter_id': 'missing-id-en',
            'letter_status': 'FAILED',
            'content': 'Please cover “Sunny Day”.',
            'material': {},
        },
        {
            'letter_id': 'missing-id-cover-provider',
            'letter_status': 'FAILED',
            'content': '自定义翻唱说明',
            'music_provider': 'ace_step_xl_cover',
            'material': {},
        },
    ]

    async def scenario():
        for original in missing_cases:
            row = dict(original)
            monkeypatch.setattr(server.store, 'letters', [row])
            preview = await server.route('POST', '/toy/letter/route-preview', {'letter_id': row['letter_id']}, {})
            assert preview['code'] == 400, (row['letter_id'], preview)
            assert preview['message'] == 'COVER_SOURCE_REQUIRED'
            assert preview['data']['error_code'] == 'COVER_SOURCE_REQUIRED'
            assert preview['data']['requires_cover_audio'] is True

            resent = await server.route('POST', '/toy/letter/resend', {'letter_id': row['letter_id']}, {}, defer_reply=True)
            assert resent['code'] == 400, (row['letter_id'], resent)
            assert resent['message'] == 'COVER_SOURCE_REQUIRED'
            assert resent['data']['error_code'] == 'COVER_SOURCE_REQUIRED'
            assert resent['data']['requires_cover_audio'] is True
            assert len(server.store.letters) == 1
            assert 'superseded_by' not in row

    asyncio.run(scenario())

    node = shutil.which('node')
    if node:
        source = BOOTSTRAP_JAVASCRIPT
        start = source.index('  window.__oliviaPrepareLetterRoute =')
        end = source.index('  const mountProactiveSetting', start)
        script = r'''
const assert = require('node:assert/strict');
global.window = {};
const apiBase = 'http://127.0.0.1:8899';
const proactiveState = {busy: false}, coverComposer = null;
async function routeRequest() { throw new Error('COVER_SOURCE_REQUIRED'); }
async function requestSetup() { assert.fail('missing cover resend must not quote billing'); }
async function confirmAction() { assert.fail('missing cover resend must not confirm charge'); }
''' + source[start:end] + r'''
(async () => {
  const req = {url: '/toy/letter/resend', data: {letterId: 'deleted-audio-file'}};
  await assert.rejects(() => window.__oliviaPrepareLetterRoute(req), error => {
    assert.match(error.message, /请先选好要翻唱的歌，再寄出/);
    assert.match(error.message, /COVER_SOURCE_REQUIRED/);
    assert.match(error.message, /本次没有重复寄出/);
    assert.equal(error.config, req);
    return true;
  });
})().catch(e => { console.error(e); process.exitCode = 1; });
'''
        path = tmp_path / 'resend-missing-cover.cjs'
        path.write_text(script, encoding='utf-8')
        result = subprocess.run([node, str(path)], capture_output=True, text=True, timeout=15)
        assert result.returncode == 0, result.stderr


@pytest.mark.parametrize('case_name', [
    'H1_switch_to_letter_during_send',
    'H1b_switch_to_original_during_cover_send',
    'H2_remount_during_inflight_send_then_success',
    'H2b_click_letter_tab_within_250ms_of_success',
    'H3_user_deletes_own_text_after_failed_send',
    'H4_slow_send_over_120s',
    'H5_fast_second_letter_under_250ms',
])
def test_audit_h1_to_h5_server_response_driven_send_cleanup(tmp_path, case_name):
    _run_composer_script(tmp_path, f'const CASE = {case_name!r};\n' + r'''
const origFetch = window.fetch;
let imgSeq = 0, songSeq = 0;
const picId = n => String(n).padStart(32, '0');
window.fetch = async (url, req) => {
  const path = new URL(url).pathname;
  if (path === '/toy/cover/upload') {
    songSeq++;
    const hex = songSeq.toString(16).padStart(32, 'a');
    return {ok: true, json: async () => ({code: 0, data: {source_id: hex, asr_available: true}})};
  }
  if (path === '/toy/cover/lyrics') {
    return {ok: true, json: async () => ({code: 0, data: {lyrics: '识别歌词-' + songSeq, language: 'zh'}})};
  }
  if (path === '/toy/letter/image/upload') {
    const id = picId(++imgSeq);
    return {ok: true, json: async () => ({code: 0, data: {image_id: id, url: 'http://127.0.0.1:8899/toy/media/letter-image-' + id + '.png'}})};
  }
  return origFetch(url, req);
};
const origSetInterval = window.setInterval;
let sendIntervalsCreated = 0;
window.setInterval = (...args) => { sendIntervalsCreated++; return origSetInterval(...args); };

(async () => {
  const check = (ok, msg) => { if (!ok) throw Error(msg); };
  const wait = ms => new Promise(r => setTimeout(r, ms));
  const choosePic = async (name) => {
    const dt = new DataTransfer();
    dt.items.add(new File([new Uint8Array(8)], name, {type: 'image/png'}));
    const picInput = document.querySelector('.olivia-compose-grid>input[type=file]');
    picInput.files = dt.files;
    await picInput.onchange();
  };
  const singBtn = () => [...document.querySelectorAll('.olivia-compose-navigation button')].find(x => x.textContent === '演唱与翻唱');
  let cur = {input, state: composerCovers.get(input)};

  if (CASE === 'H1_switch_to_letter_during_send') {
    cur.state.select('cover');
    await chooseWav('粘歌测试1.wav');
    document.querySelector('[aria-label="翻唱歌词"]').value = '不应残留的歌词1';
    document.querySelector('.olivia-compose-cover .olivia-cover-options button:last-child').click();
    const cfgH1 = await prepareAxiosSend(cur.input);
    check(cfgH1.data.material.cover_source_id && cfgH1.data.material.cover_output === 'video', 'H1 prepared cover');
    cur.state.select('letter');
    const respH1 = deliverAxiosResponse(cfgH1, 200, {code: 0, data: {letter_id: 'h1', status: 'PENDING'}});
    check(respH1 && respH1.code === 0 && respH1.data.letter_id === 'h1', 'H1 response untouched');
    cur = rebuildComposer('');
    check(cur.state.mode === 'letter' && cur.input.value === '', 'H1 next open stays on letter');
    check(cur.state.material === null && cur.state.coverLyrics === '' && cur.state.output === 'audio', 'H1 cover cleared in store');
    singBtn().click();
    check(cur.state.mode === 'cover' && cur.state.material === null && document.querySelector('.olivia-cover-name').textContent === '未选择原曲', 'H1 sing tab has no leaked song');
    cur.state.select('letter');
    cur.input.value = '普通信H1';
    const nextOrdinaryH1 = await prepareAxiosSend(cur.input);
    check(!nextOrdinaryH1.data.material.cover_source_id && !nextOrdinaryH1.data.material.cover_output, 'H1 next ordinary letter has no cover');
    deliverAxiosResponse(nextOrdinaryH1, 200, {code: 0, data: {letter_id: 'h1-ord'}});
  } else if (CASE === 'H1b_switch_to_original_during_cover_send') {
    cur = rebuildComposer('');
    cur.state.select('cover');
    await chooseWav('粘歌测试1b.wav');
    document.querySelector('.olivia-compose-cover .olivia-cover-options button:last-child').click();
    const cfgH1b = await prepareAxiosSend(cur.input);
    cur.state.select('original');
    deliverAxiosResponse(cfgH1b, 200, {code: 0, data: {letter_id: 'h1b'}});
    cur = rebuildComposer('');
    check(cur.state.mode === 'letter' && cur.input.value === '', 'H1b next open lands cleanly on letter without original auto-fill');
    check(cur.state.material === null && cur.state.output === 'audio', 'H1b cover cleared');
  } else if (CASE === 'H2_remount_during_inflight_send_then_success') {
    cur = rebuildComposer('');
    cur.state.select('cover');
    await chooseWav('粘歌测试2.wav');
    document.querySelector('[aria-label="翻唱歌词"]').value = '不应残留的歌词2';
    document.querySelector('.olivia-compose-cover .olivia-cover-options button:last-child').click();
    const cfgH2 = await prepareAxiosSend(cur.input);
    const keepH2 = cur.input.value;
    cur = rebuildComposer(keepH2);
    check(cur.state.mode === 'cover' && cur.state.material?.filename === '粘歌测试2.wav', 'H2 kept while in flight across rebuild');
    deliverAxiosResponse(cfgH2, 200, {code: 0, data: {letter_id: 'h2'}});
    cur = rebuildComposer('');
    check(cur.state.mode === 'letter' && cur.input.value === '', 'H2 cleared after in-flight rebuild + server accept');
    check(cur.state.material === null && cur.state.coverLyrics === '' && cur.state.output === 'audio', 'H2 cover store clean');
  } else if (CASE === 'H2b_click_letter_tab_within_250ms_of_success') {
    cur = rebuildComposer('');
    cur.state.select('cover');
    await chooseWav('抢点普通信.wav');
    document.querySelector('.olivia-compose-cover .olivia-cover-options button:last-child').click();
    const cfgH2b = await prepareAxiosSend(cur.input);
    await wait(20);
    deliverAxiosResponse(cfgH2b, 200, {code: 0, data: {letter_id: 'h2b'}});
    cur.input.value = '';
    await wait(30);
    cur.state.select('letter');
    check(cur.state.material === null && cur.state.output === 'audio', 'H2b cover cleared immediately on server response');
  } else if (CASE === 'H3_user_deletes_own_text_after_failed_send') {
    cur = rebuildComposer('原本想写的话');
    await choosePic('keep-me.png');
    check(cur.state.images.length === 1, 'H3 pic uploaded');
    const cfgH3Err = await prepareAxiosSend(cur.input);
    deliverAxiosResponse(cfgH3Err, 409, {code: 409, message: 'LETTER_IN_PROGRESS', data: {error_code: 'LETTER_IN_PROGRESS'}});
    cur.input.value = '';
    await wait(350);
    check(cur.state.images.length === 1, 'H3 409 failure + user clears text must keep picture');
    cur.input.value = '再试一次断网';
    await prepareAxiosSend(cur.input);
    cur.input.value = '';
    await wait(350);
    check(cur.state.images.length === 1, 'H3 network failure + user clears text must keep picture');
    cur.state.clearPictures();

    cur.state.select('cover');
    await chooseWav('失败保留.wav');
    document.querySelector('[aria-label="翻唱歌词"]').value = '失败保留歌词';
    document.querySelector('.olivia-compose-cover .olivia-cover-options button:last-child').click();
    const cfgH3CoverErr = await prepareAxiosSend(cur.input);
    deliverAxiosResponse(cfgH3CoverErr, 503, {code: 503, message: 'LLM_TIMEOUT', data: {error_code: 'LLM_TIMEOUT'}});
    cur.input.value = '';
    await wait(350);
    check(cur.state.material?.filename === '失败保留.wav' && cur.state.coverLyrics === '失败保留歌词' && cur.state.output === 'video', 'H3 failed cover send retains song/lyrics/video');
    cur.input.value = '请翻唱《失败保留》。';
    const cfgH3Retry = await prepareAxiosSend(cur.input);
    deliverAxiosResponse(cfgH3Retry, 200, {code: 0, data: {letter_id: 'h3-ok'}});
    check(cur.state.material === null, 'H3 retry success clears cover');
  } else if (CASE === 'H4_slow_send_over_120s') {
    const origDateNow = Date.now;
    let fakeOffset = 0;
    Date.now = () => origDateNow() + fakeOffset;
    try {
      cur = rebuildComposer('');
      cur.state.select('cover');
      await chooseWav('慢寄测试.wav');
      document.querySelector('.olivia-compose-cover .olivia-cover-options button:last-child').click();
      const cfgH4 = await prepareAxiosSend(cur.input);
      fakeOffset = 150000;
      await wait(300);
      deliverAxiosResponse(cfgH4, 200, {code: 0, data: {letter_id: 'h4'}});
      cur.input.value = '';
      await wait(300);
      cur = rebuildComposer('');
      check(cur.state.mode === 'letter' && cur.input.value === '', 'H4 slow send >120s clears cleanly');
      check(cur.state.material === null && cur.state.output === 'audio', 'H4 slow send store clean');
    } finally {
      Date.now = origDateNow;
    }
  } else if (CASE === 'H5_fast_second_letter_under_250ms') {
    cur = rebuildComposer('第一封带图信');
    await choosePic('fast1.png');
    const cfgH5a = await prepareAxiosSend(cur.input);
    check(cfgH5a.data.material.image_ids.length === 1, 'H5 first letter has 1 pic');
    await wait(20);
    deliverAxiosResponse(cfgH5a, 200, {code: 0, data: {letter_id: 'h5-1'}});
    cur.input.value = '';
    await wait(40);
    cur.input.value = '第二封不想带图';
    await wait(300);
    const cfgH5b = await prepareAxiosSend(cur.input);
    check(!cfgH5b.data.material.image_ids, 'H5 second letter carries no stale picture');
    deliverAxiosResponse(cfgH5b, 200, {code: 0, data: {letter_id: 'h5-2'}});
  }

  // Zero polling timers created during any send, and detached audio clears src on rebuild.
  check(sendIntervalsCreated === 0, 'no setInterval polling timer created during sends, got ' + sendIntervalsCreated);
  const createdAudios = [];
  const OrigAudio = window.Audio;
  window.Audio = function(...args) { const a = new OrigAudio(...args); createdAudios.push(a); return a; };
  try {
    cur = rebuildComposer('');
    cur.state.select('cover');
    await chooseWav('清理音频.wav');
    const firstAudio = createdAudios[createdAudios.length - 1];
    const sharedUrl = cur.state.objectUrl;
    check(firstAudio.getAttribute('src') === sharedUrl, 'mounted audio holds blob src');
    cur = rebuildComposer(cur.input.value);
    check(!firstAudio.getAttribute('src'), 'detached old audio cleared its src attribute');
    check(cur.state.objectUrl === sharedUrl, 'shared objectUrl preserved for new view');
  } finally {
    window.Audio = OrigAudio;
  }

  document.getElementById('acceptance').textContent = 'PASS';
})().catch(e => document.getElementById('acceptance').textContent = 'FAIL:' + e.message + ' ' + e.stack);
''', name=f'audit-{case_name}.html', budget=4500)


def test_inflight_send_snapshot_preserves_new_edits_and_song_swap(tmp_path):
    _run_composer_script(tmp_path, r'''
const origFetch = window.fetch;
let songSeq = 0, imgSeq = 0, holdUpload = false, releaseUpload = null;
const picId = n => String(n).padStart(32, '0');
window.fetch = async (url, req) => {
  const path = new URL(url).pathname;
  if (path === '/toy/cover/upload') {
    if (holdUpload) await new Promise(r => { releaseUpload = r; });
    songSeq++;
    const hex = String(songSeq).repeat(32).slice(0, 32);
    return {ok: true, json: async () => ({code: 0, data: {source_id: hex, asr_available: true}})};
  }
  if (path === '/toy/cover/lyrics') {
    const body = JSON.parse(req.body);
    return {ok: true, json: async () => ({code: 0, data: {lyrics: '歌词-' + body.source_id.slice(0, 4), language: 'zh'}})};
  }
  if (path === '/toy/letter/image/upload') {
    const id = picId(++imgSeq);
    return {ok: true, json: async () => ({code: 0, data: {image_id: id, url: 'http://127.0.0.1:8899/toy/media/letter-image-' + id + '.png'}})};
  }
  return origFetch(url, req);
};
(async () => {
  const check = (ok, msg) => { if (!ok) throw Error(msg); };
  const wait = ms => new Promise(r => setTimeout(r, ms));
  const choosePic = async (name) => {
    const dt = new DataTransfer();
    dt.items.add(new File([new Uint8Array(8)], name, {type: 'image/png'}));
    const picInput = document.querySelector('.olivia-compose-grid>input[type=file]');
    picInput.files = dt.files;
    await picInput.onchange();
  };

  // S1a: send cover 1, swap to cover 2 BEFORE server responds -> server accepts cover 1 -> cover 2 untouched!
  let cur = {input, state: composerCovers.get(input)};
  cur.state.select('cover');
  await chooseWav('第一首.wav');
  document.querySelector('[aria-label="翻唱歌词"]').value = '第一首手写词';
  document.querySelector('[aria-label="编曲风格"]').value = '古风';
  document.querySelector('.olivia-compose-cover .olivia-cover-options button:last-child').click();
  const cfg1 = await prepareAxiosSend(cur.input);
  check(cfg1.data.material.cover_source_id === '1'.repeat(32), 'S1a cover 1 source');

  await chooseWav('第二首.wav');
  document.querySelector('[aria-label="翻唱歌词"]').value = '第二首手写词';
  check(cur.state.material.cover_source_id === '2'.repeat(32), 'S1a swapped to cover 2');

  // Late response for cover 1 arrives (also test Axios 0.x 2-arg transformResponse with status=undefined):
  deliverAxiosResponse(cfg1, undefined, {code: 0, data: {letter_id: 's1a-1'}});
  check(cur.state.mode === 'cover', 'S1a stayed on cover tab for new song');
  check(cur.state.material?.cover_source_id === '2'.repeat(32) && cur.state.material.filename === '第二首.wav', 'S1a cover 2 kept');
  check(document.querySelector('.olivia-cover-name').textContent === '第二首.wav' && !document.querySelector('.olivia-compose-cover').hidden, 'S1a cover 2 visibly displayed');
  check(document.querySelector('[aria-label="翻唱歌词"]').value === '第二首手写词', 'S1a cover 2 lyrics kept');
  check(cur.state.output === 'video', 'S1a cover 2 video choice kept');
  const cfg2 = await prepareAxiosSend(cur.input);
  check(cfg2.data.content === '请翻唱《第二首》。' && cfg2.data.material.cover_source_id === '2'.repeat(32) && cfg2.data.material.cover_lyrics === '第二首手写词' && cfg2.data.material.cover_output === 'video', 'S1a cover 2 sends intact');

  // S1b: cover 2 is in flight; user starts uploading cover 3 (in flight) when cover 2 reply arrives -> cover 3 upload untouched!
  holdUpload = true;
  const uploading3 = chooseWav('第三首.wav');
  await wait(0);
  check(cur.state.busy === true, 'S1b cover 3 uploading');
  deliverAxiosResponse(cfg2, 200, {code: 0, data: {letter_id: 's1b-2'}});
  check(cur.state.busy === true && cur.state.mode === 'cover', 'S1b cover 3 upload still active after cover 2 accepted');
  holdUpload = false;
  releaseUpload();
  await uploading3;
  check(cur.state.material?.cover_source_id === '3'.repeat(32) && cur.state.material.filename === '第三首.wav', 'S1b cover 3 finished intact');

  // Visibility & tab invariant: cover 3 is saved, switching to letter or original NEVER attaches cover_source_id.
  cur.state.select('letter');
  cur.input.value = '普通信绝不带歌';
  const ordWhileCoverSaved = await prepareAxiosSend(cur.input);
  check(!ordWhileCoverSaved.data.material.cover_source_id && !ordWhileCoverSaved.data.material.cover_output, 'ordinary tab never attaches saved cover');
  deliverAxiosResponse(ordWhileCoverSaved, 200, {code: 0, data: {letter_id: 'ord-saved'}});
  check(cur.state.material?.cover_source_id === '3'.repeat(32), 'sending ordinary letter keeps saved cover draft');

  cur.state.select('cover');
  check(!document.querySelector('.olivia-compose-cover').hidden && document.querySelector('.olivia-cover-name').textContent === '第三首.wav', 'returning to cover visibly shows third song');
  const cfg3 = await prepareAxiosSend(cur.input);
  deliverAxiosResponse(cfg3, 200, {code: 0, data: {letter_id: 's1b-3'}});
  check(cur.state.material === null && cur.state.mode === 'letter', 'cover 3 cleared cleanly');

  // S2: ordinary letter 1 with pic1 in flight -> user writes letter 2 + uploads pic2 -> letter 1 accepted -> only pic1 removed!
  cur = rebuildComposer('第一封普通信');
  await choosePic('p1.png');
  const cfgL1 = await prepareAxiosSend(cur.input);
  const p1Id = cfgL1.data.material.image_ids[0];
  cur.input.value = '第二封新写普通信';
  cur.input.dispatchEvent(new Event('input', {bubbles: true}));
  await choosePic('p2.png');
  check(cur.state.images.length === 2, 'S2 has both pic1 and pic2 before letter 1 replies');
  deliverAxiosResponse(cfgL1, 200, {code: 0, data: {letter_id: 'l1'}});
  check(cur.state.images.length === 1 && cur.state.images[0].image_id !== p1Id, 'S2 removed only sent pic1, kept new pic2');
  check(cur.input.value === '第二封新写普通信', 'S2 kept new ordinary text');
  const cfgL2 = await prepareAxiosSend(cur.input);
  check(JSON.stringify(cfgL2.data.material.image_ids) === JSON.stringify([cur.state.images[0].image_id]), 'S2 letter 2 carries only pic2');
  deliverAxiosResponse(cfgL2, 200, {code: 0, data: {letter_id: 'l2'}});
  check(cur.state.images.length === 0, 'S2 pic2 cleared after letter 2 accepted');

  // S3: cover send in flight -> user switches to letter tab, writes new text + adds pic3 -> cover accepted -> new letter + pic3 untouched!
  cur = rebuildComposer('');
  cur.state.select('cover');
  await chooseWav('第四首.wav');
  const cfgC4 = await prepareAxiosSend(cur.input);
  cur.state.select('letter');
  cur.input.value = '趁翻唱寄出时写的新普通信';
  cur.input.dispatchEvent(new Event('input', {bubbles: true}));
  await choosePic('p3.png');
  deliverAxiosResponse(cfgC4, 200, {code: 0, data: {letter_id: 'c4'}});
  check(cur.state.material === null, 'S3 cover 4 cleared');
  check(cur.state.mode === 'letter' && cur.input.value === '趁翻唱寄出时写的新普通信' && cur.state.images.length === 1, 'S3 new ordinary letter & pic3 untouched');
  cur.state.clearPictures();

  // S4: cover send in flight -> user switches to original tab and writes new original intent -> cover accepted -> new original draft untouched!
  cur = rebuildComposer('');
  cur.state.select('cover');
  await chooseWav('第五首.wav');
  const cfgC5 = await prepareAxiosSend(cur.input);
  cur.state.select('original');
  await wait(20);
  const origIntent = document.querySelector('.olivia-original-intent textarea');
  origIntent.value = '想听一首夏夜的歌';
  origIntent.dispatchEvent(new Event('input'));
  document.querySelector('.olivia-compose-original .olivia-cover-options button:last-child').click();
  deliverAxiosResponse(cfgC5, 200, {code: 0, data: {letter_id: 'c5'}});
  check(cur.state.material === null, 'S4 cover 5 cleared');
  check(cur.state.mode === 'original' && origIntent.value === '想听一首夏夜的歌' && cur.state.originalOutput === 'video', 'S4 user original draft kept');

  // Original send with no prior transformResponse on config (raw JSON string) also works:
  const cfgOrigRaw = await window.__oliviaPrepareLetterRoute({url: '/toy/letter/send', data: {content: cur.input.value}});
  const rawReturned = deliverAxiosResponse(cfgOrigRaw, 200, '{"code":0,"data":{"letter_id":"orig-raw"}}');
  check(rawReturned === '{"code":0,"data":{"letter_id":"orig-raw"}}', 'raw string returned untouched when no prior transformResponse');
  check(cur.state.mode === 'letter' && cur.state.originalIntent === '' && cur.state.originalOutput === 'audio', 'original draft cleared on raw JSON response');

  // S1c: cover send in flight -> user edits lyrics for next song without swapping song yet -> server accepts -> old song cleared, new lyrics preserved, input emptied so user cannot send without picking a song.
  cur = rebuildComposer('');
  cur.state.select('cover');
  await chooseWav('改词不换歌.wav');
  document.querySelector('[aria-label="翻唱歌词"]').value = '旧词';
  const cfgEditLyrics = await prepareAxiosSend(cur.input);
  document.querySelector('[aria-label="翻唱歌词"]').value = '留给下一首的新词';
  deliverAxiosResponse(cfgEditLyrics, 200, {code: 0, data: {letter_id: 's1c'}});
  check(cur.state.material === null && cur.state.coverLyrics === '留给下一首的新词', 'S1c old song cleared while edited lyrics kept');
  check(cur.state.mode === 'cover' && cur.input.value === '' && cur.send.disabled, 'S1c stays visible on cover with empty input until next song chosen');
  document.getElementById('clear').click();

  // H6: ordinary letter had orphan picture before switching to cover and sending cover -> picture cleared consistently with draft.
  cur = rebuildComposer('先写的普通信');
  await choosePic('orphan.png');
  check(cur.state.images.length === 1, 'H6 orphan pic attached');
  cur.state.select('cover');
  await chooseWav('第六首.wav');
  const cfgH6 = await prepareAxiosSend(cur.input);
  deliverAxiosResponse(cfgH6, 200, {code: 0, data: {letter_id: 'h6'}});
  cur = rebuildComposer('新的普通信');
  check(cur.state.images.length === 0, 'H6 orphan pic cleared with abandoned draft when cover succeeded');
  const cfgH6Next = await prepareAxiosSend(cur.input);
  check(!cfgH6Next.data.material.image_ids, 'H6 next ordinary letter carries no orphan picture');

  document.getElementById('acceptance').textContent = 'PASS';
})().catch(e => document.getElementById('acceptance').textContent = 'FAIL:' + e.message + ' ' + e.stack);
''', name='snapshot-inflight.html', budget=6000)


def test_original_composer_inplace_reset_restores_saved_options(tmp_path):
    _run_composer_script(tmp_path, r'''
(async () => {
  const check = (ok, msg) => { if (!ok) throw Error(msg); };
  const wait = ms => new Promise(r => setTimeout(r, ms));
  const st = composerCovers.get(input);
  st.select('original');
  await wait(30);
  check(document.querySelector('[name=caption]').value === '已保存默认风格', 'loaded saved user option');
  document.querySelector('.olivia-original-intent textarea').value = '临时主题';
  document.querySelector('.olivia-original-intent textarea').dispatchEvent(new Event('input'));
  document.querySelector('[name=caption]').value = '本次临时风格';
  document.querySelector('[name=caption]').dispatchEvent(new Event('input', {bubbles: true}));
  const cfg = await prepareAxiosSend(input);
  check(cfg.data.material.music_options.caption === '本次临时风格', 'sent temporary caption');
  deliverAxiosResponse(cfg, 200, {code: 0, data: {letter_id: 'orig-saved'}});
  check(st.mode === 'letter', 'returned to letter after send');
  st.select('original');
  await wait(20);
  check(document.querySelector('[name=caption]').value === '已保存默认风格', 'in-place reset restored saved result.options instead of factory defaults');
  document.getElementById('acceptance').textContent = 'PASS';
})().catch(e => document.getElementById('acceptance').textContent = 'FAIL:' + e.message);
''', name='original-saved-reset.html', prelude='''
const routeRequest = (...args) => fixtureRouteRequest(...args);
const requestSetup = async (path, body) => {
  const res = await fixtureRequestSetup(path, body);
  if (body?.action === 'music_settings_status') {
    return {...res, options: {...res.defaults, caption: '已保存默认风格'}};
  }
  return res;
};
''')


def test_cover_source_endpoint_access_control_and_path_strictness(tmp_path, monkeypatch):
    import asyncio
    from aiohttp import web
    from aiohttp.test_utils import TestClient, TestServer
    import local_server as server

    monkeypatch.setenv('OLIVIA_LOCAL_DATA_ROOT', str(tmp_path))
    source_id = 'c' * 32
    wav_path = tmp_path / 'cover-inputs' / source_id / 'source.wav'
    _write_test_wav(wav_path)
    (wav_path.parent / 'lyrics.private.json').write_text('{"lyrics":"secret"}', encoding='utf-8')
    (tmp_path / 'secret.wav').write_bytes(b'SECRET')

    async def scenario():
        app = web.Application()
        app.router.add_route('*', '/{tail:.*}', server.handler)
        confirm = {'X-Olivia-Companion-Action': 'confirmed'}
        async with TestClient(TestServer(app)) as client:
            url = f'/toy/cover/source/{source_id}.wav'

            # 1) Disallowed origins rejected even WITH confirm header (kills disabled Origin check).
            for bad_origin in ('https://evil.example', 'null', 'http://127.0.0.1.evil.test'):
                resp = await client.get(url, headers={**confirm, 'Origin': bad_origin})
                assert resp.status == 403, (bad_origin, resp.status)
                assert 'Access-Control-Allow-Origin' not in resp.headers
                opt = await client.options(url, headers={'Origin': bad_origin})
                assert opt.status == 403, ('OPTIONS', bad_origin, opt.status)

            # 2) No Origin + not from local page (audio tag / no-cors / bare GET) rejected.
            for bad_headers in (
                {},
                {'Sec-Fetch-Site': 'cross-site', 'Sec-Fetch-Mode': 'no-cors'},
                {'Origin': 'https://olivia.local'},
                {**confirm, 'Sec-Fetch-Site': 'cross-site'},
                {**confirm, 'Sec-Fetch-Site': 'same-site'},
                {**confirm, 'Sec-Fetch-Site': 'none'},
                {**confirm, 'Referer': 'https://evil.example/page'},
            ):
                resp = await client.get(url, headers=bad_headers)
                assert resp.status == 403, (bad_headers, resp.status)

            # 3) CORS preflight allowed for trusted origin.
            preflight = await client.options(url, headers={
                'Origin': 'https://olivia.local',
                'Access-Control-Request-Method': 'GET',
                'Access-Control-Request-Headers': 'x-olivia-companion-action',
            })
            assert preflight.status == 204
            assert preflight.headers.get('Access-Control-Allow-Origin') == 'https://olivia.local'
            assert 'X-Olivia-Companion-Action' in preflight.headers.get('Access-Control-Allow-Headers', '')

            # 4) Trusted frontend origin (including Chromium cross-site Sec-Fetch-Site from https://olivia.local) allowed.
            trusted = await client.get(url, headers={
                **confirm, 'Origin': 'https://olivia.local', 'Sec-Fetch-Site': 'cross-site',
            })
            assert trusted.status == 200
            assert trusted.content_type == 'audio/wav'
            assert trusted.headers.get('Cache-Control') == 'no-store'
            assert trusted.headers.get('Cross-Origin-Resource-Policy') == 'same-origin'
            assert trusted.headers.get('Access-Control-Allow-Origin') == 'https://olivia.local'
            assert await trusted.read() == wav_path.read_bytes()

            # 5) Same-origin loopback fetch (no Origin header) allowed with confirm header.
            same_origin = await client.get(url, headers={**confirm, 'Sec-Fetch-Site': 'same-origin'})
            assert same_origin.status == 200
            assert same_origin.headers.get('Cross-Origin-Resource-Policy') == 'same-origin'
            assert await same_origin.read() == wav_path.read_bytes()

            # 6) HEAD allowed, POST rejected with 405.
            head_resp = await client.head(url, headers={**confirm, 'Origin': 'http://127.0.0.1:8899'})
            assert head_resp.status == 200
            assert (await client.post(url, headers=confirm)).status == 405

            # 7) Strict path matching: extra path segments, traversal, sibling files, bad IDs rejected.
            for bad_path in (
                f'/toy/cover/source/foo/bar/{source_id}.wav',
                f'/toy/cover/source/sub/{source_id}.wav',
                '/toy/cover/source/..%2F..%2Fsecret.wav',
                f'/toy/cover/source/{source_id}/lyrics.private.json',
                '/toy/cover/source/' + ('d' * 32) + '.wav',
                '/toy/cover/source/' + ('C' * 32) + '.wav',
                '/toy/cover/source/not-a-valid-id.wav',
                f'/toy/cover/source/{source_id}.mp3',
            ):
                resp = await client.get(bad_path, headers=confirm)
                assert resp.status == 404, (bad_path, resp.status)

    asyncio.run(scenario())

    # Frontend reloadAudio must include the X-Olivia-Companion-Action confirmation header.
    _run_composer_script(tmp_path, r'''
const origFetch = window.fetch;
let capturedHeaders = null;
window.fetch = async (url, req) => {
  const path = new URL(url).pathname;
  if (path.startsWith('/toy/cover/source/')) {
    capturedHeaders = req?.headers || null;
    return {ok: true, blob: async () => new Blob([makeWavBytes()], {type: 'audio/wav'})};
  }
  return origFetch(url, req);
};
(async () => {
  const check = (ok, msg) => { if (!ok) throw Error(msg); };
  const origPlay = HTMLMediaElement.prototype.play;
  HTMLMediaElement.prototype.play = () => Promise.resolve();
  try {
    const st = composerCovers.get(input);
    st.select('cover');
    await chooseWav('回源头检查.wav');
    st.objectUrl = null;
    st.coverFile = null;
    const r2 = rebuildComposer(input.value);
    document.querySelector('.olivia-cover-play').click();
    await new Promise(r => setTimeout(r, 30));
    check(capturedHeaders && capturedHeaders['X-Olivia-Companion-Action'] === 'confirmed', 'reloadAudio sent confirmation header: ' + JSON.stringify(capturedHeaders));
    check(r2.state.objectUrl?.startsWith('blob:'), 'reloadAudio succeeded');
    document.getElementById('acceptance').textContent = 'PASS';
  } finally {
    HTMLMediaElement.prototype.play = origPlay;
  }
})().catch(e => document.getElementById('acceptance').textContent = 'FAIL:' + e.message);
''', name='reload-audio-header.html')


def test_empty_cover_source_id_and_null_material_resend_edge_cases(tmp_path, monkeypatch):
    import asyncio
    import local_server as server
    from letter_triage import TriageResult
    from runtime.video_reply_settings import VideoReplySettingsStore, REPLY_ROUTES

    settings = VideoReplySettingsStore.initialize(tmp_path)
    settings.mutate_tier('video_reply_setting:edge-cover', 'video')
    monkeypatch.setattr(server, 'video_reply_settings_store', settings)
    monkeypatch.setattr(server.store, 'letters', [])
    monkeypatch.setattr(server.store, 'request_keys', {})
    monkeypatch.setattr(server, '_reply_route_previews', {})
    monkeypatch.setattr(server, '_persist_store_state', lambda: None)
    monkeypatch.setattr(server, '_schedule_reply_job', lambda *a, **k: None)
    monkeypatch.setattr(server, '_missing_memory_component', lambda: None)
    monkeypatch.setattr(server, '_video_reply_dependencies_ready', lambda: True)
    monkeypatch.setattr(server, '_route_readiness', lambda *a, **k: dict.fromkeys(REPLY_ROUTES, True))
    monkeypatch.setenv('OLIVIA_LOCAL_DATA_ROOT', str(tmp_path))

    classified = []
    async def classify(content, routes):
        classified.append(content)
        return TriageResult('normal', 'text_letter', 'ordinary', 'completed', False)
    monkeypatch.setattr(server, '_classify_managed_route', classify)

    async def scenario():
        # Empty cover_source_id must fail fast without calling the classifier.
        for content in ('请翻唱《晴天》。', '普通文字'):
            refused = await server.route(
                'POST', '/toy/letter/send',
                {'content': content, 'material': {'cover_source_id': ''}},
                {}, defer_reply=True,
            )
            assert refused['code'] == 400, (content, refused)
            assert refused['message'] == 'COVER_SOURCE_REQUIRED'
        assert classified == [], f'empty cover_source_id should not classify: {classified}'

        # Legacy failed letter with material=None must not crash route-preview or resend.
        legacy = {
            'letter_id': 'legacy-null-material',
            'letter_status': 'FAILED',
            'content': '旧信没有 material 字典',
            'material': None,
        }
        monkeypatch.setattr(server.store, 'letters', [legacy])
        preview = await server.route('POST', '/toy/letter/route-preview', {'letter_id': 'legacy-null-material'}, {})
        assert preview['code'] == 0, preview
        resent = await server.route(
            'POST', '/toy/letter/resend',
            {'letter_id': 'legacy-null-material', 'material': {'route_preview_token': preview['data']['token']}},
            {}, defer_reply=True,
        )
        assert resent['code'] == 0, resent

    asyncio.run(scenario())
