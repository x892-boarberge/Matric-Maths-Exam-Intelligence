/* Offline, escaped textbook rendering. Does not parse or alter submitted
   mathematics. Only visually formats recognized notation and fractions. */
((root) => {
  'use strict';
  const escape = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const sup = '⁰¹²³⁴⁵⁶⁷⁸⁹';
  function typography(value) {
    return String(value ?? '').replace(/\\sqrt\{([^{}]*)\}/g,'√($1)')
      .replace(/\bsqrt\s*\(/gi,'√(')
      .replace(/\^(?:\{(-?\d+)\}|(-?\d+)(?!\d|\.\d))/g,(_,braced,bare)=>[...(braced||bare)].map(c=>c==='-'?'⁻':sup[Number(c)]).join(''))
      .replace(/(?<=\d|\))\*(?=\d|\()/g,'×');
  }
  function closing(text,start) {
    if(text[start]!=='(')return -1;
    let depth=0;
    for(let i=start;i<text.length;i++){
      if(text[i]==='(')depth++;
      else if(text[i]===')'&&!--depth)return i;
    }
    return -1;
  }
  function mathAtoms(text,depth=0) {
    if(depth>12)return '<mtext>'+escape(typography(text))+'</mtext>';
    let out='', i=0;
    while(i<text.length) {
      const tail=text.slice(i);
      const radical=tail.match(/^(?:sqrt|√)\s*\(/i);
      if(radical) {
        const start=i+radical[0].length-1, end=closing(text,start);
        if(end!==-1){out+='<msqrt><mrow>'+mathAtoms(text.slice(start+1,end),depth+1)+'</mrow></msqrt>';i=end+1;continue;}
      }
      const tok=tail.match(/^(?:\d+(?:\.\d+)?|[a-zA-Z]|[+\-−±×*÷=()\[\]<>≤≥]|\s+|.)/u)?.[0];
      if(!tok){i++;continue;}
      i+=tok.length;
      if(/^\s+$/.test(tok))continue;
      let node=/^\d/.test(tok)?'<mn>'+escape(tok)+'</mn>':/^[a-z]$/i.test(tok)?'<mi>'+escape(tok)+'</mi>':'<mo>'+escape(tok==='*'?'×':tok==='-'?'−':tok)+'</mo>';
      const power=text.slice(i).match(/^\^(?:\{(-?\d+)\}|(-?\d+)(?!\d|\.\d))|^([⁰¹²³⁴⁵⁶⁷⁸⁹⁻]+)/u);
      if(power) {
        const n=power[1]||power[2]||[...power[3]].map(c=>c==='⁻'?'-':String(sup.indexOf(c))).join('');
        node='<msup>'+node+'<mn>'+escape(n)+'</mn></msup>';i+=power[0].length;
      }
      out+=node;
    }
    return out;
  }
  function html(value) {
    const text=String(value ?? '');
    // Strict balanced numerator/denominator after an equation assignment.
    // Keep the rest as escaped text; never evaluate or interpret arbitrary HTML.
    let out='', pos=0;
    const assignment=/\bx\s*=\s*\(/gi;
    for(let match; (match=assignment.exec(text));) {
      const start=match.index+match[0].length-1, end=closing(text,start);
      if(end<0)continue;
      const slash=text.slice(end+1).match(/^\s*\/\s*/);
      if(!slash)continue;
      const dstart=end+1+slash[0].length;
      let dend, denominator;
      if(text[dstart]==='('){
        dend=closing(text,dstart);if(dend<0)continue;
        denominator=text.slice(dstart+1,dend);
      }else{
        const simple=text.slice(dstart).match(/^(?:[+-]?\d+(?:\.\d+)?)(?![\da-zA-Z^]|\.\d)/);
        if(!simple)continue;
        denominator=simple[0];dend=dstart+denominator.length-1;
      }
      // Keep complex unsupported formatting as legible escaped typography.
      if(dend-start>500)continue;
      out+=escape(typography(text.slice(pos,match.index)))+
        '<math class="mm-fraction" xmlns="http://www.w3.org/1998/Math/MathML"><mrow><mi>x</mi><mo>=</mo><mfrac><mrow>'+mathAtoms(text.slice(start+1,end))+'</mrow><mrow>'+mathAtoms(denominator)+'</mrow></mfrac></mrow></math>';
      pos=dend+1;assignment.lastIndex=pos;
    }
    return out+escape(typography(text.slice(pos)));
  }
  const api={html,typography};
  if(typeof module==='object'&&module.exports)module.exports=api;
  else root.MethodMarkerMathDisplay=api;
})(typeof globalThis==='object'?globalThis:this);
