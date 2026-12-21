/* Operational controller for the pinned founder-approved V7 shell. No sample
   questions or mock assessment results from the reference are used here. */
(() => {
  'use strict';
  const E = esc;
  const topics = {ALG:'Algebra',SEQ:'Sequences & Series',FUNC:'Functions',FIN:'Finance',CALC:'Calculus',PROB:'Probability',STAT:'Statistics',AGEO:'Analytical Geometry',EUCL:'Euclidean Geometry',TRIG:'Trigonometry'};
  const modes = ['teach_first','explore_first','interactive_hybrid'];
  const paperLabel = p => p.replace('_P',' · Paper ');
  const summaries = {teach_first:'Learn the mathematical principle, then try it independently.',explore_first:'Attempt the question first. Your working determines the intervention.',interactive_hybrid:'Discuss your reasoning with your tutor, then apply it independently.'};
  const B = (label, action, primary=false) => '<button type="button" '+(primary?'class="primary" ':'')+'data-v7="'+E(action)+'">'+E(label)+'</button>';
  const link = (label, href) => '<a class="v7link" href="'+E(href)+'" target="_blank" rel="noopener">'+E(label)+'</a>';
  const card = (title, desc, action) => '<button type="button" class="tile" data-v7="'+E(action)+'"><strong>'+E(title)+'</strong><span>'+E(desc)+'</span>Enter →</button>';
  const el = id => document.getElementById(id);
  const qurl = (p) => '/v7/questions?paper='+encodeURIComponent(p);
  const pdf = p => link('Open original DBE paper (PDF)', '/founder/exam?paper='+encodeURIComponent(p));
  const questionLabel = qid => 'Question '+qid.split('_Q')[1];
  const unavailable = 'This question is temporarily unavailable for assessment. Choose another question.';
  function officialPages(q) {
    const p=q.question_id.split('_Q')[0];
    return '<div class="v7source">'+q.source_pages.map(n=>'<figure class="v7sourcepage"><img src="/v7/question-page?paper='+encodeURIComponent(p)+'&amp;page='+n+'" alt="Original '+E(paperLabel(p))+' question paper — page '+n+'. If unavailable, open the PDF." decoding="async" loading="lazy"></figure>').join('')+'<p>'+pdf(p)+'</p></div>';
  }
  function questionPreview(q) {
    if(!q)return '<p>No question available.</p>';
    return '<p><strong>'+E(questionLabel(q.question_id))+'</strong></p>'+(q.assessable?'':'<p>'+E(unavailable)+'</p>')+'<details><summary>View original question</summary>'+officialPages(q)+'</details>';
  }
  function questionContent(q) {
    if(q.variant_id)return '<p class="question">'+E(q.prompt)+'</p>';
    const row=rows.find(r=>r.question_id===q.problem_id);
    return '<div id="official-question">'+(row?officialPages(row):pdf(q.problem_id.split('_Q')[0]))+'</div>';
  }
  const err = e => E(e.message || 'Request failed');
  let screen='home', selectedClass=0, papers=[], paper='2025_P1', rows=[], selection='', selectedTopic='', current=null, history=[], variants=[], working=null, assessment=null, busy=false, exam=null, researchTab='Overview', drawState=null, draftKind='application';
  let viewEpoch=0, lastError='', gradeIds=new Map();
  const initial = {learner_lines_latex:[],sbc_message:'',tab_used:'Basic'};
  const api = async(path, body) => {
    const res=await fetch(path, body===undefined?{cache:'no-store'}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
    const payload=await res.json();
    if(!res.ok) throw new Error(payload.error || 'Request failed ('+res.status+')');
    return payload;
  };
  const loading = s => {app.innerHTML='<section class="panel" role="status">'+E(s)+'</section>';};
  function showError(e) {
    lastError=e.message || String(e);
    let target=el('v7error');
    if(!target){target=document.createElement('div');target.id='v7error';target.setAttribute('role','alert');app.prepend(target);}
    target.textContent=lastError;
  }
  function capture() {
    const k=el('methodkeyboard')?.contentWindow?.MethodKeyboard;
    if(k) working=k.readWorking();
    if(exam?.active && working) exam.answers[exam.index]=structuredClone(working);
    return working || structuredClone(initial);
  }
  function mountKeyboard(value, examMode=false) {
    const frame=el('methodkeyboard');
    const epoch=viewEpoch;
    frame.addEventListener('load',()=>{
      if(epoch!==viewEpoch) return;
      const k=frame.contentWindow.MethodKeyboard;
      if(!k){showError(new Error('Approved keyboard did not load'));return;}
      k.setQuestion(current.variant_id?current.prompt:questionLabel(current.problem_id));
      if(value) k.restoreWorking(value.learner_lines_latex,value.sbc_message);
      frame.contentWindow.addEventListener('methodmarker:working-submit',e=>{
        if(epoch!==viewEpoch) return;
        working=e.detail;
        if(examMode){capture();k.setStatus('Answer saved in this timed session. Marking follows submission.');}
        else run(()=>markWorking());
      });
      const fit=()=>{if(epoch===viewEpoch) {const d=frame.contentDocument;frame.style.height=Math.max(560, Math.ceil(d.querySelector('.app').getBoundingClientRect().bottom)+32)+'px';}};
      // Only observe content, not the iframe viewport, to avoid resize loops.
      const ro=new ResizeObserver(fit);ro.observe(frame.contentDocument.querySelector('.app'));
      window.addEventListener('resize',fit,{once:true});fit();frame.dataset.ready='true';frame.style.visibility='visible';frame.setAttribute('aria-busy','false');
    },{once:true});
  }
  function baseNav(){
    nav.innerHTML=exam?.active?'<span class="timer" id="navclock"></span>':[['Reception','reception'],['Classrooms','classrooms'],['Exam Room','exam'],['Reports & Research','reports'],['Salvatore Academies','salvatore']].map(([n,p])=>B(n,'go:'+p)).join('');
    document.querySelector('footer').textContent='MethodMarker V7 · Founder workspace · Grade 12 Mathematics · BE DISTINCT.';
  }
  function paint(html){viewEpoch++;baseNav();app.innerHTML='<div id="v7error" role="alert"></div>'+html;document.title='MethodMarker V7 — '+screen.replaceAll('_',' ');}
  async function go(s) {
    if(exam?.active && s!=='active_exam') throw new Error('Submit your timed session before leaving.');
    capture();screen=s;lastError='';await render();window.scrollTo(0,0);
  }
  async function getPapers(){if(!papers.length) papers=await api('/v7/papers');if(!papers.includes(paper))paper=papers[0];}
  async function getRows(){await getPapers();rows=await api(qurl(paper));if(!rows.some(q=>q.question_id===selection))selection=rows.find(q=>q.assessable)?.question_id || '';}
  function picker(examMode=false){
    const actual=rows.filter(q=>!selectedTopic||q.topic===selectedTopic);
    if(!actual.some(q=>q.question_id===selection))selection=actual.find(q=>q.assessable)?.question_id||actual[0]?.question_id||'';
    const q=actual.find(x=>x.question_id===selection);
    return '<div class="v7filters"><label>Examination paper<select id="v7paper">'+papers.map(p=>'<option value="'+E(p)+'" '+(p===paper?'selected':'')+'>'+E(paperLabel(p))+'</option>').join('')+'</select></label><label>Topic<select id="v7topic"><option value="">All topics</option>'+Object.entries(topics).filter(([t])=>rows.some(q=>q.topic===t)).map(([t,n])=>'<option value="'+t+'" '+(t===selectedTopic?'selected':'')+'>'+E(n)+'</option>').join('')+'</select></label><label>Question<select id="v7question">'+actual.map(x=>'<option value="'+E(x.question_id)+'" '+(x.question_id===selection?'selected':'')+'>'+E(x.question_id.split('_Q')[1]+' · '+(topics[x.topic]||x.topic)+(x.assessable?'':' · unavailable'))+'</option>').join('')+'</select></label></div><div id="selectedprompt">'+questionPreview(q)+'</div>'+(examMode?'<label>Duration (minutes)<input id="duration" type="number" min="1" max="180" value="5"></label><div class="actions">'+B('Start timed question','start:question',true)+B('Start paper practice','start:paper')+'</div>':B('Open question','open',true));
  }
  function frameHtml(){return '<iframe id="methodkeyboard" title="Approved MethodKeyboard" aria-busy="true" style="visibility:hidden" src="/v7_keyboard.html"></iframe>';}
  function feedback(r){
    if(!r)return '';
    const mark=r.method_assessed && r.mark?'<h3>Native method mark: '+E(r.mark.awarded)+' / '+E(r.mark.total)+'</h3>':'<h3>Method marks not assessable</h3>';
    return '<div class="feedback" data-testid="native-result">'+mark+'<p>'+E(r.diagnosis||r.match||'Assessment recorded')+'</p>'+(r.formative_only?'<p>Formative variant rehearsal only.</p>':'')+(r.misconception_id?'<p><strong>Detected misconception:</strong> '+E(r.misconception_id)+'</p>':'')+(r.teaching_concept?'<p>'+E(r.teaching_concept)+'</p>':'')+(r.intervention?'<p><strong>Intervention:</strong> '+E(r.intervention.intervention_pattern || r.intervention.intervention_id || '')+'</p>':'')+(r.memo_steps?.length?'<details><summary>Memo step evidence</summary><ul>'+r.memo_steps.map(s=>'<li>'+E((s.desc||'Step '+s.index)+' — '+s.status+' ('+s.marks+' marks)')+'</li>').join('')+'</ul></details>':'')+(r.presentation?'<details><summary>Presentation evidence (separate from marks)</summary><pre>'+E(JSON.stringify(r.presentation,null,2))+'</pre></details>':'')+'</div>';
  }
  async function openQuestion(qid, variantId=''){
    const q=rows.find(q=>q.question_id===qid);
    if(!q?.assessable)throw new Error(unavailable);
    current=await api('/next_question?question_id='+encodeURIComponent(qid)+(variantId?'&variant_id='+encodeURIComponent(variantId):''));
    variants=await api('/founder/variants?question_id='+encodeURIComponent(qid));
    gradeIds.clear();history=[];working=structuredClone(initial);assessment=null;drawState=null;
    screen='lesson';renderLesson();
    if(selectedClass!==1)await ask(selectedClass===0?'Teach the underlying principle before I attempt this question.':'Introduce a short guided discussion without revealing the answer.');
  }
  function renderLesson(){
    const t=faculty[selectedClass];const mode=modes[selectedClass];
    paint('<div class="workspace v7workspace"><aside class="panel"><img class="portrait" src="'+t.img+'" alt="'+E(t.name)+'"><h2>'+E(t.name)+'</h2><p>'+E(t.method)+'</p><p>'+E(summaries[mode])+'</p>'+B('Change question','go:topics')+'<hr><h3>Practice variants</h3>'+(variants.length?'<label>Authorised practice variant<select id="variant"><option value="">Original historical question</option>'+variants.map((v,i)=>'<option value="'+E(v.variant_id)+'" '+(v.variant_id===current.variant_id?'selected':'')+'>Variant '+(i+1)+'</option>').join('')+'</select></label>'+B('Open selected practice','variant'): '<p>No authorised variants available for this question.</p>')+'</aside><section class="panel v7work"><small>'+E(current.problem_id)+(current.variant_id?' · formative variant':' · historical question')+'</small><h2>Work through the question.</h2>'+questionContent(current)+'<div id="dialogue" aria-live="polite">'+(selectedClass===1?'<p class="feedback">What would you try first? Submit your working for diagnosis; we will intervene on evidence.</p>':'')+'</div>'+frameHtml()+'<div class="actions">'+B('Submit working','submit',true)+B('Ask for guidance','ask')+'</div><label>Your question to the teacher<input id="asktext" maxlength="2000" placeholder="Explain what you are unsure about"></label><div id="native-feedback" aria-live="polite">'+feedback(assessment)+'</div>'+drawingTools()+'</section></div>');
    mountKeyboard(working);mountDrawing();paintHistory();
  }
  function paintHistory(){const d=el('dialogue');if(d && history.length)d.innerHTML=history.map(h=>'<p class="feedback"><strong>'+E(h.role==='user'?'You':faculty[selectedClass].name)+'</strong><br>'+E(h.content)+'</p>').join('');}
  async function ask(message){
    if(!current)throw new Error('Choose a question first');
    const proposed=[...history.slice(-16),{role:'user',content:message}];
    const reply=await api('/v7/classroom',{session_id:current.session_id,mode:modes[selectedClass],history:proposed});
    history=[...proposed,{role:'assistant',content:reply.text}];paintHistory();
  }
  async function mark(q,w){
    if(!w.learner_lines_latex.length)return null;
    const key=JSON.stringify([q.session_id,q.problem_id,q.variant_id,w]);
    if(!gradeIds.has(key))gradeIds.set(key,crypto.randomUUID());
    return api('/grade',{...w,session_id:q.session_id,attempt_id:gradeIds.get(key)});
  }
  async function markWorking(){
    if(el('methodkeyboard')?.dataset.ready!=='true')throw new Error('Wait for the keyboard to finish loading.');
    const w=capture();if(!w.learner_lines_latex.length)throw new Error('Enter your mathematical working first.');
    assessment=await mark(current,w);
    el('native-feedback').innerHTML=feedback(assessment);
    el('methodkeyboard').contentWindow.MethodKeyboard.setStatus('Your working has been marked. Read the feedback below.');
    el('native-feedback').scrollIntoView({block:'nearest'});
  }
  async function startExam(scope){
    const duration=Number(el('duration').value);
    if(!Number.isInteger(duration)||duration<1||duration>180)throw new Error('Choose a duration from 1 to 180 minutes.');
    const questions=scope==='paper'?rows.filter(q=>q.assessable):rows.filter(q=>q.question_id===selection&&q.assessable);
    if(!questions.length)throw new Error('Choose an available question.');
    exam={active:true,questions,index:0,answers:{},results:[],deadline:Date.now()+duration*60000,paper};
    working=null;gradeIds.clear();screen='active_exam';await showExamItem();
  }
  async function showExamItem(){
    const q=exam.questions[exam.index];
    current=await api('/next_question?question_id='+encodeURIComponent(q.question_id));
    working=exam.answers[exam.index]||structuredClone(initial);drawState=null;
    paint('<section class="panel"><small>EXAM ROOM · '+E(paperLabel(exam.paper))+'</small><h2>Question '+E(q.question_id.split('_Q')[1])+'</h2><p>Item '+(exam.index+1)+' of '+exam.questions.length+' · Work independently; feedback follows submission.</p>'+questionContent(current)+frameHtml()+'<div class="actions">'+(exam.index?B('Previous','exam:prev'):'')+(exam.index+1<exam.questions.length?B('Next','exam:next'):'')+B('Submit session','exam:finish',true)+'</div></section>');
    mountKeyboard(working,true);tick();
  }
  async function finishExam(){
    capture();exam.active=false;screen='review';loading('Marking your submitted working…');
    for(let i=0;i<exam.questions.length;i++){
      if(exam.results[i])continue;
      const q=exam.questions[i], w=exam.answers[i];
      if(!w?.learner_lines_latex.length){exam.results[i]={question:q,result:null};continue;}
      try{const session=await api('/next_question?question_id='+encodeURIComponent(q.question_id));exam.results[i]={question:q,result:await mark(session,w)};}
      catch(e){exam.results[i]={question:q,error:e.message};}
    }
    renderReview();
  }
  function renderReview(){
    const r=exam.results;
    paint('<h1>Session review.</h1><p>'+E(paperLabel(exam.paper))+' · Indexed rehearsal, not a certified complete paper total.</p>'+r.map(x=>'<section class="panel"><h2>'+E(x.question.question_id)+'</h2>'+(x.error?'<p role="alert">'+E(x.error)+'</p>':x.result?feedback(x.result):'<p>Not attempted.</p>')+'</section>').join('')+B('Reports & Research','go:reports',true));
  }
  function tick(){
    if(!exam?.active)return;
    const seconds=Math.max(0,Math.ceil((exam.deadline-Date.now())/1000));
    if(el('navclock'))el('navclock').textContent=Math.floor(seconds/60)+':'+String(seconds%60).padStart(2,'0');
    if(!seconds && !busy)run(finishExam);
  }
  setInterval(tick,500);
  function drawingTools(){return '<details id="drawingtools"><summary>Handwriting · MethoGraph · MethoBoard</summary><label>Working tool<select id="drawingtype"><option value="handwriting">Handwritten working</option><option value="graph">Graph sketch</option><option value="teaching_board">Teaching board</option></select></label><canvas id="v7canvas" width="900" height="520" aria-label="Drawing workspace"></canvas><div class="actions">'+B('Undo stroke','draw:undo')+B('Clear drawing','draw:clear')+B('Save drawing evidence','draw:save',true)+'</div><p class="muted">Sketches are saved as evidence; they are not automatically awarded method marks.</p><p id="drawstatus" role="status"></p></details>';}
  function mountDrawing(){
    const canvas=el('v7canvas'), ctx=canvas.getContext('2d');let ink=null;
    drawState={kind:'handwriting',strokes:[],paint:()=>{
      ctx.fillStyle='#fff';ctx.fillRect(0,0,900,520);
      if(drawState.kind==='graph'){ctx.strokeStyle='#dedede';ctx.lineWidth=1;for(let x=0;x<=900;x+=20){ctx.beginPath();ctx.moveTo(x,0);ctx.lineTo(x,520);ctx.stroke()}for(let y=0;y<=520;y+=20){ctx.beginPath();ctx.moveTo(0,y);ctx.lineTo(900,y);ctx.stroke()}ctx.strokeStyle='#888';ctx.beginPath();ctx.moveTo(450,0);ctx.lineTo(450,520);ctx.moveTo(0,260);ctx.lineTo(900,260);ctx.stroke();}
      ctx.strokeStyle='#171717';ctx.lineWidth=3;ctx.lineCap='round';ctx.lineJoin='round';for(const s of drawState.strokes){ctx.beginPath();ctx.moveTo(s[0][0]*900,s[0][1]*520);for(const p of s)ctx.lineTo(p[0]*900,p[1]*520);if(s.length===1)ctx.lineTo(s[0][0]*900+.1,s[0][1]*520);ctx.stroke();}
    }};
    const point=e=>{const r=canvas.getBoundingClientRect();return [Math.max(0,Math.min(1,(e.clientX-r.left)/r.width)),Math.max(0,Math.min(1,(e.clientY-r.top)/r.height))];};
    canvas.addEventListener('pointerdown',e=>{e.preventDefault();canvas.setPointerCapture(e.pointerId);ink=[point(e)];drawState.strokes.push(ink);drawState.paint();});
    canvas.addEventListener('pointermove',e=>{if(ink&&ink.length<2000){ink.push(point(e));drawState.paint();}});
    ['pointerup','pointercancel','lostpointercapture'].forEach(n=>canvas.addEventListener(n,()=>ink=null));drawState.paint();
  }
  const researchTabs=['Overview','Individual','Class','School','District','City','Province','National','Commissioned research','Examination intelligence','Academic literature','Cohort analysis','Misconceptions','Teaching effectiveness','Hypothesis ledger','Research publications'];
  const kindFields={research:[['question','Research question'],['context','Evidence and context']],communication:[['audience','Intended audience'],['draft','Message draft']],application:[['alias','Synthetic tutor alias'],['experience','Qualifications and experience'],['interview','Interview response']],booking:[['topic','Requested topic'],['delivery','Delivery preference'],['preferred_time','Preferred time']],lesson:[['topic','Lesson topic'],['time','Scheduled time'],['notes','Lesson notes']],subscription:[['tier','Subscription tier'],['notes','Subscription notes']]};
  const kindLabels={research:'Research requests',communication:'Communication drafts',application:'Tutor recruitment',booking:'Parent referrals & bookings',lesson:'Tutor lesson scheduling',subscription:'Subscription management'};
  const transitions={application:{submitted:['reviewed'],reviewed:['approved_for_rehearsal','rejected']},booking:{requested:['scheduled','cancelled'],scheduled:['complete','cancelled']},lesson:{scheduled:['complete','cancelled']},subscription:{draft:['reviewed']},research:{queued:['reviewed']},communication:{draft:['reviewed']}};
  function recordForm(kind){
    return '<form id="recordform" data-kind="'+kind+'" class="v6form">'+kindFields[kind].map(([key,label])=>'<label>'+E(label)+(kind==='subscription'&&key==='tier'?'<select name="tier"><option>standard</option><option>premium</option></select>':'<textarea name="'+key+'" required maxlength="4000"></textarea>')+'</label>').join('')+'<button type="submit" class="primary">Save '+E(kind==='application'?'application':kind==='booking'?'request':kind==='lesson'?'lesson': 'draft')+'</button></form>';
  }
  function recordsHtml(all,kind){
    const records=all.filter(r=>r.kind===kind);
    return '<section class="panel"><h2>Saved '+E(kindLabels[kind]||kind)+'</h2>'+(records.length?records.map(r=>'<article class="v7record"><strong>'+E(r.status.replaceAll('_',' '))+'</strong><dl>'+Object.entries(r.fields).map(([k,v])=>'<dt>'+E(k.replaceAll('_',' '))+'</dt><dd>'+E(v)+'</dd>').join('')+'</dl><div class="actions">'+(transitions[kind]?.[r.status]||[]).map(s=>B(s.replaceAll('_',' '),'transition:'+r.id+':'+s)).join('')+'</div></article>').join(''):'<p>No records yet.</p>')+'</section>';
  }
  async function renderReports(){
    const summary=await api('/v7/summary'), status=await api('/founder/status');
    paint('<h1>Reports & Research</h1>'+staff('DATA SCIENTIST','Review the evidence collected in your founder workspace.')+'<div class="grid"><section class="panel"><h2>Academic reports</h2><p><strong>'+summary.typed_attempts+'</strong> recorded historical typed attempts</p><p><strong>'+summary.variant_rehearsals+'</strong> recorded formative variant rehearsals</p><p>Population: one founder rehearsal.</p>'+B('Open research office','go:research',true)+'</section><section class="panel"><h2>Commission academic research</h2>'+recordForm('research')+'</section><section class="panel"><h2>Teaching and assessment</h2><p>Native marking remains authoritative. '+E(status.mode.replaceAll('-',' '))+'.</p><p>External model availability is not verified. Real learner data is not approved for external transmission.</p>'+B('Scientific workbench','go:lab')+B('Communication centre','go:communication')+'</section></div>');
  }
  function studyCards(studies){return '<div class="grid">'+studies.map(s=>'<article class="panel"><small>'+E(s.id)+'</small><h3>'+E(s.title)+'</h3><p>'+E(s.finding)+'</p>'+link('Read committed study',s.report)+'</article>').join('')+'</div>';}
  async function renderResearch(){
    const [catalogue,summary,records]=await Promise.all([api('/founder/research'),api('/v7/summary'),api('/v7/records')]);
    let content='';
    const reportGroups={'Overview':catalogue.studies,'Teaching effectiveness':catalogue.studies.filter(s=>s.id.startsWith('MM-IE')),'Cohort analysis':catalogue.studies.filter(s=>s.id.startsWith('SIRV')),'Academic literature':catalogue.studies,'Research publications':catalogue.studies,'Class':catalogue.studies.filter(s=>s.id.startsWith('SIRV')),'School':catalogue.studies.filter(s=>s.id.startsWith('SIRV')),'District':catalogue.studies.filter(s=>s.id.startsWith('SIRV')),'City':[],'Province':catalogue.studies.filter(s=>s.id.startsWith('SIRV')),'National':[]};
    if(researchTab==='Individual'||researchTab==='Misconceptions'){
      const data=researchTab==='Misconceptions'?summary.misconceptions:summary.by_skill;
      content='<p>Recorded founder attempts only. Absence of a detected misconception is not evidence of mastery.</p><dl>'+Object.entries(data).map(([k,v])=>'<dt>'+E(k)+'</dt><dd>'+v+'</dd>').join('')+'</dl>'+(Object.keys(data).length?'':'<p>No relevant observations yet.</p>');
    }else if(researchTab==='Examination intelligence'){
      await getPapers();content='<div class="grid">'+papers.map(p=>'<section class="panel"><h3>'+E(paperLabel(p))+'</h3>'+pdf(p)+'</section>').join('')+'</div><p>Difficulty and comparative performance require validated learner evidence.</p>';
    }else if(['Commissioned research','Hypothesis ledger'].includes(researchTab)){
      content=recordForm('research')+recordsHtml(records,'research');
    }else{const s=reportGroups[researchTab]||[];content=s.length?studyCards(s):'<p>Insufficient evidence for this population.</p>';}
    paint('<h1>Data Centre & Academic Research</h1>'+staff('DATA SCIENTIST','Synthetic research and founder observations are kept separate.')+'<div class="researchnav">'+researchTabs.map(t=>B(t,'research:'+t,t===researchTab)).join('')+'</div><section class="panel"><h2>'+E(researchTab)+'</h2><p class="v6notice">No real learner effectiveness or population inference has been established. Committed simulations are research evidence, not production-approved methods.</p>'+content+'</section><div class="actions">'+B('Scientific workbench','go:lab',true)+B('Communication centre','go:communication')+'</div>');
  }
  async function renderOperations(kind){
    const records=await api('/v7/records');
    paint('<h1>'+E(kindLabels[kind])+'</h1>'+staff(kind==='application'?'TUTOR RECRUITER':'ACADEMIC SUPERVISOR','Maintain local founder records for the operational workflow.')+'<p class="v6notice">Use synthetic details only. Records persist on this device. No payment, hiring, message dispatch or live video meeting is executed.</p><div class="grid"><section class="panel">'+recordForm(kind)+'</section>'+recordsHtml(records,kind)+'</div>');
  }
  async function renderLab(){
    paint('<h1>Scientific workbench</h1>'+staff('DATA SCIENTIST · SCIENTIFIC RESEARCH','Define the educational problem and evidence before drawing conclusions.')+'<div class="workspace"><section class="panel"><h2>Research methodology</h2>'+methodology.map((m,i)=>'<details><summary>'+E(m[0])+'</summary><p>'+E(m[1])+'</p><p>'+E(m[2])+'</p></details>').join('')+'</section><section class="panel"><h2>Research dossier</h2>'+recordForm('research')+'<hr><h2>Native MM-IE-03A sensitivity analysis</h2><form id="sensitivityform"><label>Artificial scenario<select name="scenario"><option value="complete">Complete participation</option><option value="uneven_participation">Uneven participation</option></select></label><label>Estimand<select name="estimand"><option value="learner_weighted">Learner-weighted</option><option value="equal_school">Equal-school weighted</option></select></label><button type="submit">Run synthetic sensitivity analysis</button></form><div id="sensitivityresult" aria-live="polite"></div><p class="muted">Sensitivity bounds are not confidence intervals. Synthetic results do not establish educational effects.</p><hr><h2>Synthetic evidence checks</h2><form id="checkform"><label>Scenario<select name="scenario"><option value="complete">Complete participation</option><option value="random_missing">Random missing</option><option value="prior_dependent_missing">Prior-dependent missing</option><option value="outcome_dependent_missing">Outcome-dependent missing</option><option value="other_synthetic">Other synthetic scenario</option></select></label><label>Evidence classification<select name="evidence_classification"><option value="insufficient">Insufficient</option><option value="fragile">Fragile</option><option value="not_assessable">Not assessable</option></select></label>'+[['n_schools','Schools'],['n_observed','Observed'],['n_eligible','Eligible']].map(([k,n])=>'<label>'+n+'<input required type="number" min="0" name="'+k+'" value="0"></label>').join('')+'<button type="submit">Request research checks</button></form><pre id="checkresult" aria-live="polite"></pre></section></div>');
  }
  async function render(){
    if(screen==='home'){paint('<img class="hero" src="'+images.hero+'" alt="MethodMarker. BE DISTINCT."><div class="actions">'+B('Enter MethodMarker','go:reception',true)+B('Meet the faculty','go:classrooms')+'</div><p class="muted">Grade 12 Mathematics · South Africa</p>');}
    else if(screen==='reception'){paint('<div class="intro"><img src="'+supervisor+'" alt="Headmaster avatar"><div><small>HEADMASTER’S RECEPTION</small><h1>Welcome to MethodMarker.</h1><p>Choose where you would like to work today.</p></div></div><div class="grid">'+card('Classrooms','Learn with your chosen tutor.','go:classrooms')+card('Exam Room','Timed practice and original examination papers.','go:exam')+card('Reports & Research','Review your learning evidence.','go:reports')+card('Salvatore Academies','Tutor services and subscriptions.','go:salvatore')+'</div>');}
    else if(screen==='classrooms'){paint('<small>CLASSROOMS</small><h1>Choose your class.</h1>'+staff('AI HEADMASTER · ACADEMIC SUPERVISOR','Choose the teaching approach that suits you.')+'<div class="grid">'+faculty.map((t,i)=>'<button type="button" class="tile" data-v7="class:'+i+'"><img class="portrait" src="'+t.img+'" alt="'+E(t.name)+'"><small>CLASS '+t.letter+'</small><strong>'+E(t.name)+'</strong><span>'+E(t.method)+'</span>Enter class →</button>').join('')+'</div>');}
    else if(screen==='topics'||screen==='exam'){loading('Loading the historical examination catalogue…');await getRows();const t=faculty[selectedClass];paint('<small>'+E(screen==='exam'?'EXAM ROOM':'CLASS '+t.letter)+'</small><h1>'+E(screen==='exam'?'Work under exam conditions.':'Choose a topic.')+'</h1>'+staff(screen==='exam'?'AI INVIGILATOR':'ACADEMIC SUPERVISOR',screen==='exam'?'No teaching hints or marks during a timed session.':t.name+' · '+t.method)+'<section class="panel">'+picker(screen==='exam')+'</section>');}
    else if(screen==='lesson'){renderLesson();}
    else if(screen==='reports'){await renderReports();}
    else if(screen==='research'){await renderResearch();}
    else if(screen==='lab'){await renderLab();}
    else if(screen==='salvatore'){paint('<h1>Salvatore Academies</h1>'+staff('ACADEMIC SUPERVISOR','Manage the local service workflows.')+'<div class="grid">'+card('Tutor recruitment','Application and reviewer workflow.','operation:application')+card('Parent referrals','Request a tutoring session.','operation:booking')+card('Tutor lessons','Schedule and record lessons locally.','operation:lesson')+card('Subscriptions','Review standard and premium choices.','operation:subscription')+'</div>');}
    else if(screen==='operation'){await renderOperations(draftKind);}
    else if(screen==='communication'){await renderOperations('communication');}
    else if(screen==='review'){renderReview();}
  }
  async function run(fn){
    if(busy)return;
    busy=true;app.setAttribute('aria-busy','true');if(el('v7error'))el('v7error').textContent='';
    try{await fn();}catch(e){showError(e);}
    finally{busy=false;app.setAttribute('aria-busy','false');}
  }
  async function action(a){
    if(a.startsWith('go:'))return go(a.slice(3));
    if(a.startsWith('class:')){selectedClass=Number(a.slice(6));return go('topics');}
    if(a.startsWith('research:')){researchTab=a.slice(9);return renderResearch();}
    if(a.startsWith('operation:')){draftKind=a.slice(10);return go('operation');}
    if(a.startsWith('transition:')){const [,id,status]=a.split(':');await api('/v7/transition',{id,status});return render();}
    if(a==='open')return openQuestion(selection);
    if(a==='variant')return openQuestion(current.problem_id,el('variant').value);
    if(a==='submit')return markWorking();
    if(a==='ask'){const input=el('asktext');const w=capture();const msg=input.value.trim()||w.sbc_message||'Give me a hint about the principle without disclosing the answer.';input.value='';return ask((msg+(w.learner_lines_latex.length?'\nMy working so far: '+w.learner_lines_latex.join(' ; '):'')).slice(0,2000));}
    if(a.startsWith('start:'))return startExam(a.slice(6));
    if(a.startsWith('exam:')){capture();if(a==='exam:finish')return finishExam();exam.index+=a==='exam:next'?1:-1;return showExamItem();}
    if(a.startsWith('draw:')){
      if(a==='draw:clear')drawState.strokes=[];else if(a==='draw:undo')drawState.strokes.pop();else{await api('/v7/records',{kind:'board',fields:{question_id:current.problem_id,drawing_type:drawState.kind,drawing:JSON.stringify(drawState.strokes)}});el('drawstatus').textContent='Drawing evidence saved.';}drawState.paint();
    }
  }
  document.addEventListener('click',e=>{const b=e.target.closest('[data-v7]');if(!b)return;e.preventDefault();e.stopImmediatePropagation();run(()=>action(b.dataset.v7));},true);
  document.addEventListener('change',e=>{
    if(e.target.id==='v7paper'){paper=e.target.value;selectedTopic='';selection='';run(render);}
    else if(e.target.id==='v7topic'){selectedTopic=e.target.value;run(render);}
    else if(e.target.id==='v7question'){selection=e.target.value;const q=rows.find(x=>x.question_id===selection);el('selectedprompt').innerHTML=questionPreview(q);}
    else if(e.target.id==='drawingtype'){drawState.kind=e.target.value;drawState.paint();}
  },true);
  document.addEventListener('submit',e=>{
    const f=e.target;
    if(!['recordform','checkform','sensitivityform'].includes(f.id))return;
    e.preventDefault();e.stopImmediatePropagation();
    run(async()=>{
      const fields=Object.fromEntries(new FormData(f));
      if(f.id==='recordform'){
        await api('/v7/records',{kind:f.dataset.kind,fields});f.reset();
        if(screen==='operation'||screen==='communication'||screen==='research')await render();
        else {const notice=document.createElement('p');notice.setAttribute('role','status');notice.textContent='Request saved in the local founder journal.';f.append(notice);}
      }else if(f.id==='sensitivityform'){
        const r=await api('/v7/sensitivity?'+new URLSearchParams(fields));
        const pp=x=>(x*100).toFixed(2)+' pp';
        el('sensitivityresult').innerHTML='<div class="feedback"><p>Observed '+r.observed+' / '+r.eligible+' eligible · '+E(r.estimand.replaceAll('_',' '))+'</p><p>Observed-only difference: '+pp(r.observed_difference)+'</p><p>±25 pp sensitivity bounds: '+r.sensitivity_25pp.map(pp).join(' to ')+'</p><p>Worst/best-case bounds: '+r.worst_best_bounds.map(pp).join(' to ')+'</p><p>No effectiveness claim authorized.</p></div>';
      }else{for(const k of ['n_schools','n_observed','n_eligible'])fields[k]=Number(fields[k]);const r=await api('/founder/research/checks',fields);el('checkresult').textContent=r.advice?JSON.stringify(r.advice,null,2):'No external advisory result. No effectiveness claim authorized.';}
    });
  },true);
  run(render);
})();
