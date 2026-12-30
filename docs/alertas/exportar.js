// Imagens para mandar no WhatsApp: o relatorio do dia inteiro ou so o que a pessoa filtrou.
// Sem codigo de criador (outros criadores tambem compartilham): so a logo discreta e o endereco do Radar.
// Carrega so quando a pessoa pede (index.html chama compartilharRadar). Usa as funcoes da pagina (VISIVEIS, e, t, nNome...).
(function () {
  var COR = {"mítico": "#ffd21f", "lendário": "#fb923c", "épico": "#c084fc", "raro": "#60a5fa", "incomum": "#4ade80", "comum": "#94a3b8"};
  var MAXL = 12, W = 1080, M = 40, LH = 104, GAP = 12;
  var fontePronta = null, atual = [], modo = "rel", vez = 0;

  function img(src) {
    return new Promise(function (ok) { var i = new Image(); i.onload = function () { ok(i); }; i.onerror = function () { ok(null); }; i.src = src; });
  }
  function fontes() {
    if (!fontePronta) {
      var a = new FontFace("BarlowExp", "url(fonte/BarlowSemiCondensed-SemiBold.ttf)", {weight: "700"});
      var b = new FontFace("BarlowExp", "url(fonte/BarlowSemiCondensed-Medium.ttf)", {weight: "500"});
      fontePronta = Promise.all([a.load(), b.load()]).then(function (f) { f.forEach(function (x) { document.fonts.add(x); }); }).catch(function () {});
    }
    return fontePronta;
  }
  function caber(c, txt, w) {
    if (c.measureText(txt).width <= w) return txt;
    while (txt.length > 1 && c.measureText(txt + "…").width > w) txt = txt.slice(0, -1);
    return txt + "…";
  }
  function rr(c, x, y, w, h, r) { c.beginPath(); c.moveTo(x + r, y); c.arcTo(x + w, y, x + w, y + h, r); c.arcTo(x + w, y + h, x, y + h, r); c.arcTo(x, y + h, x, y, r); c.arcTo(x, y, x + w, y, r); c.closePath(); }
  function cover(c, im, x, y, w, h) {
    var s = Math.max(w / im.width, h / im.height), dw = im.width * s, dh = im.height * s;
    c.drawImage(im, x + (w - dw) / 2, y + (h - dh) / 2, dw, dh);
  }

  function subtitulo() {
    var p = [];
    if (e.modo === "aventura") p.push(t("m_av")); else if (e.mapa !== "todos") p.push(nMapa(e.mapa)); else if (e.modo === "padrao") p.push(t("seg_camp"));
    if (e.missao !== "todas") p.push(nM(e.missao));
    if (e.cats.length) p.push(e.cats.map(nCat).join(" + "));
    if (e.raridade) p.push(nRar(e.raridade));
    if (e.pmax && e.pmax < Number($("pr").max)) p.push(t("f_poder") + e.pmax);
    return p.join(" · ") || t("img_tudo");
  }

  async function desenhar() {
    var lista = VISIVEIS.slice(), total = lista.length, mostra = lista.slice(0, MAXL), resto = total - mostra.length;
    await fontes();
    var H = 250 + mostra.length * (LH + GAP) + (resto > 0 ? 60 : 0) + 100;
    var cv = document.createElement("canvas"); cv.width = W; cv.height = H; var c = cv.getContext("2d");
    var imgs = await Promise.all([img("img/espaco.webp"), img("img/logo.webp")].concat(mostra.map(function (l) { var s = fotoSrc(l); return s ? img(s) : Promise.resolve(null); })));
    var fundo = imgs[0], logo = imgs[1], fotos = imgs.slice(2);
    c.fillStyle = "#0b1e4d"; c.fillRect(0, 0, W, H);
    if (fundo) cover(c, fundo, 0, 0, W, H);
    var g = c.createLinearGradient(0, 0, 0, H); g.addColorStop(0, "rgba(10,20,70,.55)"); g.addColorStop(1, "rgba(5,8,32,.82)");
    c.fillStyle = g; c.fillRect(0, 0, W, H);
    // cabecalho
    var lx = M;
    if (logo) { var lh = 96, lw = logo.width / logo.height * lh; c.drawImage(logo, M, 38, lw, lh); lx = M + lw + 26; }
    c.textBaseline = "alphabetic"; c.fillStyle = "#fff"; c.font = "700 60px BarlowExp, sans-serif";
    c.fillText(t("img_tit") + " " + ddmm(e.dia.data), lx, 92);
    c.font = "500 30px BarlowExp, sans-serif"; c.fillStyle = "#bcd2ff";
    c.fillText(caber(c, subtitulo(), W - lx - M), lx, 134);
    // contador
    var ct = total + " " + t(total === 1 ? "img_rec1" : "img_recn");
    c.font = "700 28px BarlowExp, sans-serif"; var cw = c.measureText(ct).width + 40;
    rr(c, W - M - cw, 160, cw, 48, 24); c.fillStyle = "#ffd21f"; c.fill();
    c.fillStyle = "#13204a"; c.textAlign = "center"; c.fillText(ct, W - M - cw / 2, 194); c.textAlign = "left";
    // linhas
    var y = 232;
    mostra.forEach(function (l, i) {
      var cor = COR[l.raridade] || "#38bdf8";
      rr(c, M, y, W - 2 * M, LH, 22); c.fillStyle = "rgba(8,14,50,.78)"; c.fill();
      c.save(); rr(c, M, y, W - 2 * M, LH, 22); c.clip(); c.fillStyle = cor; c.fillRect(M, y, 9, LH); c.restore();
      var ax = M + 24 + 40, ay = y + LH / 2;
      c.save(); c.beginPath(); c.arc(ax, ay, 40, 0, 7); c.closePath(); c.fillStyle = "#1e3a8a"; c.fill(); c.clip();
      if (fotos[i]) cover(c, fotos[i], ax - 40, ay - 40, 80, 80);
      else { c.fillStyle = "#fff"; c.font = "700 40px BarlowExp, sans-serif"; c.textAlign = "center"; c.fillText(String(l.nome || "?").replace(/^\d+x\s+/, "").charAt(0).toUpperCase(), ax, ay + 14); c.textAlign = "left"; }
      c.restore();
      c.beginPath(); c.arc(ax, ay, 39, 0, 7); c.lineWidth = 4; c.strokeStyle = cor; c.stroke();
      var tx = M + 24 + 80 + 22, nome = l.tipo === "vbucks" ? "V-Bucks" : nNome(l.nome);
      var q = qtdTxt(l), ps = Number(l.poder) ? t("poder") + " " + l.poder : "";
      c.font = "700 32px BarlowExp, sans-serif"; var dir = W - M - 24, wchip = 0;
      if (ps) { c.font = "700 26px BarlowExp, sans-serif"; wchip = c.measureText(ps).width + 30; rr(c, dir - wchip, y + LH / 2 - 21, wchip, 42, 21); c.fillStyle = "rgba(255,210,31,.16)"; c.fill(); c.lineWidth = 2; c.strokeStyle = "#ffd21f"; c.stroke(); c.fillStyle = "#ffd21f"; c.textAlign = "center"; c.fillText(ps, dir - wchip / 2, y + LH / 2 + 9); c.textAlign = "left"; }
      // quantidade grudada no nome ("Sobrevivente x2", "35 V-Bucks"): nada de numero solto
      var maxw = dir - wchip - (wchip ? 16 : 0) - tx - 12;
      if (q && l.tipo === "vbucks") nome = q + " " + nome;
      var qx = q && l.tipo !== "vbucks" && q !== "1" ? " x" + q : "";
      c.fillStyle = "#fff"; c.font = "700 34px BarlowExp, sans-serif"; var wx = qx ? c.measureText(qx).width : 0, nc = caber(c, nome, maxw - wx); c.fillText(nc, tx, y + 44);
      if (qx) { var xq = tx + c.measureText(nc).width; c.fillStyle = "#ffd21f"; c.fillText(qx, xq, y + 44); }
      var sub = [nM(l.missao), l.mapa ? nMapa(l.mapa) : "", l.aventura ? t("aventura").charAt(0) + t("aventura").slice(1).toLowerCase() : ""].filter(Boolean).join(" · ");
      c.fillStyle = "#bcd2ff"; c.font = "500 25px BarlowExp, sans-serif"; c.fillText(caber(c, sub, maxw), tx, y + 79);
      y += LH + GAP;
    });
    if (resto > 0) { c.fillStyle = "#bcd2ff"; c.font = "700 30px BarlowExp, sans-serif"; c.textAlign = "center"; c.fillText(fmt(t("img_mais"), {n: resto}), W / 2, y + 36); c.textAlign = "left"; y += 60; }
    // rodape
    rodape(c, y + 50);
    return png(cv);
  }

  function png(cv) { return new Promise(function (ok, erro) { cv.toBlob(function (b) { b ? ok(b) : erro(); }, "image/png"); }); }
  function rodape(c, y) {
    c.textAlign = "center"; c.fillStyle = "#bcd2ff"; c.font = "500 27px BarlowExp, sans-serif";
    c.fillText("Radar STW · lourivaloficial.github.io/ALERTA-STW/alertas", W / 2, y); c.textAlign = "left";
  }

  // ---- relatorio do dia: os mesmos grupos das artes do Telegram (lendarios, miticos, V-Bucks e materiais 4x) ----
  var CW = (W - 2 * M - 14) / 2, CH = 92, ORDEM_MAPA = ["Floresta Pétrea", "Plankerton", "Canny Valley", "Twine Peaks"];
  function ordem(a, b) {
    return (b.mitico ? 1 : 0) - (a.mitico ? 1 : 0) || ORDEM_MAPA.indexOf(a.mapa) - ORDEM_MAPA.indexOf(b.mapa) || b.poder - a.poder;
  }
  function grupo(k) { return (e.dia[k] || []).map(function (l) { return Object.assign({tipo: k}, l); }).sort(ordem); }
  // o retrato vem da lista completa do dia (a mesma missao, o mesmo tipo)
  function foto(l) {
    var nome = String(l.nome).replace(/^\d+x\s+/, "");
    var achados = (e.dia.todas || []).filter(function (x) {
      return x.tipo === l.tipo && x.poder === l.poder && x.missao === l.missao && x.mapa === l.mapa && !x.aventura === !l.aventura &&
        (l.tipo === "materiais" ? x.nome === nome.replace(/^\d+x\s+/, "") : (l.mitico ? x.raridade === "mítico" : x.raridade === "lendário"));
    });
    var igual = achados.filter(function (x) { return x.nome === nome; });
    return fotoSrc(igual[0] || achados[0] || {tipo: l.tipo, nome: nome, poder: l.poder, missao: l.missao, mapa: l.mapa});
  }
  function celula(c, l, im, x, y) {
    var cor = l.tipo === "materiais" || l.tipo === "vbucks" ? "#38bdf8" : l.mitico ? "#ffd21f" : "#fb923c";
    rr(c, x, y, CW, CH, 18); c.fillStyle = l.mitico ? "rgba(130,94,0,.88)" : "rgba(8,14,50,.78)"; c.fill();
    c.save(); rr(c, x, y, CW, CH, 18); c.clip(); c.fillStyle = cor; c.fillRect(x, y, 7, CH); c.restore();
    var ax = x + 50, ay = y + CH / 2;
    c.save(); c.beginPath(); c.arc(ax, ay, 32, 0, 7); c.closePath(); c.fillStyle = "#1e3a8a"; c.fill(); c.clip();
    if (im) cover(c, im, ax - 32, ay - 32, 64, 64);
    c.restore();
    c.beginPath(); c.arc(ax, ay, 31, 0, 7); c.lineWidth = 3; c.strokeStyle = cor; c.stroke();
    var tx = x + 94, dir = x + CW - 16;
    c.textAlign = "right"; c.fillStyle = l.mitico ? "#fff" : "#ffd21f"; c.font = "700 34px BarlowExp, sans-serif"; c.fillText(l.poder, dir, y + 46);
    var wp = c.measureText(l.poder).width;
    c.fillStyle = "#bcd2ff"; c.font = "500 17px BarlowExp, sans-serif"; c.fillText(t("poder"), dir, y + 70); c.textAlign = "left";
    var maxw = dir - Math.max(wp, 46) - 12 - tx;
    var nome = l.tipo === "vbucks" ? l.vbucks + " V-Bucks" : String(l.nome), vezes = /^(\d+x)\s+/.exec(nome), nx = tx;
    c.font = "700 27px BarlowExp, sans-serif";
    if (vezes) { c.fillStyle = "#ffd21f"; c.fillText(vezes[1], nx, y + 36); nx += c.measureText(vezes[1] + " ").width; nome = nome.slice(vezes[0].length); }
    var cheio = nNome(nome), tam = 27;                 // nome comprido: a letra diminui antes de cortar
    while (tam > 20 && c.measureText(cheio).width > maxw - (nx - tx)) c.font = "700 " + (--tam) + "px BarlowExp, sans-serif";
    c.fillStyle = "#fff"; c.fillText(caber(c, cheio, maxw - (nx - tx)), nx, y + 36);
    c.fillStyle = "#e6eeff"; c.font = "500 21px BarlowExp, sans-serif"; c.fillText(caber(c, nM(l.missao), maxw), tx, y + 61);
    c.fillStyle = l.mitico ? "#fff" : "#93c5fd"; c.fillText(caber(c, l.mapa ? nMapa(l.mapa) + (l.aventura ? " · " + t("aventura") : "") : "", maxw), tx, y + 83);
  }
  // uma imagem com secoes em duas colunas
  async function pagina(titulo, secoes, aviso) {
    var itens = [];
    secoes.forEach(function (s) { itens = itens.concat(s.linhas); });
    var imgs = await Promise.all([img("img/espaco.webp"), img("img/logo.webp")].concat(itens.map(function (l) { var s = l.tipo === "vbucks" ? "img/icones/vbucks-g.webp" : foto(l); return s ? img(s) : Promise.resolve(null); })));
    var H = 170 + (aviso ? 60 : 0) + secoes.reduce(function (a, s) { return a + 66 + Math.ceil(s.linhas.length / 2) * (CH + 10); }, 0) + 80;
    var cv = document.createElement("canvas"); cv.width = W; cv.height = H; var c = cv.getContext("2d");
    c.fillStyle = "#0b1e4d"; c.fillRect(0, 0, W, H);
    if (imgs[0]) cover(c, imgs[0], 0, 0, W, H);
    var g = c.createLinearGradient(0, 0, 0, H); g.addColorStop(0, "rgba(10,20,70,.55)"); g.addColorStop(1, "rgba(5,8,32,.82)");
    c.fillStyle = g; c.fillRect(0, 0, W, H);
    c.textBaseline = "alphabetic"; c.fillStyle = "#fff"; c.font = "700 68px BarlowExp, sans-serif"; c.fillText(titulo, M, 92);
    c.fillStyle = "#bcd2ff"; c.font = "500 28px BarlowExp, sans-serif"; c.fillText(t("rel_sub"), M, 132);
    if (imgs[1]) { var lh = 70, lw = imgs[1].width / imgs[1].height * lh; c.drawImage(imgs[1], W - M - lw, 44, lw, lh); }
    var y = 156, n = 2;
    if (aviso) { rr(c, M, y, W - 2 * M, 48, 14); c.fillStyle = "rgba(43,50,69,.9)"; c.fill(); c.fillStyle = "#e2e8f0"; c.font = "700 27px BarlowExp, sans-serif"; c.fillText(aviso, M + 20, y + 33); y += 60; }
    secoes.forEach(function (s) {
      c.fillStyle = s.cor; c.font = "700 34px BarlowExp, sans-serif"; c.fillText(s.titulo, M, y + 44);
      var w = c.measureText(s.titulo).width; c.fillRect(M + w + 18, y + 32, W - 2 * M - w - 18, 2);
      y += 66;
      s.linhas.forEach(function (l, i) { celula(c, l, imgs[n++], M + (i % 2) * (CW + 14), y + Math.floor(i / 2) * (CH + 10)); });
      y += Math.ceil(s.linhas.length / 2) * (CH + 10);
    });
    rodape(c, y + 46);
    return png(cv);
  }
  async function relatorio() {
    await fontes();
    var data = ddmm(e.dia.data), secoes = [];
    [["vbucks", "V-BUCKS", "#38bdf8"], ["sobreviventes", t("c_sobreviventes"), "#ffd21f"], ["herois", t("c_herois"), "#ffd21f"], ["defensores", t("c_defensores"), "#ffd21f"]].forEach(function (s) {
      var L = grupo(s[0]); if (L.length) secoes.push({titulo: s[1].toUpperCase(), cor: s[2], linhas: L});
    });
    var mat = grupo("materiais"), imagens = [];
    var semVb = (e.dia.vbucks || []).length ? "" : t("rel_semvb");
    if (secoes.length || semVb) imagens.push(await pagina(t("img_tit") + " " + data, secoes, semVb));
    if (mat.length) imagens.push(await pagina(t("rel_mat") + " " + data, [{titulo: t("rel_mat4"), cor: "#38bdf8", linhas: mat}], ""));
    return imagens;
  }

  function nomeArq(n) { return "radar-stw-" + e.dia.data + (n ? "-" + (n + 1) : "") + ".png"; }
  function arquivos() { return atual.map(function (a, n) { return new File([a.blob], nomeArq(n), {type: "image/png"}); }); }
  function limpar() { atual.forEach(function (a) { URL.revokeObjectURL(a.url); }); atual = []; }
  function fechar() { var m = $("imgm"); if (m) m.hidden = true; vez++; limpar(); }
  function linkRadar() { var u = linkDia(); return u + (u.indexOf("?") < 0 ? "?" : "&") + "origem=compartilhar"; }
  function texto() { return t("sh_txt") + ddmm(e.dia.data) + " · Radar STW\n" + linkRadar(); }
  function baixar() {
    atual.forEach(function (x, n) { var a = document.createElement("a"); a.href = x.url; a.download = nomeArq(n); document.body.appendChild(a); a.click(); a.remove(); });
  }
  function compartilhar() {
    if (!atual.length) return;
    var f = arquivos();
    if (navigator.canShare && navigator.canShare({files: f}))
      // o navegador pode recusar se a imagem demorou: a janela fica aberta com o botao Compartilhar
      navigator.share({files: f, title: "Radar STW", text: texto()}).then(function () { gc("imagem/compartilhou-" + modo); }).catch(function () {});
    else return false;
    return true;
  }
  function soLink() {
    gc("compartilhar");
    if (navigator.share) { navigator.share({title: "Radar STW", text: texto()}).catch(function () {}); return; }
    var b = $("imglk");
    try { navigator.clipboard.writeText(texto()).then(function () { b.textContent = t("sh_ok"); }, function () { b.textContent = linkRadar(); }); }
    catch (x) { b.textContent = linkRadar(); }
  }
  function modal() {
    var m = $("imgm");
    if (m) return m;
    var st = document.createElement("style");
    st.textContent = "#imgm{position:fixed;inset:0;z-index:30;background:rgba(5,10,30,.82);display:flex;align-items:center;justify-content:center;padding:14px}#imgm .im{background:#0b1e4d;border:1px solid #4f78cc;border-radius:18px;max-width:560px;width:100%;max-height:100%;display:flex;flex-direction:column;overflow:hidden}#imgm .imt{display:flex;gap:6px;padding:12px 12px 0}#imgm .imv{overflow:auto;padding:12px;flex:1;min-height:120px;text-align:center;color:#bcd2ff}#imgm .imv img{width:100%;display:block;border-radius:12px;margin-bottom:10px}#imgm .imb{display:flex;gap:8px;padding:12px;border-top:1px solid rgba(255,255,255,.12);flex-wrap:wrap}#imgm button{flex:1;min-width:120px;min-height:46px;border-radius:12px;border:1px solid #4f78cc;background:rgba(10,18,64,.8);font-weight:800;cursor:pointer}#imgm button:disabled{opacity:.4;cursor:default}#imgm .imt button.on,#imgm .imb .pri{background:#ffd21f;color:#13204a;border-color:#ffd21f}";
    document.head.appendChild(st);
    m = document.createElement("div"); m.id = "imgm"; m.hidden = true;
    m.innerHTML = '<div class="im" role="dialog" aria-modal="true"><div class="imt"><button type="button" id="imgrel"></button><button type="button" id="imgfil"></button></div><div class="imv" id="imgv"></div><div class="imb"><button type="button" class="pri" id="imgsh"></button><button type="button" id="imgdl"></button><button type="button" id="imglk"></button><button type="button" id="imgfx"></button></div></div>';
    document.body.appendChild(m);
    m.onclick = function (ev) { if (ev.target === m) fechar(); };
    $("imgfx").onclick = fechar;
    $("imgrel").onclick = function () { abrir("rel", false); };
    $("imgfil").onclick = function () { abrir("fil", false); };
    $("imglk").onclick = soLink;
    $("imgdl").onclick = function () { gc("imagem/baixar"); baixar(); };
    $("imgsh").onclick = function () { gc("imagem/compartilhar"); if (!compartilhar()) baixar(); };   // PC sem compartilhamento: baixa
    return m;
  }

  async function abrir(qual, direto) {
    var m = modal(), minha = ++vez;
    modo = qual === "fil" && VISIVEIS.length ? "fil" : "rel";
    $("imgrel").textContent = t("rel_tab"); $("imgfil").textContent = t("fil_tab") + (VISIVEIS.length ? " (" + VISIVEIS.length + ")" : "");
    $("imgfil").disabled = !VISIVEIS.length;
    $("imgrel").classList.toggle("on", modo === "rel"); $("imgfil").classList.toggle("on", modo === "fil");
    $("imgsh").textContent = t("img_sh"); $("imgdl").textContent = t("img_dl"); $("imglk").textContent = t("so_link"); $("imgfx").textContent = t("img_fx");
    $("imgsh").disabled = $("imgdl").disabled = true;
    limpar(); $("imgv").textContent = t("img_gerando"); m.hidden = false;
    try {
      var blobs = modo === "rel" ? await relatorio() : [await desenhar()];
      if (minha !== vez) return;              // fechou ou trocou de opcao enquanto desenhava
      atual = blobs.map(function (b) { return {blob: b, url: URL.createObjectURL(b)}; });
      $("imgv").innerHTML = atual.map(function (a) { return '<img src="' + a.url + '" alt="">'; }).join("");
      $("imgsh").disabled = $("imgdl").disabled = false;
      gc("imagem/gerar-" + modo);
      if (direto) compartilhar();
    } catch (x) { if (minha === vez) $("imgv").textContent = t("img_erro"); }
  }

  window.compartilharRadar = function (qual) { if (e.dia) abrir(qual, true); };
})();
