// Local camera previsualization; no upload, no AI generation.
export function selectVideoMime(MR=globalThis.MediaRecorder){if(!MR)return '';return ['video/mp4;codecs=avc1.42001f','video/mp4','video/webm;codecs=vp9','video/webm;codecs=vp8','video/webm'].find(x=>MR.isTypeSupported(x))||''}
export async function recordPrevis({canvas,duration,fps=24,draw,signal,progress=()=>{},active=()=>true}){
 if(!Number.isFinite(duration)||duration<1||duration>120||![24,30].includes(fps))throw Error('Недопустимая длительность или частота кадров');
 const mime=selectVideoMime();if(!mime||!canvas.captureStream)throw Error('Браузер не поддерживает запись видео с Canvas');
 draw(0);const stream=canvas.captureStream(fps);let recorder;try{recorder=new MediaRecorder(stream,{mimeType:mime,videoBitsPerSecond:5000000})}catch(e){stream.getTracks().forEach(t=>t.stop());throw e}
 let chunks=[],failure=null,raf=0;let done=new Promise(resolve=>{recorder.ondataavailable=e=>{if(e.data.size)chunks.push(e.data)};recorder.onerror=e=>{failure=e.error||Error('Ошибка кодирования');if(recorder.state!=='inactive')recorder.stop();else resolve()};recorder.onstop=resolve});
 const stop=()=>{if(recorder.state!=='inactive')recorder.stop()};
 const abort=()=>{failure=Error('Запись отменена');stop()};
 signal?.addEventListener('abort',abort,{once:true});const visibility=()=>{if(document.hidden){failure=Error('Запись прервана: вкладка скрыта');stop()}};document.addEventListener('visibilitychange',visibility);
 try{if(signal?.aborted)throw Error('Запись отменена');recorder.start(250);const start=performance.now();let previous=-1;const tick=now=>{if(recorder.state==='inactive')return;if(!active()){failure=Error('Не скрывайте редактор во время записи');stop();return}try{let elapsed=Math.max(0,(now-start)/1000),frame=Math.min(Math.ceil(duration*fps),Math.floor(elapsed*fps));if(frame!==previous){draw(Math.min(duration,frame/fps));previous=frame;progress(Math.min(1,elapsed/duration))}if(elapsed>=duration+1/fps){stop();return}raf=requestAnimationFrame(tick)}catch(e){failure=e;stop()}};raf=requestAnimationFrame(tick);await done;if(failure)throw failure;if(!chunks.length)throw Error('Браузер не вернул видео');return new Blob(chunks,{type:recorder.mimeType||mime});}
 finally{cancelAnimationFrame(raf);signal?.removeEventListener('abort',abort);document.removeEventListener('visibilitychange',visibility);stop();stream.getTracks().forEach(t=>t.stop())}
}
