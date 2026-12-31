// Used by tests/test_site.py: reads {"data": path, "inputs": [...]} on stdin and prints outputs.
const fs = require("fs");
const { Translator } = require("./brainrot.js");
const req = JSON.parse(fs.readFileSync(0, "utf8"));
const t = new Translator(JSON.parse(fs.readFileSync(req.data, "utf8")));
process.stdout.write(JSON.stringify(req.inputs.map((x) => {
  const r = t.translate(x);
  return { output: r.output, changes: r.changes.map((c) => [c.original, c.replacement]) };
})));
