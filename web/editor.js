'use strict';
const $=id=>document.getElementById(id);
const bind=(id,fn)=>$(id).onclick=fn;
const v=$('video'), dlg=$('dialog');
const esc=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const pad=n=>String(n).padStart(2,'0');
const clamp=(x,a,b)=>Math.min(b,Math.max(a,x));
const round=x=>Math.round(x*24)/24;
const fmt=x=>{const n=Math.max(0,Math.round(x*10));return pad(Math.floor(n/600))+':'+pad(Math.floor(n%600/10))+'.'+n%10};
const seconds=t=>Number(t.toFixed(2))+'s';
const clone=x=>structuredClone(x);
const movie=id=>'/media/'+id+'/play.mp4';
const thumb=(id,k)=>'/media/'+id+'/'+k+'.jpg';
const wait=n=>new Promise(r=>setTimeout(r,n));
const media=new Map();
const undo=[],redo=[];
let example,projects,p,index=0,position=0,playing=false,playSeq=0,library=false,drag=-1;
let storageKey,toastTimer;
const active=()=>p.lines[index];
const cut=()=>active()?.cut;
const len=r=>r.cut?.length??r.length;
const sum=rows=>rows.reduce((s,r)=>s+len(r),0);
const total=()=>sum(p.lines);
const offset=i=>sum(p.lines.slice(0,i));
const minimal=c=>({id:c.id,start:c.start,length:c.length});
const busy=()=>!$('busy').hidden;
function frameAt(id,time){
  const a=media.get(id).times;
  let j=a.findIndex(t=>t>=time);
  return j<0?a.length-1:j>0&&time-a[j-1]<a[j]-time?j-1:j;
}
function toast(msg){$('toast').hidden=false;$('toast').textContent=msg;clearTimeout(toastTimer);toastTimer=setTimeout(()=>$('toast').hidden=true,3700)}
function progress(label,sub='',f=0){
  $('busy').hidden=false;$('status').textContent=label;$('substatus').textContent=sub;
  if(f>0)$('progress').value=f;else $('progress').removeAttribute('value');
}
async function request(url,data,file){
  const init = data===undefined?{}:{method:'POST',headers:{'X-Framepick':'1',...(file?{'X-Filename':encodeURIComponent(file.name)}:{'Content-Type':'application/json'})},body:file||JSON.stringify(data)};
  let res;
  try{res=await fetch('/api/'+url,init)}catch{throw Error('无法连接本地服务，请重新启动拾镜。')}
  const obj=await res.json().catch(()=>({}));
  if(!res.ok)throw Error(typeof obj.detail==='string'?obj.detail:'请检查文字长度、文件和剪点范围。');
  return obj;
}
async function task(url,data,label,file){
  progress(label);
  const {job}=await request(url,data,file);
  for(;;){
    await wait(240);
    const state=await request('job/'+job);
    if(state.state==='error')throw Error(state.error);
    if(state.state==='done')return state.result;
    progress(state.label,label,state.progress);
  }
}
async function run(fn){
  if(busy())return;
  pause();
  try{await fn()}catch(e){toast(e.message)}finally{$('busy').hidden=true}
}
function save(){
  try{
    localStorage.setItem(storageKey,JSON.stringify({current:p.key,projects}));
    $('saved').innerHTML=icon('tick',15)+'已保存到本机';
  }catch{$('saved').textContent='保存失败，请导出项目'}
  $('undo').disabled=!undo.length;$('redo').disabled=!redo.length;
}
function before(){
  undo.push({p:clone(p),index});if(undo.length>32)undo.shift();redo.length=0;
}
function recover(from,to){
  if(!from.length)return;
  const old=from.pop();to.push({p:clone(p),index});
  projects[projects.indexOf(p)]=old.p;p=old.p;index=old.index;render();
}
function demoProject(){
  return {key:'demo',title:example.title,ids:example.ids.slice(),ratio:'16:9',mute:true,
    lines:example.lines.map((r,i)=>({...r,options:example.results[i],cut:example.results[i][0]}))};
}
function switchTo(project){
  p=project;index=0;library=false;undo.length=redo.length=0;$('zoom').value=1;render();
}
function newProject(name,keep=false){
  const project={key:crypto.randomUUID(),title:name,ids:keep?p.ids.slice():[],ratio:'16:9',mute:false,lines:[]};
  projects.push(project);switchTo(project);
}
function render(){
  pause();index=clamp(index,0,Math.max(0,p.lines.length-1));
  $('title').textContent=p.title;$('count').textContent=p.ids.length;
  document.title=p.title+' · Framepick 拾镜';
  const [w,h]=p.ratio.split(':').map(Number);
  $('canvas').style.setProperty('--ratio',w/h);
  $('ratio').querySelector('span').textContent=p.ratio;
  $('credit').textContent=p.ids.some(id=>example.ids.includes(id))?'示例影像 · NASA':'仅在本机处理';
  $('total').textContent=fmt(total());$('export').disabled=!p.lines.length||p.lines.some(r=>!r.cut);
  $('play').disabled=!p.lines.some(r=>r.cut);$('lineCount').textContent=p.lines.length+' 个镜头 · '+seconds(total());
  $('match').querySelector('span').textContent=p.lines.some(r=>r.cut)?'AI 重新选镜':'AI 选镜';
  drawRows();drawLibrary();tabs(library);drawTrack();drawSound();select(index,0,false);save();
}
function tabs(lib){
  library=lib;$('story').hidden=lib;$('library').hidden=!lib;
  $('scriptTab').classList.toggle('selected',!lib);$('mediaTab').classList.toggle('selected',lib);
}
function drawRows(){
  $('rows').innerHTML=p.lines.map((r,i)=>
    '<div class="row" draggable="true" data-i="'+i+'"><span class="order" title="拖动排序">'+pad(i+1)+'</span><div class="rowtext">'+
    '<button class="line" title="选中镜头，再点文字编辑">'+esc(r.text)+'</button><small>'+seconds(len(r))+
    (r.cut?' <span>·</span> <span class="fileName">'+esc(media.get(r.cut.id).name)+'</span>':'<em>待选镜</em>')+
    '</small></div><button class="icon more" aria-label="镜头 '+(i+1)+' 操作">'+icon('more')+'</button></div>').join('')+
    '<button id="add">'+icon('plus')+'添加分镜</button>';
  document.querySelectorAll('.row').forEach((el,i)=>{
    el.onclick=e=>{
      const alreadySelected=index===i;
      if(index!==i)select(i);
      else if(!e.target.closest('button'))select(i);
      if(e.target.closest('.more'))rowMenu();
      if(alreadySelected&&e.target.closest('.line'))editLine(false);
    };
    el.ondragstart=e=>{drag=i;e.dataTransfer.setData('text/plain',String(i));e.dataTransfer.effectAllowed='move'};
    el.ondragover=e=>{if(drag>=0){e.preventDefault();el.classList.add('over')}};
    el.ondragleave=()=>el.classList.remove('over');
    el.ondrop=e=>{if(drag<0)return;e.preventDefault();el.classList.remove('over');move(drag,i);drag=-1};
    el.ondragend=()=>{drag=-1;document.querySelectorAll('.over').forEach(x=>x.classList.remove('over'))};
  });
  bind('add',()=>editLine(true));
}
function move(i,j){
  if(i===j||j<0||j>=p.lines.length)return;
  before();p.lines.splice(j,0,p.lines.splice(i,1)[0]);index=j;render();
}
function tile(c,attr,caption,chosen=false){
  const name=esc(media.get(c.id).name);
  return '<div><button '+attr+' class="option'+(chosen?' picked':'')+'" title="'+name+' · '+fmt(c.start)+'" aria-label="'+name+' '+fmt(c.start)+'">'+
   '<img alt="" src="'+thumb(c.id,c.frame)+'"><small>'+fmt(c.start)+'</small>'+(chosen?'<span class="badge">'+icon('tick',14)+'</span>':'')+'</button>'+
   (caption?'<span class="mediaLabel">'+caption+'</span>':'')+'</div>';
}
function drawLibrary(){
  $('library').innerHTML='<p>点选素材可预览、指定为当前镜头或移出项目。</p><button class="secondary" id="pickFiles">'+icon('import')+'导入本地视频</button>'+
  '<div class="gallery">'+p.ids.map(id=>{
    const s=media.get(id);return tile({id,start:0,frame:Math.floor(s.times.length/2)},'data-source="'+id+'"',esc(s.name)+' · '+seconds(s.duration))
  }).join('')+'</div><button id="existing" class="subtle">'+icon('folder')+'从本机索引添加</button>';
  $('library').querySelectorAll('[data-source]').forEach(el=>el.onclick=()=>sourceDialog(el.dataset.source));
  bind('existing',existing);bind('pickFiles',()=>$('files').click());
}
function drawDetail(){
  const c=cut(), r=active();
  let html='<div class="toolbar"><h2>镜头详情</h2>'+(r?'<span class="tag">'+pad(index+1)+'</span><div class="grow"></div><button class="subtle" id="edit">'+icon('edit')+'编辑</button>':'')+'</div>';
  $('trim').disabled=!c;
  if(!r){$('detail').innerHTML=html+'<p>写下想看到的画面。每行描述一个镜头，AI 会按顺序拼接片段。</p>';return}
  if(c){
    const src=media.get(c.id);
    html+='<div class="source">'+icon('film')+'<span>'+esc(src.name)+'</span><div class="grow"></div><small>'+seconds(src.duration)+'</small></div>'+
    '<div class="pair"><div class="field"><span>原片入点</span><button id="start">'+fmt(c.start)+'</button></div><div class="field"><span>片段时长</span><button id="length">'+seconds(c.length)+'</button></div></div>';
  }
  const options=r.options||[];
  const choices=options.filter(o=>!c||o.id!==c.id||Math.abs(o.start-c.start)>.05);
  if(c)choices.unshift(c);
  html+='<div class="sec"><div class="toolbar"><h2>候选画面</h2><div class="grow"></div>'+(choices.length>4?'<button id="all" class="subtle">全部 '+choices.length+icon('right',14)+'</button>':'')+'</div>'+
   '<div class="gallery">'+choices.slice(0,4).map((o,i)=>tile(o,'data-opt="'+i+'"','',c&&i===0)).join('')+'</div>'+
   '<p class="hint">'+(choices.length>1?'点击画面替换当前镜头':'按文字从项目素材中寻找匹配画面')+'</p></div>'+
   '<button id="again" class="secondary">'+icon('refresh',15)+'只重选这一镜</button>';
  $('detail').innerHTML=html;
  bind('edit',()=>editLine(false));bind('again',()=>rematch(true));
  if(c){bind('start',trim);bind('length',trim)}
  const attach=container=>container.querySelectorAll('[data-opt]').forEach(el=>el.onclick=()=>{
    if(container===dlg)dlg.close();
    if(!c||+el.dataset.opt!==0)replace(choices[+el.dataset.opt]);
  });
  attach($('detail'));
  if($('all'))bind('all',()=>{
    modal('选择替换画面','<p>'+esc(r.text)+'</p><div class="chooser gallery">'+choices.map((o,i)=>tile(o,'data-opt="'+i+'"',esc(media.get(o.id).name),c&&i===0)).join('')+'</div>');attach(dlg)
  });
}
function replace(c){
  before();active().cut=clone(c);active().length=c.length;
  render();toast('已替换第 '+(index+1)+' 镜，可撤销');
}
function drawSound(){v.muted=p.mute;$('sound').innerHTML=icon(p.mute?'mute':'sound',18);$('sound').title=p.mute?'开启原声（含导出）':'关闭原声（含导出）'}
function drawTrack(){
  const t=total()||1,z=Math.max(+$('zoom').value,p.lines.length/9);
  const width=$('trackscroll').clientWidth*z;
  $('track').style.width=(z*100)+'%';
  const step=[.5,1,2,3,5,10,15,20,30,60,120,240,480].find(d=>width*d/t>=75)||600;
  $('ticks').style.setProperty('--tick',(100*step/t/5)+'%');
  $('ticks').innerHTML=Array.from({length:Math.ceil(t/step)},(_,i)=>i*step/t*width+43<width?'<span style="left:'+i*step/t*100+'%">'+fmt(i*step).replace('.0','')+'</span>':'').join('');
  $('clips').innerHTML=p.lines.map((r,i)=>{
    const count=clamp(Math.ceil(width*len(r)/t/90),1,50), c=r.cut;
    return '<div class="clip'+(index===i?' active':'')+'" style="width:'+100*len(r)/t+'%">'+(c?Array.from({length:count},(_,k)=>'<img draggable="false" alt="" src="'+thumb(c.id,frameAt(c.id,c.start+c.length*(k+.5)/count))+'">').join(''):'')+
      '<span>'+pad(i+1)+(width*len(r)/t>89?' · '+seconds(len(r)):'')+'</span></div>'
  }).join('');
  paintTime();
}
function paintTime(){
  const t=offset(index)+position;
  $('now').textContent=fmt(t);$('needle').style.left='min(calc(100% - 2px), '+100*t/(total()||1)+'%)';
}
function highlight(){
  for(const group of ['.row','.clip'])document.querySelectorAll(group).forEach((el,i)=>el.classList.toggle('active',i===index));
  const row=document.querySelector('.row.active');
  if(row&&!library){
    const box=$('rows').getBoundingClientRect(), rect=row.getBoundingClientRect();
    if(rect.top<box.top||rect.bottom>box.bottom)$('rows').scrollTop+=rect.top-box.top-5;
  }
  $('prev').disabled=index<=0;$('next').disabled=index>=p.lines.length-1;
  drawDetail();
}
function pause(){
  playing=false;playSeq++;v.pause();$('play').innerHTML=icon('play',18);
}
function select(i,pos=0,auto=false){
  if(!auto)pause();
  const changed=i!==index;index=i;position=pos;
  if(!auto||changed)highlight();
  paintTime();
  const c=cut();$('blank').hidden=!!c;v.hidden=!c;
  if(!c){
    pause();$('blank').innerHTML=(!p.ids.length?icon('import',33)+'<strong>先导入一段视频</strong><button class="secondary" id="emptyAction">选择本机素材</button>':!active()?icon('list',33)+'<strong>写下想看到的画面</strong><button id="emptyAction" class="secondary">粘贴分镜脚本</button>':'<strong>等待选镜</strong><button class="secondary" id="emptyAction">匹配这一镜</button>');
    bind('emptyAction',()=>!p.ids.length?$('files').click():!active()?paste():rematch(true));return
  }
  if(v.dataset.key!==c.id){v.dataset.key=c.id;v.poster=thumb(c.id,frameAt(c.id,c.start));v.src=movie(c.id)}
  v.currentTime=c.start+Math.min(pos,c.length-1/24);
  if(auto)startPlaying();
}
function startPlaying(){
  const token=++playSeq;playing=true;$('play').innerHTML=icon('pause',18);
  v.play().then(()=>{if(token===playSeq)requestAnimationFrame(()=>watch(token))}).catch(e=>{
    if(token===playSeq){pause();toast('预览未能播放，请重试或使用支持 H.264 的浏览器。')}
  })
}
function watch(token){
  if(token!==playSeq||!playing)return;
  const c=cut();
  if(!v.seeking&&v.readyState>=2){
    position=clamp(v.currentTime-c.start,0,c.length);paintTime();
    if(position>=c.length-.016||v.ended){
      if(index+1<p.lines.length){select(index+1,0,true);return}
      position=c.length;paintTime();pause();return
    }
    const head=$('needle').offsetLeft, sc=$('trackscroll');
    if(head>sc.scrollLeft+sc.clientWidth||head<sc.scrollLeft)sc.scrollLeft=Math.max(0,head-50);
  }
  requestAnimationFrame(()=>watch(token))
}
function toggle(){
  if(playing)return pause();
  if(!cut())return toast('请先为这一镜选择画面。');
  if(position>=cut().length-.02)return select((index+1)%p.lines.length,0,true);
  startPlaying()
}
function seek(t){
  if(!p.lines.length)return;
  t=clamp(t,0,total());
  let i=0;
  while(i<p.lines.length-1&&t>=len(p.lines[i]))t-=len(p.lines[i++]);
  select(i,t);
}
