// Test harness. Offline computation using fixed public and synthetic arrays.
"use strict";
const {readFileSync}=require("node:fs");
const rehearsal=require("./engine.cjs");
const [levels,clip,shared,h]=JSON.parse(readFileSync(0,"utf8"));
const engine=rehearsal(levels);
if(process.argv[2]==="--archive") {
  process.stdout.write(JSON.stringify(engine.archivalFixture(clip,shared)));
} else {
  let result;
  try {result=engine.run(clip,shared,h)}
  catch {result={status:"WITHHOLD"}}
  process.stdout.write(JSON.stringify(result));
}
