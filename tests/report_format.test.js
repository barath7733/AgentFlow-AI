"use strict";
const assert=require("node:assert/strict");
const f=require("../static/report-format.js");
const text="# Agentic AI\n\n**Definition:** A *goal-oriented* system (s1).\n\n---\n\n## Architecture\n| Component | Role |\n|---|---|\n| **Planner** | Plans [S2] |\n\n- First item 【S1】\n- Second item `tool()`\n\n1. Review\n2. Finish\n\n> Note: verify the evidence.\n\n```python\nprint('<test>')\n```";
const sources=[{id:"S1",title:"One",url:"https://example.org/1"},{id:"S2",title:"Two",url:"https://example.org/2"}];
const blocks=f.parse(text);
assert.deepEqual(blocks.map(b=>b.kind),["heading","paragraph","rule","heading","table","list","list","quote","codeblock"]);
assert.equal(blocks[4].headers.length,2);
assert.equal(blocks[4].rows.length,1);
assert.equal(blocks[6].ordered,true);
assert.equal(f.plainText("**Bold** and *italics* (s1) [S2]"),"Bold and italics [1] [2]");
assert.equal(f.plainText("# How to use C#"),"How to use C#");
assert.equal(f.plainText("See [S1–S3]."),"See [1] [2] [3].");
assert.ok(!f.plainText(text,sources).includes("**"));
assert.ok(!f.plainText(text,sources).includes("|---|"));
assert.ok(f.plainText(text,sources).includes("Component: Planner"));
assert.equal(f.safeUrl("javascript:alert(1)"),null);
assert.equal(f.safeUrl("https://user:pass@example.org"),null);
assert.equal(f.safeUrl("https://example.org"),"https://example.org/");

// A small DOM stub checks that the renderer creates safe nodes and links.
class FakeNode{
  constructor(tag,value){this.tag=tag;this.children=[];this.attributes={};this.dataset={};this.textContent=value||"";}
  append(...items){this.children.push(...items);}
  setAttribute(key,value){this.attributes[key]=value;}
}
global.document={createElement:tag=>new FakeNode(tag),createTextNode:value=>new FakeNode("#text",value)};
const root=f.render("**Bold** <script>alert(1)</script> (s1) [S99] and [bad](javascript:alert)",sources);
const all=[];
function visit(node){all.push(node);node.children.forEach(visit);}
visit(root);
assert.ok(all.some(n=>n.tag==="strong"));
assert.ok(all.some(n=>n.tag==="#text"&&n.textContent.includes("<script>")));
assert.ok(!all.some(n=>n.tag==="script"));
assert.ok(all.some(n=>n.tag==="a"&&n.href==="https://example.org/1"&&n.textContent==="1"));
assert.ok(all.some(n=>n.tag==="span"&&n.textContent==="99?"));
assert.ok(!all.some(n=>String(n.href).startsWith("javascript:")));
console.log("Report formatter tests passed: headings, emphasis, lists, tables, citations, clean copy and safe DOM rendering.");

all.length=0;visit(f.render("Evidence [S1].",[{id:"S1",title:"Local note",url:""}]));assert.ok(all.some(n=>n.tag==="button"&&n.dataset.sourceId==="S1"));
