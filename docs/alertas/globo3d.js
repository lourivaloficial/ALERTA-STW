/* Globo 3D do Radar STW: WebGL puro, sem biblioteca.
   A arte do jogo (img/globo/globo2k.webp, 2048 px) vira a textura de uma esfera de verdade que flutua sobre o fundo da
   pagina, sem caixa e sem borda. O shader acha o ponto da esfera em cada pixel, gira e busca a cor na arte.
   - zoom suave na caveira selecionada (a esfera gira ate a caveira ficar no centro e aproxima)
   - arrastar mexe o globo, com inercia, e ele volta devagar; do outro lado do planeta fica a logo
   Sem WebGL, a mesma esfera aparece parada (canvas 2D) e as caveiras clicam igual. */
(function (global) {
  "use strict";
  var T = 2048;                         // tamanho da arte (quadrada)
  var CX = 1034.2, CY = 1205.5, R = 1037.9;   // esfera do jogo dentro da arte (medida na arte)
  var F = 0.84;                         // a esfera ocupa 84% da largura do canvas: sobra margem para brilho, balanco e flutuacao
  var K = 2 * R / F;                    // largura da CAIXA do globo, em pixels da arte
  var CS = 1.3;                         // o canvas e 1,3x maior que a caixa (sobra espaco em volta: nada de borda reta)
  var GANHO = 2.6;                      // sensibilidade do arrasto: 1 = superficie acompanha o dedo; maior = gira mais por arrasto
  var PMX = 1000, PMY = 1040;           // centro do mapa do Salve o Mundo na arte (px)
  var WA = 0.7, WB = 1.5;               // do centro (mapa ampliado) ate a borda, a arte vai se fundindo sem emenda na esfera original
  var MG = 1.25;                        // o mapa aparece 1,25x maior na esfera e fica no meio
  var ZOOM_SEL = 2.1;                   // aproximacao ao selecionar um mapa
  var LOGO_LARGURA = 1.45;               // largura da textura da logo, em raios da esfera
  var VERT = "attribute vec2 a;varying vec2 v;void main(){v=a*.5+.5;v.y=1.-v.y;gl_Position=vec4(a,0.,1.);}";
  var FRAG = [
    "precision highp float;varying vec2 v;uniform sampler2D t;uniform sampler2D g;uniform mat3 A;uniform vec2 L;uniform vec2 O;",
    "uniform float k;uniform float P;uniform float Z;uniform float LG;uniform float QN;uniform float QC;uniform float QS;uniform float CT;",
    "const float WA=" + WA.toFixed(2) + ",WB=" + WB.toFixed(2) + ";const vec2 PM=vec2(" + PMX.toFixed(1) + "," + PMY.toFixed(1) + ");const float MG=" + MG.toFixed(3) + ";const float S=" + T.toFixed(1) + ";const vec2 C=vec2(" + CX.toFixed(2) + "," + CY.toFixed(2) + ");const float R=" + R.toFixed(2) + ";const float F=" + F.toFixed(3) + ";const float LW=" + LOGO_LARGURA.toFixed(3) + ";const float CS=" + CS.toFixed(2) + ";",
    // mapeamento equidistante: a distancia ao centro do mapa na arte e proporcional ao ANGULO (nao ao seno), entao perto da borda a arte nao estica em riscos
    "vec2 artXY(vec3 s){float sn=length(s.xy);float th=acos(clamp(s.z,-1.,1.));vec2 d=sn<.001?vec2(0.):s.xy/sn;float w=smoothstep(WA,WB,th);vec2 A=mix(PM,C,w);float B=mix(R/MG*th,R*sin(th),w);return vec2(A.x+B*d.x,A.y-B*d.y);}",
    "vec3 amostra(vec2 q){vec2 u=q/S;u=abs(mod(u+1.,2.)-1.);return texture2D(t,u).rgb;}",
    "float lumA(vec3 s){vec3 c=amostra(vec2(C.x+R*s.x,C.y-R*s.y));return dot(c,vec3(.30,.59,.11));}",
    // ruido 3D com derivada (relevo sem emenda e sem polo: tudo calculado na propria esfera)
    "float hs(vec3 p){p=fract(p*.3183099+.1);p*=17.;return fract(p.x*p.y*p.z*(p.x+p.y+p.z));}",
    "vec4 nz(vec3 x){vec3 i=floor(x),f=fract(x);vec3 u=f*f*f*(f*(f*6.-15.)+10.);vec3 du=30.*f*f*(f*(f-2.)+1.);",
    " float a=hs(i),b=hs(i+vec3(1.,0.,0.)),c=hs(i+vec3(0.,1.,0.)),d=hs(i+vec3(1.,1.,0.)),e=hs(i+vec3(0.,0.,1.)),f1=hs(i+vec3(1.,0.,1.)),g1=hs(i+vec3(0.,1.,1.)),h=hs(i+vec3(1.,1.,1.));",
    " float k1=b-a,k2=c-a,k3=e-a,k4=a-b-c+d,k5=a-c-e+g1,k6=a-b-e+f1,k7=-a+b+c-d+e-f1-g1+h;",
    " return vec4(a+k1*u.x+k2*u.y+k3*u.z+k4*u.x*u.y+k5*u.y*u.z+k6*u.z*u.x+k7*u.x*u.y*u.z,du*vec3(k1+k4*u.y+k6*u.z+k7*u.y*u.z,k2+k5*u.z+k4*u.x+k7*u.z*u.x,k3+k6*u.x+k5*u.y+k7*u.x*u.y));}",
    "vec4 terra(vec3 p){float a=.5,q=1.;vec4 r=vec4(0.);for(int i=0;i<4;i++){if(float(i)>=QN)break;vec4 w=nz(p*q);r.x+=a*w.x;r.yzw+=a*q*w.yzw;a*=.5;q*=2.03;p+=vec3(1.7,9.2,3.3);}float n=1.-2.*a;return r/n;}",
    "vec4 nuvemd(vec3 p){float a=.5,q=1.;vec4 r=vec4(0.);for(int i=0;i<4;i++){if(float(i)>=QC+1.)break;vec4 w=nz(p*q);r.x+=a*w.x;r.yzw+=a*q*w.yzw;a*=.5;q*=2.05;p+=vec3(3.1,1.7,5.3);}float n=1.-2.*a;return r/n;}",
    "float nuvem(vec3 p){float a=.5,q=1.,r=0.;for(int i=0;i<3;i++){if(float(i)>=QC)break;r+=a*nz(p*q).x;a*=.5;q*=2.1;p+=vec3(3.1,1.7,5.3);}return r/(1.-2.*a);}",
    "void main(){",
    " vec2 vb=(v-.5)*CS+.5;vec2 d=(vb-.5-O)/(F*Z)*2.;float r=length(d);float r2=r*r;",
    " float aa=1.5/(P*F*Z*.5);float lado=clamp((1.-r)/aa+.5,0.,1.);",
    " float zr=clamp(Z-1.,0.,1.);float e0=mix(.72,.5,zr),e1=mix(.6,.34,zr);float ft=clamp((length(vb-.5)-e0)/(e1-e0),0.,1.);float fade=ft*ft*(3.-2.*ft);",
    " vec3 n=vec3(d.x,-d.y,sqrt(max(0.,1.-r2)));vec3 s=A*n;",
    // as leituras de textura ficam fora de "if" (derivadas do mipmap ficam corretas)
    " vec3 fr=amostra(artXY(s));",
    " vec3 gA=vec3(0.);",                                   // a frente e a arte do jogo, sem relevo inventado (fica nitida)
    " vec2 uv=vec2(.5-s.x/LW,.5-s.y/LW);vec4 lg=texture2D(g,uv);float sh0=texture2D(g,uv+vec2(-.014,.014)).a;float hl0=texture2D(g,uv+vec2(.012,-.012)).a;",
    " float wf=1.-smoothstep(.95,1.5,acos(clamp(s.z,-1.,1.)));vec3 c=fr;float mar=0.;",
    // verso: planeta proprio (mar liso e brilhante, terra com montanhas), no mesmo roxo da arte
    " if(wf<.999){",
    "  vec3 ps=s*1.6+vec3(4.3,1.1,7.7);if(QS>.5)ps+=.6*(vec3(nz(ps*.9).x,nz(ps*.9+vec3(5.,2.,8.)).x,nz(ps*.9+vec3(9.,6.,1.)).x)-.5);vec4 tr=terra(ps);float h=tr.x;",
    "  float terraf=smoothstep(.47,.53,h);mar=1.-terraf;",
    "  vec3 fundo=mix(vec3(.14,.07,.62),vec3(.30,.20,.90),smoothstep(.22,.5,h));",
    "  vec3 solo=mix(vec3(.50,.30,.86),vec3(.80,.66,1.),smoothstep(.52,.80,h));solo=mix(solo,vec3(.30,.20,.70),smoothstep(.62,.8,tr.y*tr.y+tr.z*tr.z)*.0);",
    "  vec3 bk=mix(fundo,solo,terraf);",
    "  vec3 gb=tr.yzw*1.6*terraf*.10;",
    "  c=mix(bk,fr,wf);gA=gb*(1.-wf);",
    " }",
    // luz de um lado so: relevo desvia a normal; o lado de tras fica escuro
    " vec3 gt=gA*A;gt-=n*dot(gt,n);vec3 nn=normalize(n-gt);",
    " vec3 l=normalize(vec3(.62,.50,.60));float lit=dot(nn,l);float lit0=dot(n,l);",
    " float dia=smoothstep(-.30,.65,lit);",
    " float al=0.;",
    " if(r<1.002){",
    "  float fq0=clamp((s.z+.15)/-.35,0.,1.);float fz=fq0*fq0*(3.-2.*fq0)*LG;",
    "  if(fz>0.){",
    "   float la=lg.a*fz;",
    "   c*=1.-.32*sh0*fz*(1.-la);",
    "   c=mix(c,lg.rgb*1.04,la*.97);",
    "  }",
    "  c*=mix(vec3(1.),mix(vec3(.26,.17,.52),vec3(1.14,1.12,1.16),dia),mix(1.,.10,wf));",
    "  vec3 hv=normalize(l+vec3(0.,0.,1.));c+=vec3(1.,.95,.9)*pow(max(dot(nn,hv),0.),36.)*.42*mar*(1.-wf)*dia;",
    // nuvens: camada propria, mais alta que o chao (casca de raio 1,035): giram com o planeta mas tambem derivam sozinhas, e na borda aparecem deslocadas
    "  if(QC>.5){",
    "   float zc=sqrt(max(0.,1.071-r2));vec3 ncl=vec3(d.x,-d.y,zc)/1.035;vec3 sc=A*ncl;",
    "   float an=CT*.03;float ca=cos(an),sa=sin(an);sc=vec3(ca*sc.x+sa*sc.z,sc.y,-sa*sc.x+ca*sc.z);",
    "   vec3 pc=sc*vec3(2.3,3.0,2.3)+vec3(0.,CT*.008,0.);",
    "   if(QS>.5){vec3 wv=vec3(nz(pc*.7).x,nz(pc*.7+vec3(7.,3.,1.)).x,nz(pc*.7+vec3(2.,9.,5.)).x)-.5;pc+=wv*.9;}",
    "   vec4 cf=nuvemd(pc);float cd=smoothstep(.54,.72,cf.x)*(1.-.9*smoothstep(.5,.85,s.z));",
    // volume: a normal da nuvem e inclinada pelo gradiente do ruido; luz de um lado, miolo claro e base lilas
    "   vec3 gcl=cf.yzw*A;gcl-=ncl*dot(gcl,ncl);vec3 nc=normalize(ncl-gcl*.55);",
    "   float clit=dot(nc,l);float topo=smoothstep(.50,.85,cf.x);",
    "   vec3 cc=mix(vec3(.45,.38,.90),vec3(1.,.99,1.),clamp(smoothstep(-.35,.70,clit)*.85+topo*.35,0.,1.));",
    "   cc*=mix(.62,1.,smoothstep(-.5,.35,dot(ncl,l)));",
    "   c=mix(c,cc,cd*.80*smoothstep(.0,.2,zc));",
    "  }",
    // atmosfera: bordinha que brilha mais do lado da luz
    "  float fq=pow(1.-n.z,3.);c+=vec3(.42,.32,1.)*fq*(.12+.05*sin(k*.9))*(.45+.9*smoothstep(-.3,.7,lit0));",
    "  al=lado;",
    " }",
    // brilho de atmosfera fora da esfera (some em ~10% do raio)
    " float h2=clamp(1.-(r-1.)*9.,0.,1.);float gw=h2*h2*(.50+.08*sin(k*.9))*(.55+.65*smoothstep(-.9,.8,dot(normalize(vec3(d.x,-d.y,.0)+vec3(.0001)),l.xyz)));",
    " vec3 gc=vec3(.45,.30,1.);",
    " float ao=al+gw*(1.-al);vec3 co=c*al+gc*gw*(1.-al);",
    " gl_FragColor=vec4(co*fade,ao*fade);}"].join("\n");

  var CSS = ".g3d-cv{position:absolute;left:-15%;top:-15%;width:130%;height:130%;display:block;pointer-events:none;z-index:-1}.g3d-pins{position:absolute;inset:0;pointer-events:none}" +
    ".g3d-hit{position:absolute;inset:4%;border-radius:50%;touch-action:pan-y;cursor:grab;-webkit-user-select:none;user-select:none;-webkit-touch-callout:none}" +
    ".g3d-zoom .g3d-hit{inset:0;border-radius:0}" +
    ".g3d-arrasta .g3d-hit{cursor:grabbing}.pin3d{touch-action:pan-y}" +
    // nuvens: camada propria, so em volta da borda do planeta (o miolo do mapa fica limpo), leve e devagar
    ".g3d-nuv{position:absolute;inset:-9%;pointer-events:none;overflow:hidden;border-radius:50%;opacity:.5;transition:opacity .6s;" +
    "-webkit-mask-image:radial-gradient(circle,transparent 0,transparent 40%,#000 45%,#000 48%,transparent 52%);mask-image:radial-gradient(circle,transparent 0,transparent 40%,#000 45%,#000 48%,transparent 52%)}" +
    ".g3d-nuv i{position:absolute;left:0;width:200%;height:30%;background-repeat:repeat-x;background-size:50% 100%;will-change:transform;animation:g3dn 150s linear infinite;" +
    "background-image:radial-gradient(ellipse 9% 34% at 12% 55%,rgba(255,255,255,.55),transparent 72%),radial-gradient(ellipse 7% 26% at 17% 42%,rgba(235,230,255,.5),transparent 72%),radial-gradient(ellipse 10% 30% at 40% 60%,rgba(255,255,255,.5),transparent 72%),radial-gradient(ellipse 8% 28% at 46% 46%,rgba(235,230,255,.45),transparent 72%),radial-gradient(ellipse 9% 32% at 72% 52%,rgba(255,255,255,.55),transparent 72%),radial-gradient(ellipse 7% 24% at 78% 62%,rgba(235,230,255,.45),transparent 72%),radial-gradient(ellipse 8% 28% at 93% 48%,rgba(255,255,255,.5),transparent 72%)}" +
    ".g3d-nuv i:nth-child(1){top:6%}.g3d-nuv i:nth-child(2){top:34%;animation-duration:210s;animation-direction:reverse;opacity:.7;background-position:20% 0}.g3d-nuv i:nth-child(3){top:62%;animation-duration:180s;background-position:55% 0}" +
    "@keyframes g3dn{to{transform:translateX(-50%)}}.g3d-zoom .g3d-nuv{opacity:0}" +
    "@media (prefers-reduced-motion:reduce){.g3d-nuv i{animation:none}}";
  var st = document.createElement("style"); st.textContent = CSS; document.head.appendChild(st);

  function rot(yaw, pitch) {   // M = Ry(yaw) * Rx(pitch), linha por linha
    var cy = Math.cos(yaw), sy = Math.sin(yaw), cp = Math.cos(pitch), sp = Math.sin(pitch);
    return [cy, sy * sp, sy * cp, 0, cp, -sp, -sy, cy * sp, cy * cp];
  }
  // orientacao livre (sem eixos fixos): matriz 3x3 linha a linha; a volta usa quaternios (giro liso, sem tranco)
  function mmul(A, B) {
    var C = [];
    for (var i = 0; i < 3; i++) for (var j = 0; j < 3; j++) C[i * 3 + j] = A[i * 3] * B[j] + A[i * 3 + 1] * B[3 + j] + A[i * 3 + 2] * B[6 + j];
    return C;
  }
  function eixo(ax, ay, az, th) {   // Rodrigues: giro de th em torno do eixo (ax,ay,az) de tela
    var n = Math.hypot(ax, ay, az); if (n < 1e-9) return [1, 0, 0, 0, 1, 0, 0, 0, 1];
    ax /= n; ay /= n; az /= n;
    var c = Math.cos(th), sn = Math.sin(th), t = 1 - c;
    return [t * ax * ax + c, t * ax * ay - sn * az, t * ax * az + sn * ay,
      t * ax * ay + sn * az, t * ay * ay + c, t * ay * az - sn * ax,
      t * ax * az - sn * ay, t * ay * az + sn * ax, t * az * az + c];
  }
  function m2q(m) {
    var tr = m[0] + m[4] + m[8], w, x, y, z, S;
    if (tr > 0) { S = Math.sqrt(tr + 1) * 2; w = S / 4; x = (m[7] - m[5]) / S; y = (m[2] - m[6]) / S; z = (m[3] - m[1]) / S; }
    else if (m[0] > m[4] && m[0] > m[8]) { S = Math.sqrt(1 + m[0] - m[4] - m[8]) * 2; w = (m[7] - m[5]) / S; x = S / 4; y = (m[1] + m[3]) / S; z = (m[2] + m[6]) / S; }
    else if (m[4] > m[8]) { S = Math.sqrt(1 + m[4] - m[0] - m[8]) * 2; w = (m[2] - m[6]) / S; x = (m[1] + m[3]) / S; y = S / 4; z = (m[5] + m[7]) / S; }
    else { S = Math.sqrt(1 + m[8] - m[0] - m[4]) * 2; w = (m[3] - m[1]) / S; x = (m[2] + m[6]) / S; y = (m[5] + m[7]) / S; z = S / 4; }
    var l = Math.hypot(w, x, y, z); return [w / l, x / l, y / l, z / l];
  }
  function q2m(q) {
    var w = q[0], x = q[1], y = q[2], z = q[3];
    return [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w),
      2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w),
      2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)];
  }
  function slerp(a, b, t) {
    var d = a[0] * b[0] + a[1] * b[1] + a[2] * b[2] + a[3] * b[3];
    if (d < 0) { b = [-b[0], -b[1], -b[2], -b[3]]; d = -d; }
    if (d > 0.9995) { var r = [0, 1, 2, 3].map(function (i) { return a[i] + (b[i] - a[i]) * t; }), l = Math.hypot(r[0], r[1], r[2], r[3]); return r.map(function (v) { return v / l; }); }
    var th = Math.acos(d), s0 = Math.sin((1 - t) * th) / Math.sin(th), s1 = Math.sin(t * th) / Math.sin(th);
    return [0, 1, 2, 3].map(function (i) { return a[i] * s0 + b[i] * s1; });
  }
  function suave(p) { return p * p * p * (p * (p * 6 - 15) + 10); }      // comeca e termina parado (sem tranco)
  function mk(gl, tipo, src) {
    var s = gl.createShader(tipo); gl.shaderSource(s, src); gl.compileShader(s);
    if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s));
    return s;
  }
  var PI2 = Math.PI * 2;

  // box: elemento quadrado (position:relative).
  // opts: {src, logo, pins:[{x,y,cor,nome,fixo}] (x,y em pixels da arte 2048), onPick}
  var CONT = global.__gcont = { dn: 0, mv: 0, up: 0, cx: 0, px: 0, alvo: "-" };
  function montar(box, opts) {
    var pins = opts.pins, reduz = global.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches;
    var cv = document.createElement("canvas"); cv.className = "g3d-cv"; cv.setAttribute("aria-hidden", "true"); cv.style.cssText = "position:absolute;left:-15%;top:-15%;width:130%;height:130%;max-width:none;display:block;pointer-events:none;z-index:-1";
    box.appendChild(cv);
    var nuv = document.createElement("div"); nuv.className = "g3d-nuv"; nuv.setAttribute("aria-hidden", "true"); nuv.innerHTML = "<i></i><i></i><i></i>"; box.appendChild(nuv);
    var hit = document.createElement("div"); hit.className = "g3d-hit"; box.appendChild(hit);
    var camada = document.createElement("div"); camada.className = "g3d-pins"; box.appendChild(camada);
    var bts = pins.map(function (p, i) {
      var b = document.createElement("button");
      b.type = "button"; b.className = "pin3d" + (p.fixo ? " fixo" : ""); b.dataset.i = i; b.setAttribute("aria-label", p.nome);
      b.style.setProperty("--c", p.cor); b.style.setProperty("--d", (-i * 0.55).toFixed(2) + "s");
      b.innerHTML = "<i></i><i class='b'></i><span></span>";
      if (p.fixo) { b.tabIndex = -1; b.setAttribute("aria-hidden", "true"); }
      camada.appendChild(b); return b;
    });
    // estado do movimento: posicao e velocidade (yaw, pitch, zoom) e para onde a mola puxa
    var Q = rot(0, 0), ret = null, zm = 1, vz = 0, sel = -1;
    var tilt = { y: 0, p: 0 }, ponteiro = null, luz = [0.35, 0.45], off = [0, 0], M = rot(0, 0), sway = { y: 0, p: 0 };
    var arrasto = null, fim = -1e9, soltou = -1e9, ultimo = 0, escala = 1, lentos = 0, nivel = 2;   // nivel: qualidade do planeta (2 cheia, 1 media, 0 leve)
      // escala: resolucao do desenho (cai sozinha em aparelho lento)
    var gl = null, prog, U = {}, ok = false, vivo = true, visivel = true, t0 = performance.now(), quadros = 0, ms = 0, img = null, temLogo = false;

    function sm(a, b, x) { var t = Math.max(0, Math.min(1, (x - a) / (b - a))); return t * t * (3 - 2 * t); }
    function normalDe(i) {   // inverso do shader: acha o ponto da esfera onde a arte mostra a caveira
      var px = pins[i].x, py = pins[i].y, lo = 0, hi = 1.5;
      function f(th) { var w = sm(WA, WB, th), ax = PMX + (CX - PMX) * w, ay = PMY + (CY - PMY) * w, B = (1 - w) * R / MG * th + w * R * Math.sin(th); return B - Math.hypot(px - ax, py - ay); }
      for (var k = 0; k < 40; k++) { var m = (lo + hi) / 2; if (f(m) < 0) lo = m; else hi = m; }
      var th = (lo + hi) / 2, w = sm(WA, WB, th), ax = PMX + (CX - PMX) * w, ay = PMY + (CY - PMY) * w, B = (1 - w) * R / MG * th + w * R * Math.sin(th);
      if (th < 1e-5 || B < 1e-6) return [0, 0, 1];
      var dx = (px - ax) / B, dy = (ay - py) / B;
      return [Math.sin(th) * dx, Math.sin(th) * dy, Math.cos(th)];
    }
    function casa() {   // para onde o globo quer ficar: de frente, ou com a caveira escolhida no centro
      if (sel < 0) return { y: 0, p: 0, z: 1 };
      var n = normalDe(sel), h = Math.sqrt(n[1] * n[1] + n[2] * n[2]);
      var p = Math.atan2(n[1], n[2]), y = Math.atan2(-n[0], h);
      return { y: y, p: p, z: ZOOM_SEL };
    }

    function posicionar() {
      for (var i = 0; i < pins.length; i++) {
        var n = normalDe(i), dx = n[0], dy = n[1], z = n[2];
        var sx = M[0] * dx + M[1] * dy + M[2] * z, sy = M[3] * dx + M[4] * dy + M[5] * z, sz = M[6] * dx + M[7] * dy + M[8] * z;
        var b = bts[i];
        b.style.left = ((0.5 + off[0] + sx * F * zm / 2) * 100).toFixed(2) + "%";
        b.style.top = ((0.5 + off[1] - sy * F * zm / 2) * 100).toFixed(2) + "%";
        var fore = 0.45 + 0.55 * Math.min(1, Math.max(0, sz) / 0.6);      // presa na superficie: encolhe ao ir para a borda
        b.style.transform = "translate(-50%,-50%) scale(" + (Math.min(1.6, 1 + (zm - 1) * 0.55) * fore).toFixed(3) + ")";
        var px = 0.5 + off[0] + sx * F * zm / 2, py = 0.5 + off[1] - sy * F * zm / 2;
        var zr = Math.max(0, Math.min(1, zm - 1)), e0 = 0.72 - 0.22 * zr, e1 = 0.6 - 0.26 * zr;       // mesma vinheta do shader
        var dist = Math.hypot(px - 0.5, py - 0.5), vig = Math.max(0, Math.min(1, (dist - e0) / (e1 - e0)));
        var op = Math.max(0, Math.min(1, (sz - 0.12) / 0.25)) * vig;
        b.style.opacity = op.toFixed(2); b.style.pointerEvents = op > 0.5 && !pins[i].fixo ? "auto" : "none";
      }
    }
    function tamanho() {
      var r = box.getBoundingClientRect(), dpr = Math.min(global.devicePixelRatio || 1, 2);
      var w = Math.max(64, Math.min(Math.round(r.width * CS * dpr * escala), 1280));
      if (cv.width !== w) { cv.width = w; cv.height = w; if (gl) gl.viewport(0, 0, w, w); if (!ok && !gl) pinta2d(); }
    }
    function desenhar(t) {
      if (!ok) return;
      gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT);
      gl.uniformMatrix3fv(U.A, false, new Float32Array(M));      // M linha a linha = M^T em coluna: n_arte = M^T * n_tela
      gl.uniform2f(U.L, luz[0], luz[1]); gl.uniform2f(U.O, off[0], off[1]); gl.uniform1f(U.k, t);
      gl.uniform1f(U.P, cv.width / CS); gl.uniform1f(U.Z, zm); gl.uniform1f(U.LG, temLogo ? 1 : 0);
      gl.uniform1f(U.QN, nivel >= 2 ? 4 : nivel === 1 ? 3 : 2); gl.uniform1f(U.QC, 0); gl.uniform1f(U.QS, nivel >= 2 ? 1 : 0); gl.uniform1f(U.CT, reduz ? 0 : t);
      gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
    }
    function mola(pos, vel, alvo, k, dt) {   // mola amortecida (sem balancar demais)
      var c = 2 * Math.sqrt(k) * 0.95;
      vel += (k * (alvo - pos) - c * vel) * dt; return [pos + vel * dt, vel];
    }
    function atualizar(dt, t) {                      // so a fisica (mola, inercia, balanco); o desenho vem depois
      var h = casa(), r, agora = performance.now();
      r = mola(zm, vz, h.z, reduz ? 60 : 9, dt); zm = r[0]; vz = r[1];
      if (!arrasto) {                              // com o dedo no globo, o dedo manda; solto: fica parado 3 s e volta numa animacao lisa
        var alvo = rot(h.y, h.p);
        if (reduz) Q = alvo;
        else if (agora - soltou >= 3000) {
          var qt = m2q(alvo);
          if (!ret) {
            var q0 = m2q(Q), d = Math.min(1, Math.abs(q0[0] * qt[0] + q0[1] * qt[1] + q0[2] * qt[2] + q0[3] * qt[3])), ang = 2 * Math.acos(d);
            ret = { q0: q0, t0: agora, dur: (soltou < 0 ? 0.9 + 0.5 * ang : 1.4 + 0.7 * ang) * 1000, fim: false };
            if (ret.dur > 3400) ret.dur = 3400;
          }
          if (!ret.fim) {
            var pr = (agora - ret.t0) / ret.dur;
            if (pr >= 1) { ret.fim = true; Q = alvo; } else Q = q2m(slerp(ret.q0, qt, suave(pr)));
          } else Q = alvo;
        }
      }
      // balanco leve em repouso; o ponteiro (mouse) inclina um pouco
      var amp = 1 / Math.max(1, zm * 0.8);
      sway.y = reduz ? 0 : Math.sin(t * 0.42) * 0.008 * amp; sway.p = reduz ? 0 : Math.sin(t * 0.57 + 1.3) * 0.006 * amp;
      var ay = ponteiro && !arrasto ? ponteiro.x * 0.0 : 0, ap = ponteiro && !arrasto ? -ponteiro.y * 0.0 : 0;
      tilt.y += (ay - tilt.y) * 0.08; tilt.p += (ap - tilt.p) * 0.08;
      M = mmul(rot(sway.y + tilt.y, sway.p + tilt.p), Q);
      off = reduz ? [0, 0] : [0, Math.sin(t * 0.5) * 0.004];
      luz = [0.35 + Math.sin(t * 0.3) * 0.25, 0.45 + Math.cos(t * 0.23) * 0.2];
    }
    function passo(agora) {
      if (!vivo) return;
      if (!visivel || document.hidden) { ultimo = 0; requestAnimationFrame(passo); return; }
      var t = (agora - t0) / 1000, ini = performance.now();
      var real = ultimo ? (agora - ultimo) / 1000 : 0.016;
      var dt = Math.min(0.05, real); ultimo = agora;
      if (real > 0.045) { if (++lentos >= 30) { lentos = 0; if (nivel > 0) nivel--; else if (escala > 0.8) { escala = Math.max(0.8, escala * 0.9); tamanho(); } } } else if (lentos > 0) lentos--;
      atualizar(dt, t);
      desenhar(t); posicionar();
      if (++quadros <= 120) ms += performance.now() - ini;
      requestAnimationFrame(passo);
    }
    function pinta2d() {   // sem WebGL: a esfera parada, recortada em circulo (o resto do canvas fica transparente)
      if (!img) return;
      var c = cv.getContext("2d"), w = cv.width, e = w / (K * CS);
      c.clearRect(0, 0, w, w);
      var g = c.createRadialGradient(w / 2, w / 2, R * e * 0.98, w / 2, w / 2, R * e * 1.1);
      g.addColorStop(0, "rgba(115,77,255,.55)"); g.addColorStop(1, "rgba(115,77,255,0)");
      c.fillStyle = g; c.fillRect(0, 0, w, w);
      c.save(); c.beginPath(); c.arc(w / 2, w / 2, R * e, 0, 6.2832); c.clip();
      var ox = w / 2 - CX * e, oy = w / 2 - CY * e;
      c.drawImage(img, ox, oy, T * e, T * e);
      c.save(); c.translate(0, oy + 2 * T * e); c.scale(1, -1); c.drawImage(img, ox, 0, T * e, T * e); c.restore();   // o fundo da esfera, espelhado
      c.restore();
    }

    try {
      gl = cv.getContext("webgl", { antialias: false, alpha: true, premultipliedAlpha: true, powerPreference: "low-power" }) || cv.getContext("experimental-webgl");
      if (!gl) throw new Error("sem webgl");
      prog = gl.createProgram();
      gl.attachShader(prog, mk(gl, gl.VERTEX_SHADER, VERT)); gl.attachShader(prog, mk(gl, gl.FRAGMENT_SHADER, FRAG));
      gl.linkProgram(prog);
      if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) throw new Error("link");
      gl.useProgram(prog);
      var buf = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, buf);
      gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
      var la = gl.getAttribLocation(prog, "a"); gl.enableVertexAttribArray(la); gl.vertexAttribPointer(la, 2, gl.FLOAT, false, 0, 0);
      ["A", "L", "O", "k", "P", "Z", "LG", "QN", "QC", "QS", "CT"].forEach(function (n) { U[n] = gl.getUniformLocation(prog, n); });
    } catch (e) { gl = null; }

    function textura(unidade, imagem, mip) {
      var tx = gl.createTexture(); gl.activeTexture(gl.TEXTURE0 + unidade); gl.bindTexture(gl.TEXTURE_2D, tx);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, imagem);     // 1024 e 2048: potencia de 2
      if (mip) { gl.generateMipmap(gl.TEXTURE_2D); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR); }
      else gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
    }
    img = new Image();
    img.onload = function () {
      if (gl) {
        try {
          var vazio = document.createElement("canvas"); vazio.width = vazio.height = 2;   // logo: transparente ate chegar
          textura(1, vazio, false);
          textura(0, img, true);
          gl.uniform1i(gl.getUniformLocation(prog, "t"), 0); gl.uniform1i(gl.getUniformLocation(prog, "g"), 1);
          gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
          ok = true; box.classList.add("g3d-ok");
        } catch (e) { ok = false; }
      }
      if (!ok) { gl = null; recriar2d(); box.classList.add("g3d-parado"); }
      tamanho(); posicionar(); box.classList.add("g3d-pronto");
      requestAnimationFrame(passo);
      if (ok && opts.logo) {
        var lg = new Image();
        lg.onload = function () {
          try { textura(1, lg, false); gl.activeTexture(gl.TEXTURE0); temLogo = true; } catch (e) { temLogo = false; }
        };
        lg.src = opts.logo;
      }
    };
    img.onerror = function () { posicionar(); };
    img.src = opts.src;

    function recriar2d() {   // o canvas ja tentou webgl: troca por um novo, que aceita 2d
      var novo = cv.cloneNode(false); novo.style.cssText = cv.style.cssText; box.replaceChild(novo, cv); cv = novo; tamanho(); pinta2d();
    }

    // ---- ponteiro: passar o mouse inclina; arrastar gira (com inercia); toque curto numa caveira seleciona ----
    function rel(ev) { var r = box.getBoundingClientRect(); return { r: r, x: (ev.clientX - r.left) / r.width * 2 - 1, y: (ev.clientY - r.top) / r.height * 2 - 1 }; }
    function noGlobo(p) { return Math.hypot(p.x, p.y) <= F * Math.max(1, zm) * 1.02 || zm > 1.3; }
    box.addEventListener("pointermove", function (ev) {
      var p = rel(ev);
      if (ev.pointerType === "mouse") ponteiro = { x: Math.max(-1, Math.min(1, p.x)), y: Math.max(-1, Math.min(1, p.y)) };
      var a = arrasto; if (!a || a.id !== ev.pointerId) return;
      if (!a.ativo) {
        if (Math.hypot(ev.clientX - a.x0, ev.clientY - a.y0) < 7) return;     // ainda e um toque
        a.ativo = true; box.classList.add("g3d-arrasta");
        try { box.setPointerCapture(ev.pointerId); } catch (e) {}
      }
      var dx = ev.clientX - a.x, dy = ev.clientY - a.y, kx = GANHO * 2 / (F * p.r.width) / Math.max(1, zm);       // 1:1: a superficie acompanha o dedo, sem correr nem ficar para tras
      var ddy = dx * kx, ddp = dy * kx; CONT.mv++; if (global.espacoMover) global.espacoMover(dx, dy); CONT.px += Math.abs(dx) + Math.abs(dy);
      ret = null;
      Q = q2m(m2q(mmul(eixo(ddp, ddy, 0, Math.hypot(ddy, ddp)), Q)));      // giro livre em torno de qualquer eixo, como um globo de verdade
      var agora = performance.now();
      a.x = ev.clientX; a.y = ev.clientY; a.t = agora;
    });
    box.addEventListener("pointerdown", function (ev) {
      var p = rel(ev); if (!noGlobo(p)) return;
      if (ev.pointerType === "mouse" && ev.button !== 0) return;
      CONT.dn++; CONT.alvo = ev.target.className || ev.target.tagName;
      arrasto = { id: ev.pointerId, x0: ev.clientX, y0: ev.clientY, x: ev.clientX, y: ev.clientY, t: performance.now(), ativo: false };
      ret = null;
    });
    function solta(ev) {
      if (ev) CONT[ev.type === "pointercancel" ? "cx" : "up"]++;
      var a = arrasto; if (!a || (ev && a.id !== ev.pointerId)) return;
      arrasto = null; box.classList.remove("g3d-arrasta"); soltou = performance.now();
      if (a.ativo) fim = soltou;
    }
    box.addEventListener("pointerup", solta);
    box.addEventListener("pointercancel", solta);
    box.addEventListener("pointerleave", function (ev) { if (ev.pointerType === "mouse") ponteiro = null; });
    camada.addEventListener("click", function (ev) {
      var b = ev.target.closest(".pin3d"); if (!b || b.classList.contains("fixo")) return;
      if (performance.now() - fim < 300) return;                              // soltou um arrasto: nao e clique
      b.classList.remove("ping"); void b.offsetWidth; b.classList.add("ping");     // onda de selecao, como no jogo
      if (opts.onPick) opts.onPick(+b.dataset.i);
    });
    if (global.IntersectionObserver) new IntersectionObserver(function (e) { visivel = e[0].isIntersecting; }, { threshold: 0 }).observe(box);
    if (global.ResizeObserver) new ResizeObserver(tamanho).observe(box); else global.addEventListener("resize", tamanho);
    cv.addEventListener("webglcontextlost", function (e) { e.preventDefault(); ok = false; gl = null; recriar2d(); box.classList.add("g3d-parado"); });

    return {
      marcar: function (i) {
        ret = null; soltou = -1e9;
        sel = (i >= 0 && i < pins.length && !pins[i].fixo) ? i : -1;
        bts.forEach(function (b, k) { b.classList.toggle("sel", k === sel); });
        box.classList.toggle("g3d-zoom", sel >= 0);
      },
      ir: function (y, p) { Q = rot(y, p || 0); ret = null; soltou = performance.now(); },   // so para teste
      modo: function () { return ok ? "3d" : "parado"; },
      escala: function () { return escala; },
      nivel: function () { return nivel; },
      custo: function () { return quadros ? ms / Math.min(quadros, 120) : 0; },
      estado: function () { return { yaw: Math.atan2(M[2], M[8]), pitch: Math.asin(Math.max(-1, Math.min(1, -M[5]))), zoom: zm, logo: temLogo, quadros: quadros, visivel: visivel, oculto: document.hidden }; },
      simular: function (seg) { for (var i = 0; i < seg * 60; i++) atualizar(1 / 60, i / 60); },    // so para teste
      parar: function () { vivo = false; }
    };
  }
  global.Globo3D = { montar: montar };
})(window);
