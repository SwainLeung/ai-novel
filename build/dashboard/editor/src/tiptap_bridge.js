import { Editor } from '@tiptap/core';
import StarterKit from '@tiptap/starter-kit';

let editor = null;
let changeHandler = null;
let commandMenu = null;
let syncing = false;

const commands = [
  { id: 'readiness', label: 'Readiness', description: '查看或确认 AI 写作前提', action: 'readiness' },
  { id: 'candidate', label: 'AI 候选', description: '打开 AI 候选与人工手稿差异', action: 'candidate' },
  { id: 'review', label: '人工审读', description: '查看质量审读与发布门禁', action: 'review' },
];

function bodyFromNwd(value) {
  const match = String(value || '').match(/\[Body\]\s*\r?\n?([\s\S]*)$/);
  return (match ? match[1] : value || '').trimEnd();
}

function documentFromText(value) {
  const lines = String(value || '').replace(/\r\n/g, '\n').split('\n');
  return {
    type: 'doc',
    content: lines.map((line) => (
      line ? { type: 'paragraph', content: [{ type: 'text', text: line }] } : { type: 'paragraph' }
    )),
  };
}

function closeCommandMenu() {
  if (commandMenu) commandMenu.hidden = true;
}

function runCommand(item) {
  const from = editor?.state.selection.from || 0;
  if (from > 1 && editor?.state.doc.textBetween(from - 1, from, '\n') === '/') {
    editor.commands.deleteRange({ from: from - 1, to: from });
  }
  document.dispatchEvent(new CustomEvent('novel:tiptap-command', { detail: { command: item.action } }));
  closeCommandMenu();
  editor?.commands.focus();
}

function createCommandMenu(host) {
  const menu = document.createElement('div');
  menu.className = 'tiptap-command-menu';
  menu.hidden = true;
  menu.innerHTML = '<div class="tiptap-command-title">输入 / 打开写作工具</div>';
  for (const item of commands) {
    const button = document.createElement('button');
    button.type = 'button';
    button.innerHTML = `<strong>/${item.id}</strong><span>${item.description}</span>`;
    button.addEventListener('mousedown', (event) => event.preventDefault());
    button.addEventListener('click', () => runCommand(item));
    menu.appendChild(button);
  }
  host.appendChild(menu);
  commandMenu = menu;
}

function revealCommandMenu() {
  if (commandMenu) commandMenu.hidden = false;
}

function notifyChange() {
  if (!syncing && changeHandler && editor) {
    changeHandler(editor.getText({ blockSeparator: '\n' }).trimEnd());
  }
}

function mount(host, onChange) {
  if (!host) throw new Error('Tiptap mount target is required');
  if (editor) editor.destroy();
  host.innerHTML = '<div class="tiptap-toolbar" aria-label="编辑器说明"><span>纯正文编辑：章节 .nwd 与人工手稿保持唯一事实来源</span><span>输入 <b>/</b> 打开 Readiness、候选与人工审读</span></div><div class="tiptap-editor-shell"><div class="tiptap-editor"></div></div>';
  const editable = host.querySelector('.tiptap-editor');
  changeHandler = onChange;
  editor = new Editor({
    element: editable,
    extensions: [StarterKit.configure({ heading: false, blockquote: false, codeBlock: false, bold: false, italic: false, strike: false, bulletList: false, orderedList: false })],
    content: { type: 'doc', content: [{ type: 'paragraph' }] },
    editorProps: {
      attributes: {
        class: 'tiptap-prose',
        'aria-label': '章节正文编辑器',
      },
      handleKeyDown(_view, event) {
        if (event.key === '/' && !event.ctrlKey && !event.metaKey && !event.altKey) {
          window.setTimeout(revealCommandMenu, 0);
        }
        if (event.key === 'Escape') closeCommandMenu();
        return false;
      },
    },
    onUpdate: notifyChange,
  });
  createCommandMenu(host);
  host.addEventListener('focusout', () => window.setTimeout(closeCommandMenu, 150));
  return editor;
}

function setNwdContent(value) {
  if (!editor) return;
  syncing = true;
  editor.commands.setContent(documentFromText(bodyFromNwd(value)), { emitUpdate: false });
  syncing = false;
}

function setBody(value) {
  if (!editor) return;
  syncing = true;
  editor.commands.setContent(documentFromText(value), { emitUpdate: false });
  syncing = false;
}

function getBody() {
  return editor ? editor.getText({ blockSeparator: '\n' }).trimEnd() : '';
}

window.NovelTiptap = { mount, setNwdContent, setBody, getBody, focus: () => editor?.commands.focus() };
document.dispatchEvent(new CustomEvent('novel:tiptap-ready'));
