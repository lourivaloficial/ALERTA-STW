// Imagem do filtro para mandar no WhatsApp: mesmo visual das artes de alertas, so com o que a pessoa filtrou.
// Carrega so quando a pessoa pede (index.html chama gerarImagemFiltro). Usa as funcoes da pagina (VISIVEIS, e, t, nNome...).
(function () {
  var COR = {"mítico": "#ffd21f", "lendário": "#fb923c", "épico": "#c084fc", "raro": "#60a5fa", "incomum": "#4ade80", "comum": "#94a3b8"};
  var MAXL = 12, W = 1080, M = 40, LH = 104, GAP = 12;
  var fontePronta = null, atual = null;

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
    var H = 250 + mostra.length * (LH + GAP) + (resto > 0 ? 60 : 0) + 170;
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
      var wq = 0;
      if (q) { c.font = "700 38px BarlowExp, sans-serif"; wq = c.measureText(q).width + 22; c.fillStyle = "#ffd21f"; c.textAlign = "right"; c.fillText(q, dir - wchip - (wchip ? 16 : 0), y + LH / 2 + 13); c.textAlign = "left"; }
      var maxw = dir - wchip - (wchip ? 16 : 0) - wq - tx - 12;
      c.fillStyle = "#fff"; c.font = "700 34px BarlowExp, sans-serif"; c.fillText(caber(c, nome, maxw), tx, y + 44);
      var sub = [nM(l.missao), l.mapa ? nMapa(l.mapa) : "", l.aventura ? t("aventura").charAt(0) + t("aventura").slice(1).toLowerCase() : ""].filter(Boolean).join(" · ");
      c.fillStyle = "#bcd2ff"; c.font = "500 25px BarlowExp, sans-serif"; c.fillText(caber(c, sub, maxw), tx, y + 79);
      y += LH + GAP;
    });
    if (resto > 0) { c.fillStyle = "#bcd2ff"; c.font = "700 30px BarlowExp, sans-serif"; c.textAlign = "center"; c.fillText(fmt(t("img_mais"), {n: resto}), W / 2, y + 36); c.textAlign = "left"; y += 60; }
    // rodape
    c.textAlign = "center"; c.fillStyle = "#ffd21f"; c.font = "700 44px BarlowExp, sans-serif"; c.fillText(t("img_cod"), W / 2, y + 62);
    c.fillStyle = "#bcd2ff"; c.font = "500 27px BarlowExp, sans-serif"; c.fillText("Radar STW · lourivaloficial.github.io/ALERTA-STW/alertas", W / 2, y + 108);
    return new Promise(function (ok) { cv.toBlob(ok, "image/png"); });
  }

  function nomeArq() { return "radar-stw-" + e.dia.data + ".png"; }
  function fechar() { var m = $("imgm"); if (m) m.hidden = true; if (atual) { URL.revokeObjectURL(atual.url); atual = null; } }
  function modal() {
    var m = $("imgm");
    if (m) return m;
    var st = document.createElement("style");
    st.textContent = "#imgm{position:fixed;inset:0;z-index:30;background:rgba(5,10,30,.82);display:flex;align-items:center;justify-content:center;padding:14px}#imgm .im{background:#0b1e4d;border:1px solid #4f78cc;border-radius:18px;max-width:560px;width:100%;max-height:100%;display:flex;flex-direction:column;overflow:hidden}#imgm .imv{overflow:auto;padding:12px;flex:1;min-height:0}#imgm img{width:100%;display:block;border-radius:12px}#imgm .imb{display:flex;gap:8px;padding:12px;border-top:1px solid rgba(255,255,255,.12);flex-wrap:wrap}#imgm .imb button{flex:1;min-width:120px;min-height:46px;border-radius:12px;border:1px solid #4f78cc;background:rgba(10,18,64,.8);font-weight:800;cursor:pointer}#imgm .imb .pri{background:#ffd21f;color:#13204a;border-color:#ffd21f}";
    document.head.appendChild(st);
    m = document.createElement("div"); m.id = "imgm"; m.hidden = true;
    m.innerHTML = '<div class="im" role="dialog" aria-modal="true"><div class="imv"><img id="imgp" alt=""></div><div class="imb"><button type="button" class="pri" id="imgsh"></button><button type="button" id="imgdl"></button><button type="button" id="imgfx"></button></div></div>';
    document.body.appendChild(m);
    m.onclick = function (ev) { if (ev.target === m) fechar(); };
    $("imgfx").onclick = fechar;
    $("imgdl").onclick = function () { if (!atual) return; gc("imagem/baixar"); var a = document.createElement("a"); a.href = atual.url; a.download = nomeArq(); document.body.appendChild(a); a.click(); a.remove(); };
    $("imgsh").onclick = function () {
      if (!atual) return; gc("imagem/compartilhar");
      var f = new File([atual.blob], nomeArq(), {type: "image/png"});
      if (navigator.canShare && navigator.canShare({files: [f]})) navigator.share({files: [f], title: "Radar STW"}).catch(function () {});
      else $("imgdl").click();       // sem compartilhamento do aparelho (PC): baixa
    };
    return m;
  }

  window.gerarImagemFiltro = async function () {
    if (!e.dia) return;
    if (!VISIVEIS.length) { fmsg(t("img_vazio")); return; }
    fmsg(t("img_gerando"));
    try {
      var blob = await desenhar(), m = modal();
      if (atual) URL.revokeObjectURL(atual.url);
      atual = {blob: blob, url: URL.createObjectURL(blob)};
      $("imgp").src = atual.url;
      $("imgsh").textContent = t("img_sh"); $("imgdl").textContent = t("img_dl"); $("imgfx").textContent = t("img_fx");
      m.hidden = false; fmsg(); gc("imagem/gerar");
    } catch (x) { fmsg(t("img_erro")); }
  };
})();
