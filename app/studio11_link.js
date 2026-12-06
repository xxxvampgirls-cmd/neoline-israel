'use strict';
(()=>{
 const BASE='http://127.0.0.1:8796', VIEW='studio3d';
 const $id=id=>document.getElementById(id), main=$id('main');
 const panel=document.createElement('section');panel.id='pd11Embed';panel.hidden=true;
 const help=document.createElement('div');help.className='pd11EmbedHelp';help.setAttribute('role','status');
 const message=document.createElement('p');message.textContent='Подключение 3D Studio…';
 const retry=document.createElement('button');retry.textContent='Повторить подключение';retry.onclick=()=>open(true);retry.hidden=true;
 help.append(message,retry);panel.append(help);main.prepend(panel);
 const b=document.createElement('button');b.type='button';b.className='tab';b.dataset.view=VIEW;b.textContent='3D Studio';b.onclick=()=>setView(VIEW);document.querySelector('.headnav').insertBefore(b,document.querySelector('[data-view="pose"]'));
 document.querySelector('[data-view="pose"]').textContent='Позы · классика';
 const homeTile=[...document.querySelectorAll('.homecard90')].find(n=>n.querySelector('h3')?.textContent==='Постановка сцены');if(homeTile)homeTile.onclick=()=>setView(VIEW);
 let frame=null, tokenUsed='', ready=false, timer=null;
 function theme(){return document.documentElement.dataset.theme||'ice'}
 function send(type,extra={}){if(frame&&ready)frame.contentWindow.postMessage({type,...extra},BASE)}
 function resize(){const h=document.querySelector('body > header')?.getBoundingClientRect().height||74;document.documentElement.style.setProperty('--pd11HeaderHeight',`${Math.ceil(h)}px`)}
 new ResizeObserver(resize).observe(document.querySelector('body > header'));resize();
 function failure(text){help.hidden=false;message.textContent=text;retry.hidden=false}
 function open(force=false){
  const box=$id('fvBridgeToken');let t=box?.value.trim()||'';
  if(!/^[\w-]{24,120}$/.test(t)){try{t=sessionStorage.getItem('pd11-bridge-session')||''}catch{}}
  if(!/^[\w-]{24,120}$/.test(t)){failure('Нет токена локального моста. Закройте окно PromptDock, запустите EXE из папки 12.0.10. Если не помогло — откройте launcher.log.');return}
  if(box)box.value=t;
  if(frame&&!force&&tokenUsed===t){send('pd11-host-state',{active:true,theme:theme()});return}
  if(frame&&ready&&force&&!confirm('Переподключение закроет текущую 3D-сцену. Продолжить?'))return;
  if(frame)frame.remove();clearTimeout(timer);ready=false;tokenUsed=t;help.hidden=false;retry.hidden=true;message.textContent='Подключение 3D Studio…';
  frame=document.createElement('iframe');frame.id='pd11Frame';frame.title='Встроенная 3D Studio';frame.referrerPolicy='no-referrer';frame.allow='clipboard-write; fullscreen';frame.setAttribute('allowfullscreen','');const version=document.querySelector('header .brand small i')?.textContent.match(/\b\d+\.\d+\.\d+\b/)?.[0];frame.src=BASE+'/3d/embed/'+(version?'?version='+encodeURIComponent(version):'')+'#'+encodeURIComponent(t);panel.append(frame);
  timer=setTimeout(()=>{if(!ready)failure('Не удалось подключить 3D Studio. Проверьте launcher.log и убедитесь, что запущен мост 12.0.10.')},12000);
 }
 const prev=setView;setView=function(v){prev(v);panel.hidden=v!==VIEW;if(v===VIEW){resize();open()}else send('pd11-host-state',{active:false,theme:theme()});};
 new MutationObserver(()=>send('pd11-host-state',{active:!panel.hidden,theme:theme()})).observe(document.documentElement,{attributes:true,attributeFilter:['data-theme']});
 window.addEventListener('message',e=>{
  if(!frame||e.origin!==BASE||e.source!==frame.contentWindow||!e.data||typeof e.data!=='object')return;
  if(e.data.type==='pd11-error'){clearTimeout(timer);failure(typeof e.data.message==='string'?e.data.message.slice(0,400):'Ошибка локального моста.');return}
  if(e.data.type==='pd11-ready'){ready=true;clearTimeout(timer);help.hidden=true;send('pd11-host-state',{active:!panel.hidden,theme:theme()});return}
  if(ready&&!panel.hidden&&e.data.type==='pd12-shots'){
   const shots=e.data.shots;if(!Array.isArray(shots)||!shots.length||shots.length>12||shots.some(s=>typeof s.prompt!=='string'||s.prompt.length>4000||typeof s.ru!=='string'||s.ru.length>4000||!Number.isFinite(s.seconds)||s.seconds<.1||s.seconds>120)||shots.reduce((n,s)=>n+s.seconds,0)>120.001)return;
   if(!confirm('Добавить '+shots.length+' кадров из 3D Studio в текущий монтаж?'))return;
   state.shots.push(...shots.map(s=>({prompt:s.prompt,ru:s.ru,seconds:s.seconds})));save();setView('shots');renderShots();notify('Кадры добавлены в монтаж. Видео не сгенерировано.');return;
  }
  if(!ready||panel.hidden||e.data.type!=='pd11-prompt'||typeof e.data.prompt!=='string'||!e.data.prompt.trim()||e.data.prompt.length>40000)return;
  if(!confirm('Перенести описание 3D-сцены в генерацию?'))return;
  setView('freevideo');window.pdFVLoadProject(e.data.prompt,{});notify('Описание 3D-сцены перенесено. Генерация не запущена.');
 });
})();
