// Kaya's face: one drawing, bent live on the graphics card. No picture swapping, so nothing ghosts.
// All positions are in the drawing's own pixels, 512 by 640, y down.
const FRAG=`#version 300 es
precision highp float;
uniform sampler2D face,closed;
uniform float open,wide,rnd,teeth,smile,blink,brow,t,hair,breath,roll,nudge,eyes;
uniform vec2 head,gaze;            // head: yaw, pitch
uniform float seam[8];
in vec2 uv;out vec4 col;
const vec2 SZ=vec2(512.,640.);
float ss(float a,float b,float x){return smoothstep(a,b,x);}
float g2(vec2 p,vec2 c,vec2 s){vec2 d=(p-c)/s;return exp(-dot(d,d));}
float seamY(float x){float f=clamp((x-199.)/82.,0.,1.)*7.;int i=int(min(f,6.));float k=f-float(i);k=k*k*(3.-2.*k);return mix(seam[i],seam[i+1],k);}
float lidY(float x,vec2 a,vec2 b,float rise,float drop){float u=clamp((x-a.x)/(b.x-a.x),0.,1.);float m=1.-pow(abs(2.*u-1.),2.2);return mix(a.y,b.y,u)+mix(-rise,drop,blink)*m;}
void main(){
 vec2 p=vec2(uv.x,1.-uv.y)*SZ,q=p;
 // Head on a neck: it rolls about the neck, the chest stays.
 float hw=1.-ss(452.,566.,p.y);
 float a=-roll*hw;vec2 pv=vec2(258.,512.);q=pv+mat2(cos(a),sin(a),-sin(a),cos(a))*(q-pv);q.y-=nudge*hw;
 // Turning: what is nearer to us (nose, cheeks) travels further than the cap and hair.
 vec2 e=(q-vec2(238.,322.))/vec2(188.,240.);float D=ss(0.,1.,1.-dot(e,e))+.32*g2(q,vec2(221.,356.),vec2(30.,42.));
 q-=vec2(head.x*(D*15.+3.),head.y*(D*12.+2.))*hw;
 // Hair hangs, lags behind the head and never keeps quite still.
 float side=ss(152.,84.,q.x)+ss(356.,418.,q.x),hang=ss(286.,590.,q.y);
 q.x-=side*hang*(hair*15.+1.7*sin(t*1.15+q.y*.017+q.x*.01)+.9*sin(t*2.3-q.y*.031));
 q.y-=breath*2.4*ss(492.,600.,q.y);
 q.y+=brow*(7.5*g2(q,vec2(140.,254.),vec2(46.,17.))+7.*g2(q,vec2(284.,230.),vec2(62.,18.)));
 vec2 eL=(q-vec2(165.,302.))/vec2(25.,18.),eR=(q-vec2(292.,280.))/vec2(28.,19.);
 // Surprise opens the eyes a little, a smile narrows them.
 vec2 cL=vec2(162.,302.),cR=vec2(292.,281.);
 q-=(q-cL)*eyes*.13*g2(q,cL,vec2(34.,26.))+(q-cR)*eyes*.13*g2(q,cR,vec2(42.,28.));
 vec2 qe=q-gaze*(ss(1.,.42,length(eL))+ss(1.,.42,length(eR)));
 // Mouth. First its outline: corners lift for a smile, spread for "ee", gather for "oo".
 float mid=237.,L0=seamY(q.x),near=exp(-pow((q.y-L0)/19.,2.));
 float s=(q.x-mid)/41.;
 qe.y+=smile*8.5*min(s*s,1.6)*exp(-pow((abs(s)-1.)/.75,2.))*exp(-pow((q.y-L0)/20.,2.));
 float W=1.+.24*wide-.27*rnd-.05*open;
 qe.x+=(q.x-mid)*(1./W-1.)*near*exp(-pow(max(abs(q.x-mid)-28.,0.)/17.,2.));
 // Then the opening: upper lip lifts, lower lip drops, jaw follows, all along the drawn seam.
 float d=open*27.+teeth*4.5+rnd*7.+wide*5.,u=(qe.x-mid)/(qe.x<mid?35.:39.);
 float lens=pow(max(0.,1.-pow(abs(u),2.2)),.8),L=seamY(qe.x);
 float up=(.15*d+teeth*1.6+wide*open*2.)*lens,down=(.85*d)*lens,jaw=(.42*open*27.)*exp(-pow((qe.x-252.)/(qe.x<252.?30.:62.),2.)),away=ss(28.,52.,abs(qe.x-mid));
 float y=qe.y,below=y-L,amt=mix(down,jaw,ss(mix(mix(12.,17.,ss(206.,238.,qe.x)),0.,away),mix(mix(29.,46.,ss(206.,238.,qe.x)),74.,away),below))*(1.-ss(60.,122.,below));
 float top=L-up,bot=L+down,src=y>=bot?max(y-amt,L):(y<=top?min(y+up*(1.-ss(4.,26.,L-y)),L):L);
 // Lips press together a touch when the mouth is shut, and purse for "oo".
 float puck=rnd*.16;src=mix(src,L+(src-L)*(1.-puck),exp(-pow((src-L)/16.,2.)));
 vec2 at=vec2(qe.x,src)/SZ;
 vec4 base=texture(face,at);vec3 c=base.rgb;
 float gap=max(bot-top,.001),v=(y-top)/gap,in_=ss(-.5,.8,min(y-top,bot-y))*step(.03,lens)*ss(.6,2.2,gap);
 vec3 cav=vec3(.145,.055,.07);
 cav=mix(cav,vec3(.56,.245,.25),ss(0.,.35,v-(.62+.35*u*u))*ss(1.,.7,abs(u))*ss(5.,14.,gap)*(1.-teeth));
 float th=min(gap*mix(.32,.62,max(teeth,wide*.8)),6.4+wide*1.5)*ss(.92,.6,abs(u))*(1.-.75*rnd);
 cav=mix(cav,vec3(.885,.82,.735),ss(.8,0.,y-top-th)*ss(-.4,1.1,y-top)*step(.7,th));
 float tl=min(gap*.36,5.)*ss(.85,.5,abs(u))*max(teeth,.55*wide*open);
 cav=mix(cav,vec3(.83,.76,.68),ss(.8,0.,bot-y-tl)*ss(-.4,1.,bot-y)*step(.7,tl));
 c=mix(c,cav,in_);
 float ink=clamp(exp(-pow((y-top)/1.05,2.))+.8*exp(-pow((y-bot)/1.,2.)),0.,1.)*step(.02,lens)*ss(1.,4.5,gap);
 c=mix(c,vec3(.10,.04,.055),ink*.8);
 // A blink is a lid coming down, with its lashes, not a fade.
 if(blink>.01){float lL=lidY(q.x,vec2(131.,300.),vec2(187.,307.),21.,11.),lR=lidY(q.x,vec2(254.,294.),vec2(330.,268.),25.,20.);
  float inL=ss(112.,128.,q.x)*ss(200.,186.,q.x)*ss(262.,276.,q.y)*ss(338.,326.,q.y),inR=ss(236.,252.,q.x)*ss(352.,334.,q.x)*ss(238.,252.,q.y)*ss(318.,306.,q.y);
  vec3 cl=texture(closed,q/SZ).rgb;float full=ss(.86,1.,blink);
  float mL=inL*max(ss(1.2,-1.2,q.y-lL),full),mR=inR*max(ss(1.2,-1.2,q.y-lR),full);
  c=mix(c,cl,max(mL,mR));
  float lash=(inL*step(131.,q.x)*step(q.x,187.)*exp(-pow((q.y-lL)/2.,2.))+inR*step(254.,q.x)*step(q.x,330.)*exp(-pow((q.y-lR)/2.2,2.)))*(1.-full)*ss(.0,.2,blink);
  c=mix(c,vec3(.05,.03,.04),clamp(lash,0.,1.)*.92);}
 float al=base.a;col=vec4(c*al,al);}`;
const VERT=`#version 300 es
in vec2 p;out vec2 uv;void main(){uv=p*.5+.5;gl_Position=vec4(p,0.,1.);}`;
const SEAM=[421,421,421.8,420.2,418.9,418,417.1,415.5];

class Face{
 constructor(dir){
  this.canvas=document.createElement('canvas');this.canvas.width=1024;this.canvas.height=1280;
  const gl=this.gl=this.canvas.getContext('webgl2',{premultipliedAlpha:true,alpha:true,antialias:false});this.ok=false;if(!gl)return;
  const sh=(k,s)=>{const o=gl.createShader(k);gl.shaderSource(o,s);gl.compileShader(o);if(!gl.getShaderParameter(o,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(o));return o};
  const pr=this.pr=gl.createProgram();gl.attachShader(pr,sh(gl.VERTEX_SHADER,VERT));gl.attachShader(pr,sh(gl.FRAGMENT_SHADER,FRAG));gl.linkProgram(pr);gl.useProgram(pr);
  gl.bindBuffer(gl.ARRAY_BUFFER,gl.createBuffer());gl.bufferData(gl.ARRAY_BUFFER,new Float32Array([-1,-1,3,-1,-1,3]),gl.STATIC_DRAW);
  const l=gl.getAttribLocation(pr,'p');gl.enableVertexAttribArray(l);gl.vertexAttribPointer(l,2,gl.FLOAT,false,0,0);
  this.u={};for(let i=0;i<gl.getProgramParameter(pr,gl.ACTIVE_UNIFORMS);i++){const n=gl.getActiveUniform(pr,i).name;this.u[n.replace('[0]','')]=gl.getUniformLocation(pr,n)}
  gl.uniform1fv(this.u.seam,SEAM);let left=2;
  ['face','closed'].forEach((n,i)=>{const im=new Image();im.onload=()=>{gl.activeTexture(gl.TEXTURE0+i);gl.bindTexture(gl.TEXTURE_2D,gl.createTexture());
    gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL,false);gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,im);
    for(const [k,v] of [[gl.TEXTURE_MIN_FILTER,gl.LINEAR],[gl.TEXTURE_MAG_FILTER,gl.LINEAR],[gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE],[gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE]])gl.texParameteri(gl.TEXTURE_2D,k,v);
    gl.uniform1i(this.u[n],i);if(!--left)this.ok=true};im.src=dir+n+'.webp'});
  // Everything below is how she behaves.
  this.m=[0,0,0,0];this.head=[0,0];this.hv=[0,0];this.want=[0,0];this.roll=0;this.rv=0;this.wantRoll=0;this.gz=[0,0];this.wantGz=[0,0];
  this.hair=0;this.hairV=0;this.brow=0;this.wantBrow=0;this.smile=.3;this.wantSmile=.3;this.nudge=0;this.nv=0;this.eyes=0;this.wantEyes=0;this.born=null;this.lid=1;this.task=null;this.act='';
  this.next=1;this.blinkAt=1.6;this.beat=0;this.last=null;this.prevOpen=0;this.phrase=false;this.quietAt=0;
 }
 // mouth: [open, wide, round, teeth]; hearing: how loudly you are talking, 0 to 1
 // act: '', 'happy', 'surprised', 'thinking' or 'bye'. task: what the list says she is doing
 step(t,mouth,hearing,act,task){
  const R=(a,b)=>a+Math.random()*(b-a),dt=Math.min(.05,this.last===null?.016:t-this.last);this.last=t;if(dt<=0)return;
  if(this.born===null){this.born=t;this.head=[-.2,1.1];this.roll=-.03;this.want=[-.1,.7];this.next=t+1.25;this.blinkAt=t+2.6} // she is asleep, chin down
  const age=t-this.born;
  const k=1-Math.exp(-dt/.026);for(let i=0;i<4;i++)this.m[i]+=(mouth[i]-this.m[i])*k;
  const o=mouth[0],talking=o>.08||mouth[3]>.2;if(talking)this.quietAt=t;const speaking=t-this.quietAt<.45&&this.quietAt>0;
  if(speaking&&!this.phrase){ // a new sentence brings a new pose
   this.want=[R(-.55,.55),R(-.25,.3)];this.wantRoll=R(-.035,.035);this.wantBrow=R(.1,.7);this.wantSmile=R(.15,.55);this.wantGz=[0,0];this.next=t+R(1.1,2.2);if(Math.random()<.4)this.blinkAt=Math.min(this.blinkAt,t+.05)}
  this.phrase=speaking;
  if(speaking){ // stressed syllables land as small nods and lifted brows
   if(o-this.prevOpen>.16&&o>.45&&t-this.beat>R(.32,.7)){this.beat=t;this.hv[1]+=R(1.2,2.6);this.nv+=R(5,16);if(Math.random()<.35)this.wantBrow=R(.4,1)}
   if(t>this.next){this.want=[R(-.8,.8),R(-.3,.35)];this.wantRoll=R(-.045,.045);this.wantBrow=R(0,.5);this.wantSmile=R(.1,.5);this.next=t+R(.9,2.4);
    this.wantGz=Math.random()<.25?[R(-4,4),R(-2,1)]:[0,0]}
  }else if(hearing>.12){ // you are talking: eyes on you, head tilted, the odd nod
   if(t>this.next){this.want=[R(-.2,.2),R(0,.25)];this.wantRoll=(Math.random()<.5?-1:1)*R(.025,.05);this.wantBrow=R(.15,.55);this.wantSmile=R(.2,.45);this.wantGz=[0,0];this.next=t+R(1.6,3.2);
    if(Math.random()<.6)this.hv[1]+=2.4}
  }else if(task!==this.task&&this.task!==null&&age>3){ // something changed on her list: she checks it
   this.want=[-.75,.3];this.wantRoll=-.015;this.wantGz=[-4.6,1.8];this.wantBrow=.35;this.next=t+1.3;this.blinkAt=t
  }else if(t>this.next){ // quiet: mostly watching you, sometimes a glance away
   const away=Math.random()<.34,x=away?R(-1,1):R(-.22,.22);this.want=[x*.7,away?R(-.3,.4):R(-.1,.12)];this.wantRoll=R(-.022,.022);
   this.wantGz=away?[x*4.6,R(-2,1.6)]:[0,0];this.wantBrow=R(0,.25);this.wantSmile=R(.2,.45);this.next=t+(away?R(.8,1.7):R(1.8,4.4));if(away)this.blinkAt=Math.min(this.blinkAt,t+.02)}
  this.prevOpen=o;this.task=task;
  const fresh=act!==this.act;this.act=act;this.wantEyes=0;
  if(act==='bye'){this.wantSmile=1;this.wantRoll=.045;this.want=[0,.1];this.wantGz=[0,0];this.wantEyes=-.35}
  else if(act==='happy'){this.wantSmile=1;this.wantEyes=-.4;if(fresh){this.nv+=14;this.wantRoll=.035}}
  else if(act==='surprised'){this.wantEyes=1;this.wantBrow=1.25;this.wantSmile=.1;if(fresh){this.hv[1]-=3;this.blinkAt=t+1.2}}
  else if(act==='thinking'){this.wantGz=[3.6,-2.6];this.want=[.5,-.3];this.wantRoll=.03;this.wantBrow=.6;this.wantSmile=.1}
  // Springs, in small steps so a slow frame cannot fling her head.
  for(let n=0;n<3;n++){const h=dt/3;
   for(let i=0;i<2;i++){this.hv[i]+=((this.want[i]-this.head[i])*46-this.hv[i]*9.5)*h;this.head[i]+=this.hv[i]*h}
   this.rv+=((this.wantRoll-this.roll)*38-this.rv*8.5)*h;this.roll+=this.rv*h;
   this.nv+=(-this.nudge*90-this.nv*13)*h;this.nudge+=this.nv*h;
   const pull=-this.hv[0]*.34-this.rv*3.2;this.hairV+=((pull-this.hair)*30-this.hairV*4.2)*h;this.hair+=this.hairV*h}
  this.hair=Math.max(-1,Math.min(1,this.hair));
  const e=(a,b,s)=>a+(b-a)*(1-Math.exp(-dt/s));
  this.gz=[e(this.gz[0],this.wantGz[0],.035),e(this.gz[1],this.wantGz[1],.035)]; // eyes jump, heads swing
  this.brow=e(this.brow,this.wantBrow,.11);this.wantBrow=e(this.wantBrow,.12,1.4);this.smile=e(this.smile,this.wantSmile,.22);this.eyes=e(this.eyes,this.wantEyes,.09);
  if(t>this.blinkAt+.26)this.blinkAt=t+(Math.random()<.16?.1:R(1.8,5));
  const b=(t-this.blinkAt)/.26;this.lid=b<0||b>1?0:b<.32?Math.sin(b/.32*1.5708):b<.44?1:Math.cos((b-.44)/.56*1.5708);
  if(age<1.9)this.lid=Math.max(this.lid,age<.9?1:age<1.25?1-(age-.9)/.35*.7:age<1.45?.3+(age-1.25)/.2*.45:Math.max(0,.75*(1-(age-1.45)/.45))); // the eyes open, droop once, then stay open
 }
 draw(t){const gl=this.gl,u=this.u,f=(n,v)=>gl.uniform1f(u[n],v);
  f('open',this.m[0]);f('wide',this.m[1]);f('rnd',this.m[2]);f('teeth',this.m[3]);f('smile',this.smile*(1-.7*this.m[2]));f('blink',this.lid||0);f('brow',this.brow);f('t',t);
  f('hair',this.hair);f('breath',Math.sin(t*1.45));f('roll',this.roll);f('nudge',this.nudge);f('eyes',this.eyes);gl.uniform2f(u.head,this.head[0],this.head[1]);gl.uniform2f(u.gaze,this.gz[0]+Math.sin(t*3.1)*.25,this.gz[1]);
  gl.viewport(0,0,this.canvas.width,this.canvas.height);gl.clearColor(0,0,0,0);gl.clear(gl.COLOR_BUFFER_BIT);gl.drawArrays(gl.TRIANGLES,0,3);return this.canvas}
}
