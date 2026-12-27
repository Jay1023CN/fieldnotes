const fs=require('node:fs'), vm=require('node:vm'), path=require('node:path'), assert=require('node:assert/strict');
const source=fs.readFileSync(path.join(__dirname,'index.html'),'utf8').split('<script>')[1].split('const get=id')[0];
const {measure,diagram,glyph}=vm.runInNewContext(source+'\n;({measure,diagram,glyph})');
const base='WEST/0246';
const cases=[
 [base,72,1,0],[base+'8',72,1,-7],[base+'8',96,1,17],[base+'8',72,0,2],
 ['west/0246',72,1,0],['MW/1I',72,2,28],['/',72,2,58],['M'.repeat(18),96,2,-94],
 ['I'.repeat(18)+'W',72,0,-2],['/'.repeat(42),96,0,0]
];
for(const [text,plate,gap,left] of cases)assert.equal(measure(text,plate,gap).left,left,text);
for(const invalid of ['','  ','&','A\n','ß','A_1','小','<svg>','/'.repeat(43)])assert.equal(measure(invalid,96,0).valid,false);
const chars='ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789/';
for(const c of chars){
 const state=measure(c,72,2);
 assert.ok(glyph[c]&&state.valid&&!state.gaps);
 const art=diagram(state);
 assert.ok(!/NaN|undefined|Infinity/.test(art));
}
assert.equal(Object.keys(glyph).length,chars.length);
if(process.argv.includes('--sample')){
 const svg='<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="360" viewBox="0 0 108 36" role="img" aria-label="WEST/0246 占满 60 毫米版心"><rect width="108" height="36" fill="#dfe7e9"/>'+diagram(measure(base,72,1))+'</svg>\n';
 fs.writeFileSync(path.join(__dirname,'sample.svg'),svg);
}
console.log({widthCases:cases.length,invalid:9,glyphs:chars.length});
