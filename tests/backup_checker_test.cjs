"use strict";
const assert = require("node:assert/strict");
const {verify,scan} = require("../site/backup-check.js");
const {cases,game} = JSON.parse(require("node:fs").readFileSync(0,"utf8"));
const data = s=>Buffer.from(s,"base64");
async function main() {
  for (const [i,[encoded,expected]] of cases.entries()) {
    if (expected) assert.deepEqual({...await verify(data(encoded))},expected,"fixture "+i);
    else await assert.rejects(verify(data(encoded)),undefined,"fixture "+i);
  }
  const rom = new File([data(game)],"sample.gb");
  const file = new File([data(cases[0][0])],"a.apsave");
  const bad = new File(["x"],"bad.apsave");
  const wrong = new File(["x"],"file.sav");
  let reads = 0;
  const big = {name:"big.apsave",size:64*1024*1024,arrayBuffer(){ ++reads; throw Error(); }};
  const rows = await scan([file,bad,file,wrong,big,big],rom);
  assert.equal(rows[0].group,1);
  assert.equal(rows[2].group,1);
  assert.equal(rows[0].match,true);
  assert.equal(rows[1].error,"Unknown format");
  assert.equal(rows[3].skip,"Choose .apsave");
  assert.equal(rows[4].error,"Read failed");
  assert.equal(rows[5].skip,"Batch limit");
  assert.equal(reads,1);
  assert.equal((await scan([file],null))[0].match,null);
  assert.equal((await scan([file],wrong))[0].match,false);
  await assert.rejects(scan(Array(101).fill(file),null));
  await assert.rejects(scan([file],{size:big.size+1}));
  assert.equal(await scan([big],null,()=>{},()=>true),null);
  assert.equal(reads,1);
  console.log(cases.length+" desktop fixtures passed. Grouping, read limits, cancellation and game matching passed.");
}
main().catch(e=>{console.error(e);process.exitCode=1;});
