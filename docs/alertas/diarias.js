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
 intro:["Marque as suas diárias. O Radar mostra a missão fácil e a de melhor recompensa para fazer cada uma hoje. As sugestões valem até às 21h.","Mark your dailies. Radar shows the easy mission and the best reward mission for each one today. Suggestions are valid until 9 PM (Brasília)."],
 regra:["Chega 1 diária por dia, dá para guardar 3 e trocar 1. Além do valor abaixo, a diária dá ouro e XP do Passe.","You get 1 daily per day, can hold 3 and replace 1. Dailies also give gold and Battle Pass XP."],
 fund:["Sou Fundador","Founder"],nfund:["Não sou Fundador","Not a Founder"],
 suas:["Suas diárias","Your dailies"],todas:["As {n} diárias","All {n} dailies"],todos:["Todas","All"],busca:["Buscar diária (ex.: urso, bombeiro)","Search daily (e.g. teddy, fire truck)"],
 nada:["Nenhuma diária com essa busca.","No daily matches that search."],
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
function premio(d){
  var v=d.recompensa,b=v+" "+x("bil");
  return S.f===true?v+" V-Bucks + "+b:S.f===false?b:v+" V-Bucks ("+x("fundador")+") · "+b;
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
  if(um)cards.push({m:um,t:x("facil"),r:zr?x("r_menorz",{z:z(um.zona)}):x("r_menor")});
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
function cardMissao(c,conta){
  var m=c.m,s=simb(m.missao),n=conta[m.k]||0;
  MISSOES_ABERTAS[m.k]=m.linhas[0];
  return '<button type="button" class="d-mis" data-mis="'+esc(m.k)+'"><span class="d-tit">'+c.t+(n>1?' <i class="d-res">'+x("resolve",{n:n})+'</i>':"")+'</span>'
   +'<span class="d-l1">'+(s?'<img src="img/missoes/'+s+'.webp" alt="">':"")+'<span><b>'+esc(missaoNome(m.missao))+'</b><small>'+esc(mapaNome(m.mapa||""))+(m.zona?" · "+x("zona",{z:z(m.zona)}):"")+'</small></span><span class="pow">'+m.poder+'<small>'+t("poder")+'</small></span></span>'
   +'<span class="d-prs">'+premiosMissao(m)+'</span><small class="d-why">'+c.r+'</small></button>';
}
function progresso(d){
  var v=S.p[d.id]||0,q=d.quantidade,passo=q>=300?50:q>=100?25:q>=20?5:1;
  return '<div class="d-prog" data-id="'+d.id+'"><button type="button" data-a="menos" data-n="'+passo+'" aria-label="-'+passo+'">−'+(passo>1?passo:"")+'</button><span><input type="number" inputmode="numeric" min="0" max="'+q+'" value="'+v+'" aria-label="'+esc(nome(d))+'"> / '+q+'</span><button type="button" data-a="mais" data-n="'+passo+'" aria-label="+'+passo+'">+'+(passo>1?passo:"")+'</button><i style="width:'+Math.round(v/q*100)+'%"></i></div>';
}
function cartaoDiaria(d,minha){
  var marcada=S.m.indexOf(d.id)>=0;
  return '<div class="d-card'+(minha?" minha":marcada?" marcada":"")+'"><button type="button" class="d-abre" data-abre="'+d.id+'"><b>'+esc(nome(d))+'</b><span>'+esc(pede(d))+'</span><em>'+esc(premio(d))+'</em>'
   +(minha?"":'<small>'+esc(onde(d))+'</small>')+'</button>'+(minha?progresso(d):"")+'</div>';
}
function lista(){
  var b=sem(busca.toLowerCase());
  var L=LISTA.filter(function(d){return(!grupo||d.grupo===grupo)&&(!b||sem((d.nome_en+" "+(d.nome_pt||"")+" "+d.pede+" "+d.pede_en).toLowerCase()).indexOf(b)>=0)});
  var h="";
  Object.keys(G).forEach(function(g){var l=L.filter(function(d){return d.grupo===g});if(l.length)h+='<h3>'+G[g][LANG==="en"?1:0]+' <span class="d-n">'+l.length+'</span></h3><div class="d-grid">'+l.map(function(d){return cartaoDiaria(d)}).join("")+'</div>'});
  $("dList").innerHTML=h||'<div class="vazio">'+x("nada")+'</div>';
}
function desenhar(){
  if(!LISTA){if(erro)$("dList").innerHTML='<div class="vazio">'+x("erro")+'</div>';return}
  $("dIntro").textContent=x("intro");$("dRegra").textContent=x("regra");$("dBusca").placeholder=x("busca");$("dBusca").setAttribute("aria-label",x("busca"));
  $("dFund").innerHTML='<button type="button" data-f="1" class="'+(S.f===true?"on":"")+'">'+x("fund")+'</button><button type="button" data-f="0" class="'+(S.f===false?"on":"")+'">'+x("nfund")+'</button>';
  var minhas=S.m.map(porId).filter(Boolean);
  $("dMinhas").innerHTML=minhas.length?'<h3>'+x("suas")+' <span class="d-n">'+minhas.length+'/'+MAX+'</span></h3><div class="d-grid">'+minhas.map(function(d){return cartaoDiaria(d,true)}).join("")+'</div>':"";
  $("dTit").textContent=x("todas",{n:LISTA.length});
  var h='<span class="chip'+(grupo?"":" on")+'" data-g="">'+x("todos")+'</span>';
  Object.keys(G).forEach(function(g){h+='<span class="chip'+(grupo===g?" on":"")+'" data-g="'+g+'">'+G[g][LANG==="en"?1:0]+'</span>'});
  $("dGrupos").innerHTML=h;
  lista();
  if(aberta&&!$("folha").hidden&&$("dDet"))detalheDiaria(aberta,true);
  if(!$("diariasTab").hidden)document.title=x("titulo");
}
function detalheDiaria(id,manter){
  var d=porId(id);if(!d)return;aberta=id;MISSOES_ABERTAS={};
  var f=$("folhac"),y=manter?f.scrollTop:0,marcada=S.m.indexOf(id)>=0;
  var h='<div class="fh" id="dDet"><div><b>'+esc(nome(d))+'</b><small>'+esc(premio(d))+'</small></div><button class="fx" id="fechar" aria-label="'+t("fechar")+'">✕</button></div>';
  h+='<div class="d-topo"><p class="d-pede">'+esc(pede(d))+'</p>'+(marcada?'<button type="button" class="d-marcar sim" data-ir="1">✓ '+x("marcada")+' ↓</button>':'<button type="button" class="d-marcar" data-marca="'+id+'">'+x("marcar")+'</button>')+'</div><div class="d-msg" id="dMsg"></div>';
  h+='<h3>'+x("hoje")+'</h3>';
  var M=missoes();
  if(!M)h+='<div class="aviso">'+x("semdia")+'</div>';
  else{
    var o=opcoes(d,M);
    if(o.aviso)h+='<div class="aviso">'+esc(o.aviso)+'</div>';
    h+=o.cards.map(function(c){return cardMissao(c,o.conta)}).join("");
    h+='<label class="d-poder">'+x("meup")+' <input id="dPoder" type="number" inputmode="numeric" min="1" max="160" value="'+(poderMeu()||"")+'"></label><p class="mini">'+x("nota")+'</p>';
  }
  if(marcada)h+='<div id="dMeu">'+progresso(d)+'<button type="button" class="d-concluir" data-concluir="'+id+'">'+x("concluir")+'</button><button type="button" class="d-tirar" data-marca="'+id+'">'+x("tirar")+'</button></div>';
  if(d.foto)h+='<figure class="d-foto"><img src="img/diarias/'+d.foto+'" alt="'+esc(nome(d))+'" loading="lazy" onerror="this.parentNode.remove()"><figcaption>'+esc(LANG==="en"?d.legenda_en:d.legenda)+'</figcaption></figure>';
  h+='<p class="d-onde"><b>'+x("onde")+':</b> '+esc(onde(d))+(d.id==="radar-tower"?'<br><span class="mini">'+x("uma_rede")+'</span>':/^\d|^umas/.test(d.estimativa_missoes)?'<br><span class="mini">'+x("est",{e:LANG==="en"?d.estimativa_missoes.replace("na Rede de Radares","in Build the Radar Grid").replace("umas ","about ").replace(" a "," to ").replace(" no mínimo"," at least"):d.estimativa_missoes.replace(" no mínimo"," ou mais")})+'</span>':"")+'</p>';
  f.innerHTML=h;$("folha").hidden=false;document.body.style.overflow="hidden";f.scrollTop=y;
}
function marcar(id){
  var i=S.m.indexOf(id);
  if(i>=0){S.m.splice(i,1);delete S.p[id]}
  else if(S.m.length>=MAX){$("dMsg").textContent=x("cheio");return false}
  else{S.m.push(id);gc("diaria/marcar/"+id)}
  salvar();return true;
}
function mudaProg(id,v){var d=porId(id);S.p[id]=Math.max(0,Math.min(d.quantidade,Math.round(v)||0));salvar()}
function clique(ev){
  var el;
  if((el=ev.target.closest("[data-a][data-n]"))){var id=el.parentNode.dataset.id;mudaProg(id,(S.p[id]||0)+(el.dataset.a==="mais"?1:-1)*Number(el.dataset.n));desenhar();return true}
  if(ev.target.closest("[data-ir]")){$("dMeu").scrollIntoView({behavior:"smooth",block:"center"});return true}
  if((el=ev.target.closest("[data-marca]"))){if(marcar(el.dataset.marca)){detalheDiaria(el.dataset.marca,true);desenhar()}return true}
  if((el=ev.target.closest("[data-concluir]"))){var c=el.dataset.concluir;gc("diaria/concluir/"+c);marcar(c);desenhar();detalheDiaria(c,true);$("dMsg").textContent=x("feita");return true}
  if((el=ev.target.closest("[data-mis]"))){var l=MISSOES_ABERTAS[el.dataset.mis];if(l){if(e.dia!==e.ultimoDia)trocarDia(e.ultimoDia);aberta=null;detalhe(l);$("folhac").scrollTop=0}return true}
  if((el=ev.target.closest("[data-abre]"))){gc("diaria/abrir/"+el.dataset.abre);detalheDiaria(el.dataset.abre);return true}
}
$("diariasTab").addEventListener("click",function(ev){
  if(clique(ev))return;var el;
  if((el=ev.target.closest("[data-f]"))){var v=el.dataset.f==="1";S.f=S.f===v?null:v;salvar();desenhar()}
  else if((el=ev.target.closest("[data-g]"))){grupo=el.dataset.g;desenhar()}
});
$("folha").addEventListener("click",function(ev){if($("dDet"))clique(ev)});
document.addEventListener("change",function(ev){
  var el=ev.target,p=el.closest&&el.closest(".d-prog");
  if(p){mudaProg(p.dataset.id,el.value);desenhar()}
  else if(el.id==="dPoder"){var v=Math.round(Number(el.value));S.poder=v>=1?Math.min(v,160):null;salvar();detalheDiaria(aberta,true)}
});
$("dBusca").addEventListener("input",function(){busca=this.value.trim();if(LISTA)lista()});
fetch("diarias.json").then(function(r){if(!r.ok)throw 0;return r.json()}).then(function(d){LISTA=d;try{localStorage.setItem("diarias",JSON.stringify(d))}catch(err){}desenhar()})
 .catch(function(){try{LISTA=JSON.parse(localStorage.getItem("diarias"))}catch(err){}erro=!LISTA;desenhar()});
return{desenhar:desenhar};
})();
