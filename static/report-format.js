/* A deliberately limited, safe Markdown renderer for generated research reports.
   No raw HTML is inserted, and only http(s) source links are clickable. */
(function(root){
  "use strict";
  const citationPattern = /(?:\[([sS]\d+(?:\s*[,;–—-]\s*[sS]\d+)*)\]|\(([sS]\d+(?:\s*[,;–—-]\s*[sS]\d+)*)\)|【([sS]\d+(?:\s*[,;–—-]\s*[sS]\d+)*)】|［([sS]\d+(?:\s*[,;–—-]\s*[sS]\d+)*)］)/g;
  function sourceNumber(id){return /^S\d+$/i.test(String(id))?String(id).slice(1):String(id);}
  function safeUrl(value){
    try {const url=new URL(value);return ["https:","http:"].includes(url.protocol)&&!url.username&&!url.password?url.href:null;}
    catch{return null;}
  }
  function citationIds(value){
    const ids=[];
    for(const part of value.split(/[,;]/)){
      const range=part.trim().match(/^S(\d+)\s*[–—-]\s*S(\d+)$/i);
      if(range&&Number(range[2])>=Number(range[1])&&Number(range[2])-Number(range[1])<=30){
        for(let n=Number(range[1]);n<=Number(range[2]);n++)ids.push("S"+n);
      }else for(const match of part.matchAll(/S\d+/gi))ids.push(match[0].toUpperCase());
    }
    return [...new Set(ids)];
  }
  // Each token is data, never markup. Recursively handle nested inline formatting.
  function inline(text, depth=0){
    text=String(text??"");
    if(depth>5)return [{kind:"text",value:text}];
    const tokens=[];
    const pattern = /(`[^`\n]+`|\[[^\]\n]+\]\([^\s)]+\)|(?:\[[sS]\d+(?:\s*[,;–—-]\s*[sS]\d+)*\]|\([sS]\d+(?:\s*[,;–—-]\s*[sS]\d+)*\)|【[sS]\d+(?:\s*[,;–—-]\s*[sS]\d+)*】|［[sS]\d+(?:\s*[,;–—-]\s*[sS]\d+)*］)|\*\*\*[^*\n]+\*\*\*|\*\*[^*\n]+\*\*|__[^_\n]+__|~~[^~\n]+~~|(?<!\w)\*[^*\n]+\*(?!\w)|(?<!\w)_[^_\n]+_(?!\w))/g;
    let start=0;
    function addText(value){if(value)tokens.push({kind:"text",value:value.replace(/\*\*(?=\s|$)|(?<!\w)\*\*(?=\S)/g,"")});}
    for(const match of text.matchAll(pattern)){
      addText(text.slice(start,match.index));
      const raw=match[0];
      if(raw[0]==="`")tokens.push({kind:"code",value:raw.slice(1,-1)});
      else if(/^\[[^\]]+\]\(/.test(raw)){
        const m=raw.match(/^\[([^\]]+)\]\((.+)\)$/);
        tokens.push({kind:"link",children:inline(m[1],depth+1),url:safeUrl(m[2])});
      }else{
        citationPattern.lastIndex=0;
        const c=citationPattern.exec(raw);
        if(c&&c[0]===raw){
          tokens.push({kind:"cite",ids:citationIds(c.slice(1).find(Boolean))});
        }else if(raw.startsWith("***"))tokens.push({kind:"strong-em",children:inline(raw.slice(3,-3),depth+1)});
        else if(raw.startsWith("**")||raw.startsWith("__"))tokens.push({kind:"strong",children:inline(raw.slice(2,-2),depth+1)});
        else if(raw.startsWith("~~"))tokens.push({kind:"del",children:inline(raw.slice(2,-2),depth+1)});
        else tokens.push({kind:"em",children:inline(raw.slice(1,-1),depth+1)});
      }
      start=match.index+raw.length;
    }
    addText(text.slice(start));return tokens;
  }

  const heading=line=>line.match(/^\s*(#{1,6})\s+(.+?)\s*$/);
  const bullet=line=>line.match(/^\s*[-+*•]\s+(.+)/);
  const ordered=line=>line.match(/^\s*(\d+)[.)]\s+(.+)/);
  const rule=line=>/^\s*(?:-{3,}|\*{3,}|_{3,})\s*$/.test(line);
  const fence=line=>/^\s*```/.test(line);
  const splitCells=line=>line.trim().replace(/^\|/,"").replace(/\|$/,"").split(/(?<!\\)\|/).map(s=>s.trim().replace(/\\\|/g,"|"));
  const tableStart=(lines,i)=>lines[i]?.includes("|")&&lines[i+1]?.includes("|")&&splitCells(lines[i+1]).length>=2&&splitCells(lines[i+1]).every(s=>/^:?-{3,}:?$/.test(s));
  function parse(text){
    let lines=String(text??"").replace(/\r\n?/g,"\n").trim().split("\n");
    if(/^\s*```(?:markdown|md)\s*$/i.test(lines[0])&&/^\s*```\s*$/.test(lines.at(-1)))lines=lines.slice(1,-1);
    const blocks=[];
    for(let i=0;i<lines.length;){
      const line=lines[i],trim=line.trim();
      if(!trim){i++;continue;}
      if(fence(line)){
        const code=[];i++;
        while(i<lines.length&&!fence(lines[i]))code.push(lines[i++]);
        if(i<lines.length)i++;
        blocks.push({kind:"codeblock",value:code.join("\n")});continue;
      }
      const h=heading(line);
      if(h){blocks.push({kind:"heading",level:Number(h[1].length),tokens:inline(h[2].replace(/\s+#+\s*$/,""))});i++;continue;}
      if(rule(line)){blocks.push({kind:"rule"});i++;continue;}
      if(tableStart(lines,i)){
        const headers=splitCells(line).map(x=>inline(x)),rows=[];i+=2;
        while(i<lines.length&&lines[i].trim()&&lines[i].includes("|")&&!tableStart(lines,i)&&!heading(lines[i])&&!rule(lines[i])){
          const row=splitCells(lines[i++]);rows.push(headers.map((_,j)=>inline(row[j]??"")));
        }
        blocks.push({kind:"table",headers,rows});continue;
      }
      const b=bullet(line),o=ordered(line);
      if(b||o){
        const isOrdered=!!o,items=[],first=o?Number(o[1]):1;
        while(i<lines.length){
          const m=isOrdered?ordered(lines[i]):bullet(lines[i]);
          if(!m)break;items.push(inline(m[isOrdered?2:1]));i++;
        }
        blocks.push({kind:"list",ordered:isOrdered,start:first,items});continue;
      }
      if(/^\s*>\s?/.test(line)){
        blocks.push({kind:"quote",tokens:inline(line.replace(/^\s*>\s?/,""))});i++;continue;
      }
      const paragraph=[trim];i++;
      while(i<lines.length&&lines[i].trim()&&!heading(lines[i])&&!rule(lines[i])&&!fence(lines[i])&&!bullet(lines[i])&&!ordered(lines[i])&&!tableStart(lines,i)&&!/^\s*>/.test(lines[i]))paragraph.push(lines[i++].trim());
      blocks.push({kind:"paragraph",tokens:inline(paragraph.join(" "))});
    }
    return blocks;
  }

  function create(tag,cls,value){
    const el=document.createElement(tag);
    if(cls)el.className=cls;if(value!==undefined)el.textContent=value;return el;
  }
  function renderInline(parent,tokens,sourceMap){
    for(const token of tokens){
      if(token.kind==="text"){parent.append(document.createTextNode(token.value));continue;}
      if(token.kind==="code"){parent.append(create("code","inline-code",token.value));continue;}
      if(token.kind==="cite"){
        for(const id of token.ids){
          const source=sourceMap.get(id),url=source?safeUrl(source.url):null;
          const label=sourceNumber(id);
          const a=create(url?"a":source?"button":"span","citation-ref"+(!source?" citation-unknown":""),source?label:label+"?");
          a.title=source?source.title||("Source "+label):"Source "+label+" is not available";
          a.setAttribute("aria-label",source?"Source "+label+": "+(source.title||"Reference"):"Unlisted source "+label);
          if(url){a.href=url;a.target="_blank";a.rel="noopener noreferrer";}
          else if(source){a.type="button";a.dataset.sourceId=id;}
          parent.append(a);
        }
        continue;
      }
      if(token.kind==="link"){
        const a=create(token.url?"a":"span","report-link");
        if(token.url){a.href=token.url;a.target="_blank";a.rel="noopener noreferrer";}
        renderInline(a,token.children,sourceMap);parent.append(a);continue;
      }
      const tag=token.kind==="strong-em"?"strong":token.kind;
      const node=create(["strong","em","del"].includes(tag)?tag:"span");
      if(token.kind==="strong-em"){
        const em=create("em");renderInline(em,token.children,sourceMap);node.append(em);
      }else renderInline(node,token.children||[],sourceMap);
      parent.append(node);
    }
  }
  function render(text,sources=[]){
    const map=new Map(sources.map(s=>[String(s.id).toUpperCase(),s]));
    const doc=create("div","document formatted-report");
    for(const b of parse(text)){
      if(b.kind==="codeblock"){const pre=create("pre","report-code");pre.append(create("code","",b.value));doc.append(pre);continue;}
      if(b.kind==="rule"){doc.append(create("hr","report-divider"));continue;}
      if(b.kind==="list"){
        const list=create(b.ordered?"ol":"ul");if(b.ordered)list.start=b.start;
        for(const tokens of b.items){const li=create("li");renderInline(li,tokens,map);list.append(li);}doc.append(list);continue;
      }
      if(b.kind==="table"){
        const wrap=create("div","report-table-scroll"),table=create("table","report-table");
        const thead=create("thead"),head=create("tr"),tbody=create("tbody");
        for(const tokens of b.headers){const th=create("th");th.scope="col";renderInline(th,tokens,map);head.append(th);}
        thead.append(head);
        for(const row of b.rows){const tr=create("tr");for(const tokens of row){const td=create("td");renderInline(td,tokens,map);tr.append(td);}tbody.append(tr);}
        table.append(thead,tbody);wrap.append(table);doc.append(wrap);continue;
      }
      const tag=b.kind==="heading"?(b.level===1?"h2":b.level===2?"h3":"h4"):b.kind==="quote"?"blockquote":"p";
      const node=create(tag);renderInline(node,b.tokens,map);doc.append(node);
    }
    return doc;
  }
  function plainInline(tokens){
    return tokens.map(t=>t.kind==="cite"?t.ids.map(id=>"["+sourceNumber(id)+"]").join(" "):t.children?plainInline(t.children):t.value||"").join("");
  }
  function plainText(text,sources=[]){
    const parts=parse(text).map(b=>{
      if(b.kind==="rule")return "";
      if(b.kind==="codeblock")return b.value;
      if(b.kind==="list")return b.items.map((item,i)=>(b.ordered?(b.start+i)+". ":"• ")+plainInline(item)).join("\n");
      if(b.kind==="table"){const headers=b.headers.map(plainInline);return b.rows.map(row=>row.map((cell,i)=>headers[i]+": "+plainInline(cell)).join("\n")).join("\n\n");}
      return plainInline(b.tokens);
    });
    if(sources.length)parts.push("Sources\n"+sources.map(s=>sourceNumber(s.id)+". "+s.title+(safeUrl(s.url)?" — "+safeUrl(s.url):"")).join("\n"));
    return parts.filter(Boolean).join("\n\n");
  }
  const api={parse,inline,render,plainText,sourceNumber,safeUrl};
  if(typeof module!=="undefined"&&module.exports)module.exports=api;else root.AgentFlowReport=api;
})(typeof window!=="undefined"?window:globalThis);
