const { spawn } = require('node:child_process');
const fs = require('node:fs');
const path = require('node:path');
const { pathToFileURL } = require('node:url');
const pause = ms => new Promise(resolve => setTimeout(resolve, ms));
const root = path.dirname(__dirname);
const profile = path.join(__dirname, 'controle-navigateur');
const chrome = spawn('C:/Program Files/Google/Chrome/Application/chrome.exe',
  ['--headless', '--disable-gpu', '--no-first-run', '--disable-background-networking',
   '--remote-debugging-port=0', '--window-size=1440,1080',
   '--user-data-dir=' + profile, 'about:blank'],
  { windowsHide: true, stdio: 'ignore' });

async function main() {
  const portFile = path.join(profile, 'DevToolsActivePort');
  for (let i = 0; i < 50 && !fs.existsSync(portFile); i++) await pause(100);
  const port = fs.readFileSync(portFile, 'utf8').split(/\r?\n/)[0];
  const tabs = await (await fetch('http://127.0.0.1:' + port + '/json/list')).json();
  const sock = new WebSocket(tabs.find(tab => tab.type === 'page').webSocketDebuggerUrl);
  await new Promise((ok,fail) => {
    sock.addEventListener('open', ok, {once:true});
    sock.addEventListener('error', fail, {once:true});
  });
  let id = 0;
  const pending = new Map();
  sock.addEventListener('message', ev => {
    const response = JSON.parse(ev.data);
    const cb = pending.get(response.id);
    if (!cb) return;
    pending.delete(response.id);
    response.error ? cb.reject(response.error) : cb.resolve(response.result);
  });
  const call = (method,params={}) => new Promise((resolve,reject) => {
    pending.set(++id,{resolve,reject});
    sock.send(JSON.stringify({id,method,params}));
  });
  const read = async expression => {
    const r = await call('Runtime.evaluate', {expression, returnByValue:true, awaitPromise:true});
    if (r.exceptionDetails) throw Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text);
    return r.result.value;
  };
  await call('Page.navigate', {url:pathToFileURL(path.join(root,'index.html')).href});
  await pause(800);
  const scan = await read(`(() => ({
    count:document.querySelectorAll('.split').length,
    videoPairs:document.querySelectorAll('.motion').length,
    local:[...new Set([...document.querySelectorAll('img[src],video[src]')].map(el=>el.src))]
  }))()`);
  if (scan.count < 40 || scan.videoPairs !== 2) throw Error(JSON.stringify(scan));
  for (const url of scan.local) {
    if (!fs.existsSync(new URL(url))) throw Error('Missing media: ' + url);
  }
  const rect = await read(`(() => {
    const stage=document.querySelector('.viewer');
    stage.scrollIntoView({block:'center'});
    return stage.getBoundingClientRect().toJSON()
  })()`);
  const y = Math.round(rect.top + rect.height*.45);
  const x = Math.round(rect.left + rect.width*.27);
  await call('Input.dispatchMouseEvent',{type:'mousePressed',x,y,button:'left',clickCount:1});
  await call('Input.dispatchMouseEvent',{type:'mouseMoved',x:Math.round(rect.left+rect.width*.72),y,button:'left',buttons:1});
  await call('Input.dispatchMouseEvent',{type:'mouseReleased',x:Math.round(rect.left+rect.width*.72),y,button:'left',clickCount:1});
  const divider = await read(`Number(document.querySelector('.split').value)`);
  if (Math.abs(divider-72)>1) throw Error('Divider did not move: '+divider);
  const movies = await read(`(async()=>{
    const out=[];
    for (const a of document.querySelectorAll('article:has(.motion)')){
      a.querySelector('[data-play]').click();
      await new Promise(r=>setTimeout(r,950));
      const vids=[...a.querySelectorAll('video')];
      out.push([a.id,...vids.map(v=>({time:v.currentTime,error:v.error?.code||null,
                                    width:v.videoWidth,height:v.videoHeight}))]);
      a.querySelector('[data-play]').click();
    }
    return out;
  })()`);
  for (const [name,...v] of movies) {
    if (v.some(x=>x.error || x.time<=0 || x.width!==2560 || x.height!==1368) ||
        Math.abs(v[0].time-v[1].time)>.25) throw Error(name+': '+JSON.stringify(v));
  }
  console.log(JSON.stringify({sliders:scan.count,médias:scan.local.length,déplacement:divider,lectures:movies},null,2));
  sock.close();
}

main().catch(error => { console.error(error); process.exitCode=1; }).finally(() => chrome.kill());
