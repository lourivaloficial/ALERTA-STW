/* Globo 3D do Radar STW: WebGL puro, sem biblioteca (~5 KB).
   A arte do jogo (img/globo/globo.webp) vira a textura de uma esfera de verdade: o shader acha o ponto da esfera
   em cada pixel, gira de leve e busca a cor na arte. Sem WebGL, a mesma arte aparece parada e os pontos clicam igual. */
(function (global) {
  "use strict";
  var W = 1024, H = 660;            // tamanho da arte
  var CX = 522, CY = 429, R = 533;  // esfera do jogo dentro da arte (centro e raio em pixels, medidos na arte)
  var ZOOM = 1.07;                  // aproxima um pouco: o giro nunca mostra fora da arte
  var VERT = "attribute vec2 a;varying vec2 v;void main(){v=a*.5+.5;v.y=1.-v.y;gl_Position=vec4(a,0.,1.);}";
  var FRAG = [
    "precision highp float;varying vec2 v;uniform sampler2D t;uniform mat3 A;uniform vec2 L;uniform float k;",
    "const vec2 S=vec2(" + W + "." + "," + H + ".);const vec2 C=vec2(" + CX + "." + "," + CY + ".);const float R=" + R + ".;const float Z=" + ZOOM + ";",
    "vec3 amostra(vec2 q){vec2 u=q/S;u=abs(mod(u+1.,2.)-1.);return texture2D(t,u).rgb;}",
    "void main(){",
    " vec2 f=v*S;vec2 p=(f-S*.5)/Z+S*.5;vec2 d=(p-C)/R;float r2=dot(d,d);vec3 c;",
    " if(r2<1.){",
    "  vec3 n=vec3(d.x,-d.y,sqrt(1.-r2));vec3 s=A*n;",
    "  if(s.z<0.){s.xy=normalize(s.xy+1e-5)*.9995;}",
    "  c=amostra(vec2(C.x+R*s.x,C.y-R*s.y));",
    "  vec3 l=normalize(vec3(L,.8));float lit=dot(n,l);",
    "  c*=.9+.2*lit;",
    "  float fr=pow(1.-n.z,3.);c+=vec3(.42,.32,1.)*fr*(.22+.06*sin(k*.9));",
    "  c+=vec3(1.,.95,.8)*pow(max(dot(n,normalize(l+vec3(0.,0.,1.))),0.),48.)*.05;",
    " }else{",
    "  vec2 par=(A*vec3(0.,0.,1.)).xy*28.;c=amostra(p+vec2(par.x,-par.y));",
    "  float h=max(0.,1.-(sqrt(r2)-1.)*9.);c+=vec3(.35,.28,.9)*h*h*.10;",
    " }",
    " gl_FragColor=vec4(c,1.);}"].join("\n");

  function rot(yaw, pitch) {   // M = Ry(yaw) * Rx(pitch), linha por linha
    var cy = Math.cos(yaw), sy = Math.sin(yaw), cp = Math.cos(pitch), sp = Math.sin(pitch);
    return [cy, sy * sp, sy * cp, 0, cp, -sp, -sy, cy * sp, cy * cp];
  }
  function mk(gl, tipo, src) {
    var s = gl.createShader(tipo); gl.shaderSource(s, src); gl.compileShader(s);
    if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s));
    return s;
  }

  // box: elemento (relative) onde entram o canvas e os pontos. opts: {src, pins:[{x,y,cor,nome}] (x,y em pixels da arte), onPick}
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
    var M = rot(0, 0), alvo = { y: 0, p: 0 }, atual = { y: 0, p: 0 }, ponteiro = null, luz = [0.35, 0.45];
    var gl = null, prog, uA, uL, uK, ok = false, vivo = true, visivel = true, t0 = performance.now(), quadros = 0, ms = 0;

    function posicionar() {
      for (var i = 0; i < pins.length; i++) {
        var dx = (pins[i].x - CX) / R, dy = -(pins[i].y - CY) / R, z = Math.sqrt(Math.max(0, 1 - dx * dx - dy * dy));
        var sx = M[0] * dx + M[1] * dy + M[2] * z, sy = M[3] * dx + M[4] * dy + M[5] * z, sz = M[6] * dx + M[7] * dy + M[8] * z;
        var px = W / 2 + (CX + R * sx - W / 2) * ZOOM, py = H / 2 + (CY - R * sy - H / 2) * ZOOM;
        var b = bts[i];
        b.style.left = (px / W * 100).toFixed(2) + "%"; b.style.top = (py / H * 100).toFixed(2) + "%";
        b.style.opacity = sz > 0.2 ? "1" : "0"; b.style.pointerEvents = sz > 0.2 && !pins[i].fixo ? "auto" : "none";
      }
    }
    function tamanho() {
      var r = box.getBoundingClientRect(), dpr = Math.min(global.devicePixelRatio || 1, 2);
      var w = Math.min(Math.round(r.width * dpr), 1800), h = Math.round(w * H / W);
      if (cv.width !== w) { cv.width = w; cv.height = h; if (gl) gl.viewport(0, 0, w, h); }
    }
    function desenhar(t) {
      if (!ok) return;
      gl.uniformMatrix3fv(uA, false, new Float32Array(M));      // M linha a linha = (M transposta) em coluna: n_arte = M^T * n_tela
      gl.uniform2f(uL, luz[0], luz[1]); gl.uniform1f(uK, t);
      gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
    }
    function passo(agora) {
      if (!vivo) return;
      if (!visivel || document.hidden) { requestAnimationFrame(passo); return; }
      var t = (agora - t0) / 1000, ini = performance.now();
      // movimento de repouso (flutuacao leve) + inclinacao em direcao ao ponteiro
      var iy = reduz ? 0 : Math.sin(t * 0.42) * 0.030, ip = reduz ? 0 : Math.sin(t * 0.57 + 1.3) * 0.022;
      var ay = (ponteiro ? ponteiro.x * 0.085 : 0), ap = (ponteiro ? -ponteiro.y * 0.060 : 0);
      alvo.y = iy + ay; alvo.p = ip + ap;
      atual.y += (alvo.y - atual.y) * 0.06; atual.p += (alvo.p - atual.p) * 0.06;
      M = rot(atual.y, atual.p);
      luz = [0.35 + Math.sin(t * 0.3) * 0.25 + (ponteiro ? ponteiro.x * 0.4 : 0), 0.45 + Math.cos(t * 0.23) * 0.2 - (ponteiro ? ponteiro.y * 0.3 : 0)];
      desenhar(t); posicionar();
      if (++quadros <= 120) { ms += performance.now() - ini; }
      requestAnimationFrame(passo);
    }

    try {
      gl = cv.getContext("webgl", { antialias: false, alpha: false, powerPreference: "low-power" }) || cv.getContext("experimental-webgl");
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
    } catch (e) { gl = null; }

    var img = new Image();
    img.onload = function () {
      tamanho();
      if (gl) {
        try {
          var tx = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, tx);
          gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGB, gl.RGB, gl.UNSIGNED_BYTE, (function () {
            // coloca a arte (1024x660) esticada nos 1024x1024 da textura
            var c = document.createElement("canvas"); c.width = 1024; c.height = 1024;
            c.getContext("2d").drawImage(img, 0, 0, 1024, 1024); return c;
          })());
          gl.generateMipmap(gl.TEXTURE_2D);
          gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
          gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
          gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
          gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
          gl.uniform1i(gl.getUniformLocation(prog, "t"), 0);
          ok = true; box.classList.add("g3d-ok");
        } catch (e) { ok = false; }
      }
      if (!ok) { fallback(); }
      posicionar(); box.classList.add("g3d-pronto");
      requestAnimationFrame(passo);
    };
    img.onerror = function () { fallback(); posicionar(); };
    img.src = opts.src;

    function fallback() {   // sem WebGL: a arte parada, pontos nos mesmos lugares
      cv.style.display = "none"; box.style.backgroundImage = "url(" + opts.src + ")"; box.style.backgroundSize = "100% 100%";
      box.classList.add("g3d-parado");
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
    cv.addEventListener("webglcontextlost", function (e) { e.preventDefault(); ok = false; vivo = false; fallback(); });

    return {
      marcar: function (i) { bts.forEach(function (b, k) { b.classList.toggle("sel", k === i); }); },
      modo: function () { return ok ? "3d" : "parado"; },
      custo: function () { return quadros ? ms / Math.min(quadros, 120) : 0; },
      parar: function () { vivo = false; }
    };
  }
  global.Globo3D = { montar: montar };
})(window);
