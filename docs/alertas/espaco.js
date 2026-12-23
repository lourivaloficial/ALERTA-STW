/* Fundo "espaco" do Radar STW, em camadas de profundidade: a nebulosa do jogo (bem longe, quase parada) e tres camadas de estrelas.
   As de tras quase nao mexem; as da frente se mexem um pouco quando o globo e girado (window.espacoMover) e voltam devagar.
   So transform e opacity (leve para celular fraco). Respeita "reduzir movimento". */
(function () {
  "use strict";
  var css = "#espaco{position:fixed;inset:0;z-index:0;overflow:hidden;pointer-events:none;background:#070a2e}" +
    "#espaco .neb{position:absolute;inset:-9%;background:url(img/espaco.webp) center/cover no-repeat;will-change:transform;animation:neb 120s ease-in-out infinite alternate}" +
    "#espaco .cam{position:absolute;inset:-6%;will-change:transform}" +
    "#espaco .veu{position:absolute;inset:0;background:radial-gradient(ellipse at 50% 40%,rgba(4,6,34,0) 0%,rgba(4,6,34,.35) 100%)}" +
    "#espaco .e{position:absolute;border-radius:50%;background:#fff;opacity:.2}" +
    "#espaco .p{animation:pisca var(--t,4s) ease-in-out infinite;animation-delay:var(--a,0s)}" +
    "@keyframes neb{from{transform:translate3d(-2.2%,-1.4%,0) scale(1.04)}to{transform:translate3d(2.2%,1.4%,0) scale(1.1)}}" +
    "@keyframes pisca{0%,100%{opacity:.12;transform:scale(.8)}50%{opacity:.95;transform:scale(1.25)}}" +
    "#espaco .met{position:absolute;width:110px;height:2px;border-radius:2px;background:linear-gradient(90deg,rgba(255,255,255,0),rgba(255,255,255,.85));opacity:0;will-change:transform,opacity}" +
    "@keyframes met{0%{opacity:0;transform:translate3d(0,0,0) rotate(var(--r))}12%{opacity:.9}100%{opacity:0;transform:translate3d(var(--dx),var(--dy),0) rotate(var(--r))}}" +
    "@media (max-width:700px){#espaco .neb{opacity:.55;animation-duration:260s}}" +
    "@media (prefers-reduced-motion:reduce){#espaco .neb,#espaco .p{animation:none}#espaco .p{opacity:.5}}";
  var st = document.createElement("style"); st.textContent = css; document.head.appendChild(st);
  var box = document.createElement("div"); box.id = "espaco"; box.setAttribute("aria-hidden", "true");
  box.innerHTML = '<div class="neb"></div>';
  var pequeno = window.innerWidth < 700, seed = 7;
  function rnd() { seed = (seed * 16807) % 2147483647; return seed / 2147483647; }   // sempre as mesmas estrelas
  // camadas: quantidade, tamanho, brilho, quanto acompanha o giro (paralaxe) e se pisca
  var CAMADAS = [
    { n: pequeno ? 46 : 90, tam: [0.8, 1.3], op: 0.35, par: 0.015, pisca: false },    // fundo: minusculas, quase paradas
    { n: pequeno ? 22 : 40, tam: [1.2, 2.0], op: 0.6, par: 0.05, pisca: true },       // meio
    { n: pequeno ? 9 : 16, tam: [2.0, 3.2], op: 0.9, par: 0.12, pisca: true }          // frente: poucas e maiores
  ];
  var cams = CAMADAS.map(function (c) {
    var cam = document.createElement("div"); cam.className = "cam";
    for (var i = 0; i < c.n; i++) {
      var e = document.createElement("span"), s = c.tam[0] + rnd() * (c.tam[1] - c.tam[0]);
      e.className = "e" + (c.pisca ? " p" : "");
      e.style.cssText = "left:" + (rnd() * 100).toFixed(1) + "%;top:" + (rnd() * 100).toFixed(1) + "%;width:" + s.toFixed(1) + "px;height:" + s.toFixed(1) + "px;--t:" + (2.5 + rnd() * 5).toFixed(1) + "s;--a:-" + (rnd() * 6).toFixed(1) + "s" + (c.pisca ? "" : ";opacity:" + (c.op * (0.5 + rnd() * 0.5)).toFixed(2));
      cam.appendChild(e);
    }
    box.appendChild(cam); return cam;
  });
  var veu = document.createElement("div"); veu.className = "veu"; box.appendChild(veu);
  document.body.insertBefore(box, document.body.firstChild);

  // paralaxe: o giro do globo empurra cada camada (a da frente mais), e ela volta devagar ao lugar
  var reduz = window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches;
  var px = 0, py = 0, rodando = false, MAX = 60;
  function quadro() {
    px *= 0.94; py *= 0.94;
    var parado = Math.abs(px) < 0.05 && Math.abs(py) < 0.05;
    if (parado) { px = py = 0; }
    cams.forEach(function (cam, i) {
      cam.style.transform = parado && !i ? "" : "translate3d(" + (px * CAMADAS[i].par * 6).toFixed(2) + "px," + (py * CAMADAS[i].par * 6).toFixed(2) + "px,0)";
    });
    if (parado) rodando = false; else requestAnimationFrame(quadro);
  }
  window.espacoMover = function (dx, dy) {
    if (reduz) return;
    px = Math.max(-MAX, Math.min(MAX, px + dx * 0.25)); py = Math.max(-MAX, Math.min(MAX, py + dy * 0.25));
    if (!rodando) { rodando = true; requestAnimationFrame(quadro); }
  };

  // meteoro: de vez em quando um risco fino cai na diagonal (so transform e opacity; pausa com a aba escondida)
  if (!reduz) {
    var met = document.createElement("span"); met.className = "met"; box.appendChild(met);
    var lanca = function () {
      if (!document.hidden) {
        var W = window.innerWidth, H = window.innerHeight, d = 260 + Math.random() * 200;
        met.style.cssText = "left:" + (W * (0.3 + Math.random() * 0.6)).toFixed(0) + "px;top:" + (H * Math.random() * 0.4).toFixed(0) + "px;--r:145deg;--dx:" + (-d * 0.82).toFixed(0) + "px;--dy:" + (d * 0.57).toFixed(0) + "px";
        met.style.animation = "none"; void met.offsetWidth; met.style.animation = "met 1.1s ease-out 1";
      }
      setTimeout(lanca, 9000 + Math.random() * 9000);
    };
    setTimeout(lanca, 4000);
  }
})();