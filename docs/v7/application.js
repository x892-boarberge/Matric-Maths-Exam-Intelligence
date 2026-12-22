/* Operational controller for the pinned founder-approved V7 shell. No sample
   questions or mock assessment results from the reference are used here. */
(() => {
  'use strict';
  const E = esc;
  const M = text => MethodMarkerMathDisplay.html(text);
  const studentPrompt = text => String(text??"").replace(/ in linked set 20\d{2}_P[12]_Q[\d.]+_[A-Z]+_\d+ with /g," with ").replace(/\bR(\d{4,})(?=\b|\.)/g,(_,n)=>"R"+n.replace(/\B(?=(\d{3})+(?!\d))/g," "));
  const topics = {ALG:'Algebra',SEQ:'Sequences & Series',FUNC:'Functions',FIN:'Finance',CALC:'Calculus',PROB:'Probability',STAT:'Statistics',AGEO:'Analytical Geometry',EUCL:'Euclidean Geometry',TRIG:'Trigonometry'};
  const modes = ['teach_first','explore_first','interactive_hybrid'];
  const paperLabel = p => p.replace('_P',' · Paper ');
  const summaries = {teach_first:'Can I walk you through a similar question?',explore_first:'What would you try first?',interactive_hybrid:'Let’s work through a similar question together. What is your first step?'};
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
    return '<div class="v7source"><div class="v7paper-pages" tabindex="0" aria-label="Original question paper pages">'+q.source_pages.map(n=>'<figure class="v7sourcepage"><img src="/v7/question-page?paper='+encodeURIComponent(p)+'&amp;page='+n+'" alt="Original '+E(paperLabel(p))+' question paper — page '+n+'. If unavailable, open the PDF." decoding="async" loading="lazy"></figure>').join('')+'</div><p>'+pdf(p)+'</p></div>';
  }
  function questionPreview(q) {
    if(!q)return '<p>No question available.</p>';
    return '<p><strong>'+E(questionLabel(q.question_id))+'</strong></p>'+(q.assessable?'':'<p>'+E(unavailable)+'</p>')+'<details><summary>View original question</summary>'+officialPages(q)+'</details>';
  }
  function questionContent(q) {
    if(q.variant_id)return '<p class="question">'+M(studentPrompt(q.prompt))+'</p>'+variantGraph(q.diagram);
    const row=rows.find(r=>r.question_id===q.problem_id);
    return '<div id="official-question">'+(row?officialPages(row):pdf(q.problem_id.split('_Q')[0]))+'</div>';
  }
  function variantGraph(spec){
    if(spec?.kind!=='parabola_hyperbola')return '';
    const {h,k,a,b,x,y}=spec;if(![h,k,a,b,x,y].every(Number.isFinite))return '';
    const radius=k>0?Math.sqrt(-k/a):0, gx=k!==0?h-b/k:h;
    const lo=Math.min(0,h,x,h-radius,gx)-2,hi=Math.max(0,h,x,h+radius,gx)+2;
    const bot=Math.min(0,k,y)-5,top=Math.max(0,k,y)+5;
    const X=v=>34+(v-lo)/(hi-lo)*332,Y=v=>16+(top-v)/(top-bot)*238;
    const plot=(fn,left,right)=>{let d='',move=true;for(let i=0;i<=240;i++){const xx=left+(right-left)*i/240, yy=fn(xx);if(!Number.isFinite(yy)||yy<bot||yy>top){move=true;continue;}d+=(move?'M':'L')+X(xx).toFixed(2)+' '+Y(yy).toFixed(2)+' ';move=false;}return d;};
    const epsilon=(hi-lo)/1000, f=v=>a*(v-h)**2+k,g=v=>b/(v-h)+k;
    const mx=k>0?h-Math.sqrt(-k/a):NaN,tx=k!==0?h-b/k:NaN;
    const label=(xx,yy,t)=>'<text x="'+X(xx).toFixed(2)+'" y="'+Y(yy).toFixed(2)+'">'+E(t)+'</text>';
    return '<figure class="variant-graph"><svg viewBox="0 0 400 290" role="img" aria-label="Diagram of the same parabola f and hyperbola g, with points P and D and their asymptotes.">'+
      '<path d="M34 '+Y(0)+' H366 M'+X(0)+' 16 V254" class="axes"/>'+
      '<path d="M'+X(h)+' 16 V254 M34 '+Y(k)+' H366" class="asymptote"/>'+
      '<path d="'+plot(f,lo,hi)+'" class="graph-f"/><path d="'+plot(g,lo,h-epsilon)+plot(g,h+epsilon,hi)+'" class="graph-g"/>'+
      '<circle cx="'+X(h)+'" cy="'+Y(k)+'" r="3.5"/><circle cx="'+X(x)+'" cy="'+Y(y)+'" r="3.5"/>'+
      ([mx,tx].every(Number.isFinite)?'<circle cx="'+X(mx)+'" cy="'+Y(0)+'" r="3"/><circle cx="'+X(tx)+'" cy="'+Y(0)+'" r="3"/>'+label(mx-.3,-.6,'M')+label(tx+.2,-.6,'T'):'')+label(h+.25,k+.65,'P ('+h+'; '+k+')')+label(x+.25,y+.5,'D ('+x+'; '+y+')')+label(hi-.7,0-.5,'x')+label(.35,top-.5,'y')+
      '</svg><figcaption>f (solid) and g (dashed). Schematic graph of the practice question.</figcaption></figure>';
  }
  const err = e => E(e.message || 'Request failed');
  let screen='home', selectedClass=0, papers=[], paper='2025_P1', rows=[], selection='', selectedTopic='', current=null, history=[], variants=[], working=null, assessment=null, busy=false, exam=null, researchTab='Overview', drawState=null, draftKind='application';
  let teacherThreads=new Map(), lessonStep=1, currentLinkedSet='', completedMethods=new Set();
  let viewEpoch=0, lastError='', gradeIds=new Map(), usedVariants=new Set(), lessonPhase='original', lessonPlan=null, preceding=null, precedingMessage='', keyboardObserver=null;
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
    const frame=el('methodkeyboard');
    const k=frame?.dataset.ready==='true'?frame.contentWindow.MethodKeyboard:null;
    if(k) working=k.readWorking();
    if(exam?.active && working) {
      exam.answers[exam.index]=structuredClone(working);
      if(drawState){if(!drawState.byKind)drawState.byKind={};drawState.byKind[drawState.kind]=drawState.strokes;
        exam.drawings[exam.index]=structuredClone(drawState.byKind);}
    }
    return working || structuredClone(initial);
  }
  function mountKeyboard(value, examMode=false) {
    const frame=el('methodkeyboard');
    if(!frame)return;
    const epoch=viewEpoch;
    frame.addEventListener('load',()=>{
      if(epoch!==viewEpoch) return;
      const k=frame.contentWindow.MethodKeyboard;
      if(!k){showError(new Error('The mathematics keyboard could not load. Please reopen the question.'));return;}
      k.setQuestion(notebookPrompt());
      k.setMode(examMode);
      if(value) k.restoreWorking(value.learner_lines_latex,value.sbc_message,value.notebook_rows);
      if(!examMode)teacherThreads.forEach((turns,line)=>showTeacherThread(k,line));
      // All classroom questions, including an offered or demonstrated
      // variant, are assessable. Teaching never disables formative marking.
      frame.contentWindow.addEventListener('methodmarker:working-submit',e=>{
        if(epoch!==viewEpoch)return;
        working=e.detail;
        if(examMode)run(advanceExam);
        else run(markWorking);
      });
      frame.contentWindow.addEventListener('methodmarker:comment',e=>{
        if(epoch!==viewEpoch||examMode)return;
        run(()=>askInline(e.detail));
      });
      const fit=()=>{if(epoch===viewEpoch) {
        const d=frame.contentDocument;
        frame.style.height=Math.max(260, Math.ceil(d.querySelector('.app').getBoundingClientRect().bottom)+4)+'px';
      }};
      if(keyboardObserver)keyboardObserver.disconnect();
      keyboardObserver=new ResizeObserver(fit);
      keyboardObserver.observe(frame.contentDocument.querySelector('.app'));
      window.addEventListener('resize',fit,{once:true});fit();frame.dataset.ready='true';frame.style.visibility='visible';frame.setAttribute('aria-busy','false');
      const submit=el('lesson-submit');if(submit)submit.disabled=false;
    },{once:true});
  }
  function baseNav(){
    nav.innerHTML=exam?.active?'<span class="timer" id="navclock"></span>':[['Reception','reception'],['Classrooms','classrooms'],['Exam Room','exam'],['Reports & Research','reports'],['Salvatore Academies','salvatore']].map(([n,p])=>B(n,'go:'+p)).join('');
    document.querySelector('footer').textContent='Tanaka is an AI tool. He can make mistakes.';
  }
  function paint(html){viewEpoch++;if(keyboardObserver){keyboardObserver.disconnect();keyboardObserver=null;}baseNav();app.innerHTML='<div id="v7error" role="alert"></div>'+html;document.title='MethodMarker V7 — '+screen.replaceAll('_',' ');}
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
    return '<div class="v7filters"><label>Examination paper<select id="v7paper">'+papers.map(p=>'<option value="'+E(p)+'" '+(p===paper?'selected':'')+'>'+E(paperLabel(p))+'</option>').join('')+'</select></label><label>Topic<select id="v7topic"><option value="">All topics</option>'+Object.entries(topics).filter(([t])=>rows.some(q=>q.topic===t)).map(([t,n])=>'<option value="'+t+'" '+(t===selectedTopic?'selected':'')+'>'+E(n)+'</option>').join('')+'</select></label><label>Question<select id="v7question">'+actual.map(x=>'<option value="'+E(x.question_id)+'" '+(x.question_id===selection?'selected':'')+'>'+E(x.question_id.split('_Q')[1]+' · '+(topics[x.topic]||x.topic)+(x.assessable?'':' · unavailable'))+'</option>').join('')+'</select></label></div><div id="selectedprompt">'+questionPreview(q)+'</div>'+(examMode?'<label>Duration (minutes)<input id="duration" type="number" min="1" max="180" value="180"></label><div class="actions">'+B('Start timed question','start:question',true)+B('Start paper practice','start:paper')+'</div>':B('Open question','open',true));
  }
  function notebookPrompt(){return current.variant_id?studentPrompt(current.prompt):questionLabel(current.problem_id)+' — '+(rows.find(r=>r.question_id===current.problem_id)?.notebook_prompt||current.prompt);}
  function frameHtml(){return '<iframe id="methodkeyboard" title="Approved MethodKeyboard" aria-busy="true" style="visibility:hidden" src="/v7_keyboard.html"></iframe>';}
  function feedback(r){
    if(!r)return '';
    const score=r.method_assessed&&r.mark?'Method marks: '+r.mark.awarded+' / '+r.mark.total:'Method marks unavailable';
    const tips=[...new Set(r.presentation?.feedback||[])];
    const instruction=r.instruction;
    const start=instruction?.display_line_number||instruction?.line_number;
    const end=instruction?.display_line_end||instruction?.line_end||start;
    const evidenceLabel=start===end?'Line '+start:'Lines '+start+'–'+end;
    const diagnosis=instruction?'<strong>'+E(instruction.heading)+'</strong>'+
      (instruction.line_number?'<p class="working-quote">'+E(evidenceLabel)+': '+M(instruction.quote)+'</p>':'')+
      '<p>'+M(instruction.explanation)+'</p>'+
      (instruction.correction?'<p><strong>Correction:</strong> '+M(instruction.correction)+'</p>':'')+
      (instruction.next_step?'<p>'+M(instruction.next_step)+'</p>':''):'<p>'+E(r.diagnosis||'Working reviewed.')+'</p>';
    const advice=r.advisory?'<details open><summary>Additional teacher guidance</summary><p>Line '+E(r.advisory.line)+': '+M(r.advisory.quote)+'</p><p>'+M(r.advisory.explanation)+'</p><p>'+M(r.advisory.next_step)+'</p></details>':'';
    const teaching=instruction?.teaching?'<details><summary>Learn the method</summary><p class="native-teaching">'+M(instruction.teaching)+'</p></details>':'';
    return '<div class="feedback learner-feedback" data-testid="native-result">'+diagnosis+teaching+advice+
      '<p class="mark-summary">'+E(score)+'</p>'+
      (tips.length?'<div class="presentation-tips"><strong>Presentation</strong><ul>'+tips.map(t=>'<li>'+E(t)+'</li>').join('')+'</ul></div>':'')+'</div>';
  }
  function nextVariant(){
    const eligible=variants.filter(v=>!usedVariants.has(v.variant_id));
    return eligible.length?eligible[Math.floor(Math.random()*eligible.length)]:null;
  }
  async function activate(qid, variantId='', phase='original', prior=null, message=''){
    const q=rows.find(q=>q.question_id===qid);
    if(!q?.assessable)throw new Error(unavailable);
    const result=await api('/next_question?question_id='+encodeURIComponent(qid)+(variantId?'&variant_id='+encodeURIComponent(variantId):''));
    current=result;
    if(variantId&&q.question_id.startsWith('2025_P1_Q5.')){
      try{current.diagram=(await api('/v7/variant-diagram?session_id='+encodeURIComponent(result.session_id))).diagram;}catch(e){/* original question remains available */}
    }
    if(variantId){usedVariants.add(variantId);currentLinkedSet=variants.find(v=>v.variant_id===variantId)?.variant_set_id||"";}
    lessonPhase=phase;lessonPlan=null;lessonStep=1;preceding=prior;precedingMessage=message;
    history=[];teacherThreads=new Map();working=structuredClone(initial);assessment=null;drawState=null;screen='lesson';
    renderLesson();
    if(phase==='intervention'){
      try{
        lessonPlan=await api('/v7/lesson',{session_id:current.session_id,purpose:'intervention'});
        if(lessonPlan?.variant_id)usedVariants.add(lessonPlan.variant_id);
        el('lesson-content').innerHTML=lessonContent();
      }catch(e){ /* Independent practice remains available if a lesson is missing. */ }
    }
    window.scrollTo(0,0);
  }
  async function completeFamilyVariants(qid){
    const q=rows.find(q=>q.question_id===qid);
    if(!q?.assessable)throw new Error(unavailable);
    let items=await api('/founder/variants?question_id='+encodeURIComponent(qid));
    if(q.linked_family?.length>1){
      const siblings=await Promise.all(q.linked_family.filter(id=>id!==qid).map(id=>api('/founder/variants?question_id='+encodeURIComponent(id)).catch(()=>[])));
      items=items.filter(v=>v.variant_set_id&&siblings.every(list=>list.some(item=>item.variant_set_id===v.variant_set_id)));
    }
    return items;
  }
  async function openQuestion(qid,preferSet="",linked=false,ack=""){
    selection=qid;variants=await completeFamilyVariants(qid);
    gradeIds.clear();usedVariants.clear();currentLinkedSet="";
    // A linked continuation must not silently select an unrelated scenario.
    const v=linked?(preferSet&&variants.find(v=>v.variant_set_id===preferSet)):nextVariant();
    if(v)await activate(qid,v.variant_id,selectedClass===0?'offer':'practice',null,ack);
    else await activate(qid,'','original',null,ack);

  }
  async function practiceAgain(prior=null,message='',intervention=false){
    const v=nextVariant();
    if(!v){
      if(current.variant_id)await activate(selection,'','original',prior,message||'Let’s return to the examination question.');
      else {
        preceding=prior;precedingMessage=message||'Let’s try this examination question again.';
        assessment=null;el('native-feedback').innerHTML=feedback(preceding);el('lesson-content').innerHTML=lessonContent();updateLessonActions();
      }
      return;
    }
    await activate(selection,v.variant_id,intervention?'intervention':'practice',prior,message);
  }
  async function returnOriginal(prior=null,message='',skipped=false){
    if(skipped&&current.variant_id){
      try{await api('/v7/lesson',{session_id:current.session_id,purpose:'skip'});}
      catch(e){/* A telemetry problem must not trap a learner in practice. */}
    }
    await activate(selection,'','original',prior,message);
  }
  async function startWalkthrough(){
    if(!current?.variant_id||!['offer','practice','intervention'].includes(lessonPhase))return;
    capture();
    lessonPlan=await api('/v7/lesson',{session_id:current.session_id,purpose:'walkthrough'});
    lessonPhase='walkthrough';lessonStep=1;renderLesson();
  }
  function workedExample(plan){
    if(!plan?.steps?.length)return '';
    const detailed=plan.explanations?.some(step=>step.explanation);
    const all=detailed?plan.explanations:plan.steps.map(working=>({working,explanation:'',check:''}));
    const progressive=['walkthrough','intervention'].includes(lessonPhase);
    const shown=progressive?all.slice(0,lessonStep):all;
    const steps=shown.map(step=>'<li>'+(step.explanation?'<p>'+M(step.explanation)+'</p>':'')+'<div class="teacher-math">'+M(step.working)+'</div>'+(step.check?'<small>'+M(step.check)+'</small>':'')+'</li>').join('');
    const more=progressive&&shown.length<all.length?'<div class="teacher-step-nav"><small>Step '+shown.length+' of '+all.length+'</small>'+B('Next teaching step','teach:next',true)+B('Show all steps','teach:all')+'</div>':'';
    const method=!detailed&&plan.method_hints?.length?'<section class="lesson-marking"><strong>How to approach this question</strong><ul>'+plan.method_hints.map(v=>'<li>'+M(v)+'</li>').join('')+'</ul></section>':'';
    const marks=plan.mark_criteria?.length?'<section class="lesson-marking"><strong>Where you earn marks</strong><ul>'+plan.mark_criteria.map(m=>'<li>'+E(m.marks+' mark'+(m.marks===1?'':'s')+' — '+m.description)+'</li>').join('')+'</ul><small>One marking route for this practice question. The marker assesses your actual work.</small></section>':'';
    const risks=plan.risks?.length?'<section class="lesson-risks"><strong>Common mistakes to avoid</strong><ul>'+plan.risks.map(v=>'<li>'+M(v)+'</li>').join('')+'</ul></section>':'';
    const evidence=plan.diagnostic_evidence?.length?'<details class="lesson-diagnostic"><summary>What DBE diagnostics reported</summary>'+plan.diagnostic_evidence.map(v=>'<p>'+M(v)+'</p>').join('')+'<small>Historical aggregate evidence, not a diagnosis of your working.</small></details>':'';
    return '<div class="teacher-example">'+(plan.example===current?.prompt?'':'<p><strong>Separate worked example</strong></p><p class="teacher-math">'+M(studentPrompt(plan.example||''))+'</p>')+'<ol>'+steps+'</ol>'+more+method+marks+risks+evidence+
      (detailed?'<details><summary>Answer-book working</summary><ol>'+(plan.display_steps||plan.steps).map(line=>'<li class="teacher-math">'+M(line)+'</li>').join('')+'</ol></details>':'')+'</div>';
  }
  function lessonContent(){
    if(lessonPhase==='offer')return '<p>'+E(summaries.teach_first)+'</p><p class="muted">You can try this question yourself and submit your working, or ask me to teach it first.</p>';
    if(lessonPhase==='walkthrough')return '<p>'+M(lessonPlan?.principle||'Let’s look at this method together.')+'</p>'+workedExample(lessonPlan);
    if(lessonPhase==='intervention')return '<p>'+M(lessonPlan?.principle||'Let’s work on the step that needs attention.')+'</p>'+workedExample(lessonPlan);
    if(lessonPhase==='practice')return '<p>'+E(selectedClass===0?'Try this one yourself.':summaries[modes[selectedClass]])+'</p>'+(selectedClass!==0?'<p class="muted">Write your first mathematical step in the exercise book, or enter your idea in the teacher comment.</p>':'');
    return '<p>'+E(selectedClass===0?'Your turn. Try the examination question.':selectedClass===1?'Show me how you would approach this question.':'Let’s apply what we have discussed.')+'</p>'+(selectedClass!==0?B('Tell my teacher my idea','teacher:focus'):'');
  }
  function lessonActions(){
    if(lessonPhase==='offer')return B('Walk me through it','walk',true)+B('Skip teaching','original');
    if(lessonPhase==='walkthrough')return B('Try the exam question','original',true)+(nextVariant()?B('Try a similar question','practice'):'');
    if(current.variant_id)return (lessonPhase==='practice'&&selectedClass!==0?B('Tell my teacher my idea','teacher:focus',true)+B('Teach me this step','walk'):'')+B('Skip to exam question','original')+(assessment&&assessment.match!=='MATCH'&&nextVariant()?B('Try another question','practice'):'');
    if(assessment?.match==='MATCH')return nextVariant()?B('Another question like this','practice'):'';
    return assessment&&nextVariant()?B('Try a similar question','practice'):'';
  }
  function updateLessonActions(){if(el('lesson-actions'))el('lesson-actions').innerHTML=lessonActions();}
  function classroomQuestions(){return rows.filter(q=>q.assessable&&(!selectedTopic||q.topic===selectedTopic));}
  function classroomNavigation(){
    const eligible=classroomQuestions(), index=eligible.findIndex(q=>q.question_id===selection);
    return '<div class="classroom-navigation"><span>'+E(questionLabel(selection))+' · '+(index+1)+' of '+eligible.length+'</span><div class="classroom-navigation-buttons">'+
      (index>0?B('Previous question','lesson:prev'):'')+
      (index>=0&&index+1<eligible.length?B('Next exam question','lesson:next',true):'<span>Last question</span>')+
      B('Change paper or topic','go:topics')+'</div></div>';
  }
  function renderLesson(){
    const t=faculty[selectedClass];
    const title=current.variant_id?'A similar question':questionLabel(current.problem_id);
    const currentFeedback=assessment||preceding;
    paint('<div class="classroom-heading"><div class="teacher-identity"><img src="'+t.img+'" alt=""><div><h2>'+E(t.name)+'</h2><small>'+E(t.method)+'</small></div></div>'+'</div>'+classroomNavigation()+'<div class="v7class-grid"><section class="panel teacher-board"><h2>'+E(title)+'</h2>'+questionContent(current)+(rows.find(r=>r.question_id===selection)?.linked_guidance?'<p class="linked-guidance">'+M(rows.find(r=>r.question_id===selection).linked_guidance)+'</p>':'')+'<div id="dialogue" aria-live="polite"><div id="lesson-content">'+lessonContent()+'</div></div><div id="lesson-actions" class="actions">'+lessonActions()+'</div></section><section class="panel notebook"><div id="native-feedback" aria-live="polite">'+(precedingMessage?'<p class="learning-transition">'+E(precedingMessage)+'</p>':'')+feedback(currentFeedback)+'</div>'+notebookTools()+'</section></div>');
    mountKeyboard(working);mountDrawing();
  }
  function showTeacherThread(k,line){
    const turns=teacherThreads.get(line)||[];
    const name=faculty[selectedClass].name;
    const text=turns.slice(-4).map(t=>'You: '+t.question+'\n'+name+': '+(t.reply||'Thinking…')).join('\n\n');
    k.showAdvice(text,line||null);
  }
  async function askInline(detail){
    if(!current||!detail?.message?.trim())return;
    const consent=detail.message.replace(/^#\s*/,'').trim().toLowerCase().replace(/[.!]+$/,'');
    if(lessonPhase==='offer'&&/^(yes|yes ma[’']?am|ok|okay|okay ma[’']?am|sure|please do|yes please)$/.test(consent))return startWalkthrough();
    if(current.variant_id&&/^(skip|skip it|skip teaching|skip to exam question)$/.test(consent))return returnOriginal(null,'',true);
    const k=el('methodkeyboard')?.contentWindow?.MethodKeyboard;
    if(!k)return;
    const sid=current.session_id, epoch=viewEpoch, line=detail.inline?detail.active_line:0;
    const stillHere=()=>current?.session_id===sid&&viewEpoch===epoch;
    const turn={question:detail.message.replace(/^#\s*/,''),reply:'',pending:false,status:''};
    const turns=teacherThreads.get(line)||[];turns.push(turn);teacherThreads.set(line,turns);
    k.setBusy(true);showTeacherThread(k,line);
    try{
      const msg=turn.question+'\nAbout line '+detail.active_line+
        (detail.active_latex?': '+detail.active_latex:'')+
        (detail.working?.length?'\nMy working: '+detail.working.join(' ; '):'');
      const proposed=[...history.slice(-16),{role:'user',content:msg.slice(0,2000)}];
      // General comments and per-line comments carry the same actual working.
      const request={session_id:sid,mode:modes[selectedClass],history:proposed,notebook:{
        line:detail.active_line,latex:(detail.active_latex||'').slice(0,1000),working:(detail.working||[]).slice(0,100).map(x=>x.slice(0,1000)),comment:turn.question.slice(0,1000)}};
      const local=await api('/v7/classroom',{...request,local_only:true});
      if(!stillHere())return;
      turn.reply=local.text;turn.pending=local.llm_status==='available';
      history=[...proposed,{role:'assistant',content:local.text.slice(0,2000)}];
      k.clearComment(line||null,turn.question);k.setBusy(false);showTeacherThread(k,line);
      // Local teaching arrives immediately. Optional remote enrichment does
      // not block the notebook, feedback or another learner question.
      if(turn.pending){
        const version=history;
        api('/v7/classroom',request).then(reply=>{
          if(!stillHere())return;
          turn.pending=false;
          if(reply.llm_status==='accepted') {
            turn.reply=reply.text;
            if(history===version)history=[...proposed,{role:'assistant',content:reply.text.slice(0,2000)}];
          }
          showTeacherThread(k,line);
        }).catch(()=>{if(stillHere()){turn.pending=false;showTeacherThread(k,line);}});
      }
    }catch(e){if(stillHere()){turn.reply='I could not read that comment just now. Please try again.';showTeacherThread(k,line);}}
    finally{if(stillHere())k.setBusy(false);}
  }
  async function mark(q,w){
    if(!w.learner_lines_latex.length)return null;
    const math={learner_lines_latex:w.learner_lines_latex,sbc_message:'',tab_used:w.tab_used};
    const key=JSON.stringify([q.session_id,q.problem_id,q.variant_id,math]);
    if(!gradeIds.has(key))gradeIds.set(key,crypto.randomUUID());
    const result=await api('/grade',{...math,session_id:q.session_id,attempt_id:gradeIds.get(key)});
    if(result.instruction?.line_number&&w.notebook_rows){
      const mapping=w.notebook_rows.map((r,i)=>r.latex.trim()?i+1:null).filter(i=>i!==null);
      result.instruction.display_line_number=mapping[result.instruction.line_number-1];
      if(result.instruction.line_end)result.instruction.display_line_end=mapping[result.instruction.line_end-1];
    }
    return result;
  }
  async function markWorking(){
    const frame=el('methodkeyboard');
    if(frame?.dataset.ready!=='true')throw new Error('Wait for the keyboard to finish loading.');
    const w=capture();
    const k=frame.contentWindow.MethodKeyboard;
    if(!w.learner_lines_latex.length){k.setStatus('Enter your mathematical working first.');showError(new Error('Enter your mathematical working first.'));return;}
    try{assessment=await mark(current,w);}catch(e){k.setStatus('Could not mark your working. Try again.');throw e;}
    el('native-feedback').innerHTML=feedback(assessment);
    k.highlightLine(assessment.instruction?.line_number,assessment.instruction?.line_end);
    k.setStatus('Working assessed.');
    updateLessonActions();
    if(assessment.match==='MATCH')completedMethods.add(current.problem_id+'|'+(current.variant_id?currentLinkedSet:'original'));
    if(current.variant_id&&assessment.match==='MATCH'){
      await returnOriginal(assessment,'Well done. Now try the original examination question.');
    }else if(!current.variant_id&&assessment.match!=='MATCH'&&nextVariant()){
      await practiceAgain(assessment,'Let’s work on the method with a similar question.',true);
    }else if(current.variant_id&&assessment.match!=='MATCH'){
      // Keep the actual variant and feedback visible; never replace its
      // mathematical marking with an LLM response.
      if(!lessonPlan&&nextVariant()){
        lessonPlan=await api('/v7/lesson',{session_id:current.session_id,purpose:'intervention'});
        if(lessonPlan?.variant_id)usedVariants.add(lessonPlan.variant_id);
        lessonPhase='intervention';el('lesson-content').innerHTML=lessonContent();
        updateLessonActions();
      }
    }
  }
  async function nextLessonQuestion(direction=1){
    const eligible=classroomQuestions();
    const i=eligible.findIndex(q=>q.question_id===selection);
    if(i<0||!eligible[i+direction])return;
    if(current?.variant_id&&lessonPhase!=='walkthrough'){
      try{await api('/v7/lesson',{session_id:current.session_id,purpose:'skip'});}catch(e){/* no learner lock-in */}
    }
    const next=eligible[i+direction], same=eligible[i].linked_family?.includes(next.question_id);
    const context=current?.variant_id?currentLinkedSet:'original';
    const ack=same&&direction>0&&completedMethods.has(selection+'|'+context)?
      'Your method on '+questionLabel(selection)+' was accepted. Let’s use that reasoning in this next part.':'';
    await openQuestion(next.question_id,current?.variant_id?currentLinkedSet:'',Boolean(same),ack);
  }
  async function startExam(scope){
    const duration=Number(el('duration').value);
    if(!Number.isInteger(duration)||duration<1||duration>180)throw new Error('Choose a duration from 1 to 180 minutes.');
    const questions=scope==='paper'?rows.filter(q=>q.assessable):rows.filter(q=>q.question_id===selection&&q.assessable);
    if(!questions.length)throw new Error('Choose an available question.');
    exam={active:true,questions,index:0,answers:{},drawings:{},results:[],deadline:Date.now()+duration*60000,paper};
    working=null;gradeIds.clear();screen='active_exam';await showExamItem();
  }
  async function showExamItem(){
    const q=exam.questions[exam.index];
    current=await api('/next_question?question_id='+encodeURIComponent(q.question_id));
    working=exam.answers[exam.index]||structuredClone(initial);drawState=null;
    paint('<section class="panel"><div class="exam-heading"><div><small>'+E(paperLabel(exam.paper))+'</small><h2>'+E(questionLabel(q.question_id))+'</h2></div><label>Go to question<select id="exam-jump">'+exam.questions.map((it,i)=>'<option value="'+i+'" '+(i===exam.index?'selected':'')+'>'+E(questionLabel(it.question_id))+(exam.answers[i]?.learner_lines_latex.length?' ✓':'')+'</option>').join('')+'</select></label></div><p>Question '+(exam.index+1)+' of '+exam.questions.length+' · Marks appear when you submit the paper.</p><div class="v7class-grid"><div class="teacher-board">'+questionContent(current)+'</div><div class="notebook">'+notebookTools()+'</div></div><div class="actions">'+(exam.index?B('Previous','exam:prev'):'')+(exam.index+1<exam.questions.length?B('Next question','exam:next',true)+B('Skip','exam:next'):'')+B('Submit paper','exam:finish',exam.index+1===exam.questions.length)+'</div></section>');
    mountKeyboard(working,true);mountDrawing();
    if(exam.drawings[exam.index]){drawState.byKind=structuredClone(exam.drawings[exam.index]);drawState.strokes=drawState.byKind.handwriting||[];drawState.paint();}
    tick();
  }
  async function advanceExam(){
    if(el('methodkeyboard')?.dataset.ready!=='true')return;
    capture();
    if(exam.index+1<exam.questions.length){exam.index++;await showExamItem();}
    else el('methodkeyboard').contentWindow.MethodKeyboard.setStatus('Answer saved. Submit the paper when you are ready.');
  }
  async function finishExam(){
    capture();exam.active=false;screen='review';loading('Marking your submitted working…');
    for(let i=0;i<exam.questions.length;i++){
      if(exam.results[i])continue;
      const q=exam.questions[i], w=exam.answers[i];
      if(!w?.learner_lines_latex.length){exam.results[i]={question:q,result:null};continue;}
      try{const session=await api('/next_question?question_id='+encodeURIComponent(q.question_id));exam.results[i]={question:q,result:await mark(session,w)};}
      catch(e){exam.results[i]={question:q,error:'This answer could not be marked. Please try again in the classroom.'};}
    }
    renderReview();
  }
  function renderReview(){
    const r=exam.results;
    const completed=r.filter(x=>x.result).length;
    paint('<h1>Paper review</h1><p>'+E(paperLabel(exam.paper))+' · '+completed+' of '+exam.questions.length+' questions marked. This is a review of the selected questions, not an official paper total.</p>'+r.map(x=>'<section class="panel"><h2>'+E(questionLabel(x.question.question_id))+'</h2>'+(x.error?'<p role="alert">'+E(x.error)+'</p>':x.result?feedback(x.result)+B(x.result.match==='MATCH'?'Another question like this':'Work on this question','review:practice:'+x.question.question_id):'<p>Not attempted.</p>')+'</section>').join('')+B('Reports & Research','go:reports',true));
  }
  function tick(){
    if(!exam?.active)return;
    const seconds=Math.max(0,Math.ceil((exam.deadline-Date.now())/1000));
    if(el('navclock'))el('navclock').textContent=Math.floor(seconds/60)+':'+String(seconds%60).padStart(2,'0');
    if(!seconds && !busy)run(finishExam);
  }
  setInterval(tick,500);
  function notebookTools(){return '<div class="notebook-modes" aria-label="Exercise book input">'+B('Type','notebook:typed',true)+B('Handwrite','notebook:handwriting')+B('Graph','notebook:graph')+B('Board','notebook:teaching_board')+'</div>'+(screen==='lesson'?'<div id="lesson-submit-row" class="actions"><button id="lesson-submit" class="primary" type="button" data-v7="lesson:submit" disabled>'+E(current?.variant_id?'Submit practice working':'Submit working')+'</button></div>':'')+frameHtml()+'<div id="drawingtools" hidden><p class="notebook-drawing-question">'+E(notebookPrompt())+'</p><canvas id="v7canvas" width="900" height="520" aria-label="Drawing workspace"></canvas><div class="actions">'+B('Undo stroke','draw:undo')+B('Clear drawing','draw:clear')+B('Save drawing evidence','draw:save',true)+'</div><p class="muted">Drawings are saved separately; typed mathematical working is currently used for automatic assessment.</p><p id="drawstatus" role="status"></p></div>';}
  function setNotebookMode(mode){
    const frame=el('methodkeyboard'),panel=el('drawingtools');
    if(mode!=='typed'){
      if(!drawState.byKind)drawState.byKind={};
      drawState.byKind[drawState.kind]=drawState.strokes;
      drawState.kind=mode;drawState.strokes=drawState.byKind[mode]||[];drawState.paint();
    }
    frame.hidden=mode!=='typed';panel.hidden=mode==='typed';
    const submitRow=el('lesson-submit-row');if(submitRow)submitRow.hidden=mode!=='typed';
    document.querySelectorAll('.notebook-modes button').forEach(b=>{b.classList.toggle('primary',b.dataset.v7==='notebook:'+mode);b.setAttribute('aria-pressed',String(b.dataset.v7==='notebook:'+mode));});
  }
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
    else if(screen==='topics'||screen==='exam'){loading('Loading the historical examination catalogue…');await getRows();const t=faculty[selectedClass];paint('<small>'+E(screen==='exam'?'EXAM ROOM':'CLASS '+t.letter)+'</small><h1>'+E(screen==='exam'?'Work under exam conditions.':'Choose a topic.')+'</h1>'+staff(screen==='exam'?'AI INVIGILATOR':'ACADEMIC SUPERVISOR',screen==='exam'?'Work independently.':t.name+' · '+t.method)+'<section class="panel">'+picker(screen==='exam')+'</section>');}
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
    if(a==='teacher:focus'){const field=el('methodkeyboard')?.contentDocument?.getElementById('sbc');if(field){field.scrollIntoView({block:'center'});field.focus();}return;}
    if(a==='lesson:submit'&&screen==='lesson')return markWorking();
    if(a==='walk')return startWalkthrough();
    if(a==='teach:next'||a==='teach:all'){
      if(!['walkthrough','intervention'].includes(lessonPhase)||!lessonPlan)return;
      lessonStep=a==='teach:all'?Infinity:lessonStep+1;
      el('lesson-content').innerHTML=lessonContent();return;
    }
    if(a==='original')return returnOriginal(null,'',lessonPhase!=='walkthrough');
    if(a==='practice')return practiceAgain(assessment);
    if(a==='lesson:next'||a==='lesson:prev')return nextLessonQuestion(a==='lesson:prev'?-1:1);
    if(a.startsWith('review:practice:')){
      const qid=a.slice('review:practice:'.length), result=exam.results.find(x=>x.question.question_id===qid)?.result;
      paper=exam.paper;await getRows();selection=qid;
      variants=await completeFamilyVariants(qid);gradeIds.clear();usedVariants.clear();
      const v=nextVariant();
      if(v)await activate(qid,v.variant_id,result?.match==='MATCH'?'practice':'intervention',result,'Let’s practise this skill.');
      else await activate(qid,'','original',result,'Let’s review this question.');
      return;
    }
    if(a.startsWith('start:'))return startExam(a.slice(6));
    if(a.startsWith('exam:')){if(el('methodkeyboard')?.dataset.ready!=='true')throw new Error('Wait for the keyboard to finish loading.');if(a==='exam:finish')return finishExam();capture();exam.index+=a==='exam:next'?1:-1;return showExamItem();}
    if(a.startsWith('notebook:'))return setNotebookMode(a.slice(9));
    if(a.startsWith('draw:')){
      if(a==='draw:clear')drawState.strokes=[];else if(a==='draw:undo')drawState.strokes.pop();else{await api('/v7/records',{kind:'board',fields:{question_id:current.problem_id,drawing_type:drawState.kind,drawing:JSON.stringify(drawState.strokes)}});el('drawstatus').textContent='Drawing evidence saved.';}drawState.paint();
    }
  }
  document.addEventListener('click',e=>{const b=e.target.closest('[data-v7]');if(!b)return;e.preventDefault();e.stopImmediatePropagation();run(()=>action(b.dataset.v7));},true);
  document.addEventListener('change',e=>{
    if(e.target.id==='v7paper'){paper=e.target.value;selectedTopic='';selection='';run(render);}
    else if(e.target.id==='v7topic'){selectedTopic=e.target.value;run(render);}
    else if(e.target.id==='v7question'){selection=e.target.value;const q=rows.find(x=>x.question_id===selection);el('selectedprompt').innerHTML=questionPreview(q);}
    else if(e.target.id==='exam-jump'){const target=Number(e.target.value);run(async()=>{if(el('methodkeyboard')?.dataset.ready!=='true')return;capture();exam.index=target;await showExamItem();});}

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
