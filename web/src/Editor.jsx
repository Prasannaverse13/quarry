import CodeMirror, { EditorView } from '@uiw/react-codemirror';
import { javascript } from '@codemirror/lang-javascript';
import { oneDarkHighlightStyle } from '@codemirror/theme-one-dark';
import { syntaxHighlighting } from '@codemirror/language';
const theme = EditorView.theme({
  '&': { background: 'transparent', color: '#fdfbf6', fontSize: '13px' }, '.cm-scroller': { fontFamily: 'var(--mono)', lineHeight: '1.65' },
  '.cm-gutters': { background: 'transparent', border: 'none', color: '#8d939c' }, '.cm-activeLine, .cm-activeLineGutter': { background: 'rgba(253,251,246,.05)' },
  '&.cm-focused': { outline: 'none' }, '.cm-cursor': { borderLeftColor: '#fdfbf6' }, '&.cm-focused .cm-selectionBackground, .cm-selectionBackground, ::selection': { background: 'rgba(150,185,255,.28) !important' },
}, { dark: true });
const ext = [javascript(), syntaxHighlighting(oneDarkHighlightStyle), theme, EditorView.contentAttributes.of({ 'aria-label': 'Extractor source code' })];
export default function Editor(p) { return <CodeMirror {...p} height="460px" theme="none" extensions={ext} basicSetup={{ foldGutter: false }} />; }
