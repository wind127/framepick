function modal(title,body,confirm,ok='确定'){
  pause();
  if(dlg.open)dlg.close();
  dlg.innerHTML='<div class="toolbar"><h2>'+esc(title)+'</h2><div class="grow"></div><button class="icon" id="close" aria-label="关闭">'+icon('close',20)+'</button></div>'+
    body+(confirm?'<div class="inline"><button id="cancel">取消</button><button class="primary" id="ok">'+ok+'</button></div>':'');
  bind('close',()=>dlg.close());
  if(confirm){
    bind('cancel',()=>dlg.close());
    bind('ok',()=>{
      const bad=dlg.querySelector(':invalid');
      if(bad)return bad.reportValidity();
      const after=confirm();
      if(after!==false){dlg.close();if(typeof after==='function')after()}
    });
  }
  dlg.showModal();
}
dlg.addEventListener('close',()=>{if(!dlg.open)dlg.replaceChildren()});
function editLine(add){
  if(add&&p.lines.length>=40)return toast('每个项目最多 40 镜。');
  const r=add?{text:'',length:3}:active();
  modal(add?'添加分镜':'编辑第 '+pad(index+1)+' 镜',
    '<label class="field">想看到的画面<input id="desc" type="text" placeholder="例如，夕阳下的海面" required maxlength="160" value="'+esc(r.text)+'"></label>'+
    '<p></p><label class="field">期望时长（秒）<input id="seconds" type="number" required min="0.5" max="60" step="any" value="'+Number(len(r).toFixed(3))+'"></label>'+
    '<p>匹配以画面为依据。写具体的物体、地点和颜色，更容易找到想要的镜头。</p>',
    ()=>{
      const text=$('desc').value.trim(),length=round(+$('seconds').value);
      if(!text){$('desc').focus();return false}
      before();
      const line={text,length};
      if(add){p.lines.push(line);index=p.lines.length-1}else p.lines[index]=line;
      render();return ()=>{if(p.ids.length)rematch(true)}
    },p.ids.length?'保存并选镜':'保存');
  $('desc').focus();$('desc').onkeydown=e=>{if(e.key==='Enter'&&!e.isComposing)$('ok').click()};
}
function rowMenu(){
  modal('第 '+pad(index+1)+' 镜','<button class="choice" id="editRow">'+icon('edit')+'修改描述和时长</button>'+
    '<button class="choice" id="rowUp" '+(!index?'disabled':'')+'>'+icon('up')+'上移</button>'+
    '<button class="choice" id="rowDown" '+(index>=p.lines.length-1?'disabled':'')+'>'+icon('arrow')+'下移</button>'+
    '<button class="choice" id="remove">'+icon('minus')+'从时间线移除</button>');
  bind('editRow',()=>editLine(false));bind('rowUp',()=>{dlg.close();move(index,index-1)});
  bind('rowDown',()=>{dlg.close();move(index,index+1)});
  bind('remove',()=>{dlg.close();before();p.lines.splice(index,1);render()});
}
function paste(){
  modal('粘贴分镜脚本','<p>每行一个画面，最多 40 行。可在行末加「@秒数」，如「日出时的山谷 @4」。默认为每镜 3 秒。</p>'+
    '<textarea id="script" placeholder="清晨的站台&#10;车窗外的田野 @2.5&#10;傍晚的海边" required></textarea>'+
    (p.lines.length?'<select id="method"><option value="replace">替换当前分镜（可撤销）</option><option value="append">追加到末尾</option></select>':'')+
    '<p id="warn" role="alert"></p>',()=>{
    const lines=$('script').value.split(/\r?\n/).map(x=>x.trim()).filter(Boolean).map(s=>{
      const match=s.match(/\s*[@＠]\s*([0-9.]+)\s*(秒|s)?$/i);
      return {text:match?s.slice(0,match.index).trim():s,length:match?round(Number(match[1])):3}
    });
    const append=$('method')?.value==='append';
    if(!lines.length||lines.length+(append?p.lines.length:0)>40||lines.some(r=>!r.text||r.text.length>160||!(r.length>=.5&&r.length<=60))){
      $('warn').textContent='请保留 1–40 镜，每镜 1–160 字，时长 0.5–60 秒。';return false
    }
    before();index=append?p.lines.length:0;p.lines=append?p.lines.concat(lines):lines;
    render();return ()=>{if(p.ids.length)rematch(false,lines);else toast('已保存脚本，导入视频后即可选镜。')}
  },p.ids.length?'按脚本选镜':'保存脚本');
  $('script').focus()
}
function rematch(one=false,subset=null){
  if(!p.lines.length)return paste();
  if(!p.ids.length){toast('先导入至少一条素材。');return $('files').click()}
  const rows=subset||(one?[active()]:p.lines);
  const fixed=p.lines.filter(x=>!rows.includes(x)&&x.cut).map(x=>minimal(x.cut));
  const data={ids:p.ids,lines:rows.map(r=>({text:r.text,length:r.length})),fixed};
  run(async()=>{
    const results=await task('match',data,'从 '+p.ids.length+' 条素材中匹配 '+rows.length+' 镜');
    if(rows.some(r=>r.cut))before();
    let noOther=false;
    rows.forEach((r,i)=>{
      r.options=results[i];
      if(one&&r.cut){
        const old=r.cut;
        const alternatives=r.options.filter(o=>o.id!==old.id||Math.abs(o.start-old.start)>.05);
        // A single-shot retry should actually change the cut. Keep good
        // alternate takes of the same subject ahead of unrelated images.
        const pick=alternatives.find(o=>o.score>=r.options[0].score-.014)||alternatives[0];
        if(pick)r.cut=pick;else noOther=true;
      }else r.cut=r.options[0]
    });
    tabs(false);render();
    toast(noOther?'没有其他可选片段，试试缩短时长或加入素材。':one?'已更新这一镜的匹配结果':'已按分镜顺序选好 '+rows.length+' 个镜头')
  })
}
function trim(){
  const c=cut(),s=media.get(c.id);
  modal('调整剪点','<video id="scrub" src="'+movie(c.id)+'" muted playsinline></video>'+
  '<div class="pair"><label class="field">入点（秒）<input type="number" id="begin" min="0" required step="any"></label>'+
  '<label class="field">片段时长（秒）<input type="number" id="dur" min=".5" required step="any"></label></div>'+
  '<label class="field">在 '+esc(s.name)+' 中定位入点<input type="range" step="1" min="0" id="slider"></label>'+
  '<p id="trimInfo"></p><button id="preview" class="secondary">'+icon('play',14)+'预览选段</button>',()=>{
    before();const adj={...minimal(c),start:a,length:d,frame:frameAt(c.id,a+d/2)};
    active().cut=adj;active().length=d;render()
  },'应用剪点');
  const player=$('scrub');player.muted=p.mute;
  let a=c.start,d=c.length;
  function update(){
    player.pause();$('begin').value=+a.toFixed(4);$('dur').value=+d.toFixed(4);
    $('slider').max=Math.round((s.duration-d)*24);$('slider').value=Math.round(a*24);
    player.currentTime=a;
    $('trimInfo').textContent=fmt(a)+' → '+fmt(a+d)+'　原片 '+seconds(s.duration)+' · 24 帧/秒';
  }
  $('begin').onchange=()=>{a=clamp(round(+$('begin').value),0,s.duration-d);update()};
  $('dur').onchange=()=>{d=clamp(round(+$('dur').value),.5,Math.min(60,s.duration));a=Math.min(a,s.duration-d);update()};
  $('slider').oninput=()=>{a=+$('slider').value/24;update()};
  bind('preview',()=>{
    if(!player.paused)return player.pause();
    player.currentTime=a;player.play();
    const check=()=>{if(player.paused)return;if(player.currentTime>=a+d-.02)player.pause();else requestAnimationFrame(check)};
    requestAnimationFrame(check)
  });
  update()
}
function sourceDialog(id){
  const s=media.get(id);
  modal('素材预览','<video src="'+movie(id)+'" controls playsinline></video><p>'+esc(s.name)+' · '+seconds(s.duration)+(s.silent?' · 无声':'')+'</p>'+
  '<button class="choice" id="useSource">'+icon('tick')+(active()?'用于第 '+pad(index+1)+' 镜':'加入时间线')+'</button>'+
  '<button class="choice" id="detach">'+icon('minus')+'移出项目，保留本地文件</button>');
  bind('useSource',()=>{
    dlg.close();before();if(!active())p.lines.push({text:s.name.slice(0,160),length:3});
    const r=active(),length=Math.min(r.length,s.duration);
    r.cut={id,length,start:0,frame:frameAt(id,length/2)};tabs(false);render();
  });
  bind('detach',()=>{
    dlg.close();before();
    p.ids=p.ids.filter(k=>k!==id);
    p.lines.forEach(r=>{if(r.cut?.id===id)r.cut=null;r.options=r.options?.filter(c=>c.id!==id)});
    render();toast('已从当前项目移出，可撤销')
  });
}
function existing(){
  const items=[...media.values()].filter(s=>!p.ids.includes(s.id));
  modal('添加已索引的素材','<p>选择一条视频加入当前项目，无需再次识别。</p><div class="chooser">'+
   (items.map(s=>'<button class="choice" data-id="'+s.id+'">'+icon('plus')+esc(s.name)+'　'+seconds(s.duration)+'</button>').join('')||'没有更多素材')+'</div>');
  dlg.querySelectorAll('[data-id]').forEach(b=>b.onclick=()=>{
    if(p.ids.length>=60)return;
    before();p.ids.push(b.dataset.id);dlg.close();render()
  })
}
function importFiles(list){
  if(!list.length)return;
  if(p.key==='demo'){
    modal('导入自己的素材','<p>新建项目可以单独使用这批视频。继续编辑「'+esc(p.title)+'」则会一起搜索示例影像。</p><button id="fresh" class="choice current">'+icon('plus')+'新建项目并导入</button><button id="mix" class="choice">加入当前示例项目</button>');
    bind('fresh',()=>{dlg.close();newProject(list[0].name.replace(/\.[^.]+$/,'').slice(0,40)||'新项目');addFiles(list)});
    bind('mix',()=>{dlg.close();addFiles(list)});
  }else addFiles(list)
}
function addFiles(list){
  if(list.length+p.ids.length>60)return toast('一个项目最多可放入 60 条素材。');
  run(async()=>{
    before();const errors=[];let added=0;
    for(const [i,f] of list.entries()){
      try{
        const s=await task('import',{},(i+1)+' / '+list.length+'　'+f.name,f);
        media.set(s.id,s);
        if(!p.ids.includes(s.id)){p.ids.push(s.id);added++}
        save()
      }catch(e){errors.push(f.name+' · '+e.message)}
    }
    library=false;render();
    if(errors.length)modal('部分素材未能导入','<p>'+errors.map(esc).join('<br>')+'</p>');
    else if(!p.lines.length)paste();
    else toast('已添加 '+added+' 条新素材，点击 AI 选镜即可使用。')
  })
}
function projectMenu(){
  modal('本机项目','<button class="choice current" id="create">'+icon('plus')+'新建项目</button>'+
  '<div class="chooser">'+projects.map((pr,i)=>'<button class="choice" data-project="'+i+'">'+icon(pr===p?'tick':'film')+esc(pr.title)+'<div class="grow"></div><small>'+pr.lines.length+' 镜</small></button>').join('')+'</div>'+
  '<button class="choice" id="rename">'+icon('edit')+'重命名当前项目</button>'+
  '<button class="choice" id="reset">'+icon('refresh')+'打开原始演示副本</button>'+
  '<p>项目保存在当前浏览器。视频索引与成片保存在本机数据目录。</p>');
  dlg.querySelectorAll('[data-project]').forEach(b=>b.onclick=()=>{dlg.close();switchTo(projects[+b.dataset.project])});
  bind('reset',()=>{const cp=demoProject();cp.key=crypto.randomUUID();cp.title+=' · 副本';projects.push(cp);dlg.close();switchTo(cp)});
  function naming(create){
    modal(create?'新建项目':'项目名称','<label class="field">片名<input id="projectTitle" required maxlength="48" value="'+(create?'未命名短片':esc(p.title))+'"></label>'+
      (create?'<p><label><input id="keep" type="checkbox"> 复用当前项目的素材</label></p>':''),()=>{
      const title=$('projectTitle').value.trim();if(!title)return false;
      if(create)newProject(title,$('keep').checked);else{before();p.title=title;render()}
    });
    $('projectTitle').select()
  }
  bind('create',()=>naming(true));bind('rename',()=>naming(false))
}
const sizes={'16:9':'1280 × 720','9:16':'720 × 1280','1:1':'720 × 720'};
function ratio(){
  modal('画幅','<p>保留完整画面，比例不一致时填充黑边。</p>'+Object.keys(sizes).map(r=>'<button class="choice '+(r===p.ratio?'current':'')+'" data-ratio="'+r+'">'+r+'　'+sizes[r]+'</button>').join(''));
  dlg.querySelectorAll('[data-ratio]').forEach(b=>b.onclick=()=>{dlg.close();before();p.ratio=b.dataset.ratio;render()})
}
function exportFilm(){
  modal('导出 MP4','<p>'+esc(p.title)+' · '+p.lines.length+' 个镜头 · '+seconds(total())+'</p><p>'+sizes[p.ratio]+'　24 fps　H.264　'+(p.mute?'静音':'保留原声')+'</p>'+
  '<p>由本地预览视频合成。成片同时保留在本机数据目录的 exports 中。</p>',()=>()=>run(async()=>{
    const {url}=await task('export',{ratio:p.ratio,mute:p.mute,cuts:p.lines.map(r=>minimal(r.cut))},'合成 '+seconds(total())+' 短片');
    const name=esc(p.title.replace(/[/\\?%*:|"<>]/g,'_'));
    modal('短片已生成','<video controls playsinline src="'+url+'"></video><p>'+name+'.mp4　·　'+sizes[p.ratio]+'　·　'+seconds(total())+'</p>'+
    '<div class="inline"><button id="edl">保存剪辑清单</button><a id="download" class="btn primary" href="'+url+'" download="'+name+'.mp4">'+icon('export')+'保存 MP4</a></div>');
    bind('edl',()=>{
      const plan={title:p.title,ratio:p.ratio,mute:p.mute,shots:p.lines.map(r=>({text:r.text,source:media.get(r.cut.id).name,in:r.cut.start,out:r.cut.start+r.cut.length}))};
      const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([JSON.stringify(plan,null,2)],{type:'application/json'}));
      a.download=p.title+'.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),5000);
    })
  }),'开始导出')
}
function help(){
  modal('拾镜使用指南','<p>1　导入本机视频，或在项目菜单中打开演示。每个项目最多 60 个文件，每个不超过 1 GB 或 30 分钟。</p>'+
   '<p>2　粘贴脚本，每行一个画面，行尾可写 @3 指定秒数。点击分镜文字可以修改，拖动可排序。</p>'+
   '<p>3　AI 根据采样帧的相似度选镜，听不懂对白，也可能漏掉快速动作。候选画面按相对匹配排序，点击即可替换。选中入点或时长微调。</p>'+
   '<p>4　空格连播，左右键逐帧，Ctrl+Z 撤销。扬声器开关也会影响导出。MP4 由本地副本合成，建议保留原文件。</p>'+
   '<p>素材仅传到本机服务。项目保存在此浏览器，清理站点数据会丢失编辑记录。示例视频来自 NASA 不同任务，无原声。</p>')
}
bind('scriptTab',()=>tabs(false));bind('mediaTab',()=>tabs(true));
bind('undo',()=>recover(undo,redo));bind('redo',()=>recover(redo,undo));
bind('projects',projectMenu);bind('ratio',ratio);bind('trim',trim);bind('paste',paste);
bind('match',()=>rematch());bind('export',exportFilm);bind('help',help);
bind('import',()=>$('files').click());$('files').onchange=e=>{const files=Array.from(e.target.files);e.target.value='';importFiles(files)};
bind('play',toggle);v.onclick=toggle;
bind('sound',()=>{before();p.mute=!p.mute;drawSound();save()});
bind('full',()=>document.fullscreenElement?document.exitFullscreen():$('canvas').requestFullscreen());
bind('prev',()=>select(Math.max(0,index-1)));bind('next',()=>select(Math.min(index+1,p.lines.length-1)));
$('zoom').oninput=drawTrack;bind('minus',()=>{$('zoom').stepDown();drawTrack()});bind('plus',()=>{$('zoom').stepUp();drawTrack()});
const track=$('track');
const pointer=e=>{const b=track.getBoundingClientRect();seek(round((e.clientX-b.left)/b.width*total()))};
track.onpointerdown=e=>{track.setPointerCapture(e.pointerId);pointer(e)};
track.onpointermove=e=>{if(track.hasPointerCapture(e.pointerId))pointer(e)};
window.addEventListener('resize',()=>{if(p)drawTrack()});
window.addEventListener('keydown',e=>{
  if(!p||dlg.open||busy()||e.target.matches('textarea, input, select'))return;
  if(e.key===' '){e.preventDefault();toggle()}
  if(e.key==='ArrowRight'||e.key==='ArrowLeft'){e.preventDefault();seek(round(offset(index)+position+(e.key==='ArrowLeft'?-1:1)/24))}
  if((e.ctrlKey||e.metaKey)&&['z','y'].includes(e.key.toLowerCase())){
    e.preventDefault();e.key.toLowerCase()==='z'&&!e.shiftKey?recover(undo,redo):recover(redo,undo)
  }
});
window.addEventListener('dragover',e=>{if(e.dataTransfer.types.includes('Files')){e.preventDefault();if(!dlg.open&&!busy())$('drop').hidden=false}});
window.addEventListener('dragleave',e=>{if(!e.relatedTarget)$('drop').hidden=true});
window.addEventListener('drop',e=>{
  if(!e.dataTransfer.types.includes('Files'))return;
  e.preventDefault();$('drop').hidden=true;
  if(!busy()&&!dlg.open)importFiles(Array.from(e.dataTransfer.files))
});
async function init(){
  progress('打开本地剪辑台');
  try{
    const state=await request('state');
    example=state.demo;state.sources.forEach(s=>media.set(s.id,s));storageKey='framepick-1-'+example.version;
    let db;
    try{db=JSON.parse(localStorage.getItem(storageKey))}catch{}
    projects=db?.projects||[demoProject()];
    for(const item of projects){
      item.ids=item.ids.filter(id=>media.has(id));
      item.lines.forEach(r=>{if(!media.has(r.cut?.id))r.cut=null;r.options=r.options?.filter(c=>media.has(c.id))})
    }
    switchTo(projects.find(x=>x.key===db?.current)||projects[0])
  }catch(e){modal('无法打开项目','<p>'+esc(e.message)+'</p><button id="reload" class="secondary">重新连接</button>');bind('reload',()=>location.reload())}
  finally{$('busy').hidden=true}
}
init();
