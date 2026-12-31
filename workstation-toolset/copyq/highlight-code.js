// Syntax highlighting for CopyQ item preview using Pygments (inspired by hluk/copyq-commands).
function highlightCode() {
    const mimeTags = 'application/x-copyq-tags'
    const textData = data(mimeText)
    if (dataFormats().indexOf(mimeHidden) !== -1 || dataFormats().indexOf(mimeHtml) !== -1)
        return false
    if (!textData || textData.length === 0 || textData.length > 10000)
        return false

    const pythonCode = `
import json, re, sys
from pygments import highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import TextLexer, get_lexer_by_name, guess_lexer
from pygments.util import ClassNotFound

text = sys.stdin.read()
hint = sys.argv[1].strip() if len(sys.argv) > 1 else ''
if not text.strip() or len(text) > 10000:
    sys.exit(0)

def detect_language(code, hint):
    if hint:
        return hint
    stripped = code.lstrip()
    first = stripped.splitlines()[0] if stripped else ''
    if first.startswith('#!'):
        lower = first.lower()
        for needle, lang in (('python','python'), ('bash','bash'), ('zsh','bash'),
                             ('/sh','bash'), ('node','javascript'), ('ruby','ruby'), ('perl','perl')):
            if needle in lower:
                return lang
    if stripped.startswith('copyq:'):
        return 'javascript'
    if re.match(r'(?is)^(select|insert|update|delete|create\\s+table)\\b', stripped):
        return 'sql'
    if stripped.startswith(('{', '[')):
        try:
            json.loads(code)
            return 'json'
        except Exception:
            pass
    if re.search(r'(?m)^(def|class)\\s+\\w+.*:\\s*$', code) or re.search(r'(?m)^\\s*(import|from)\\s+\\w+', code):
        return 'python'
    if re.search(r'(?m)^\\s*(const|let|var)\\s+\\w+\\s*=|function\\s+\\w+\\s*\\(', code):
        return 'javascript'
    if re.search(r'(?m)^\\s*(for\\s+\\w+\\s+in\\s+.*;\\s*do|if\\s+\\[)', code):
        return 'bash'
    if re.match(r'^\\[[^\\]\\n]+\\]\\n\\w+=', stripped):
        return 'ini'
    if re.search(r'(?m)^[A-Za-z_][\\w.-]*:\\s*\\S*$', code) and not re.search(r'[{;]', code):
        return 'yaml'
    if '#include' in code or re.search(r'(?m)^\\s*(if|for|while)\\s*\\(.*\\)\\s*\\{', code):
        return 'cpp'
    lexer = guess_lexer(code)
    if not isinstance(lexer, TextLexer):
        return lexer.aliases[0] if lexer.aliases else ''
    return ''

language = detect_language(text, hint)
if not language:
    sys.exit(0)
try:
    lexer = get_lexer_by_name(language, stripall=True)
except ClassNotFound:
    sys.exit(0)
formatter = HtmlFormatter(noclasses=True, style='monokai')
formatter.style.background_color = 'none'
sys.stdout.write(highlight(text, lexer, formatter))
`

    try {
        const tags = str(data(mimeTags))
        const match = tags.match(/(?:^|,)code::([A-Za-z0-9_+#.-]+)/)
        const hint = match ? match[1] : ''
        const result = execute('python3', '-c', pythonCode, hint, null, textData)
        if (!result || result.exit_code !== 0) {
            if (result && result.stderr)
                serverLog('Highlight Code failed: ' + str(result.stderr))
            return false
        }
        const html = str(result.stdout)
        if (!html.trim())
            return false
        setData(mimeHtml, result.stdout)
        return true
    } catch (e) {
        serverLog('Highlight Code failed: ' + e)
        return false
    }
}

highlightCode()
