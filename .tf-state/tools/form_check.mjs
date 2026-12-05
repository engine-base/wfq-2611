// 解いた・合わせたファイルの形の確かめ（2026-11-27 PM・スキル catch_up.check 用）。作業場所の根で流す。引数＝ファイル。壊れていれば 1 で終わる
import ts from '/Users/masato0420/Downloads/受託開発/自社事業/kaname/node_modules/typescript/lib/typescript.js';
import {readFileSync} from 'fs'; import {execFileSync} from 'child_process';
const bad=[];
for (const f of process.argv.slice(2)){
  let s; try{s=readFileSync(f,'utf8')}catch{continue}
  if (/\.(tsx?|mts|cts|jsx?|mjs|cjs)$/.test(f)){
    const sf=ts.createSourceFile(f,s,99,true,/x$/.test(f)?4:3);
    if (sf.parseDiagnostics.length){const d=sf.parseDiagnostics[0];const {line}=sf.getLineAndCharacterOfPosition(d.start);bad.push(`${f}:${line+1} ${ts.flattenDiagnosticMessageText(d.messageText,' ')}（${sf.parseDiagnostics.length} 件）`)}
  } else if (/\.json$/.test(f)) { try{JSON.parse(s)}catch(e){bad.push(`${f} JSON：${e.message}`)} }
  else if (/\.py$/.test(f)) { try{execFileSync('python3',['-c','import ast,sys;ast.parse(sys.stdin.read())'],{input:s,stdio:['pipe','ignore','pipe']})}catch(e){bad.push(`${f} Python の構文`)} }
  else if (/\.jsonl$/.test(f)) { s.split('\n').forEach((l,i)=>{ if(l.trim()) try{JSON.parse(l)}catch{bad.push(`${f}:${i+1} JSONL`)} }) }
}
if (bad.length){console.log(bad.join('\n'));process.exit(1)}
