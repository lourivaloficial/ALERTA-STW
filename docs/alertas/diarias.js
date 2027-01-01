"use strict";
/* Aba Diarias. A diaria e sorteada por conta: quem marca e a pessoa, e tudo fica so no aparelho.
   Dado fixo: diarias.json. Missoes do dia: alertas.json (o mesmo da aba Alertas). Usa as funcoes do index.html. */
var Diarias=(function(){
var CHAVE="radar-diarias-v1",MAX=3;
var LISTA=null,grupo="",busca="",aberta=null,erro=false,MISSOES_ABERTAS={};
var G={destruicao:["Destruição","Destroy"],vigilancia:["Vigilância","Scouting"],exterminio:["Extermínio","Husk Extermination"],especialista:["Especialista","Specialist"],outras:["Outras","Others"]};
var ZONA={urbana:["urbana","city"],suburbana:["suburbana","suburban"],industrial:["industrial","industrial"],floresta:["floresta","forest"],pradaria:["pradaria","grasslands"]};
// tipos de missao (nomes como vem no alertas.json)
var TEMPESTADE=["enfrente a tempestade categoria 1","enfrente a tempestade categoria 2","enfrente a tempestade categoria 3","enfrente a tempestade categoria 4"];
var TIPOS={
 exploracao:["resgate os sobreviventes","destrua agrupamentos"],
 eliminacao:["elimine e colete","destrua agrupamentos"],
 defesa:TEMPESTADE.concat("recupere os dados"),
 missao_curta:["domine o relâmpago","enfrente a tempestade categoria 1"],
 resgate_sobrevivente:["resgate os sobreviventes"],
 rede_radares:["construa grade radar"]};
// na aba em portugues os mapas saem com o nome em portugues
var MAPAS_PT={"Canny Valley":"Vale Cinzento","Twine Peaks":"Picos Tortuosos"};
function mapaNome(m){return LANG==="en"?nMapa(m):(MAPAS_PT[m]||m)}
function missaoNome(m){return LANG!=="en"&&m==="protect the presents"?"Proteja os Presentes":nM(m)}
var X={
 uma_rede:["Na Construa Grade Radar, costuma fechar em 1 missão (estimativa de jogadores).","In Build the Radar Grid, usually 1 mission (players' estimate)."],
 intro:["Toque na sua diária para ver onde fazer hoje.","Tap your daily to see where to do it today."],
 sugestoes:["As sugestões de missão valem até às 21h.","Mission suggestions are valid until 9 PM (Brasília)."],
 como:["Como funciona","How it works"],guia:["Onde achar cada diária","Where to find each daily"],
 premio:["Cada diária dá 100 ou 150 V-Bucks, dependendo da missão. Sem Fundador, a recompensa vem só em bilhetes.","Each daily gives 100 or 150 V-Bucks, depending on the quest. Without Founder status, the reward is tickets only."],
 ver_onde:["Ver onde fazer","See where"],mais:["Ver mais","See more"],ampliar:["Ver a foto inteira","See the whole photo"],
 dica:["Dica para ir mais rápido","Tip to go faster"], semf:["sem Fundador: só bilhetes ({n})","without Founder: tickets only ({n})"],resist:["Pra só fechar a diária, a Resistência rende mais: as primeiras ondas já vêm cheias de carcaça. Se você também quer recurso, segue as missões recomendadas aqui em cima.","Just want to finish the daily? Endurance pays off more: the first waves already come full of husks. If you also want resources, follow the missions recommended above."],voltar:["Voltar à diária","Back to the daily"],desfazer:["Desfazer","Undo"],confirma:["Tirar da lista e perder o progresso?","Remove it and lose your progress?"],
 regra:["Chega 1 diária por dia, dá para guardar 3 e trocar 1. Além do valor abaixo, a diária dá ouro e XP do Passe.","You get 1 daily per day, can hold 3 and replace 1. Dailies also give gold and Battle Pass XP."],
 suas:["Suas diárias","Your dailies"],todas:["As {n} diárias","All {n} dailies"],todos:["Todas","All"],busca:["Buscar diária (ex.: urso, bombeiro)","Search daily (e.g. teddy, fire truck)"],
 nada:["Nenhuma diária com “{b}”.","No daily matches “{b}”."],nadag:["Nenhuma diária com “{b}” em {g}.","No daily matches “{b}” in {g}."],limpar:["Limpar busca","Clear search"],limpart:["Limpar todos","Clear all"],
 parte:["{n} de {t} diárias, neste filtro","{n} of {t} dailies, in this filter"],parecido:["Nada exato para “{b}”. Mostrando parecidas.","No exact match for “{b}”. Showing similar ones."],
 marcar:["É a minha","It's mine"],marcada:["Marcada","Marked"],tirar:["Tirar da lista","Remove"],concluir:["Concluir","Complete"],feita:["Diária concluída ✓","Daily completed ✓"],
 cheio:["Você já marcou 3. Conclua ou tire uma para marcar outra.","You already marked 3. Complete or remove one first."],
 onde:["Onde achar","Where to find"],est:["Costuma levar {e} missões (estimativa de jogadores).","Usually takes {e} missions (players' estimate)."],
 hoje:["Para fazer hoje","Do it today"],facil:["Fácil","Easy"],melhor:["Melhor recompensa","Best reward"],
 nota:["Melhor opção entre as missões de hoje que o Radar conhece (alertas e materiais). Existem outras no mapa.","Best option among today's missions Radar knows about (alerts and materials). There are others on the map."],
 r_menor:["Menor poder de hoje","Lowest power today"],r_menorz:["Menor poder na zona {z} hoje","Lowest power in the {z} zone today"],r_prox:["Segundo menor poder","Second lowest power"],
 r_melhor:["Melhor recompensa de hoje","Best reward today"],r_melhorz:["Melhor recompensa na zona {z} hoje","Best reward in the {z} zone today"],r_meu:["Melhor recompensa até o seu poder","Best reward within your power"],r_seg:["Próxima melhor recompensa","Next best reward"],
 uma:["Hoje só tem uma missão boa para essa diária.","Only one good mission for this daily today."],
 semzona:["Hoje não tem missão {z} nos alertas. Esta é a melhor alternativa, o objetivo pode aparecer menos.","No {z} mission today. This is the best alternative, the target may show up less."],
 sem_resgate_sobrevivente:["Hoje não tem Resgate os Sobreviventes. Em outras missões aparecem menos sobreviventes.","No Rescue the Survivors today. Other missions have fewer survivors."],
 sem_defesa:["Hoje não tem missão de defesa nos alertas. Qualquer missão serve, com menos rendimento.","No defense mission today. Any mission works, with a lower yield."],
 sem_eliminacao:["Hoje não tem Elimine e Colete nem Destrua Agrupamentos. Qualquer missão serve, com menos rendimento.","No Eliminate and Collect or Destroy the Encampments today. Any mission works, with a lower yield."],
 sem_missao_curta:["Hoje não tem missão curta nos alertas. Qualquer missão conta.","No short mission today. Any mission counts."],
 sem_rede_radares:["Hoje não tem Construa Grade Radar. Nas outras missões a torre é aleatória.","No Build the Radar Grid today. In other missions towers are random."],
 sugind:["Sugestão de missão indisponível hoje para essa zona. Procure uma missão de zona {z}.","Mission suggestion unavailable today for this zone. Look for a {z} mission."],
 semdia:["As missões de hoje ainda não chegaram. Volte depois das 21h.","Today's missions haven't arrived yet. Check back after 9 PM (Brasília)."],
 semposs:["Nenhuma missão de hoje resolve essa diária até o seu poder.","No mission today solves this daily within your power."],
 meup:["Seu poder (opcional)","Your power (optional)"],resolve:["Resolve {n} das suas diárias","Solves {n} of your dailies"],
 zona:["zona {z}","{z} zone"],bunker:["Bunker não é zona que dá para escolher no mapa.","Bunkers are not a zone you can pick on the map."],
 erro:["Não consegui abrir as diárias. Tente de novo.","Could not load the dailies. Try again."],
 bil:["bilhetes","tickets"],fundador:["fundador","founder"],titulo:["Diárias do Salve o Mundo – Radar STW","Save the World Daily Quests – Radar STW"]};
function x(k,o){var v=X[k][LANG==="en"?1:0];return o?fmt(v,o):v}
function z(k){return ZONA[k][LANG==="en"?1:0]}

// ---- o que fica salvo no aparelho ----
var S={m:[],p:{},f:null,poder:null};
try{var s=JSON.parse(localStorage.getItem(CHAVE));if(s&&Array.isArray(s.m))S={m:s.m.slice(0,MAX),p:s.p||{},f:s.f===true||s.f===false?s.f:null,poder:s.poder>0?s.poder:null}}catch(err){}
function salvar(){try{localStorage.setItem(CHAVE,JSON.stringify(S))}catch(err){}}
function poderMeu(){
  if(S.poder)return S.poder;
  var f=filtroSalvo();if(f&&f.pmax>0)return f.pmax;
  var r=$("pr");return e.dia&&e.pmax<Number(r.max)?e.pmax:null;
}
function porId(id){return LISTA.filter(function(d){return d.id===id})[0]}
function nome(d){return LANG==="en"?d.nome_en:(d.nome_pt||d.nome_en)}
function pede(d){return LANG==="en"?d.pede_en:d.pede}
function onde(d){return LANG==="en"?d.onde_en:d.onde}
// icone pequeno antes de V-Bucks e de bilhetes (texto ja escapado)
function icones(s){return s.replace(/V-Bucks/,'<img class="d-ic" src="img/icones/vbucks.webp" alt="">V-Bucks').replace(/bilhetes|tickets/,function(p){return '<img class="d-ic" src="img/icones/bilhete.png" alt="">'+p})}
function premio(d){
  return d.recompensa+" V-Bucks · "+x("semf",{n:d.recompensa});
}

// ---- missoes de hoje ----
// devolve null se o dia de hoje ainda nao chegou
function missoes(){
  var d=e.ultimoDia;if(!d||d.data!==hoje()||!Array.isArray(d.todas))return null;
  var zonas=d.zonas||{},m={},o=[];
  d.todas.forEach(function(l){
    if(l.aventura)return;   // diaria so sugere mapa da campanha (pedido do dono): Fiordes fica de fora
    var k=chaveM(l),c=m[k];
    if(!c){c=m[k]={k:k,mapa:l.mapa,missao:l.missao,poder:Number(l.poder),aventura:l.aventura,zona:zonas[k]||null,linhas:[],nota:[0,0,0,0]};o.push(c)}
    c.linhas.push(l);
    // melhor recompensa, nesta ordem: V-Bucks, miticos, lendarios (heroi/sobrevivente/defensor), material 4x ou mais
    if(l.tipo==="vbucks")c.nota[0]+=Number(l.vbucks)||0;
    else if(l.raridade==="mítico")c.nota[1]+=Number(l.quantidade)||1;
    else if(l.raridade==="lendário"&&COM_RAR.indexOf(l.tipo)>=0)c.nota[2]+=Number(l.quantidade)||1;
    else if(ehMult(l)&&Number(l.quantidade)>=4)c.nota[3]+=Number(l.quantidade);
  });
  o.temZona=!!d.zonas;
  return o;
}
function tem(tipo,m){return TIPOS[tipo]&&TIPOS[tipo].indexOf(m.missao)>=0}
// quais missoes resolvem a diaria: {lista, aviso, preferida(m)}
function candidatas(d,M){
  var aviso="",L=M,tipos=d.tipos_preferidos;
  var doTipo=function(m){return tipos.some(function(k){return tem(k,m)})||(d.id==="husk-trap"&&m.missao==="domine o relâmpago")};
  var pref=function(m){return(d.zona_preferida&&m.zona===d.zona_preferida?2:0)+(doTipo(m)?1:0)};
  // prioridade de certeza: havendo hoje missao da zona preferida, as duas opcoes saem so dela; zona fraca so sem nenhuma
  var certa=d.zona_preferida&&M.temZona?M.filter(function(m){return m.zona===d.zona_preferida}):null;
  if(certa&&certa.length)return{lista:certa,aviso:"",pref:pref,zona:d.zona_preferida};
  if(certa&&d.zonas[0]==="qualquer")aviso=x("semzona",{z:z(d.zona_preferida)});
  if(d.zonas[0]!=="qualquer"){   // a zona manda (destruicao, descoberta, rack, cofre)
    var nas=function(zs){return M.filter(function(m){return zs.indexOf(m.zona)>=0})};
    if(!M.temZona)return{lista:[],aviso:x("sugind",{z:d.zonas.map(z).join(" / ")}),pref:pref};
    L=nas(d.zonas);
    if(certa&&!certa.length&&L.length&&d.zonas.length>1)aviso=x("semzona",{z:z(d.zona_preferida)});
    if(!L.length){
      aviso=x("semzona",{z:d.zonas.map(z).join(" / ")});
      L=d.zonas_reserva?nas(d.zonas_reserva):[];
      if(!L.length)L=M.filter(function(m){return tem("exploracao",m)});
    }
  }else if(tipos[0]!=="qualquer"){   // o tipo de missao manda
    L=M.filter(doTipo);
    if(!L.length){L=M;if(tipos[0]!=="exploracao")aviso=x("sem_"+tipos[0])}
  }
  return{lista:L,aviso:aviso,pref:pref};
}
function cmp(a,b){for(var i=0;i<a.length;i++)if(a[i]!==b[i])return a[i]-b[i];return 0}
function opcoes(d,M){
  var c=candidatas(d,M);
  // quantas das diarias marcadas cada missao resolve (so desempata, nao muda o criterio das duas opcoes)
  var conta={};S.m.forEach(function(id){var o=porId(id);if(o)candidatas(o,M).lista.forEach(function(m){conta[m.k]=(conta[m.k]||0)+1})});
  var n=function(m){return conta[m.k]||0},neg=function(a){return a.map(function(v){return -v})};
  var facil=c.lista.slice().sort(function(a,b){return cmp([a.poder,-n(a),-c.pref(a)].concat(neg(a.nota)),[b.poder,-n(b),-c.pref(b)].concat(neg(b.nota)))});
  var p=poderMeu();
  var premioOrd=c.lista.filter(function(m){return!p||m.poder<=p}).sort(function(a,b){return cmp(neg(a.nota).concat([-n(a),-c.pref(a),-a.poder]),neg(b.nota).concat([-n(b),-c.pref(b),-b.poder]))});
  var um=facil[0],dois=premioOrd.filter(function(m){return!um||m.k!==um.k})[0];
  var zr=um&&um.zona&&(um.zona===c.zona||d.zonas.indexOf(um.zona)>=0);
  var cards=[];
  if(um)cards.push({m:um,facil:1,t:x("facil"),r:zr?x("r_menorz",{z:z(um.zona)}):x("r_menor")});
  if(dois)cards.push({m:dois,t:x("melhor"),r:premioOrd[0].k!==dois.k?x("r_seg"):p?x("r_meu"):zr&&c.lista.every(function(m){return m.zona===um.zona})?x("r_melhorz",{z:z(um.zona)}):x("r_melhor")});
  var aviso=c.aviso;
  if(c.lista.length===1)aviso=(aviso?aviso+" ":"")+x("uma");
  else if(um&&!dois&&p)aviso=(aviso?aviso+" ":"")+x("semposs");
  return{cards:cards,aviso:aviso,conta:conta};
}

// ---- desenho ----
function premiosMissao(m){
  var peso=function(l){return l.tipo==="vbucks"?0:l.raridade==="mítico"?1:l.raridade==="lendário"&&COM_RAR.indexOf(l.tipo)>=0?2:ehMult(l)?3:4};
  var L=m.linhas.slice().sort(function(a,b){return peso(a)-peso(b)}),h="";
  L.slice(0,3).forEach(function(l){
    var src=fotoSrc(l),q=l.tipo==="vbucks"?l.vbucks:(Number(l.quantidade)>1?(ehMult(l)?l.quantidade+"x":num(l.quantidade)):"");
    h+='<span class="d-pr">'+(src?'<img src="'+esc(src)+'" alt="" loading="lazy" onerror="this.remove()">':"")+(q?"<b>"+esc(q)+"</b> ":"")+esc(l.tipo==="vbucks"?"V-Bucks":nNome(l.nome))+'</span>'});
  if(L.length>3)h+='<span class="d-pr">+'+(L.length-3)+'</span>';
  return h;
}
var SVG={
 rifle:'<path d="M3 26h34l3-4h18v7H44l-3 5h-8l-3 12h-8l3-12H18l-6 8H4z"/>',
 smg:'<path d="M10 22h40v9H38v14h-8V31h-6l-4 10h-8l3-10h-5z"/><path d="M50 25h8"/>',
 shotgun:'<path d="M3 30l14-6h42v6H34l-2 6H22l-9 9H5l6-11H3z"/><path d="M34 34h18"/>',
 pistol:'<path d="M10 18h44v12H34l-2 6h-8l-4 16H9l5-22h-4z"/>',
 sniper:'<path d="M3 34h20l4-4h34v5H40l-3 5h-9l-4 10h-7l3-10H3z"/><path d="M22 22h22v5H22zM28 27v3M39 27v3"/>',
 melee:'<path d="M14 54L42 22M36 10c10 0 18 8 18 18l-10-2-10-10z"/>',
 trap:'<path d="M6 50h52M10 50l6-22 6 22M26 50l6-30 6 30M42 50l6-22 6 22"/>',
 safe:'<rect x="8" y="10" width="48" height="42" rx="5"/><circle cx="32" cy="31" r="11"/><path d="M32 20v6M32 36v6M21 31h6M37 31h6M14 52v5M50 52v5"/>',
 chest:'<path d="M8 28c0-10 8-16 24-16s24 6 24 16v24H8z"/><path d="M8 30h48"/><rect x="27" y="26" width="10" height="12" rx="2"/>',
 rural:'<path d="M8 54V28l10-14h28l10 14v26zM24 54V36h16v18M24 36l16 18M40 36L24 54"/>',
 map:'<path d="M6 14l16-6 20 6 16-6v42l-16 6-20-6-16 6zM22 8v42M42 14v42"/>'};
var ICONE={"husk-assault-rifle":"rifle","husk-smg":"smg","husk-shotgun":"shotgun","husk-pistol":"pistol","husk-sniper":"sniper","husk-melee":"melee","husk-trap":"trap","playing-it-safe":"safe","lost-treasures":"chest","scouting-rural":"rural","exploration-party":"map"};
var RET={constructor:"Constructor-HID-Constructor-009-SR-T01-L",ninja:"Ninja-HID-Ninja-008-SR-T01-L",outlander:"Outlander-HID-Outlander-010-SR-T01-L",soldier:"Soldier-HID-Commando-009-SR-T01-L"};
function ret(k,c){return '<img'+(c?' class="'+c+'"':"")+' src="img/fotos/T-'+RET[k]+'.webp" alt="" loading="lazy">'}
// capa desenhada para quem nao tem foto: heroi, simbolo do jogo ou desenho do item, com a meta em amarelo
function capa(d){
  var id=d.id,m,h;
  if((m=id.match(/-(constructor|ninja|outlander|soldier)$/)))h=ret(m[1],"d-ret");
  else if(/(-any|-veteran)$/.test(id))h='<span class="d-mos">'+Object.keys(RET).map(function(k){return ret(k)}).join("")+'</span>';
  else if(id==="radar-tower")h='<img class="d-sim" src="img/missoes/radar.webp" alt="">';
  else if(id==="party-of-25"||id==="all-together-now")h='<img class="d-sim" src="img/missoes/resgate.webp" alt="">';
  else h='<svg viewBox="0 0 64 64" aria-hidden="true">'+(SVG[ICONE[id]]||SVG.map)+'</svg>';
  return '<span class="d-capa">'+h+'<i>'+d.quantidade+'</i></span>';
}
function mini(d){return d.foto?'<img class="d-ft" src="img/diarias/mini/'+d.id+'.webp" alt="" loading="lazy">':capa(d)}
function curto(d){return LANG==="en"?d.curto_en:d.curto}
function curtoMinha(d){var g=d.grupo==="exterminio"||d.grupo==="especialista";return(g?G[d.grupo][LANG==="en"?1:0]+" · ":"")+curto(d)}
function tarefa(d){return pede(d).replace(/ em missões bem-sucedidas| com qualquer herói| in successful missions| with any hero/g,"")}
function zonaSelo(d){
  if(d.grupo!=="destruicao")return "";
  var k=d.zona_preferida||(d.zonas[0]!=="qualquer"?d.zonas[0]:null);
  return k?'<span class="d-zona">'+z(k)+'</span>':"";
}
function progresso(d){
  var v=S.p[d.id]||0,q=d.quantidade,passo=q>=300?50:q>=100?25:q>=20?5:1;
  return '<div class="d-prog" data-id="'+d.id+'"><button type="button" data-a="menos" data-n="'+passo+'" aria-label="-'+passo+'">−'+(passo>1?passo:"")+'</button><span><input type="number" inputmode="numeric" min="0" max="'+q+'" value="'+v+'" aria-label="'+esc(curto(d))+'"> / '+q+'</span><button type="button" data-a="mais" data-n="'+passo+'" aria-label="+'+passo+'">+'+(passo>1?passo:"")+'</button><i style="width:'+Math.round(v/q*100)+'%"></i></div>';
}
function bloco(d){
  var marcada=S.m.indexOf(d.id)>=0;
  return '<button type="button" class="d-bl g-'+d.grupo+(marcada?" marcada":"")+'" data-abre="'+d.id+'"><span class="d-img">'+mini(d)+zonaSelo(d)+'<em aria-label="'+d.recompensa+' V-Bucks"><img class="d-ic" src="img/icones/vbucks.webp" alt="">'+d.recompensa+'</em>'+(marcada?'<u>✓</u>':"")+'</span><b>'+esc(curto(d))+'</b><small>'+esc(tarefa(d))+'</small></button>';
}
function minha(d){
  return '<div class="d-card g-'+d.grupo+'"><button type="button" class="d-linha" data-abre="'+d.id+'"><span class="d-mini">'+mini(d)+'</span><span><b>'+esc(curtoMinha(d))+'</b><span>'+esc(tarefa(d))+'</span><em>'+x("ver_onde")+' ›</em></span></button>'+progresso(d)+'</div>';
}
function alvoD(d){return norm([d.nome_en,d.nome_pt,d.curto,d.curto_en,d.pede,d.pede_en].join(" "))}
function lista(){
  var ps=norm(busca).split(" ").filter(Boolean),parecido=false;
  var doGrupo=LISTA.filter(function(d){return !grupo||d.grupo===grupo});
  var L=doGrupo.filter(function(d){var a=alvoD(d);return ps.every(function(w){return a.indexOf(w)>=0})});
  if(!L.length&&ps.length){   // erro de digitacao: aceita 1 letra errada (2 em palavra comprida)
    L=doGrupo.filter(function(d){var v=alvoD(d).split(" ");return ps.every(function(w){return v.some(function(u){return u.indexOf(w)>=0||w.length>3&&dist(w,u)<=(w.length>7?2:1)})})});parecido=L.length>0}
  var h="";
  Object.keys(G).forEach(function(g){var l=L.filter(function(d){return d.grupo===g});if(l.length)h+='<h3>'+G[g][LANG==="en"?1:0]+' <span class="d-n">'+l.length+'</span></h3><div class="d-grid">'+l.map(bloco).join("")+'</div>'});
  if(parecido)h='<p class="res">'+x("parecido",{b:esc(busca)})+'</p>'+h;
  var fil=!!(busca||grupo);
  $("dTit").innerHTML=fil?x("parte",{n:L.length,t:LISTA.length})+' <button type="button" class="chip" data-limpa="tudo">'+x("limpart")+' ✕</button>':x("todas",{n:LISTA.length});
  $("dList").innerHTML=h||'<div class="vazio">'+x(grupo?"nadag":"nada",{b:esc(busca),g:grupo?G[grupo][LANG==="en"?1:0]:""})+'<button type="button" class="mais" data-limpa="busca">'+x("limpar")+'</button></div>';
}
function poe(g,b){grupo=G[g]?g:"";busca=b.trim().slice(0,60);if($("dBusca").value.trim()!==busca)$("dBusca").value=busca}
function guia(){
  $("dGuia").innerHTML=Object.keys(G).map(function(g){return '<h4>'+G[g][LANG==="en"?1:0]+'</h4>'+LISTA.filter(function(d){return d.grupo===g}).map(function(d){return '<p><b>'+esc(nome(d))+'</b>: '+esc(pede(d))+'. '+esc(onde(d))+'</p>'}).join("")}).join("");
}
function desenhar(){
  if(!LISTA){if(erro)$("dList").innerHTML='<div class="vazio">'+x("erro")+'</div>';return}
  $("dIntro").textContent=x("intro");$("dRegra").textContent=x("sugestoes")+" "+x("regra");$("dBusca").placeholder=x("busca");$("dBusca").setAttribute("aria-label",x("busca"));
  $("dComoT").textContent=x("como");$("dGuiaT").textContent=x("guia");
  $("dPremio").innerHTML=icones(x("premio"));
  var minhas=S.m.map(porId).filter(Boolean);
  $("dMinhas").innerHTML=minhas.length?'<h3>'+x("suas")+' <span class="d-n">'+minhas.length+'/'+MAX+'</span></h3><div class="d-minhas">'+minhas.map(minha).join("")+'</div>':"";
  var h="";[""].concat(Object.keys(G)).forEach(function(g){h+='<button type="button" class="chip'+(grupo===g?" on":"")+'" aria-pressed="'+(grupo===g)+'" data-g="'+g+'">'+(g?G[g][LANG==="en"?1:0]:x("todos"))+'</button>'});
  $("dGrupos").innerHTML=h;
  lista();guia();
  if(aberta&&!$("folha").hidden&&$("dDet"))detalheDiaria(aberta,true);
  if(!$("diariasTab").hidden)document.title=x("titulo");
}
function frases(s){return s.split(/(?<=\.)\s+(?=\S)/)}
function detalheDiaria(id,manter){
  var d=porId(id);if(!d)return;aberta=id;MISSOES_ABERTAS={};
  var f=$("folhac"),y=manter?f.scrollTop:0,marcada=S.m.indexOf(id)>=0,mais=manter&&f.querySelector(".d-vm")&&f.querySelector(".d-vm").open;
  var h='<div id="dDet"></div><div class="d-x"><button class="fx" id="fechar" aria-label="'+t("fechar")+'">✕</button></div>';
  h+='<div class="d-hero g-'+d.grupo+(d.alta?" alta":"")+'">'+(d.foto?'<button type="button" class="d-ampliar" aria-label="'+x("ampliar")+'"><img class="d-ft" src="img/diarias/'+d.foto+'" alt="'+esc(curto(d))+'"></button>':capa(d))+'</div>';
  if(d.foto)h+='<p class="d-leg">'+esc(LANG==="en"?d.legenda_en:d.legenda)+'</p>';
  h+='<h2 class="d-nome">'+esc(curtoMinha(d))+'</h2><p class="d-oficial">'+esc(nome(d))+'</p><p class="d-pede">'+esc(pede(d))+'</p><p class="d-premio">'+icones(esc(premio(d)))+'</p>';
  var fr=frases(onde(d));
  h+='<div class="d-onde"><b>'+x("onde")+':</b> '+esc(fr[0])+(fr.length>1?'<details class="d-vm"'+(mais?" open":"")+'><summary>'+x("mais")+'</summary><ul>'+fr.slice(1).map(function(a){return '<li>'+esc(a)+'</li>'}).join("")+'</ul></details>':"")+'</div>';
  if(d.dica)h+='<p class="d-dica"><b>'+x("dica")+':</b> '+esc(LANG==="en"?d.dica_en:d.dica)+'</p>';
  h+='<h3>'+x("hoje")+'</h3>';
  var M=missoes();
  if(!M)h+='<div class="aviso">'+x("semdia")+'</div>';
  else{
    var o=opcoes(d,M);
    if(o.aviso)h+='<div class="aviso">'+esc(o.aviso)+'</div>';
    h+=o.cards.map(function(c){return cardMissao(c,o.conta)}).join("");
    if(d.grupo==="exterminio")h+='<p class="d-dica">'+x("resist")+'</p>';
    h+='<label class="d-poder">'+x("meup")+' <input id="dPoder" type="number" inputmode="numeric" min="1" max="160" value="'+(poderMeu()||"")+'"></label><p class="mini">'+x("nota")+'</p>';
  }
  var est=d.id==="radar-tower"?x("uma_rede"):/^\d|^umas/.test(d.estimativa_missoes)?x("est",{e:LANG==="en"?d.estimativa_missoes.replace("umas ","about ").replace(" a "," to ").replace(" no mínimo"," at least"):d.estimativa_missoes.replace(" no mínimo"," ou mais")}):"";
  if(est)h+='<p class="mini">'+est+'</p>';
  if(marcada)h+='<button type="button" class="d-tirar" data-tirar="'+id+'">'+x("tirar")+'</button>';
  // barra presa no rodape da folha: marcar, ou o contador de quem ja marcou
  h+='<div class="d-pe"><div class="d-msg" id="dMsg" aria-live="polite"></div>'+(marcada?progresso(d)+'<button type="button" class="d-concluir" data-concluir="'+id+'">'+x("concluir")+'</button>':'<button type="button" class="d-marcar" data-marca="'+id+'">'+x("marcar")+'</button>')+'</div>';
  f.innerHTML=h;f.setAttribute("role","dialog");f.setAttribute("aria-modal","true");f.setAttribute("aria-label",curtoMinha(d));
  $("folha").hidden=false;document.body.style.overflow="hidden";f.scrollTop=y;
}
function cardMissao(c,conta){
  var m=c.m,s=simb(m.missao),n=conta[m.k]||0;
  MISSOES_ABERTAS[m.k]=m.linhas[0];
  return '<button type="button" class="d-mis'+(c.facil?" d-facil":"")+'" data-mis="'+esc(m.k)+'"><span class="d-tit">'+c.t+(n>1?' <i class="d-res">'+x("resolve",{n:n})+'</i>':"")+'</span>'
   +'<span class="d-l1">'+(s?'<img src="img/missoes/'+s+'.webp" alt="">':"")+'<span><b>'+esc(missaoNome(m.missao))+'</b><small>'+esc(mapaNome(m.mapa||""))+(m.zona?" · "+x("zona",{z:z(m.zona)}):"")+'</small></span><span class="pow">'+m.poder+'<small>'+t("poder")+'</small></span></span>'
   +'<span class="d-prs">'+premiosMissao(m)+'</span><small class="d-why">'+c.r+'</small></button>';
}
// ---- avisos com desfazer ----
var avisoTimer=null;
function aviso(txt,desfazer){
  var el=$("dToast");
  if(!el){el=document.createElement("div");el.id="dToast";el.setAttribute("aria-live","polite");document.body.appendChild(el)}
  el.innerHTML='<span>'+esc(txt)+'</span><button type="button">'+x("desfazer")+'</button>';el.hidden=false;
  el.querySelector("button").onclick=function(){el.hidden=true;desfazer()};
  clearTimeout(avisoTimer);avisoTimer=setTimeout(function(){el.hidden=true},8000);
}
function marcar(id){
  if(S.m.length>=MAX){$("dMsg").textContent=x("cheio");return false}
  S.m.push(id);gc("diaria/marcar/"+id);salvar();return true;
}
function remover(id){
  var i=S.m.indexOf(id);if(i<0)return function(){};
  var p=S.p[id];S.m.splice(i,1);delete S.p[id];salvar();
  return function(){if(S.m.indexOf(id)<0&&S.m.length<MAX){S.m.splice(i,0,id);if(p)S.p[id]=p;salvar();desenhar()}};
}
function mudaProg(id,v){var d=porId(id);S.p[id]=Math.max(0,Math.min(d.quantidade,Math.round(v)||0));salvar()}
// ---- botao voltar do celular: fecha a folha, ou volta da missao para a diaria ----
function abrir(id){
  gravaURL();var st=history.state;
  if(st&&st.diaria)history.replaceState({diaria:id},"");else history.pushState({diaria:id},"");
  detalheDiaria(id);
}
function verMissao(l){
  var id=aberta;
  if(e.dia!==e.ultimoDia)trocarDia(e.ultimoDia);
  history.pushState({diaria:id,missao:1},"");aberta=null;detalhe(l);
  $("folhac").insertAdjacentHTML("afterbegin",'<button type="button" class="d-voltar">← '+x("voltar")+'</button>');$("folhac").scrollTop=0;
}
window.addEventListener("popstate",function(){
  var st=history.state;
  if(st&&st.diaria&&!st.missao&&LISTA)detalheDiaria(st.diaria);
  else if(!st&&!$("folha").hidden){aberta=null;fecharFolha()}
});
new MutationObserver(function(){   // fechou pelo X, por fora ou arrastando: tira a entrada do historico
  var st=history.state;
  if($("folha").hidden&&st&&st.diaria){aberta=null;history.go(st.missao?-2:-1)}
}).observe($("folha"),{attributes:true,attributeFilter:["hidden"]});

function clique(ev){
  var el;
  if((el=ev.target.closest("[data-a][data-n]"))){var id=el.parentNode.dataset.id;mudaProg(id,(S.p[id]||0)+(el.dataset.a==="mais"?1:-1)*Number(el.dataset.n));desenhar();return true}
  if((el=ev.target.closest("[data-marca]"))){if(marcar(el.dataset.marca))desenhar();return true}
  if((el=ev.target.closest("[data-tirar]"))){var r=el.dataset.tirar;if(S.p[r]>0&&!confirm(x("confirma")))return true;remover(r);desenhar();return true}
  if((el=ev.target.closest("[data-concluir]"))){var c=el.dataset.concluir;gc("diaria/concluir/"+c);var volta=remover(c);desenhar();aviso(x("feita"),volta);return true}
  if(ev.target.closest(".d-voltar")){history.back();return true}
  if(ev.target.closest(".d-ampliar")){ev.target.closest(".d-hero").classList.toggle("inteira");return true}
  if((el=ev.target.closest("[data-mis]"))){var l=MISSOES_ABERTAS[el.dataset.mis];if(l)verMissao(l);return true}
  if((el=ev.target.closest("[data-abre]"))){gc("diaria/abrir/"+el.dataset.abre);abrir(el.dataset.abre);return true}
}
$("diariasTab").addEventListener("click",function(ev){
  if(clique(ev))return;var el;
  if((el=ev.target.closest("[data-g]"))){grupo=el.dataset.g;desenhar();gravaURL()}
  else if((el=ev.target.closest("[data-limpa]"))){poe(el.dataset.limpa==="tudo"?"":grupo,"");desenhar();gravaURL()}
});
$("folha").addEventListener("click",function(ev){if($("dDet")||ev.target.closest(".d-voltar"))clique(ev)});
document.addEventListener("change",function(ev){
  var el=ev.target,p=el.closest&&el.closest(".d-prog");
  if(p){mudaProg(p.dataset.id,el.value);desenhar()}
  else if(el.id==="dPoder"){var v=Math.round(Number(el.value));S.poder=v>=1?Math.min(v,160):null;salvar();detalheDiaria(aberta,true)}
});
$("dBusca").addEventListener("input",function(){busca=this.value.trim();if(LISTA)lista();marcaURL()});
fetch("diarias.json").then(function(r){if(!r.ok)throw 0;return r.json()}).then(function(d){LISTA=d;try{localStorage.setItem("diarias2",JSON.stringify(d))}catch(err){}desenhar()})
 .catch(function(){try{LISTA=JSON.parse(localStorage.getItem("diarias2"))}catch(err){}erro=!LISTA;desenhar()});
return{desenhar:desenhar,filtro:function(){return{grupo:grupo,busca:busca}},aplicar:function(g,b){if(g===grupo&&b===busca)return;poe(g,b);if(LISTA)desenhar()}};
})();
