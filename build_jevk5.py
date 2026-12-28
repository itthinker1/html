#!/usr/bin/env python3
"""
Convert JevK5安装使用指南.md to a clean, professional single-file HTML.
All CSS/JS inline, no external dependencies.
"""

import re
import html
import os

INPUT = "/opt/data/output/html/JevK5安装使用指南.md"
OUTPUT = "/opt/data/output/html/jevk5-guide.html"

with open(INPUT, "r", encoding="utf-8") as f:
    md = f.read()

# ── Helper: generate slug from heading text ──────────────────────────
def slugify(text):
    s = text.strip()
    s = re.sub(r'[，。、；：""''（）【】《》！？·\s]+', '-', s)
    s = re.sub(r'[^\w\u4e00\u9fff-]', '', s)
    s = s.strip('-').lower()
    return s

# ── Inline formatting ────────────────────────────────────────────────
def inline_format(text):
    """Format inline markdown: bold, italic, code, links."""
    code_spans = []
    def save_code(m):
        code_spans.append(m.group(1))
        return f'\x00CODE{len(code_spans)-1}\x00'
    text = re.sub(r'`([^`]+)`', save_code, text)

    links = []
    def save_link(m):
        links.append((m.group(1), m.group(2)))
        return f'\x00LINK{len(links)-1}\x00'
    text = re.sub(r'\[([^\]]+)\]\(([^)]+)\)', save_link, text)

    text = re.sub(r'\*\*([^*]+)\*\*', r'<strong>\1</strong>', text)
    text = re.sub(r'(?<!\*)\*([^*]+)\*(?!\*)', r'<em>\1</em>', text)

    def restore_link(m):
        idx = int(m.group(1))
        label, url = links[idx]
        return f'<a href="{html.escape(url)}">{label}</a>'
    text = re.sub(r'\x00LINK(\d+)\x00', restore_link, text)

    def restore_code(m):
        idx = int(m.group(1))
        return f'<code>{html.escape(code_spans[idx])}</code>'
    text = re.sub(r'\x00CODE(\d+)\x00', restore_code, text)

    return text

# ── Parse ──────────────────────────────────────────────────────────
toc_items = []
heading_counter = {}

html_body_parts = []
list_stack = []
in_code = False
code_lang = ''
code_buf = []
in_table = False
table_buf = []
in_blockquote = False
bq_lines = []
para_lines = []

def close_list_to(level):
    while list_stack and list_stack[-1][1] >= level:
        tag, _ = list_stack.pop()
        html_body_parts.append(f'</{tag}>')

def flush_para():
    global para_lines
    if not para_lines:
        return
    text = ' '.join(para_lines)
    html_body_parts.append(f'<p>{inline_format(text)}</p>')
    para_lines = []

def flush_code():
    global code_buf, code_lang, in_code
    if not in_code:
        return
    code_text = '\n'.join(code_buf)
    escaped = html.escape(code_text)
    lang_cls = f' class="lang-{code_lang}"' if code_lang else ''
    html_body_parts.append(
        f'<div class="code-block"><pre><code{lang_cls}>{escaped}</code></pre>'
        f'<button class="copy-btn" onclick="copyCode(this)">复制</button></div>'
    )
    code_buf = []
    code_lang = ''
    in_code = False

def flush_table():
    global table_buf, in_table
    if not in_table:
        return
    rows = [r for r in table_buf if r.strip()]
    if len(rows) < 2:
        in_table = False
        table_buf = []
        return
    header = rows[0]
    sep = rows[1]
    body_rows = rows[2:]
    cols = [c.strip() for c in sep.strip('|').split('|')]
    aligns = []
    for c in cols:
        c = c.strip()
        if c.startswith(':') and c.endswith(':'):
            aligns.append('center')
        elif c.endswith(':'):
            aligns.append('right')
        else:
            aligns.append('left')

    def parse_row(row):
        return [c.strip() for c in row.strip('|').split('|')]

    header_cells = parse_row(header)
    thead = '<thead><tr>'
    for i, cell in enumerate(header_cells):
        a = f' style="text-align:{aligns[i]}"' if i < len(aligns) else ''
        thead += f'<th{a}>{inline_format(cell)}</th>'
    thead += '</tr></thead>'

    tbody = '<tbody>'
    for r in body_rows:
        cells = parse_row(r)
        tbody += '<tr>'
        for i, cell in enumerate(cells):
            a = f' style="text-align:{aligns[i]}"' if i < len(aligns) else ''
            tbody += f'<td{a}>{inline_format(cell)}</td>'
        tbody += '</tr>'
    tbody += '</tbody>'

    html_body_parts.append(f'<div class="table-wrap"><table>{thead}{tbody}</table></div>')
    in_table = False
    table_buf = []

def flush_blockquote():
    global in_blockquote, bq_lines
    if not in_blockquote:
        return
    content = '<br>'.join(inline_format(l) for l in bq_lines if l.strip())
    is_warning = any('⚠️' in l for l in bq_lines)
    if is_warning:
        html_body_parts.append(
            f'<div class="callout callout-warning">{content}</div>'
        )
    else:
        html_body_parts.append(f'<blockquote>{content}</blockquote>')
    in_blockquote = False
    bq_lines = []

# ── Main parse loop ──────────────────────────────────────────────
lines = md.split('\n')

for line in lines:
    # Code blocks
    if line.startswith('```'):
        flush_para()
        flush_blockquote()
        close_list_to(0)
        if not in_code:
            in_code = True
            code_lang = line[3:].strip()
        else:
            flush_code()
        continue

    if in_code:
        code_buf.append(line)
        continue

    # Tables
    stripped = line.rstrip()
    if stripped.startswith('|') and stripped.endswith('|'):
        flush_para()
        flush_blockquote()
        close_list_to(0)
        if not in_table:
            in_table = True
            table_buf = []
        table_buf.append(line)
        continue
    else:
        if in_table:
            flush_table()

    # Headings
    heading_match = re.match(r'^(#{1,4})\s+(.+?)\s*#*\s*$', line)
    if heading_match:
        flush_para()
        flush_blockquote()
        close_list_to(0)
        level = len(heading_match.group(1))
        text = heading_match.group(2).strip()
        h_id = slugify(text)
        base_id = h_id
        counter = 1
        while h_id in heading_counter:
            counter += 1
            h_id = f"{base_id}-{counter}"
        heading_counter[h_id] = True

        if level <= 3:
            toc_items.append((level, text, h_id))

        part_class = ''
        if level == 1 and ('部分' in text or '附录' in text):
            part_class = ' class="part-heading"'

        html_body_parts.append(f'<h{level} id="{h_id}"{part_class}>{inline_format(text)}</h{level}>')
        continue

    # Horizontal rule
    if re.match(r'^---+\s*$', line):
        flush_para()
        flush_blockquote()
        close_list_to(0)
        html_body_parts.append('<hr>')
        continue

    # Blockquotes
    bq_match = re.match(r'^>\s*(.*)$', line)
    if bq_match:
        flush_para()
        close_list_to(0)
        bq_content = bq_match.group(1)
        if not in_blockquote:
            in_blockquote = True
            bq_lines = []
        bq_lines.append(bq_content)
        continue
    else:
        if in_blockquote and stripped == '':
            flush_blockquote()
        elif in_blockquote:
            flush_blockquote()

    # Empty line
    if stripped == '':
        flush_para()
        continue

    # Unordered list
    ul_match = re.match(r'^(\s*)[-*]\s+(.*)$', line)
    if ul_match:
        flush_para()
        flush_blockquote()
        indent = len(ul_match.group(1)) // 2
        content = ul_match.group(2)
        while list_stack and list_stack[-1][1] > indent:
            tag, _ = list_stack.pop()
            html_body_parts.append(f'</{tag}>')
        if not list_stack or list_stack[-1][1] < indent or list_stack[-1][0] != 'ul':
                if list_stack and list_stack[-1][1] == indent and list_stack[-1][0] != 'ul':
                    tag, _ = list_stack.pop()
                    html_body_parts.append(f'</{tag}>')
                list_stack.append(('ul', indent))
                html_body_parts.append('<ul>')
        html_body_parts.append(f'<li>{inline_format(content)}')
        continue

    # Ordered list
    ol_match = re.match(r'^(\s*)(\d+)\.\s+(.*)$', line)
    if ol_match:
        flush_para()
        flush_blockquote()
        indent = len(ol_match.group(1)) // 2
        content = ol_match.group(3)
        while list_stack and list_stack[-1][1] > indent:
            tag, _ = list_stack.pop()
            html_body_parts.append(f'</{tag}>')
        if not list_stack or list_stack[-1][1] < indent or list_stack[-1][0] != 'ol':
            if list_stack and list_stack[-1][1] == indent and list_stack[-1][0] != 'ol':
                tag, _ = list_stack.pop()
                html_body_parts.append(f'</{tag}>')
            list_stack.append(('ol', indent))
            html_body_parts.append('<ol>')
        html_body_parts.append(f'<li>{inline_format(content)}')
        continue

    # Regular paragraph line
    close_list_to(0)
    para_lines.append(stripped)

# End of file - flush everything
flush_para()
flush_blockquote()
flush_code()
flush_table()
close_list_to(0)

body_html = '\n'.join(html_body_parts)

# Close <li> tags properly (they're opened but not explicitly closed)
# Simple approach: close each <li> before next <li> or closing tag
body_html = re.sub(r'(<li>.*?)(?=\n\s*<li>|\n\s*</[uo]l>)', r'\1</li>', body_html, flags=re.DOTALL)

# ── Generate TOC HTML ─────────────────────────────────────────────────
toc_html_parts = ['<nav class="toc"><div class="toc-title">目录</div><ul>']
for level, text, hid in toc_items:
    if level == 1:
        toc_html_parts.append(f'<li class="toc-part"><a href="#{hid}">{inline_format(text)}</a></li>')
    elif level == 2:
        toc_html_parts.append(f'<li><a href="#{hid}">{inline_format(text)}</a></li>')
    elif level == 3:
        toc_html_parts.append(f'<li class="toc-sub"><a href="#{hid}">{inline_format(text)}</a></li>')

toc_html_parts.append('</ul></nav>')
toc_html = '\n'.join(toc_html_parts)

# ── Build full HTML ────────────────────────────────────────────
full_html = f'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>JevK5 本地部署指南：MacBook Pro M5 · llama.cpp + Metal</title>
<style>
*, *::before, *::after {{ box-sizing: border-box; margin: 0; padding: 0; }}

:root {{
  --bg: #fafbfc;
  --bg-elevated: #ffffff;
  --text: #1f2937;
  --text-muted: #6b7280;
  --text-faint: #9ca3af;
  --border: #e5e7eb;
  --border-strong: #d1d5db;
  --accent: #2563eb;
  --accent-soft: #eff6ff;
  --accent-border: #bfdbfe;
  --code-bg: #1e293b;
  --code-text: #e2e8f0;
  --code-muted: #94a3b8;
  --warning-bg: #fffbeb;
  --warning-border: #fcd34d;
  --warning-text: #92400e;
  --table-head: #f3f4f6;
  --table-stripe: #f9fafb;
  --radius: 8px;
  --radius-sm: 4px;
  --shadow-sm: 0 1px 2px rgba(0,0,0,0.04);
  --shadow: 0 1px 3px rgba(0,0,0,0.06), 0 1px 2px rgba(0,0,0,0.04);
  --font-sans: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", "Helvetica Neue", Helvetica, Arial, sans-serif;
  --font-mono: "SF Mono", "Monaco", "Inconsolata", "Fira Code", "Fira Mono", "Roboto Mono", "Source Han Sans SC", "Noto Sans Mono CJK SC", Consolas, "Courier New", monospace;
}}

html {{ scroll-behavior: smooth; }}

body {{
  font-family: var(--font-sans);
  font-size: 16px;
  line-height: 1.7;
  color: var(--text);
  background: var(--bg);
  -webkit-font-smoothing: antialiased;
  -moz-osx-font-smoothing: grayscale;
}}

.page {{
  display: flex;
  min-height: 100vh;
}}

.sidebar {{
  width: 280px;
  flex-shrink: 0;
  position: sticky;
  top: 0;
  height: 100vh;
  overflow-y: auto;
  border-right: 1px solid var(--border);
  background: var(--bg-elevated);
  padding: 24px 0;
}}

.main {{
  flex: 1;
  min-width: 0;
  padding: 48px 64px 96px;
  max-width: 880px;
  margin: 0 auto;
}}

@media (max-width: 1024px) {{
  .sidebar {{ display: none; }}
  .main {{ padding: 32px 24px 64px; }}
}}

.toc {{
  padding: 0 16px;
  font-size: 14px;
}}

.toc-title {{
  font-weight: 600;
  font-size: 12px;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: var(--text-faint);
  margin-bottom: 12px;
  padding: 0 8px;
}}

.toc ul {{ list-style: none; }}

.toc li a {{
  display: block;
  padding: 5px 8px;
  color: var(--text-muted);
  text-decoration: none;
  border-radius: var(--radius-sm);
  transition: color 0.15s, background 0.15s;
  line-height: 1.5;
}}

.toc li a:hover {{
  color: var(--accent);
  background: var(--accent-soft);
}}

.toc li.toc-part > a {{
  font-weight: 600;
  color: var(--text);
  margin-top: 12px;
}}

.toc li.toc-sub > a {{
  padding-left: 24px;
  font-size: 13px;
  color: var(--text-faint);
}}

.toc li.toc-sub > a:hover {{ color: var(--accent); }}

.toc li a.active {{
  color: var(--accent);
  font-weight: 500;
  background: var(--accent-soft);
}}

.doc-header {{
  border-bottom: 1px solid var(--border);
  margin-bottom: 40px;
  padding-bottom: 32px;
}}

.doc-header h1 {{
  font-size: 28px;
  font-weight: 700;
  line-height: 1.3;
  margin-bottom: 12px;
  letter-spacing: -0.01em;
}}

.doc-header .subtitle {{
  color: var(--text-muted);
  font-size: 16px;
  margin-bottom: 20px;
}}

.doc-header .meta-table {{
  width: 100%;
  border-collapse: collapse;
  font-size: 14px;
  margin-bottom: 20px;
}}

.doc-header .meta-table td {{
  padding: 6px 12px;
  border: 1px solid var(--border);
}}

.doc-header .meta-table td:first-child {{
  width: 110px;
  background: var(--table-stripe);
  font-weight: 500;
  color: var(--text-muted);
}}

.doc-actions {{
  display: flex;
  gap: 12px;
  flex-wrap: wrap;
}}

.btn {{
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 8px 16px;
  font-size: 14px;
  font-weight: 500;
  border-radius: var(--radius);
  text-decoration: none;
  border: 1px solid var(--border-strong);
  background: var(--bg-elevated);
  color: var(--text);
  cursor: pointer;
  transition: all 0.15s;
  font-family: inherit;
}}

.btn:hover {{
  border-color: var(--accent);
  color: var(--accent);
}}

.btn-primary {{
  background: var(--accent);
  border-color: var(--accent);
  color: #fff;
}}

.btn-primary:hover {{
  background: #1d4ed8;
  border-color: #1d4ed8;
  color: #fff;
}}

.btn svg {{ width: 16px; height: 16px; }}

h1, h2, h3, h4 {{
  font-weight: 600;
  line-height: 1.3;
  color: var(--text);
  scroll-margin-top: 24px;
}}

h1 {{ font-size: 26px; margin: 40px 0 16px; }}
h2 {{
  font-size: 22px;
  margin: 48px 0 16px;
  padding-bottom: 8px;
  border-bottom: 1px solid var(--border);
}}
h3 {{ font-size: 18px; margin: 32px 0 12px; }}
h4 {{ font-size: 16px; margin: 24px 0 10px; }}

p {{ margin: 0 0 16px; }}

a {{
  color: var(--accent);
  text-decoration: none;
}}
a:hover {{ text-decoration: underline; }}

strong {{ font-weight: 600; }}
em {{ font-style: italic; }}

hr {{
  border: none;
  border-top: 1px solid var(--border);
  margin: 40px 0;
}}

.part-heading {{
  margin-top: 64px;
  padding-top: 24px;
  border-top: 2px solid var(--text);
  font-size: 24px;
}}

ul, ol {{
  margin: 0 0 16px;
  padding-left: 24px;
}}

li {{ margin-bottom: 6px; }}

li > ul, li > ol {{
  margin-top: 6px;
  margin-bottom: 0;
}}

code {{
  font-family: var(--font-mono);
  font-size: 0.9em;
  background: #f1f5f9;
  padding: 2px 6px;
  border-radius: var(--radius-sm);
  color: #334155;
}}

.code-block {{
  position: relative;
  margin: 0 0 20px;
}}

pre {{
  background: var(--code-bg);
  color: var(--code-text);
  padding: 18px 20px;
  border-radius: var(--radius);
  overflow-x: auto;
  font-family: var(--font-mono);
  font-size: 13.5px;
  line-height: 1.6;
  box-shadow: var(--shadow-sm);
}}

pre code {{
  background: none;
  color: inherit;
  padding: 0;
  font-size: inherit;
  border-radius: 0;
}}

.copy-btn {{
  position: absolute;
  top: 8px;
  right: 8px;
  padding: 4px 10px;
  font-size: 12px;
  background: rgba(255,255,255,0.1);
  color: var(--code-muted);
  border: 1px solid rgba(255,255,255,0.15);
  border-radius: var(--radius-sm);
  cursor: pointer;
  font-family: var(--font-sans);
  transition: all 0.15s;
  opacity: 0;
}}

.code-block:hover .copy-btn {{ opacity: 1; }}

.copy-btn:hover {{
  background: rgba(255,255,255,0.2);
  color: #fff;
}}

.copy-btn.copied {{
  background: #10b981;
  color: #fff;
  border-color: #10b981;
  opacity: 1;
}}

blockquote {{
  margin: 0 0 16px;
  padding: 12px 16px;
  border-left: 3px solid var(--border-strong);
  background: var(--table-stripe);
  color: var(--text-muted);
  border-radius: 0 var(--radius-sm) var(--radius-sm) 0;
  font-size: 15px;
}}

.callout {{
  margin: 0 0 16px;
  padding: 14px 16px;
  border-radius: var(--radius);
  border: 1px solid;
  font-size: 15px;
}}

.callout-warning {{
  background: var(--warning-bg);
  border-color: var(--warning-border);
  color: var(--warning-text);
}}

.callout-warning strong {{ color: var(--warning-text); }}

.table-wrap {{
  overflow-x: auto;
  margin: 0 0 20px;
  border-radius: var(--radius);
  border: 1px solid var(--border);
  box-shadow: var(--shadow-sm);
}}

table {{
  width: 100%;
  border-collapse: collapse;
  font-size: 14.5px;
}}

th, td {{
  padding: 10px 14px;
  text-align: left;
  border-bottom: 1px solid var(--border);
  vertical-align: top;
}}

th {{
  background: var(--table-head);
  font-weight: 600;
  font-size: 13.5px;
  color: var(--text);
  border-bottom: 1px solid var(--border-strong);
}}

tbody tr:last-child td {{ border-bottom: none; }}

tbody tr:nth-child(even) td {{ background: var(--table-stripe); }}

table code {{ font-size: 0.9em; }}

.doc-footer {{
  margin-top: 64px;
  padding-top: 24px;
  border-top: 1px solid var(--border);
  color: var(--text-faint);
  font-size: 13px;
  display: flex;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 12px;
}}

.doc-footer a {{ color: var(--text-muted); }}

.sidebar::-webkit-scrollbar {{ width: 6px; }}
.sidebar::-webkit-scrollbar-track {{ background: transparent; }}
.sidebar::-webkit-scrollbar-thumb {{
  background: var(--border-strong);
  border-radius: 3px;
}}

pre::-webkit-scrollbar {{ height: 6px; }}
pre::-webkit-scrollbar-track {{ background: transparent; }}
pre::-webkit-scrollbar-thumb {{
  background: #475569;
  border-radius: 3px;
}}

@media print {{
  .sidebar {{ display: none; }}
  .main {{ max-width: none; padding: 0; }}
  .doc-actions {{ display: none; }}
  .copy-btn {{ display: none; }}
  body {{ background: white; }}
}}
</style>
</head>
<body>
<div class="page">
  <aside class="sidebar">
    {toc_html}
  </aside>
  <main class="main">
    <header class="doc-header">
      <h1>JevK5 本地部署指南</h1>
      <p class="subtitle">MacBook Pro M5 (24 GB) · llama.cpp + Metal</p>
      <table class="meta-table">
        <tr><td>适用设备</td><td>MacBook Pro，Apple M5，24 GB 统一内存，macOS</td></tr>
        <tr><td>推荐技术栈</td><td><code>jevk5-4b-v0.3-Q8_0.gguf</code> + llama.cpp (Metal) + <code>jevk5</code> 的 <code>JevK5GGUF</code> 客户端</td></tr>
        <tr><td>目标</td><td>在 M5 GPU 上本地运行 JevK5，并保留其 typed-decision（yes/no、单选、评分）与校准概率输出</td></tr>
        <tr><td>文档日期</td><td>2026-10-08</td></tr>
      </table>
      <div class="doc-actions">
        <a href="./JevK5安装使用指南.md" class="btn btn-primary" download>
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"></path><polyline points="7 10 12 15 17 10"></polyline><line x1="12" y1="15" x2="12" y2="3"></line></svg>
          下载源文件 .md
        </a>
        <button class="btn" onclick="window.print()">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="6 9 6 2 18 2 18 9"></polyline><path d="M6 18H4a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2"></path><rect x="6" y="14" width="12" height="8"></rect></svg>
          打印 / 导出 PDF
        </button>
      </div>
      <p style="margin-top: 16px; font-size: 14px; color: var(--text-muted);">
        <strong style="color: var(--text);">标记说明：</strong>文中 ⚠️ 表示该点编写时无法从公开资料直接核实，请按"附录 D"在本机确认。
      </p>
    </header>

    <article class="content">
      {body_html}
    </article>

    <footer class="doc-footer">
      <span>JevK5 本地部署指南 · 2026-10-08</span>
      <a href="./JevK5安装使用指南.md" download>下载 Markdown 源文件</a>
    </footer>
  </main>
</div>

<script>
function copyCode(btn) {{
  const pre = btn.parentElement.querySelector('pre code');
  const text = pre.textContent;
  navigator.clipboard.writeText(text).then(() => {{
    btn.textContent = '已复制';
    btn.classList.add('copied');
    setTimeout(() => {{
      btn.textContent = '复制';
      btn.classList.remove('copied');
    }}, 1500);
  }});
}}

const tocLinks = document.querySelectorAll('.toc a[href^="#"]');
const headings = [];
tocLinks.forEach(link => {{
  const id = link.getAttribute('href').substring(1);
  const el = document.getElementById(id);
  if (el) headings.push({{ el, link }});
}});

function updateActiveToc() {{
  const scrollPos = window.scrollY + 120;
  let current = null;
  for (const h of headings) {{
    if (h.el.offsetTop <= scrollPos) {{
      current = h;
    }}
  }}
  tocLinks.forEach(l => l.classList.remove('active'));
  if (current) current.link.classList.add('active');
}}

window.addEventListener('scroll', updateActiveToc, {{ passive: true }});
updateActiveToc();
</script>
</body>
</html>
'''

with open(OUTPUT, "w", encoding="utf-8") as f:
    f.write(full_html)

print(f"Generated {OUTPUT}")
print(f"Size: {os.path.getsize(OUTPUT)} bytes")
print(f"TOC items: {len(toc_items)}")
