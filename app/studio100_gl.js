'use strict';
// Small standalone WebGL viewport, world-space triangles + depth buffer.
window.PD100Renderer=function(canvas){
 const gl=canvas.getContext('webgl',{antialias:true,preserveDrawingBuffer:true});if(!gl)return window.PD100Software(canvas);
 function shader(type,src){let s=gl.createShader(type);gl.shaderSource(s,src);gl.compileShader(s);if(!gl.getShaderParameter(s,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(s));return s}
 let p=gl.createProgram();gl.attachShader(p,shader(gl.VERTEX_SHADER,`attribute vec3 pos;attribute vec3 col;uniform vec3 eye,right,up,forward;uniform vec2 focal;varying vec3 color;void main(){vec3 d=pos-eye;float z=dot(d,forward);gl_Position=vec4(dot(d,right)*focal.x,dot(d,up)*focal.y,1.0010005*z-0.10005,z);color=col;}`));gl.attachShader(p,shader(gl.FRAGMENT_SHADER,`precision mediump float;varying vec3 color;void main(){gl_FragColor=vec4(color,1.0);}`));gl.linkProgram(p);if(!gl.getProgramParameter(p,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(p));let buffer=gl.createBuffer();
 const sub=(a,b)=>a.map((x,i)=>x-b[i]),unit=a=>a.map(x=>x/(Math.hypot(...a)||1)),cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]];
 function render(data,cam){let f=unit(sub(cam.target,cam.eye)),r=unit(cross(f,Math.abs(f[1])>.99?[0,0,1]:[0,1,0])),u=cross(r,f),factor=2*cam.lens/36;gl.viewport(0,0,canvas.width,canvas.height);gl.clearColor(.19,.23,.29,1);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);gl.enable(gl.DEPTH_TEST);gl.depthFunc(gl.LEQUAL);gl.useProgram(p);gl.bindBuffer(gl.ARRAY_BUFFER,buffer);gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(data),gl.DYNAMIC_DRAW);for(let [name,offset]of [['pos',0],['col',12]]){let a=gl.getAttribLocation(p,name);gl.enableVertexAttribArray(a);gl.vertexAttribPointer(a,3,gl.FLOAT,false,24,offset)}for(let [n,v]of [['eye',cam.eye],['right',r],['up',u],['forward',f]])gl.uniform3fv(gl.getUniformLocation(p,n),v);gl.uniform2f(gl.getUniformLocation(p,'focal'),factor,factor*canvas.width/canvas.height);gl.drawArrays(gl.TRIANGLES,0,data.length/6)}
 return {render,mode:"WebGL"};
};

window.PD100Software=function(canvas){
 const ctx=canvas.getContext('2d');if(!ctx)throw Error('Нет доступного графического контекста');
 const sub=(a,b)=>a.map((x,i)=>x-b[i]),unit=a=>a.map(x=>x/(Math.hypot(...a)||1)),cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]],dot=(a,b)=>a.reduce((v,x,i)=>v+x*b[i],0);
 function render(data,cam){let w=canvas.width,h=canvas.height,f=unit(sub(cam.target,cam.eye)),r=unit(cross(f,Math.abs(f[1])>.99?[0,0,1]:[0,1,0])),u=cross(r,f),scale=w*cam.lens/36;ctx.fillStyle='#303b4a';ctx.fillRect(0,0,w,h);let faces=[];for(let i=0;i<data.length;i+=18){let pts=[];for(let j=0;j<3;j++){let d=sub(data.slice(i+j*6,i+j*6+3),cam.eye),z=dot(d,f);if(z<.05)break;pts.push([w/2+dot(d,r)*scale/z,h/2-dot(d,u)*scale/z,z])}if(pts.length===3)faces.push({pts,z:pts.reduce((a,b)=>a+b[2],0)/3,color:data.slice(i+3,i+6).map(x=>Math.round(x*255))})}faces.sort((a,b)=>b.z-a.z);for(let f of faces){ctx.beginPath();ctx.moveTo(...f.pts[0].slice(0,2));for(let p of f.pts.slice(1))ctx.lineTo(...p.slice(0,2));ctx.closePath();ctx.fillStyle='rgb('+f.color.join(',')+')';ctx.fill()}}
 return {render,mode:'CPU'};
};
