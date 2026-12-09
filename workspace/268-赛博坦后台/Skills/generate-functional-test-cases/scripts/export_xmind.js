#!/usr/bin/env node

'use strict';

const fs = require('fs');
const path = require('path');

function loadJsZip() {
  try {
    return require('jszip');
  } catch (_) {
    const repositoryModule = path.resolve(__dirname, '../../../node_modules/jszip');
    try {
      return require(repositoryModule);
    } catch (_) {
      throw new Error('缺少 jszip。请在 test-case-generator 仓库运行 npm install 后重试。');
    }
  }
}

function escapeXml(value) {
  return String(value)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&apos;');
}

function parseNodes(content) {
  return String(content)
    .split('\n')
    .map((line) => {
      const match = line.match(/^(#+)\s*(.+?)\s*$/);
      if (!match) return null;
      return { level: match[1].length, title: match[2] };
    })
    .filter(Boolean);
}

function buildTree(nodes) {
  const root = { title: '测试用例', children: [] };
  const stack = [{ level: 0, node: root }];
  for (const item of nodes) {
    while (stack.length > 1 && stack[stack.length - 1].level >= item.level) stack.pop();
    const node = { title: item.title, children: [] };
    stack[stack.length - 1].node.children.push(node);
    stack.push({ level: item.level, node });
  }
  return root;
}

function topicXml(node, idState, indent) {
  const id = idState.value++;
  const pad = ' '.repeat(indent);
  let xml = `${pad}<topic id="topic${id}">\n${pad}  <title>${escapeXml(node.title)}</title>`;
  if (node.children.length) {
    xml += `\n${pad}  <children>\n${pad}    <topics type="attached">\n`;
    xml += node.children.map((child) => topicXml(child, idState, indent + 6)).join('\n');
    xml += `\n${pad}    </topics>\n${pad}  </children>`;
  }
  return `${xml}\n${pad}</topic>`;
}

function contentXml(content) {
  const root = buildTree(parseNodes(content));
  const ids = { value: 1 };
  const children = root.children.map((child) => topicXml(child, ids, 10)).join('\n');
  return `<?xml version="1.0" encoding="UTF-8"?>
<xmap-content xmlns="urn:xmind:xmap:xmlns:content:2.0" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xsi:schemaLocation="urn:xmind:xmap:xmlns:content:2.0 content.xsd" version="2.0">
  <sheet id="sheet1" theme="classic">
    <topic id="root" structure-class="org.xmind.ui.logic.right">
      <title>测试用例</title>
      <children>
        <topics type="attached">
${children}
        </topics>
      </children>
    </topic>
  </sheet>
</xmap-content>`;
}

async function main() {
  const [, , inputPath, outputPath] = process.argv;
  if (!inputPath || !outputPath) {
    throw new Error('用法: node export_xmind.js <input.md> <output.xmind>');
  }
  const source = fs.readFileSync(path.resolve(inputPath), 'utf8');
  if (!source.trim()) throw new Error('输入 Markdown 为空');
  const JSZip = loadJsZip();
  const zip = new JSZip();
  zip.file('content.xml', contentXml(source));
  zip.file('META-INF/manifest.xml', `<?xml version="1.0" encoding="UTF-8"?>
<manifest xmlns="urn:xmind:xmap:xmlns:manifest:1.0">
  <file-entry full-path="content.xml" media-type="text/xml"/>
</manifest>`);
  zip.file('meta.xml', `<?xml version="1.0" encoding="UTF-8"?>
<meta xmlns="urn:xmind:xmap:xmlns:meta:2.0" version="2.0">
  <Author>Test Case Generator</Author>
  <Create-Time>${new Date().toISOString()}</Create-Time>
</meta>`);
  const buffer = await zip.generateAsync({ type: 'nodebuffer' });
  fs.writeFileSync(path.resolve(outputPath), buffer);
  process.stdout.write(`${path.resolve(outputPath)}\n`);
}

main().catch((error) => {
  process.stderr.write(`${error.message}\n`);
  process.exitCode = 1;
});
