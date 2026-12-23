/* Fundo "espaco" do Radar STW: a nebula do jogo ocupa a pagina inteira, desliza bem devagar e as estrelas piscam.
   So transform e opacity (leve para celular fraco). Respeita "reduzir movimento". */
(function () {
  "use strict";
  var css = "#espaco{position:fixed;inset:0;z-index:0;overflow:hidden;pointer-events:none;background:#070a2e}" +
    "#espaco .neb{position:absolute;inset:-9%;background:url(img/espaco.webp) center/cover no-repeat;will-change:transform;animation:neb 120s ease-in-out infinite alternate}" +
    "#espaco .veu{position:absolute;inset:0;background:radial-gradient(ellipse at 50% 40%,rgba(4,6,34,0) 0%,rgba(4,6,34,.35) 100%)}" +
    "#espaco .e{position:absolute;border-radius:50%;background:#fff;opacity:.2;animation:pisca var(--t,4s) ease-in-out infinite;animation-delay:var(--a,0s)}" +
    "@keyframes neb{from{transform:translate3d(-2.2%,-1.4%,0) scale(1.04)}to{transform:translate3d(2.2%,1.4%,0) scale(1.1)}}" +
    "@keyframes pisca{0%,100%{opacity:.12;transform:scale(.8)}50%{opacity:.95;transform:scale(1.25)}}" +
    "@media (max-width:700px){#espaco .neb{opacity:.55;animation-duration:260s}}" +
    "@media (prefers-reduced-motion:reduce){#espaco .neb,#espaco .e{animation:none}#espaco .e{opacity:.5}}";
  var st = document.createElement("style"); st.textContent = css; document.head.appendChild(st);
  var box = document.createElement("div"); box.id = "espaco"; box.setAttribute("aria-hidden", "true");
  box.innerHTML = '<div class="neb"></div><div class="veu"></div>';
  var n = (window.innerWidth < 700 ? 38 : 70), seed = 7;
  function rnd() { seed = (seed * 16807) % 2147483647; return seed / 2147483647; }   // sempre as mesmas estrelas
  for (var i = 0; i < n; i++) {
    var e = document.createElement("span"), s = 1 + rnd() * 1.8;
    e.className = "e";
    e.style.cssText = "left:" + (rnd() * 100).toFixed(1) + "%;top:" + (rnd() * 100).toFixed(1) + "%;width:" + s.toFixed(1) + "px;height:" + s.toFixed(1) + "px;--t:" + (2.5 + rnd() * 5).toFixed(1) + "s;--a:-" + (rnd() * 6).toFixed(1) + "s";
    box.appendChild(e);
  }
  document.body.insertBefore(box, document.body.firstChild);
})();
