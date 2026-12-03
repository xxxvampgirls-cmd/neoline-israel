'use strict';
(()=>{const sel=document.getElementById('theme7');let t='ice';try{t=localStorage.getItem('promptdock.theme7')||'ice'}catch{}if(!Array.from(sel.options).some(o=>o.value===t))t='ice';function apply(v){document.documentElement.dataset.theme=v;sel.value=v;try{localStorage.setItem('promptdock.theme7',v)}catch{}}apply(t);sel.onchange=()=>apply(sel.value)})();
