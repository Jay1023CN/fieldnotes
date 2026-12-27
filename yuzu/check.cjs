const fs=require('node:fs'), assert=require('node:assert/strict'), vm=require('node:vm');
const page=fs.readFileSync(require('node:path').join(__dirname,'index.html'),'utf8');
const source=page.split('<script>')[1].split('let counts =')[0];
const {basket,change} = vm.runInNewContext(source+'\n;({basket,change})',{document:{querySelectorAll:()=>[]}});
const states=[];
let tests=0,denied=0;
for(let s=0;s<=4;s++) for(let b=0;b<=2;b++){
  const used=s*3+b*5;
  if(used>12) continue;
  const original=Object.freeze([s,b]);
  const snapshot=basket(original);
  assert.equal(snapshot.cents,(36*s+56*b)*100);
  assert.equal(snapshot.pieces,used);
  assert.equal(snapshot.packs,s+b);
  states.push(original.join(','));
  for (const [i,kind,ds,db] of [[0,'more',1,0],[1,'more',0,1],[0,'less',-1,0],[1,'less',0,-1],[0,'switch',-1,1],[1,'switch',1,-1],[0,'clear',-s,-b]]){
    const res=change(original,i,kind);
    const a=s+ds,c=b+db;
    const outOfStock=3*a+5*c-12;
    if(a<0||c<0||outOfStock>0) {
      assert.deepEqual([...res.counts],[s,b]);
      if(a>=0 && c>=0){assert.equal(res.excess,outOfStock);denied++}
    } else assert.deepEqual([...res.counts],[a,c]);
    tests++;
  }
}
assert.equal((page.match(/class="pastry"/g)||[]).length,12);
assert.ok(!/<(?:link|img|script|iframe)\b[^>]*\s(?:href|src)=/i.test(page));
console.log({states:states.length,tests,denied,bytes:Buffer.byteLength(page)});
