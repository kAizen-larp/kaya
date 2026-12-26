// Kaya's face: one drawing, bent live on the graphics card like a solid head. It never changes to
// another drawing, so her eyes, forehead and jaw keep their proportions however she moves.
// All positions are in the drawing's own pixels, 512 by 640, y down.
const FRAG=`#version 300 es
precision highp float;
uniform sampler2D face,closed,shape;
uniform float open,wide,rnd,teeth,smile,blink,brow,t,breath,roll,nudge,eyes,blush,sad,hairY,tuck,spark;
uniform float hairL[5],hairR[5];   // sideways swing of the hair at five heights
uniform vec2 head,gaze;            // head: yaw, pitch
uniform float seam[8];
in vec2 uv;out vec4 col;
const vec2 SZ=vec2(512.,640.);
float ss(float a,float b,float x){return smoothstep(a,b,x);}
float g2(vec2 p,vec2 c,vec2 s){vec2 d=(p-c)/s;return exp(-dot(d,d));}
float seamY(float x){float f=clamp((x-199.)/82.,0.,1.)*7.;int i=int(min(f,6.));float k=f-float(i);k=k*k*(3.-2.*k);return mix(seam[i],seam[i+1],k);}
float lidY(float x,vec2 a,vec2 b,float rise,float drop){float u=clamp((x-a.x)/(b.x-a.x),0.,1.);float m=1.-pow(abs(2.*u-1.),2.2);return mix(a.y,b.y,u)+mix(-rise,drop,blink)*m;}
// Where a point of the drawing lands once her head has turned. Depth makes it a solid head:
// near parts travel far, the outline hardly moves, and everything foreshortens together.
const vec3 PV=vec3(258.,498.,58.);
vec2 posed(vec2 q){
 float hw=1.-.8*ss(455.,640.,q.y),z=texture(shape,q/SZ).r*255.;
 vec3 v=vec3(q,z)-PV;float cy=cos(head.x*.16*hw),sy=sin(head.x*.16*hw),cp=cos(head.y*.125*hw),sp=sin(head.y*.125*hw),cr=cos(roll*hw),sr=sin(roll*hw);
 v=vec3(v.x*cy+v.z*sy,v.y,-v.x*sy+v.z*cy);v=vec3(v.x,v.y*cp+v.z*sp,-v.y*sp+v.z*cp);
 v.xy=vec2(v.x*cr-v.y*sr,v.x*sr+v.y*cr);v.y+=nudge*hw;
 return PV.xy+v.xy*(1500./(1500.-v.z));}
float chain(float y,float h[5]){float f=clamp((y-230.)/390.,0.,.9999)*4.;int i=int(f);float k=f-float(i);k=k*k*(3.-2.*k);return mix(h[i],h[i+1],k);}
void main(){
 vec2 p=vec2(uv.x,1.-uv.y)*SZ,q=p;
 for(int i=0;i<6;i++)q=p-(posed(q)-q); // work back from the screen to the drawing
 // Loose hair swings on its own.
 vec2 sh=texture(shape,clamp(q,vec2(1.),SZ-1.)/SZ).rg;float hm=sh.g;
 float sw=q.x<250.?chain(q.y,hairL)-tuck*15.*exp(-pow((q.y-330.)/85.,2.)):chain(q.y,hairR);
 q.x-=hm*(sw+1.3*sin(t*1.15+q.y*.017+q.x*.01)+.7*sin(t*2.3-q.y*.031));q.y-=hm*hairY*ss(250.,560.,q.y);
 q.y-=breath*2.4*ss(492.,600.,q.y);
 // Sad brows lift at their inner ends and sink at the outer ones.
 q.y+=sad*(8.*g2(q,vec2(166.,254.),vec2(20.,18.))-4.*g2(q,vec2(118.,258.),vec2(18.,16.))+9.*g2(q,vec2(240.,238.),vec2(24.,20.))-4.*g2(q,vec2(322.,226.),vec2(24.,18.)));
 q.y+=brow*(7.5*g2(q,vec2(140.,254.),vec2(46.,17.))+7.*g2(q,vec2(284.,230.),vec2(62.,18.)));
 vec2 eL=(q-vec2(165.,302.))/vec2(25.,18.),eR=(q-vec2(292.,280.))/vec2(28.,19.);
 // Surprise opens the eyes a little, a smile narrows them.
 vec2 cL=vec2(162.,302.),cR=vec2(292.,281.);
 q-=(q-cL)*eyes*.075*g2(q,cL,vec2(34.,26.))+(q-cR)*eyes*.075*g2(q,cR,vec2(42.,28.));
 vec2 qe=q-gaze*(ss(1.,.42,length(eL))+ss(1.,.42,length(eR)));
 // Mouth. First its outline: corners lift for a smile, spread for "ee", gather for "oo".
 float mid=237.,L0=seamY(q.x),near=exp(-pow((q.y-L0)/19.,2.));
 float s=(q.x-mid)/41.;
 qe.y+=smile*8.5*min(s*s,1.6)*exp(-pow((abs(s)-1.)/.75,2.))*exp(-pow((q.y-L0)/20.,2.))*ss(10.,30.,q.x-(148.+(q.y-384.)*.77)); // never as far as the edge of her cheek
 float W=1.+.17*max(smile-.3,0.)+.24*wide-.27*rnd-.05*open;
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
 if(spark>.01){ // happy light in her eyes: a small star on the shine, a dot across from it
  for(int i=0;i<2;i++){vec2 d=qe-(i==0?vec2(157.5,297.5):vec2(283.5,276.));float k=i==0?.8:1.35,tw=.85+.15*sin(t*7.+float(i)*2.);
   float st=exp(-abs(d.x)/(1.+4.2*spark*k*tw))*exp(-abs(d.y)*1.15)+exp(-abs(d.y)/(1.+4.2*spark*k*tw))*exp(-abs(d.x)*1.15);
   vec2 e=qe-(i==0?vec2(171.,308.):vec2(300.,288.));st=st*1.25+.9*exp(-dot(e,e)/3.4);c=mix(c,vec3(1.,.97,.9),clamp(st*spark,0.,1.));}}
 if(blush>.01){ // warm cheeks and nose, with the little slanted strokes anime uses
  float ck=g2(qe,vec2(152.,346.),vec2(40.,25.))+g2(qe,vec2(318.,326.),vec2(52.,28.))+0.7*g2(qe,vec2(212.,338.),vec2(46.,16.));
  float st=ss(.62,.95,sin((qe.x+qe.y*.62)*.62))*(g2(qe,vec2(154.,345.),vec2(22.,9.))+g2(qe,vec2(318.,325.),vec2(30.,10.)));
  float skin=ss(.02,.16,c.r-c.b);
  c=mix(c,vec3(.97,.34,.38),clamp(ck*1.15,0.,1.)*.7*blush*skin);c=mix(c,vec3(.74,.16,.2),clamp(st,0.,1.)*.7*blush*skin);}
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
 vec2 px=vec2(5.,0.);float gx=(texture(shape,(q+px)/SZ).r-texture(shape,(q-px)/SZ).r)*25.5,gy=(texture(shape,(q+px.yx)/SZ).r-texture(shape,(q-px.yx)/SZ).r)*25.5;
 c*=1.+clamp(gx*head.x*.10+gy*head.y*.08,-.13,.13)*(1.-hm);
 float al=base.a;col=vec4(c*al,al);}`;
const VERT=`#version 300 es
in vec2 p;out vec2 uv;void main(){uv=p*.5+.5;gl_Position=vec4(p,0.,1.);}`;
const SEAM=[421,421,421.8,420.2,418.9,418,417.1,415.5];

const ease01=x=>x<0?0:x>1?1:x*x*(3-2*x);
class Face{
 constructor(dir){
  this.canvas=document.createElement('canvas');this.canvas.width=1024;this.canvas.height=1280;
  const gl=this.gl=this.canvas.getContext('webgl2',{premultipliedAlpha:true,alpha:true,antialias:false});this.ok=false;if(!gl)return;
  const sh=(k,s)=>{const o=gl.createShader(k);gl.shaderSource(o,s);gl.compileShader(o);if(!gl.getShaderParameter(o,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(o));return o};
  const link=(v,f)=>{const pr=gl.createProgram();gl.attachShader(pr,sh(gl.VERTEX_SHADER,v));gl.attachShader(pr,sh(gl.FRAGMENT_SHADER,f));gl.linkProgram(pr);return pr};
  const names=pr=>{const u={};for(let i=0;i<gl.getProgramParameter(pr,gl.ACTIVE_UNIFORMS);i++){const n=gl.getActiveUniform(pr,i).name;u[n.replace('[0]','')]=gl.getUniformLocation(pr,n)}return u};
  const fill=(pr,n,b,size)=>{const l=gl.getAttribLocation(pr,n);gl.bindBuffer(gl.ARRAY_BUFFER,gl.createBuffer());gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(b),gl.STATIC_DRAW);gl.enableVertexAttribArray(l);gl.vertexAttribPointer(l,size,gl.FLOAT,false,0,0)};
  const pr=this.pr=link(VERT,FRAG);this.u=names(pr);this.quad=gl.createVertexArray();gl.bindVertexArray(this.quad);fill(pr,'p',[-1,-1,3,-1,-1,3],2);gl.useProgram(pr);
  gl.uniform1fv(this.u.seam,SEAM);let left=3;
  ['face','closed','shape'].forEach((n,i)=>{const im=new Image();im.onload=()=>{gl.activeTexture(gl.TEXTURE0+i);gl.bindTexture(gl.TEXTURE_2D,gl.createTexture());
    gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL,false);gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,im);
    for(const [k,v] of [[gl.TEXTURE_MIN_FILTER,gl.LINEAR],[gl.TEXTURE_MAG_FILTER,gl.LINEAR],[gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE],[gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE]])gl.texParameteri(gl.TEXTURE_2D,k,v);
    if(this.u[n]){gl.useProgram(pr);gl.uniform1i(this.u[n],i)}if(!--left)this.ok=true};im.src=dir+n+(n==='shape'?'.png':'.webp')});
  this.hand=new Image();this.hand.src=dir+'hand.webp';
  // Everything below is how she behaves.
  this.m=[0,0,0,0];this.head=[0,0];this.hv=[0,0];this.want=[0,0];this.roll=0;this.rv=0;this.wantRoll=0;this.gz=[0,0];this.wantGz=[0,0];
  this.L=[0,0,0,0,0];this.Lv=[0,0,0,0,0];this.Rr=[0,0,0,0,0];this.Rv=[0,0,0,0,0];this.hY=0;this.hYv=0;this.wind=0;this.tuck=0;this.reach=0;this.goal=[0,0];this.goalRoll=0;this.brow=0;this.wantBrow=0;this.smile=.3;this.wantSmile=.3;this.nudge=0;this.nv=0;this.eyes=0;this.wantEyes=0;this.blush=0;this.sad=0;this.spark=0;this.droop=0;this.actAt=0;this.voiceAt=0;this.born=null;this.lid=1;this.task=null;this.act='';
  this.next=1;this.blinkAt=1.6;this.beat=0;this.last=null;this.prevOpen=0;this.phrase=false;this.quietAt=0;
 }
 // mouth: [open, wide, round, teeth]; hearing: how loudly you are talking, 0 to 1
 // act: a feeling, or ''. task: what the list says she is doing. mouth[4]: how lively her voice is, -1 to 1
 step(t,mouth,hearing,act,task){
  const R=(a,b)=>a+Math.random()*(b-a),dt=Math.min(.05,this.last===null?.016:t-this.last);this.last=t;if(dt<=0)return;
  if(this.born===null){this.born=t;this.head=[-.2,1.1];this.roll=-.03;this.want=[-.1,.7];this.next=t+1.25;this.blinkAt=t+2.6} // she is asleep, chin down
  const age=t-this.born,tone=mouth[4]||0;
  if(hearing>.12||mouth[0]>.08||this.voiceAt===0)this.voiceAt=t;
  const hour=new Date().getHours();if(!act&&t-this.voiceAt>(hour<5?35:75))act='sleepy'; // nobody has talked for a while
  const o=mouth[0],talking=o>.08||mouth[3]>.2;if(talking)this.quietAt=t;const speaking=t-this.quietAt<.45&&this.quietAt>0;
  if(speaking&&!this.phrase){ // a new sentence brings a new pose
   this.want=[R(-.5,.5),R(-.1,.13)];this.wantRoll=R(-.025,.025);this.wantBrow=R(.1,.7);this.wantSmile=R(.15,.55);this.wantGz=[0,0];this.next=t+R(2.4,4.2);if(Math.random()<.4)this.blinkAt=Math.min(this.blinkAt,t+.05)}
  this.phrase=speaking;
  if(speaking){ // stressed syllables land as small nods and lifted brows
   if(o-this.prevOpen>.16&&o>.45&&t-this.beat>R(.32,.7)){this.beat=t;this.hv[1]+=R(.35,.8);this.nv+=R(2,6);if(Math.random()<.35)this.wantBrow=R(.4,1)}
   if(t>this.next){this.want=[R(-.6,.6),R(-.11,.14)];this.wantRoll=R(-.028,.028);this.wantBrow=R(0,.5);this.wantSmile=R(.1,.5);this.next=t+R(2.2,4.4);
    this.wantGz=Math.random()<.25?[R(-4,4),R(-2,1)]:[0,0]}
  }else if(hearing>.12){ // you are talking: eyes on you, head tilted, the odd nod
   if(t>this.next){this.want=[R(-.25,.25),R(0,.14)];this.wantRoll=(Math.random()<.5?-1:1)*R(.025,.05);this.wantBrow=R(.15,.55);this.wantSmile=R(.2,.45);this.wantGz=[0,0];this.next=t+R(1.6,3.2);
    if(Math.random()<.6)this.hv[1]+=.9}
  }else if(task!==this.task&&this.task!==null&&age>3){ // something changed on her list: she checks it
   this.want=[-.6,.15];this.wantRoll=-.015;this.wantGz=[-4.6,1.8];this.wantBrow=.35;this.next=t+1.3;this.blinkAt=t
  }else if(t>this.next){ // quiet: mostly watching you, sometimes a glance away
   const away=Math.random()<.34,x=away?R(-1,1):R(-.22,.22);this.want=[x*.7,away?R(-.14,.18):R(-.07,.08)];this.wantRoll=R(-.022,.022);
   this.wantGz=away?[x*4.6,R(-2,1.6)]:[0,0];this.wantBrow=R(0,.25);this.wantSmile=R(.2,.45);this.next=t+(away?R(.8,1.7):R(1.8,4.4));if(away)this.blinkAt=Math.min(this.blinkAt,t+.02);}
  this.prevOpen=o;this.task=task;
  const fresh=act!==this.act;this.act=act;if(fresh)this.actAt=t;const since=t-this.actAt;
  let wantBlush=0,wantSad=0,wantDroop=0;this.wantEyes=0;
  if(speaking&&!act){ // the tone of her voice colors everything: lively lifts her, soft settles her
   this.wantBrow=Math.max(this.wantBrow,tone*.8);this.wantSmile=Math.max(this.wantSmile,.25+tone*.5);this.wantEyes=tone>0?tone*.35:tone*.3;if(tone>.45)this.nv+=Math.sin(t*7)*dt*70}
  if(act==='bye'){this.wantSmile=1;this.wantRoll=.045;this.want=[0,.1];this.wantGz=[0,0];this.wantEyes=-.35}
  else if(act==='happy'){this.wantSmile=1;this.wantEyes=-.4;if(fresh){this.nv+=14;this.wantRoll=.035}}
  else if(act==='blush'){wantBlush=1;this.wantSmile=.9;this.wantBrow=.4;this.wantEyes=-.5;const peek=since>2.9&&since<4.6;this.wantRoll=peek?.01:.03;this.want=peek?[-.1,.3]:[-1,.85]; // turns her face away, shy
  
   this.wantGz=since<2.7?[-3,2.4]:since<4.4?[0,0]:[-2.4,2];this.next=t+.4;   // looks away, peeks at you, looks away again
   if(fresh)this.reach=.001}                                               // and tucks her hair behind her ear
  else if(act==='laugh'){ // eyes squeezed shut, shoulders going, hair bouncing along
   const go=Math.exp(-since*.55);wantDroop=since<2.3?1:0;this.wantSmile=1;this.wantBrow=.7;wantBlush=.3;
   this.want=[.2,-.4+.2*Math.sin(since*3)];this.wantRoll=.035*Math.sin(since*2.1);this.nv+=Math.sin(since*19)*dt*560*go;this.wind+=Math.sin(since*9.5)*dt*30*go;
   if(!talking&&since<2.6)mouth=[.36+.1*Math.sin(since*19)*go,.85,0,0,0];this.next=t+.4}
  else if(act==='sleepy'){ // dozing: lids and head sink, then she catches herself
   const c=(since%6.4)/6.4,sink=c<.78?ease01(c/.78):Math.max(0,1-(c-.78)/.05);wantDroop=.6+.42*sink;
   this.want=[-.15,.2+1.35*sink];this.wantRoll=-.01-.05*sink;this.wantGz=[0,1.5];this.wantBrow=c>.8&&c<.92?.9:-.15;this.wantSmile=.12;this.next=t+.4}
  else if(act==='excited'){ // a quick breath in, then beaming: chin up, bright eyes, happy little tilts from side to side
   const go=since<.32?0:Math.exp(-(since-.32)*.33);this.wantSmile=since<.32?.5:1;this.wantBrow=since<.32?1.25:.75+.25*Math.sin(since*6)*go;this.wantEyes=.12;wantBlush=.32;
   this.want=since<.32?[0,.35]:[.55*Math.sin((since-.32)*4.1)*go,-.6+.2*Math.sin(since*8.2)*go];this.wantRoll=since<.32?0:.042*Math.sin((since-.32)*4.1)*go;this.wantGz=[0,0];
   this.nv+=Math.sin(since*8.2)*dt*230*go;this.wind+=Math.cos((since-.32)*4.1)*dt*26*go;
   if(!talking)mouth=since<.32?[.12,0,.3,0,0]:since<3.4?[.34+.05*Math.sin(since*8.2)*go,.8,0,0,0]:[0,0,0,0,0];this.next=t+.4}
  else if(act==='sad'){wantSad=1;this.wantSmile=-.75;this.want=[-.2,.75];this.wantRoll=-.035;this.wantGz=since<2.5?[-1,3]:[0,0];wantDroop=.2;this.next=t+.4}
  else if(act==='pout'){this.wantBrow=-1;this.wantSmile=-.6;this.want=[.85,-.15];this.wantRoll=-.03;this.wantGz=since<1.6?[4.5,0]:[-3.5,0];wantDroop=.16;wantBlush=.25;if(fresh)this.wind-=8;this.next=t+.4}
  else if(act==='surprised'){this.wantEyes=1;this.wantBrow=1.1;this.wantSmile=.1;if(fresh){this.hv[1]-=3;this.blinkAt=t+1.2}}
  else if(act==='thinking'){this.wantGz=[3.6,-2.6];this.want=[.5,-.3];this.wantRoll=.03;this.wantBrow=.6;this.wantSmile=.1}
  // Springs, in small steps so a slow frame cannot fling her head.
  const k=1-Math.exp(-dt/.026);for(let i=0;i<4;i++)this.m[i]+=(mouth[i]-this.m[i])*k;
  const lively=act==='laugh'||act==='sleepy'||act==='excited',shy=act==='blush',st=lively?30:shy?17:11,dp=lively?9.6:shy?8.2:6.6,ez=1-Math.exp(-dt/(lively?.16:shy?.24:.34)); // everyday moves are slow and never overshoot
  for(let i=0;i<2;i++)this.goal[i]+=(this.want[i]-this.goal[i])*ez;this.goalRoll+=(this.wantRoll-this.goalRoll)*ez; // poses ease in
  for(let n=0;n<4;n++){const h=dt/4;
   for(let i=0;i<2;i++){this.hv[i]+=((this.goal[i]-this.head[i])*st-this.hv[i]*dp)*h;this.head[i]+=this.hv[i]*h}
   this.rv+=((this.goalRoll-this.roll)*st-this.rv*dp)*h;this.roll+=this.rv*h;
   this.nv+=(-this.nudge*80-this.nv*13)*h;this.nudge+=this.nv*h;
   // Each lock is a chain: the top rides on her head, every link follows the one above, the ends rest on her shoulders.
   for(const [x,v,s] of [[this.L,this.Lv,-1],[this.Rr,this.Rv,1]]){
    const at=y=>{const w=1-.8*ease01((y-455)/185);return(-this.roll*(y-498)+this.head[0]*(y<470?9:5))*w};
    x[0]=at(230)+0;
    for(let i=1;i<5;i++){v[i]+=((x[i-1]-x[i])*[0,150,95,62,40][i]-x[i]*[0,0,5,16,34][i]-v[i]*[0,9,6.4,5,4.6][i]+this.wind*[0,5,12,20,24][i])*h;x[i]+=v[i]*h}
    x.out=x.map((q,i)=>{if(!i)return 0;const d=q-at(230+i*97.5);return d*s>0?s*6*Math.tanh(d*s/6):Math.max(-24,Math.min(24,d))})} // away from her face only a little, or it drags her jaw along
   this.hYv+=((-this.nv*.05-this.hY)*70-this.hYv*7)*h;this.hY+=this.hYv*h;
   this.wind*=Math.exp(-h/.22)}
  const e=(a,b,s)=>a+(b-a)*(1-Math.exp(-dt/s));
  this.gz=[e(this.gz[0],this.wantGz[0],.035),e(this.gz[1],this.wantGz[1],.035)]; // eyes jump, heads swing
  this.brow=e(this.brow,this.wantBrow,.11);this.wantBrow=e(this.wantBrow,.12,1.4);this.smile=e(this.smile,this.wantSmile,.22);this.eyes=e(this.eyes,this.wantEyes,.09);
  this.blush=e(this.blush,wantBlush,wantBlush>this.blush?.4:1.8);this.sad=e(this.sad,wantSad,.3);this.spark=e(this.spark,act==='excited'?1:act==='happy'?.45:0,.18);this.droop=e(this.droop,wantDroop,wantDroop>this.droop?.35:.1);
  if(t>this.blinkAt+.26)this.blinkAt=t+(Math.random()<.16?.1:R(1.8,5));
  const b=(t-this.blinkAt)/.26;this.lid=b<0||b>1?0:b<.32?Math.sin(b/.32*1.5708):b<.44?1:Math.cos((b-.44)/.56*1.5708);
  // The hand: up from below, along the hair, away again.
  if(this.reach>0){this.reach+=dt/2.9;if(this.reach>=1)this.reach=0}
  const rc=this.reach;this.tuck=e(this.tuck,rc>.34||(act==='blush'&&since>1)?1:0,rc>.3?.18:.9);
  this.lid=Math.min(1,Math.max(this.lid,this.droop));
  if(age<1.9)this.lid=Math.max(this.lid,age<.9?1:age<1.25?1-(age-.9)/.35*.7:age<1.45?.3+(age-1.25)/.2*.45:Math.max(0,.75*(1-(age-1.45)/.45))); // the eyes open, droop once, then stay open
 }
 draw(t){const gl=this.gl,u=this.u,f=(n,v)=>gl.uniform1f(u[n],v);
  f('open',this.m[0]);f('wide',this.m[1]);f('rnd',this.m[2]);f('teeth',this.m[3]);f('smile',this.smile*(1-.7*this.m[2]));f('blink',this.lid||0);f('brow',this.brow);f('t',t);
  gl.uniform1fv(u.hairL,this.L.out||this.L);gl.uniform1fv(u.hairR,this.Rr.out||this.Rr);f('hairY',Math.max(-9,Math.min(9,this.hY)));f('tuck',this.tuck);f('breath',Math.sin(t*1.45));f('roll',this.roll);f('nudge',this.nudge);f('eyes',this.eyes);f('blush',this.blush);f('sad',this.sad);f('spark',this.spark);gl.uniform2f(u.head,this.head[0],this.head[1]);gl.uniform2f(u.gaze,this.gz[0]+Math.sin(t*3.1)*.25,this.gz[1]);
  gl.viewport(0,0,this.canvas.width,this.canvas.height);gl.clearColor(0,0,0,0);gl.clear(gl.COLOR_BUFFER_BIT);gl.drawArrays(gl.TRIANGLES,0,3);return this.canvas}
 // Her hand, over the finished picture. x, y, W, H: where the picture was drawn.
 drawHand(g,x,y,W,H){const r=this.reach,im=this.hand;if(!r||!im.naturalWidth)return;
  const S=ease01,up=S(r/.3),slide=S((r-.32)/.3),down=S((r-.66)/.34),k=W/512;
  const hx=-120*(1-up)+(4+16*slide)-135*down+this.head[0]*9+this.roll*150,hy=250*(1-up)+(-22+58*slide)+270*down+this.nudge*.6,a=-.22*(1-up)+.02-.13*slide-.2*down;
  g.save();g.globalAlpha*=Math.min(1,r/.06)*Math.min(1,(1-r)/.08);g.translate(x+(60+hx)*k,y+(470+hy)*k);g.rotate(a);g.imageSmoothingQuality='high';
  g.drawImage(im,-60*k,-230*k,im.naturalWidth/2*k,im.naturalHeight/2*k);g.restore()}
}
