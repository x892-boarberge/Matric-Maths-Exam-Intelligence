const test=require('node:test');
const assert=require('node:assert/strict');
const {html,typography}=require('../docs/v7/math-display.js');
test('quadratic example renders actual fraction, root and exponent',()=>{
  const result=html('x=(-35±sqrt(35^2-4(5)(2)))/(2*5).');
  assert.match(result,/<mfrac>/);
  assert.match(result,/<msqrt>/);
  assert.match(result,/<msup><mn>35<\/mn><mn>2<\/mn><\/msup>/);
  assert.match(result,/<mn>2<\/mn><mo>×<\/mo><mn>5<\/mn>/);
  assert.doesNotMatch(result,/sqrt\(/);
  assert.doesNotMatch(result,/\^2/);
});
test('symbolic formula and two lines stay intact',()=>{
  const result=html('x = (−b ± √(b² − 4ac)) / (2a)\nx=(-35±sqrt(1185))/(10).');
  assert.equal((result.match(/<mfrac>/g)||[]).length,2);
  assert.equal((result.match(/<msqrt>/g)||[]).length,2);
  assert.match(result,/\n/);
});
test('fallback typography and HTML escaping',()=>{
  assert.equal(typography('5x^2+2=-35x'), '5x²+2=-35x');
  const result=html('<img src=x onerror=alert(1)> sqrt(4) and 8x^2 > 2x');
  assert.doesNotMatch(result,/<img/);
  assert.match(result,/&lt;img/);
  assert.match(result,/<msqrt><mrow><mn>4<\/mn><\/mrow><\/msqrt>/);
  assert.match(result,/<msup><mi>x<\/mi><mn>2<\/mn><\/msup><mo>&gt;<\/mo>/);
});
test('numeric denominator uses fraction even with final sentence punctuation',()=>{
  const result=html('x=(-38±sqrt(1404))/10.');
  assert.match(result,/<mfrac>/);
  assert.match(result,/<msqrt>/);
  assert.match(result,/<mn>10<\/mn>/);
  assert.match(result,/<\/math>\.$/);
});


test('founder nested radical has real nested fractions and vincula',()=>{
  const result=html('√(1/√(x)+462)=1/√(x).');
  assert.equal((result.match(/<msqrt>/g)||[]).length,3);
  assert.equal((result.match(/<mfrac>/g)||[]).length,2);
  assert.match(result,/<mo>\+<\/mo><mn>462<\/mn><\/mrow><\/msqrt><mo>=<\/mo>/);
  assert.doesNotMatch(result,/sqrt\(|√\(/);
});
test('sequence notation uses actual subscript, exponent and infinity',()=>{
  const result=html('Calculate T_25 and write your answer in the form b^x.');
  assert.match(result,/<msub><mrow><mi>T<\/mi><\/mrow><mrow><mn>25<\/mn>/);
  assert.match(result,/<msup><mi>b<\/mi><mi>x<\/mi><\/msup>/);
  assert.doesNotMatch(result,/T_25|b\^x/);
  assert.match(html('S_inf = a/(1-r)'),/<mo>∞<\/mo>/);
});

test('examiner sigma limits and rational function are actual textbook structure',()=>{
  const sigma=html('Given Σ_(p=k)^(42) (2p - 1) = 1715.');
  assert.match(sigma,/<munderover>/);
  assert.match(sigma,/<mn>42<\/mn>/);
  assert.ok(!sigma.includes('Σ_('));
  const rational=html('Then f(x)=a/(x+c)+1+c.');
  assert.match(rational,/<mfrac><mrow><mi>a<\/mi><\/mrow><mrow><mi>x<\/mi><mo>\+<\/mo><mi>c<\/mi><\/mrow><\/mfrac>/);
});
