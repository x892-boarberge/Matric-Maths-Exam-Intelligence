/* Local presentation grammar. No evaluation, no changes to answers or marking.
   Strict expression spans are formatted as MathML; everything else is escaped. */
((root)=>{
  'use strict';
  const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const digits='⁰¹²³⁴⁵⁶⁷⁸⁹';
  function typography(value){
    return String(value??'').replace(/\\sqrt\{([^{}]*)\}/g,'√($1)').replace(/\bsqrt\s*\(/gi,'√(')
      .replace(/\^(?:\{(-?\d+)\}|(-?\d+)(?!\d|\.\d))/g,(_,a,b)=>[...(a||b)].map(c=>c==='-'?'⁻':digits[+c]).join(''))
      .replace(/(?<=\d|\))\*(?=\d|\()/g,'×');
  }
  const wrap=(tag,value)=>'<'+tag+'>'+value+'</'+tag+'>';
  const mo=v=>wrap('mo',esc(v==='-'?'−':v==='*'?'×':v));
  const node=(h,rich=false,bare=null)=>({h,rich,bare});
  const joined=(a,op,b)=>node(a.h+mo(op)+b.h,a.rich||b.rich);
  const row=h=>wrap('mrow',h);
  class Parser {
    constructor(text,start){this.t=text;this.i=start;this.start=start;this.depth=0;}
    ws(){while(/[ \t]/.test(this.t[this.i]||'')&&this.i-this.start<500)this.i++;}
    eat(re){const p=this.i;this.ws();const m=this.t.slice(this.i,this.start+501).match(re);if(!m){this.i=p;return null;}this.i+=m[0].length;return m[0];}
    group(op,cl){
      if(!this.eat(op))return null;
      if(++this.depth>16)throw Error('depth');
      const a=this.expr();if(!a||!this.eat(cl))throw Error('unclosed');
      this.depth--;return node(mo('(')+a.h+mo(')'),a.rich,a.h);
    }
    atom(){
      const p=this.i;
      if(this.eat(/^[Σ∑]/)){
        if(!this.eat(/^_/))return node(mo('∑'),true);
        const lower=this.group(/^\(/,/^\)/)||this.group(/^\{/,/^\}/);
        if(!lower||!this.eat(/^\^/))throw Error('sum limits');
        const upper=this.group(/^\(/,/^\)/)||this.group(/^\{/,/^\}/)||this.atom();
        if(!upper)throw Error('upper limit');
        return node('<munderover>'+mo('∑')+row(lower.bare??lower.h)+row(upper.bare??upper.h)+'</munderover>',true);
      }
      if(this.eat(/^(?:sqrt|√)(?![a-z])/i)){
        const a=this.group(/^\(/,/^\)/)||this.group(/^\{/,/^\}/);
        if(!a)throw Error('root');
        return node(wrap('msqrt',row(a.bare)),true);
      }
      const grouped=this.group(/^\(/,/^\)/);if(grouped)return grouped;
      const num=this.eat(/^\d+(?:\.\d+)?/);if(num)return node(wrap('mn',esc(num)));
      const word=this.eat(/^[a-zA-Z]+/);
      if(word&&(/^[a-zA-Z]$/.test(word)||/^(?:ab|ac|bc|xy|yx|ar|ax|bx|cx|dx|dy)$/i.test(word))){
        return node([...word].map(c=>wrap('mi',esc(c))).join(''));
      }
      this.i=p;return null;
    }
    postfix(){
      let a=this.atom();if(!a)return null;
      if(this.eat(/^_/)){
        const sub=this.eat(/^inf(?![a-z])/i);const v=sub?node(mo('∞')):this.group(/^\{/,/^\}/)||this.atom();
        if(!v)throw Error('subscript');
        a=node('<msub>'+row(a.h)+row(v.bare??v.h)+'</msub>',true);
      }
      if(this.eat(/^\^/)){
        const b=this.group(/^\(/,/^\)/)||this.group(/^\{/,/^\}/)||this.unary();
        if(!b)throw Error('power');
        // Keep simple numeric/letter atom directly as a child; groups use mrow.
        const base=a.h.startsWith('<mn>')||a.h.startsWith('<mi>') ? (/<\/(?:mn|mi)>$/.test(a.h)&&a.h.match(/<(mn|mi)>/g)?.length===1?a.h:row(a.h)):row(a.h);
        const exp=b.bare!==null?row(b.bare):(/^(?:<mn>[^<]+<\/mn>|<mi>[^<]+<\/mi>)$/.test(b.h)?b.h:row(b.h));
        a=node('<msup>'+base+exp+'</msup>',true);
      }else{
        const exp=this.eat(/^[⁰¹²³⁴⁵⁶⁷⁸⁹⁻]+/);
        if(exp){const n=[...exp].map(c=>c==='⁻'?'-':digits.indexOf(c)).join('');a=node('<msup>'+a.h+wrap('mn',esc(n))+'</msup>',true);}
      }
      return a;
    }
    unary(){
      const sign=this.eat(/^[+\-−±]/);
      if(sign){const a=this.unary();if(!a)throw Error('sign');return node(mo(sign)+a.h,a.rich);}
      return this.postfix();
    }
    product(){
      let a=this.unary();if(!a)return null;
      for(let k=0;k<100;k++){
        const p=this.i,op=this.eat(/^[*/×÷]/);
        if(op){
          const b=this.unary();if(!b){this.i=p;break;}
          a=op==='/'?node('<mfrac>'+row(a.bare??a.h)+row(b.bare??b.h)+'</mfrac>',true):joined(a,op,b);
        }else{
          // Juxtaposition: a variable, number or bracket, but never a prose word.
          const b=this.postfix();
          if(!b){this.i=p;break;}
          a=node(a.h+b.h,a.rich||b.rich);
        }
      }
      return a;
    }
    sum(){let a=this.product();if(!a)return null;for(let n=0;n<100;n++){const p=this.i,op=this.eat(/^[+\-−±]/);if(!op)break;const b=this.product();if(!b){this.i=p;break;}a=joined(a,op,b);}return a;}
    expr(){let a=this.sum();if(!a)return null;for(let n=0;n<30;n++){const p=this.i,op=this.eat(/^(?:<=|>=|!=|[=<>≤≥≠])/);if(!op)break;const b=this.sum();if(!b){this.i=p;break;}a=joined(a,op,b);}return a;}
  }
  function html(value){
    const text=String(value??'');let out='',pos=0,i=0;
    while(i<text.length){
      // Only begin at a word boundary; skip underscore-bearing internal IDs.
      if(i>0&&/[a-zA-Z0-9_]/.test(text[i-1])){i++;continue;}
      if(!/[a-zA-Z0-9(√Σ∑+\-−]/.test(text[i])){i++;continue;}
      try{
        const p=new Parser(text,i),a=p.expr();
        if(a?.rich&&p.i>i&&p.i-i<=500&&!/[a-zA-Z0-9_^]/.test(text[p.i]||'')){
          out+=esc(typography(text.slice(pos,i)))+'<math class="mm-fraction" xmlns="http://www.w3.org/1998/Math/MathML">'+row(a.h)+'</math>';
          i=p.i;pos=i;continue;
        }
      }catch(_){/* Preserve unsupported input verbatim as escaped typography. */}
      i++;
    }
    return out+esc(typography(text.slice(pos)));
  }
  const api={html,typography};if(typeof module==='object'&&module.exports)module.exports=api;else root.MethodMarkerMathDisplay=api;
})(typeof globalThis==='object'?globalThis:this);
