(function(){
"use strict";
var $=function(s,r){return (r||document).querySelector(s)},$$=function(s,r){return Array.prototype.slice.call((r||document).querySelectorAll(s))};
function esc(s){return String(s==null?"":s).replace(/[&<>"']/g,function(c){return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]})}
function api(path,data){
  return fetch(path,{method:"POST",headers:{"content-type":"application/json"},body:JSON.stringify(data)}).then(function(r){
    return r.json().catch(function(){return {error:"Server error "+r.status}}).then(function(j){if(!r.ok||j.error)throw new Error(j.error||("HTTP "+r.status));return j})});
}
var KIND={company:"Company",case_study:"Case study",concept:"Concept",book:"Book",person:"Person",agency:"Agency",ad_campaign:"Ad campaign",campaign:"Campaign",election:"Election",ballot:"Ballot measure",vc_firm:"VC firm",essay:"Essay",podcast:"Podcast",article:"Article",framework:"Framework"};
var SEC={business:"Business",politics:"Politics",advertising:"Advertising"};
var OUT={success:"Worked",failure:"Failed",mixed:"Mixed",ongoing:"Ongoing",neutral:""};
var ENT={};
function remember(e){if(e&&e.id)ENT[e.id]=e;return e}
function srcLinks(srcs){return (srcs||[]).map(function(s){return '<a href="'+esc(s.url)+'" target="_blank" rel="noopener">'+esc(s.label||"Source")+' \u2197</a>'}).join(" ")}
function meta(e){
  var bits=[KIND[e.kind]||e.kind,SEC[e.vertical]];if(e.vc)bits.push("VC");if(e.show)bits.push(e.show);if(e.year)bits.push(e.year);
  var o=OUT[e.outcome];return '<span class="badge">'+esc(bits.filter(Boolean).join(" \u00b7 "))+'</span>'+(o?'<span class="oc '+esc(e.outcome)+'">'+o+'</span>':'');
}
function evChips(ids,refs){
  return (ids||[]).map(function(id){var r=refs[id]||ENT[id];if(!r)return "";var s=(r.sources||[])[0];var t=r.title||"";
    return s?'<a class="evc" href="'+esc(s.url)+'" target="_blank" rel="noopener" title="'+esc(t)+'">'+esc(t.length>48?t.slice(0,46)+"\u2026":t)+'</a>':""}).join("");
}
function bar(v){v=Math.max(0,Math.min(100,v|0));return '<span class="appl" title="Applicability '+v+'/100"><i style="width:'+v+'%"></i></span><span class="applv">'+v+'</span>'}

/* ---------- matcher ---------- */
var form=$("#match"),res=$("#results"),state={profile:null,ids:[],refs:{}},busy=false;
function mode(){return $("input[name=mode]:checked").value}
function steps(active,note){
  var S=["Reading the site","Profiling","Searching the archive","Ranking insights"];
  return '<ol class="steps">'+S.map(function(s,i){return '<li class="'+(i<active?"done":i===active?"on":"")+'">'+s+'</li>'}).join("")+'</ol>'+(note?'<p class="notice">'+esc(note)+'</p>':'');
}
function profileCard(r){
  var p=r.profile;var tags=function(arr,cls){return (arr||[]).map(function(t){return '<span class="tag'+(cls?" "+cls:"")+'">'+esc(t)+'</span>'}).join("")};
  var basis={website:"Read from the website"+(r.pages_read&&r.pages_read.length>1?" ("+r.pages_read.length+" pages)":""),web_research:"Site couldn't be read, so this profile comes from web search",wikipedia:"Site couldn't be read, so this profile comes from its Wikipedia article",description:"From your description"}[r.basis]||r.basis;
  return '<div class="prof"><div class="rtop"><span class="badge">'+esc(SEC[p.vertical]||p.vertical)+(p.is_vc?" \u00b7 VC":"")+'</span><span class="badge">'+esc(basis)+'</span></div>'+
   '<h2>'+esc(p.name)+'</h2><p class="rsum">'+esc(p.one_liner)+'</p>'+
   '<dl class="pgrid"><div><dt>Offer</dt><dd>'+esc(p.offer)+'</dd></div><div><dt>Customer</dt><dd>'+esc(p.customer)+'</dd></div>'+(p.pricing?'<div><dt>Pricing</dt><dd>'+esc(p.pricing)+'</dd></div>':'')+'</dl>'+
   '<div class="tags">'+tags(p.industries,"hit")+tags(p.business_models)+tags(p.gtm)+tags(p.stages)+'</div>'+
   '<p class="fine"><b>Likely challenges:</b> '+esc((p.challenges||[]).join(", "))+'</p></div>';
}
function run(url,desc){
  if(busy)return;busy=true;$("#go").disabled=true;
  res.hidden=false;state={profile:null,ids:[],refs:{}};
  res.innerHTML=steps(url?0:1);
  var t1=setTimeout(function(){if(busy&&!state.profile)res.innerHTML=steps(1)},2500);
  api("/api/analyze",{url:url,description:desc,mode:mode()}).then(function(a){
    clearTimeout(t1);state.profile=a.profile;
    res.innerHTML=profileCard(a)+'<div id="rs">'+steps(2)+'</div>';
    if(a.fetch_error&&a.basis!=="website")$("#rs").insertAdjacentHTML("beforebegin",'<p class="notice">We couldn\u2019t read '+esc(url)+' directly ('+esc(a.fetch_error)+').'+(a.basis==="web_research"?" Used web search instead.":" Add a one-line description for better results.")+'</p>');
    return api("/api/match",{profile:a.profile,mode:mode()});
  }).then(function(m){
    m.results.forEach(remember);state.ids=m.results.map(function(e){return e.id});
    var rs=$("#rs");rs.innerHTML=steps(3,"Found "+m.results.length+" candidates in "+m.corpus_size.toLocaleString()+" entries. Writing the analysis\u2026")+'<div id="syn"></div>'+allMatches(m.results);
    var ids=state.ids.slice(0,24);
    var pa=api("/api/synthesize",{profile:state.profile,ids:ids,part:"a"}),pb=api("/api/synthesize",{profile:state.profile,ids:ids,part:"b"});
    return Promise.all([pa.catch(function(e){return {error:e.message}}),pb.catch(function(e){return {error:e.message}})]);
  }).then(function(two){
    var a=two[0],b=two[1];Object.assign(state.refs,a.refs||{},b.refs||{});
    var steps_=$("#rs .steps");if(steps_)steps_.remove();var n=$("#rs > .notice");if(n)n.remove();
    $("#syn").innerHTML=synthHTML(a,b);
    chatContext();
  }).catch(function(e){
    clearTimeout(t1);res.insertAdjacentHTML("beforeend",'<p class="notice err">Something went wrong: '+esc(e.message)+'. Try again, or add a description.</p>');
    var s=$(".steps",res);if(s)s.remove();
  }).then(function(){busy=false;$("#go").disabled=false});
}
function synthHTML(a,b){
  var h="",refs=state.refs;
  if(a.headline)h+='<p class="headline">'+esc(a.headline)+'</p>';
  if(a.analogues&&a.analogues.length){
    h+='<h3 class="sec-h">What this reminds us of</h3><div class="rlist">'+a.analogues.map(function(x){var e=remember(x.entry);
      return '<article class="rcard"><div class="rtop">'+meta(e)+'<span class="strength">'+bar(x.applicability)+'</span></div><h3>'+esc(e.title)+'</h3><p class="rsum">'+esc(e.summary)+'</p>'+
      '<div class="cmp"><div><h4>Why it\u2019s similar</h4><p>'+esc(x.why_similar)+'</p></div><div><h4>Why it\u2019s different</h4><p>'+esc(x.why_different)+'</p></div></div>'+
      '<div class="lessonbox"><h4>Takeaway for you</h4><p>'+esc(x.takeaway)+'</p></div>'+
      '<details class="more"><summary>What happened</summary><p>'+esc(e.story)+'</p><ul>'+(e.lessons||[]).map(function(l){return '<li>'+esc(l)+'</li>'}).join("")+'</ul></details>'+
      '<p class="srcs"><b>Source:</b> '+srcLinks(e.sources)+'</p></article>'}).join("")+'</div>';
  }else if(a.error)h+='<p class="notice err">Analogue write-up failed ('+esc(a.error)+'). The ranked matches below still apply.</p>';
  if(b.insights&&b.insights.length){
    h+='<h3 class="sec-h">Key insights, ranked for you</h3><ol class="ins">'+b.insights.map(function(x){
      return '<li><div class="ins-h"><b>'+esc(x.insight)+'</b>'+bar(x.applicability)+'</div><p>'+esc(x.why_it_applies)+'</p><p class="act"><b>Do:</b> '+esc(x.action)+'</p><div class="evs">'+evChips(x.evidence_ids,refs)+'</div></li>'}).join("")+'</ol>';
  }else if(b.error)h+='<p class="notice err">Insight write-up failed ('+esc(b.error)+').</p>';
  if(a.risks&&a.risks.length){
    h+='<h3 class="sec-h">Risks history warns about</h3><div class="risks">'+a.risks.map(function(r){
      return '<div class="risk"><b>'+esc(r.risk)+'</b><p>'+esc(r.history)+'</p><p><span class="lbl">Warning sign</span> '+esc(r.warning_sign)+'</p><p><span class="lbl">Mitigation</span> '+esc(r.mitigation)+'</p><div class="evs">'+evChips(r.evidence_ids,refs)+'</div></div>'}).join("")+'</div>';
  }
  if(b.playbook&&b.playbook.length){
    var groups={};b.playbook.forEach(function(p){(groups[p.when]=groups[p.when]||[]).push(p)});
    h+='<h3 class="sec-h">Playbook</h3><div class="pbk">'+["This week","Next 30 days","Next 90 days","This year"].filter(function(w){return groups[w]}).map(function(w){
      return '<div><h4>'+w+'</h4><ol>'+groups[w].map(function(p){return '<li><b>'+esc(p.step)+'</b> '+esc(p.detail)+' <span class="evs">'+evChips(p.evidence_ids,refs)+'</span></li>'}).join("")+'</ol></div>'}).join("")+'</div>';
  }
  if(b.reading&&b.reading.length){
    h+='<h3 class="sec-h">Further reading &amp; listening</h3><ul class="reading">'+b.reading.map(function(r){var e=remember(r.entry);
      return '<li>'+meta(e)+' <a href="'+esc((e.sources[0]||{}).url)+'" target="_blank" rel="noopener"><b>'+esc(e.title)+'</b></a><br><span>'+esc(r.why)+'</span></li>'}).join("")+'</ul>';
  }
  return h;
}
function allMatches(list){
  return '<details class="allm"><summary>All '+list.length+' ranked matches, with scores</summary><p class="fine">Score = semantic similarity + tag overlap + keyword match + transferability + source quality + section fit + recency, then diversified. See <a href="open.html#algorithm">the algorithm</a>.</p><ol class="xl">'+
    list.map(function(e){var p=e.parts||{};
      return '<li><div>'+meta(e)+(e.slot?'<span class="tag">slot: '+esc(e.slot)+'</span>':'')+'</div><a href="'+esc((e.sources[0]||{}).url)+'" target="_blank" rel="noopener"><b>'+esc(e.title)+'</b></a><p>'+esc(e.summary)+'</p>'+
      '<p class="sc">score '+e.score+' \u00b7 semantic '+p.sem+' \u00b7 tags '+p.facet+' \u00b7 keywords '+p.lex+(e.matched_tags&&e.matched_tags.length?' \u00b7 shared: '+esc(e.matched_tags.join(", ")):'')+'</p></li>'}).join("")+'</ol></details>';
}
form.addEventListener("submit",function(ev){ev.preventDefault();var u=$("#url").value.trim(),d=$("#desc").value.trim();
  if(!u&&!d){$("#url").focus();return}
  try{var q=new URLSearchParams(location.search);u?q.set("q",u):q.delete("q");history.replaceState(null,"","?"+q.toString())}catch(e){}
  run(u,d)});
$("#clear").addEventListener("click",function(){$("#url").value="";$("#desc").value="";res.hidden=true;res.innerHTML=""});
$$(".examples button").forEach(function(b){b.addEventListener("click",function(){$("#url").value=b.getAttribute("data-url");$("#desc").value="";form.requestSubmit?form.requestSubmit():form.dispatchEvent(new Event("submit"))})});

/* ---------- explore ---------- */
var xmode="all",xt;
function xsearch(){var q=$("#q").value.trim();if(!q){$("#grid").innerHTML="";$("#count").textContent="";return}
  $("#count").textContent="Searching\u2026";
  api("/api/search",{q:q,mode:xmode,k:30}).then(function(r){
    $("#count").textContent=r.results.length+" closest of "+r.corpus_size.toLocaleString()+" entries";
    $("#grid").innerHTML=r.results.map(function(e){remember(e);return '<article class="xe"><div>'+meta(e)+'</div><h3><a href="'+esc((e.sources[0]||{}).url)+'" target="_blank" rel="noopener">'+esc(e.title)+'</a></h3><p>'+esc(e.summary)+'</p><details><summary>Story &amp; lessons</summary><p>'+esc(e.story)+'</p><ul>'+(e.lessons||[]).map(function(l){return '<li>'+esc(l)+'</li>'}).join("")+'</ul>'+(e.contrarian?'<p><b>Contrarian:</b> '+esc(e.contrarian)+'</p>':'')+'</details></article>'}).join("");
  }).catch(function(e){$("#count").textContent="Search failed: "+e.message});
}
$("#xform").addEventListener("submit",function(ev){ev.preventDefault();xsearch()});
$("#q").addEventListener("input",function(){clearTimeout(xt);xt=setTimeout(xsearch,500)});
$$("#filters .chip").forEach(function(c){c.addEventListener("click",function(){$$("#filters .chip").forEach(function(x){x.classList.remove("on")});c.classList.add("on");xmode=c.getAttribute("data-f");xsearch()})});
fetch("/api/search").then(function(r){return r.json()}).then(function(j){if(j.corpus_size){var m=j.meta||{},v=m.by_vertical||{};
  $("#explore-sub").textContent=j.corpus_size.toLocaleString()+" entries: "+(v.business||0).toLocaleString()+" business & VC, "+(v.politics||0).toLocaleString()+" politics, "+(v.advertising||0).toLocaleString()+" advertising. Search by idea, not just name.";
  $("#corpus-line").textContent="We fetch the page you paste, profile it with Google Gemini, then rank analogues from "+j.corpus_size.toLocaleString()+" sourced entries. Nothing is stored."}}).catch(function(){});

/* ---------- chat ---------- */
var log=$("#log"),hist=[];
function addMsg(html,me){var d=document.createElement("div");d.className="msg "+(me?"me":"bot");d.innerHTML=(me?"":'<span class="who">Advisor \u00b7 grounded in the archive</span>')+html;log.appendChild(d);log.scrollTop=log.scrollHeight;return d}
function fmt(text,refs){
  var h=esc(text).replace(/\*\*(.+?)\*\*/g,"<b>$1</b>").replace(/\[(e[0-9a-f]{8})\]/g,function(m,id){var r=refs[id];if(!r||!r.sources||!r.sources[0])return "";return '<a class="cite" href="'+esc(r.sources[0].url)+'" target="_blank" rel="noopener" title="'+esc(r.title)+'">['+esc(r.title.length>30?r.title.slice(0,28)+"\u2026":r.title)+']</a>'});
  return h.split(/\n{2,}/).map(function(p){if(/^\s*[-*\u2022] /m.test(p))return '<ul>'+p.split(/\n/).map(function(l){return '<li>'+l.replace(/^\s*[-*\u2022]\s*/,"")+'</li>'}).join("")+'</ul>';return '<p>'+p.replace(/\n/g,"<br>")+'</p>'}).join("");
}
var QUICK=["How do I win my first 10 customers?","Should we raise money or bootstrap?","How do agencies stop competing on price?","What makes a small-donor campaign work?","How do I write a sharper creative brief?","What usually kills companies like mine?"];
function renderQuick(){$("#quick").innerHTML=QUICK.map(function(q){return '<button type="button">'+esc(q)+'</button>'}).join("");$$("#quick button").forEach(function(b){b.addEventListener("click",function(){send(b.textContent)})})}
function chatContext(){if(state.profile)$("#chat-banner").textContent="Context: "+state.profile.name+" \u00b7 grounded in the archive \u00b7 cites sources \u00b7 not legal or financial advice"}
function send(text){text=(text||"").trim();if(!text)return;addMsg('<p>'+esc(text)+'</p>',true);hist.push({role:"user",text:text});
  var w=addMsg('<p class="typing">Searching the archive\u2026</p>');
  api("/api/chat",{messages:hist,profile:state.profile,ids:state.ids.slice(0,10)}).then(function(r){w.innerHTML='<span class="who">Advisor \u00b7 grounded in the archive</span>'+fmt(r.answer,r.refs||{});hist.push({role:"assistant",text:r.answer});log.scrollTop=log.scrollHeight})
  .catch(function(e){w.innerHTML='<span class="who">Advisor</span><p>Sorry, that failed: '+esc(e.message)+'</p>'});
}
$("#chat-form").addEventListener("submit",function(ev){ev.preventDefault();var i=$("#chat-in");send(i.value);i.value=""});
addMsg('<p>Tell me what you\u2019re stuck on. I\u2019ll answer from the archive and cite where each idea comes from.</p>');renderQuick();

/* ---------- ?q= prefill ---------- */
try{var q=new URLSearchParams(location.search).get("q");if(q){var looksUrl=/^[^\s]+\.[a-z]{2,}(\/|$)/i.test(q.trim());if(looksUrl)$("#url").value=q;else $("#desc").value=q;run(looksUrl?q:"",looksUrl?"":q)}}catch(e){}
})();
