/* Globo 3D do Radar STW: WebGL puro, sem biblioteca.
   A arte do jogo (img/globo/globo2k.webp, 2048 px) vira a textura de uma esfera de verdade que flutua sobre o fundo da
   pagina, sem caixa e sem borda. O shader acha o ponto da esfera em cada pixel, gira de leve e busca a cor na arte.
   Sem WebGL, a mesma esfera aparece parada (canvas 2D) e as caveiras clicam igual. */
(function (global) {
  "use strict";
  var T = 2048;                         // tamanho da arte (quadrada)
  var CX = 1034.2, CY = 1205.5, R = 1037.9;   // esfera do jogo dentro da arte (medida na arte)
  var F = 0.84;                         // a esfera ocupa 84% da largura do canvas: sobra margem para brilho, balanco e flutuacao
  var K = 2 * R / F;                    // largura do canvas, em pixels da arte
  var VERT = "attribute vec2 a;varying vec2 v;void main(){v=a*.5+.5;v.y=1.-v.y;gl_Position=vec4(a,0.,1.);}";
  var FRAG = [
    "precision highp float;varying vec2 v;uniform sampler2D t;uniform mat3 A;uniform vec2 L;uniform vec2 O;uniform float k;uniform float P;",
    "const float S=" + T.toFixed(1) + ";const vec2 C=vec2(" + CX.toFixed(2) + "," + CY.toFixed(2) + ");const float R=" + R.toFixed(2) + ";const float F=" + F.toFixed(3) + ";",
    "vec3 amostra(vec2 q){vec2 u=q/S;u=abs(mod(u+1.,2.)-1.);return texture2D(t,u).rgb;}",
    "void main(){",
    " vec2 d=(v-.5-O)/F*2.;float r=length(d);float r2=r*r;",
    " float aa=1.5/(P*F*.5);float lado=clamp((1.-r)/aa+.5,0.,1.);",
    " vec3 c=vec3(0.);float al=0.;",
    " if(r<1.002){",
    "  vec3 n=vec3(d.x,-d.y,sqrt(max(0.,1.-r2)));vec3 s=A*n;",
    "  if(s.z<0.){s.xy=normalize(s.xy+1e-5)*.9995;}",
    "  c=amostra(vec2(C.x+R*s.x,C.y-R*s.y));",
    "  vec3 l=normalize(vec3(L,.8));float lit=dot(n,l);c*=.92+.16*lit;",
    "  float fr=pow(1.-n.z,3.);c+=vec3(.42,.32,1.)*fr*(.14+.05*sin(k*.9));",
    "  c+=vec3(1.,.95,.8)*pow(max(dot(n,normalize(l+vec3(0.,0.,1.))),0.),48.)*.04;",
    "  al=lado;",
    " }",
    // brilho de atmosfera fora da esfera (some em ~10% do raio)
    " float h=clamp(1.-(r-1.)*9.,0.,1.);float g=h*h*(.55+.08*sin(k*.9));",
    " vec3 gc=vec3(.45,.30,1.);",
    " float ao=al+g*(1.-al);vec3 co=c*al+gc*g*(1.-al);",
    " gl_FragColor=vec4(co,ao);}"].join("\n");

  function rot(yaw, pitch) {   // M = Ry(yaw) * Rx(pitch), linha por linha
    var cy = Math.cos(yaw), sy = Math.sin(yaw), cp = Math.cos(pitch), sp = Math.sin(pitch);
    return [cy, sy * sp, sy * cp, 0, cp, -sp, -sy, cy * sp, cy * cp];
  }
  function mk(gl, tipo, src) {
    var s = gl.createShader(tipo); gl.shaderSource(s, src); gl.compileShader(s);
    if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s));
    return s;
  }

  // box: elemento quadrado (position:relative). opts: {src, pins:[{x,y,cor,nome,fixo}] (x,y em pixels da arte 2048), onPick}
  function montar(box, opts) {
    var pins = opts.pins, reduz = global.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches;
    var cv = document.createElement("canvas"); cv.className = "g3d-cv"; cv.setAttribute("aria-hidden", "true");
    box.appendChild(cv);
    var camada = document.createElement("div"); camada.className = "g3d-pins"; box.appendChild(camada);
    var bts = pins.map(function (p, i) {
      var b = document.createElement("button");
      b.type = "button"; b.className = "pin3d" + (p.fixo ? " fixo" : ""); b.dataset.i = i; b.setAttribute("aria-label", p.nome);
      b.style.setProperty("--c", p.cor); b.style.setProperty("--d", (-i * 0.55).toFixed(2) + "s");
      b.innerHTML = "<i></i><i class='b'></i><span></span>";
      if (p.fixo) { b.tabIndex = -1; b.setAttribute("aria-hidden", "true"); }
      camada.appendChild(b); return b;
    });
    var M = rot(0, 0), atual = { y: 0, p: 0 }, ponteiro = null, luz = [0.35, 0.45], off = [0, 0];
    var gl = null, prog, uA, uL, uK, uO, uP, ok = false, vivo = true, visivel = true, t0 = performance.now(), quadros = 0, ms = 0, img = null;

    function posicionar() {
      for (var i = 0; i < pins.length; i++) {
        var dx = (pins[i].x - CX) / R, dy = -(pins[i].y - CY) / R, z = Math.sqrt(Math.max(0, 1 - dx * dx - dy * dy));
        var sx = M[0] * dx + M[1] * dy + M[2] * z, sy = M[3] * dx + M[4] * dy + M[5] * z, sz = M[6] * dx + M[7] * dy + M[8] * z;
        var b = bts[i];
        b.style.left = ((0.5 + off[0] + sx * F / 2) * 100).toFixed(2) + "%";
        b.style.top = ((0.5 + off[1] - sy * F / 2) * 100).toFixed(2) + "%";
        b.style.opacity = sz > 0.2 ? "1" : "0"; b.style.pointerEvents = sz > 0.2 && !pins[i].fixo ? "auto" : "none";
      }
    }
    function tamanho() {
      var r = box.getBoundingClientRect(), dpr = Math.min(global.devicePixelRatio || 1, 2);
      var w = Math.max(64, Math.min(Math.round(r.width * dpr), 1700));
      if (cv.width !== w) { cv.width = w; cv.height = w; if (gl) gl.viewport(0, 0, w, w); if (!ok) pinta2d(); }
    }
    function desenhar(t) {
      if (!ok) return;
      gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT);
      gl.uniformMatrix3fv(uA, false, new Float32Array(M));      // M linha a linha = M^T em coluna: n_arte = M^T * n_tela
      gl.uniform2f(uL, luz[0], luz[1]); gl.uniform2f(uO, off[0], off[1]); gl.uniform1f(uK, t); gl.uniform1f(uP, cv.width);
      gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
    }
    function passo(agora) {
      if (!vivo) return;
      if (!visivel || document.hidden) { requestAnimationFrame(passo); return; }
      var t = (agora - t0) / 1000, ini = performance.now();
      // repouso: balanco e flutuacao leves; com ponteiro, inclina para onde o dedo/mouse esta
      var iy = reduz ? 0 : Math.sin(t * 0.42) * 0.030, ip = reduz ? 0 : Math.sin(t * 0.57 + 1.3) * 0.022;
      var ay = ponteiro ? ponteiro.x * 0.085 : 0, ap = ponteiro ? -ponteiro.y * 0.060 : 0;
      atual.y += (iy + ay - atual.y) * 0.06; atual.p += (ip + ap - atual.p) * 0.06;
      M = rot(atual.y, atual.p);
      off = reduz ? [0, 0] : [Math.sin(t * 0.31) * 0.004, Math.sin(t * 0.5) * 0.011];
      luz = [0.35 + Math.sin(t * 0.3) * 0.25 + (ponteiro ? ponteiro.x * 0.4 : 0), 0.45 + Math.cos(t * 0.23) * 0.2 - (ponteiro ? ponteiro.y * 0.3 : 0)];
      desenhar(t); posicionar();
      if (++quadros <= 120) ms += performance.now() - ini;
      requestAnimationFrame(passo);
    }
    function pinta2d() {   // sem WebGL: a esfera parada, recortada em circulo (o resto do canvas fica transparente)
      if (!img) return;
      var c = cv.getContext("2d"), w = cv.width, e = w / K;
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
      uA = gl.getUniformLocation(prog, "A"); uL = gl.getUniformLocation(prog, "L"); uK = gl.getUniformLocation(prog, "k");
      uO = gl.getUniformLocation(prog, "O"); uP = gl.getUniformLocation(prog, "P");
    } catch (e) { gl = null; }

    img = new Image();
    img.onload = function () {
      if (gl) {
        try {
          var tx = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, tx);
          gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGB, gl.RGB, gl.UNSIGNED_BYTE, img);     // 2048x2048: potencia de 2, aceita mipmap
          gl.generateMipmap(gl.TEXTURE_2D);
          gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
          gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
          gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
          gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
          gl.uniform1i(gl.getUniformLocation(prog, "t"), 0);
          gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
          ok = true; box.classList.add("g3d-ok");
        } catch (e) { ok = false; }
      }
      if (!ok) { gl = null; recriar2d(); box.classList.add("g3d-parado"); }
      tamanho(); posicionar(); box.classList.add("g3d-pronto");
      requestAnimationFrame(passo);
    };
    img.onerror = function () { posicionar(); };
    img.src = opts.src;

    function recriar2d() {   // o canvas ja tentou webgl: troca por um novo, que aceita 2d
      var novo = cv.cloneNode(false); box.replaceChild(novo, cv); cv = novo; tamanho(); pinta2d();
    }

    function aponta(ev) {
      var r = box.getBoundingClientRect();
      ponteiro = { x: Math.max(-1, Math.min(1, (ev.clientX - r.left) / r.width * 2 - 1)), y: Math.max(-1, Math.min(1, (ev.clientY - r.top) / r.height * 2 - 1)) };
    }
    box.addEventListener("pointermove", aponta);
    box.addEventListener("pointerleave", function () { ponteiro = null; });
    box.addEventListener("pointerdown", aponta);
    camada.addEventListener("click", function (ev) {
      var b = ev.target.closest(".pin3d"); if (!b || b.classList.contains("fixo")) return;
      b.classList.remove("ping"); void b.offsetWidth; b.classList.add("ping");     // onda de selecao, como no jogo
      if (opts.onPick) opts.onPick(+b.dataset.i);
    });
    if (global.IntersectionObserver) new IntersectionObserver(function (e) { visivel = e[0].isIntersecting; }, { threshold: 0 }).observe(box);
    if (global.ResizeObserver) new ResizeObserver(tamanho).observe(box); else global.addEventListener("resize", tamanho);
    cv.addEventListener("webglcontextlost", function (e) { e.preventDefault(); ok = false; gl = null; recriar2d(); box.classList.add("g3d-parado"); });

    return {
      marcar: function (i) { bts.forEach(function (b, k) { b.classList.toggle("sel", k === i); }); },
      modo: function () { return ok ? "3d" : "parado"; },
      custo: function () { return quadros ? ms / Math.min(quadros, 120) : 0; },
      parar: function () { vivo = false; }
    };
  }
  global.Globo3D = { montar: montar };
})(window);
