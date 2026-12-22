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
  assert.match(result,/√\(4\)/);
  assert.match(result,/8x² &gt; 2x/);
});
test('numeric denominator uses fraction even with final sentence punctuation',()=>{
  const result=html('x=(-38±sqrt(1404))/10.');
  assert.match(result,/<mfrac>/);
  assert.match(result,/<msqrt>/);
  assert.match(result,/<mn>10<\/mn>/);
  assert.match(result,/<\/math>\.$/);
});
