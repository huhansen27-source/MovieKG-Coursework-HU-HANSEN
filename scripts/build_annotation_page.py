"""Create a self-contained, prediction-blinded human annotation page."""
import json
from pathlib import Path
from graph_io import ROOT
def main(directory=None,registry_path=None):
    directory=directory or ROOT/'data/annotations'
    packet=json.loads((directory/'evaluation_annotation_packet.json').read_text(encoding='utf-8'))
    registry_path=registry_path or ROOT/'outputs/task2/evaluation/frozen_work_registry.jsonl'
    registry=[json.loads(x) for x in registry_path.read_text(encoding='utf-8').splitlines() if x]
    html=r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>MovieKG Human Annotation</title>
<style>
*{box-sizing:border-box}body{font:15px/1.5 Arial,sans-serif;color:#172638;background:#f2f5f8;margin:0}
header{background:#162b42;color:white;padding:22px 28px}h1{font-size:25px;margin:0 0 5px}header p{margin:4px 0;color:#dce7f0}
main{max-width:1450px;margin:auto;padding:22px}button,input,select,textarea{font:inherit}button{cursor:pointer;border:1px solid #aebdcb;border-radius:6px;padding:8px 12px;background:white;color:#172638}
button.primary{background:#1763a8;color:white;border-color:#1763a8}button.approve{background:#1b6c49;color:white;border-color:#1b6c49}button:disabled{opacity:.45;cursor:default}
input,select,textarea{border:1px solid #b6c2ce;border-radius:5px;padding:8px;max-width:100%;background:white}input[type=text],input[type=url],textarea{width:100%}
.bar{display:flex;gap:9px;align-items:center;flex-wrap:wrap;margin-bottom:16px}.bar input{max-width:240px}.bar select{flex:1;min-width:220px}
.grid{display:grid;grid-template-columns:minmax(400px,1.45fr) minmax(330px,1fr);gap:20px}.panel{background:white;border:1px solid #dae2e9;border-radius:10px;padding:20px;margin-bottom:16px}
h2{font-size:19px;margin:0 0 10px}h3{font-size:16px;margin:15px 0 8px}.meta,.small{font-size:13px;color:#536579}
#passage{font:18px/1.75 Georgia,serif;white-space:pre-wrap;word-break:normal;background:#fbfcfe;border:1px solid #e4eaf0;padding:20px;cursor:text;margin:16px 0}
#selection{border-left:4px solid #1763a8;padding:9px 12px;background:#edf4fc;min-height:42px}
label{display:block;margin:10px 0 4px}.check{display:flex;gap:8px;align-items:flex-start}.check input{margin-top:5px}
.item{border:1px solid #d8e1e9;border-radius:6px;padding:10px;margin:8px 0;background:#fafcfe;overflow-wrap:anywhere}.item button{float:right;padding:2px 7px}
.notice{background:#fff5da;padding:12px 15px;border-radius:6px;margin:12px 0}.status{font-weight:bold}#message{min-height:25px;color:#8e361e;white-space:pre-wrap}
code{font:12px Consolas,monospace;overflow-wrap:anywhere}details{margin:12px 0}.registry{max-height:260px;overflow:auto}
footer{font-size:12px;color:#526273;padding:15px 0}.muted{color:#647487}@media(max-width:850px){.grid{grid-template-columns:1fr}header{padding:18px}main{padding:12px}}
</style></head><body>
<header><h1>MovieKG Human Annotation</h1><p>Independent reference labels · 30 held-out passages · No model predictions shown</p>
<p>Select text, label Movie or novel Work mentions, then connect supported adaptations. Export often.</p></header>
<main>
<div class="bar"><button id="previous">Previous</button><select id="documentList" aria-label="Passage"></select><button id="next">Next</button>
<input id="reviewer" placeholder="Your name / reviewer ID" aria-label="Reviewer name"><span id="progress" class="status"></span></div>
<div class="bar"><button id="export" class="primary">Export annotations</button><label style="margin:0">Resume export <input id="import" type="file" accept=".jsonl,.json" style="width:220px"></label>
<span class="small">Downloads do not replace the project file automatically; use the import command in the guide.</span></div>
<div id="message" role="status"></div>
<div class="grid">
<section>
<div class="panel"><h2 id="title"></h2><div id="identity" class="meta"></div><div id="section" class="meta"></div>
<a id="source" target="_blank" rel="noreferrer">Open pinned source revision</a>
<pre id="passage" tabindex="0" aria-label="Source passage"></pre>
<div id="selection">Select a mention in the source text.</div>
<h3>1. Add an entity mention</h3>
<label>Type</label><select id="type"><option>Movie</option><option>Work</option></select>
<label>Canonical identity (optional if uncertain)</label><input id="canonical" type="text" placeholder="IMDb tconst or stable reference Work ID">
<div class="bar" style="margin-top:8px"><button id="mainMovie">Use article movie ID</button><button id="newWork">New reference Work ID</button></div>
<label>Identity source URL (required for a resolved Work)</label><input id="identitySource" type="url" placeholder="Specific novel source; a series page alone is insufficient">
<label>Author / novel context, or why identity is uncertain</label><input id="identityContext" type="text" placeholder="Specific title, author and novel type; or uncertainty reason">
<button id="addEntity" class="primary" style="margin-top:12px">Add selected mention</button>
<h3>2. Add a supported relation</h3><p class="small">Select the supporting text if possible. Otherwise the whole paragraph is retained as evidence.</p>
<label>Movie mention</label><select id="head"></select><label>Novel Work mention</label><select id="tail"></select>
<button id="addRelation" style="margin-top:12px">Add Movie → BASED_ON → Work</button>
</div>
<details class="panel"><summary>Annotation rules and identity help</summary>
<p>Annotate all Movie and novel Work mentions, even if no positive relation exists. Include clear film/novel coreference; exclude people, characters, poems, nonfiction and whole series. Use exact minimal referential spans and exclude unrelated trailing clauses.</p>
<p>Only explicit positive film-to-novel adaptation is BASED_ON. A denial, hypothetical proposal or remake alone is insufficient. Do not transfer an earlier film's relative-clause adaptation claim to its remake.</p>
<p>Do not merge novels by title alone. Reuse a registry ID only with matching source identity, author and novel type. Otherwise use a stable reference Work ID plus a source and context. Keep unresolved identities blank with an explanation.</p>
<p>Full frozen instructions: evaluation_annotation_guidelines.md. Final scores require actual human approval of all passages.</p>
<h3>Frozen model identity registry (development only)</h3><div id="registry" class="registry"></div>
<h3>Reference Work IDs used in your annotations</h3><div id="referenceIds" class="registry"></div>
</details>
</section>
<aside>
<div class="panel"><h2>Human reference annotations</h2><div id="currentStatus" class="status"></div>
<h3>Entities</h3><div id="entities"></div><h3>Positive relations</h3><div id="relations"></div>
<label class="check"><input id="noEntities" type="checkbox"><span>I checked: no Movie or novel Work mentions in this passage.</span></label>
<label class="check"><input id="noRelations" type="checkbox"><span>I checked: no positive Movie → novel adaptation relation in this passage.</span></label>
<label>Passage notes / ambiguity</label><textarea id="notes" rows="3"></textarea>
<label class="check"><input id="attest" type="checkbox"><span>I personally reviewed the entire passage and the reference labels. These are human annotations.</span></label>
<button id="approve" class="approve" style="margin-top:14px">Approve this passage</button>
<div class="notice small">Instructor confirmation of the proposed 25-film / 30-passage scope remains pending. This page records annotation review only.</div>
</div>
</aside></div>
<footer>Source excerpts: Wikipedia contributors, CC BY-SA 4.0. HTML and citation superscripts removed; whitespace normalized. Source revision links are provided per passage. This page contains no machine prediction labels.</footer>
</main><script>
'use strict';
const PACKET=__PACKET__;
const REGISTRY=__REGISTRY__;
const $=id=>document.getElementById(id);
let index=0,chosen=null,dirty=false;
let labels=PACKET.map(p=>JSON.parse(JSON.stringify(p.annotation)));
const current=()=>PACKET[index];
const annotation=()=>labels[index];
function message(text){$('message').textContent=text;}
function changed(){const a=annotation();a.review_status='pending';a.annotation_method=null;a.reviewed_at_utc=null;$('attest').checked=false;dirty=true;shortStatus();}
function shortStatus(){$('progress').textContent=labels.filter(a=>a.review_status==='approved').length+' / '+labels.length+' approved';$('currentStatus').textContent='Status: '+annotation().review_status;}
function box(parent,text,remove){const item=document.createElement('div');item.className='item';const b=document.createElement('button');b.textContent='Remove';b.onclick=remove;item.append(b,document.createTextNode(text));parent.appendChild(item);}
function render(){
 const d=current(),a=annotation();chosen=null;$('selection').textContent='Select a mention in the source text.';
 $('title').textContent=d.movie_title+' ('+d.movie_year+')';
 $('identity').textContent='Article movie: '+d.movie_id+' · Passage '+(index+1)+' / '+PACKET.length;
 $('section').textContent='Source section: '+d.source_passages[0].section;
 $('source').href=d.source_revision_url;$('passage').textContent=d.text;$('documentList').value=String(index);
 $('previous').disabled=index===0;$('next').disabled=index===PACKET.length-1;
 $('notes').value=a.notes||'';$('noEntities').checked=!!a.no_entities_confirmed;$('noRelations').checked=!!a.no_positive_relations_confirmed;
 $('noEntities').disabled=a.entities.length>0;$('noRelations').disabled=a.relations.length>0;$('attest').checked=false;
 $('entities').replaceChildren();$('relations').replaceChildren();$('head').replaceChildren();$('tail').replaceChildren();
 for(const e of a.entities){
  box($('entities'),e.label+' '+e.entity_id+' ['+e.start+', '+e.end+'): '+e.text+'\nID: '+(e.canonical_id||'unresolved'),()=>{
   a.entities=a.entities.filter(x=>x.entity_id!==e.entity_id);a.relations=a.relations.filter(r=>r.head!==e.entity_id&&r.tail!==e.entity_id);changed();render();
  });
  const option=document.createElement('option');option.value=e.entity_id;option.textContent=e.entity_id+': '+e.text;
  (e.label==='Movie'?$('head'):$('tail')).appendChild(option);
 }
 if(!a.entities.length)$('entities').textContent='No mentions labelled yet.';
 for(const r of a.relations){box($('relations'),r.head+' → BASED_ON → '+r.tail,()=>{a.relations=a.relations.filter(x=>x!==r);changed();render();});}
 if(!a.relations.length)$('relations').textContent='No positive relation labelled.';
 $('referenceIds').replaceChildren();const refs=new Map();
 for(const l of labels)for(const e of l.entities)if(e.label==='Work'&&e.canonical_id)refs.set(e.canonical_id,e);
 for(const [id,e] of refs){const item=document.createElement('p');item.textContent=id+' | '+e.identity_context+' | '+e.identity_source_url;$('referenceIds').appendChild(item);}
 shortStatus();message('');
}
function capture(){
 const selection=window.getSelection();if(!selection||selection.rangeCount===0)return;
 const range=selection.getRangeAt(0);if(!$('passage').contains(range.commonAncestorContainer))return;
 const prefix=range.cloneRange();prefix.selectNodeContents($('passage'));prefix.setEnd(range.startContainer,range.startOffset);
 let start=Array.from(prefix.toString()).length,end=start+Array.from(range.toString()).length;
 const points=Array.from(current().text);
 while(start<end&&/\s/u.test(points[start]))start++;
 while(end>start&&/\s/u.test(points[end-1]))end--;
 if(start===end)return;
 chosen={start,end,text:points.slice(start,end).join('')};
 $('selection').textContent='Selected ['+start+', '+end+'): '+chosen.text;
}
$('passage').onmouseup=capture;$('passage').onkeyup=capture;
$('addEntity').onclick=()=>{
 if(!chosen)return message('Select a source-text mention first.');
 const a=annotation(),type=$('type').value,id=$('canonical').value.trim(),source=$('identitySource').value.trim(),context=$('identityContext').value.trim();
 if(a.entities.some(e=>e.start===chosen.start&&e.end===chosen.end&&e.label===type))return message('This typed mention is already labelled.');
 if(type==='Movie'&&id&&!/^tt\d+$/.test(id))return message('Movie identity must use an IMDb tconst.');
 if(type==='Work'&&id&&(!source||!context))return message('A resolved Work needs its source URL and author/title/novel context.');
 if(!id&&!context)return message('Record why the identity is uncertain, or provide its canonical ID.');
 let counter=1;while(a.entities.some(e=>e.entity_id==='g'+counter))counter++;
 a.entities.push({entity_id:'g'+counter,label:type,...chosen,canonical_id:id||null,identity_source_url:source||null,identity_context:context||''});
 a.no_entities_confirmed=false;changed();$('canonical').value='';$('identitySource').value='';$('identityContext').value='';render();
};
$('mainMovie').onclick=()=>{$('type').value='Movie';$('canonical').value=current().movie_id;$('identitySource').value=current().source_revision_url;$('identityContext').value='Main article film: '+current().movie_title+' ('+current().movie_year+')';};
$('newWork').onclick=()=>{$('type').value='Work';$('canonical').value='reference-work:'+(crypto.randomUUID?crypto.randomUUID():Date.now().toString(36)+'-'+Math.random().toString(36).slice(2));};
$('addRelation').onclick=()=>{
 const a=annotation(),head=$('head').value,tail=$('tail').value;
 if(!head||!tail)return message('Add a Movie and a novel Work mention first.');
 if(a.relations.some(r=>r.head===head&&r.tail===tail))return message('This relation is already labelled.');
 const evidence=chosen||{start:0,end:Array.from(current().text).length,text:current().text};
 a.relations.push({type:'BASED_ON',head,tail,support_start:evidence.start,support_end:evidence.end,evidence_text:evidence.text});
 a.no_positive_relations_confirmed=false;changed();render();
};
$('noEntities').onchange=()=>{annotation().no_entities_confirmed=$('noEntities').checked;changed();};
$('noRelations').onchange=()=>{annotation().no_positive_relations_confirmed=$('noRelations').checked;changed();};
$('notes').oninput=()=>{annotation().notes=$('notes').value;changed();};
$('approve').onclick=()=>{
 const a=annotation(),name=$('reviewer').value.trim();
 if(!name)return message('Enter the actual human reviewer name.');
 if(!$('attest').checked)return message('Confirm personal review before approval.');
 if(!a.entities.length&&!a.no_entities_confirmed)return message('Label the mentions or explicitly confirm that there are none.');
 if(!a.relations.length&&!a.no_positive_relations_confirmed)return message('Label positive relations or explicitly confirm none.');
 a.review_status='approved';a.reviewer=name;a.reviewed_at_utc=new Date().toISOString();a.annotation_method='human';dirty=true;render();message('Passage approved by '+name+'. Export to retain your work.');
};
$('documentList').onchange=()=>{index=Number($('documentList').value);render();};
$('previous').onclick=()=>{if(index>0){index--;render();}};
$('next').onclick=()=>{if(index<PACKET.length-1){index++;render();}};
$('export').onclick=()=>{
 const body=labels.map(a=>JSON.stringify(a)).join('\n')+'\n';
 const url=URL.createObjectURL(new Blob([body],{type:'application/x-ndjson;charset=utf-8'}));const link=document.createElement('a');
 link.href=url;link.download='__GOLD_EXPORT_FILENAME__';link.click();setTimeout(()=>URL.revokeObjectURL(url),1000);dirty=false;
 message('Exported '+labels.filter(a=>a.review_status==='approved').length+' approved passages. Import the downloaded file into the project; pending passages remain pending.');
};
$('import').onchange=async()=>{
 try{
 const file=$('import').files[0];if(!file)return;const data=(await file.text()).replace(/^\uFEFF/,'').trim().split(/\r?\n/).filter(Boolean).map(x=>JSON.parse(x));
 const map=new Map(data.map(a=>[a.document_id,a]));
 if(data.length!==PACKET.length||map.size!==PACKET.length)throw Error('Import must contain the same 30 passages.');
 for(const d of PACKET){const a=map.get(d.document_id);if(!a||a.text_sha256!==d.text_sha256||!Array.isArray(a.entities)||!Array.isArray(a.relations))throw Error('Document identity or annotation structure differs.');}
 labels=PACKET.map(d=>map.get(d.document_id));dirty=false;render();message('Annotation export resumed. Formal validation runs when importing into the project.');
 }catch(e){message(e.message);}
};
for(let i=0;i<PACKET.length;i++){const option=document.createElement('option');option.value=String(i);option.textContent=(i+1)+'. '+PACKET[i].movie_title+' · '+PACKET[i].source_passages[0].section;$('documentList').appendChild(option);}
for(const work of REGISTRY){const line=document.createElement('p');line.textContent=work.work_id+' | '+work.title+' | '+work.author;$('registry').appendChild(line);}
window.addEventListener('beforeunload',event=>{if(dirty){event.preventDefault();event.returnValue='';}});
render();
</script></body></html>"""
    encode=lambda x:json.dumps(x,ensure_ascii=False).replace('<','\\u003c')
    html=html.replace('__PACKET__',encode(packet)).replace('__REGISTRY__',encode(registry))
    name='evaluation_gold.jsonl' if directory==ROOT/'data/annotations' else 'fresh_evaluation_gold.jsonl'
    html=html.replace('__GOLD_EXPORT_FILENAME__',name)
    target=directory/'annotation_review.html';target.write_text(html,encoding='utf-8')
    print('BLINDED_ANNOTATION_PAGE',len(packet),'passages; no prediction inputs.')
if __name__=='__main__':main()

