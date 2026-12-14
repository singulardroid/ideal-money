#!/usr/bin/env python3
"""Translate the site.

The English pages (index.html, letters.html) are the source. This script

  extract   writes i18n/en.json: every piece of visible text, keyed by a short id
  build     writes ru/, zh/ and ar/ from the English pages and i18n/<lang>.json
  split     splits i18n/en.json into i18n/parts/en-1..3.json for translation
  checkpart checks translated parts, e.g. i18n/parts/ru-1.json
  merge     combines the parts into i18n/<lang>.json
  check     lists ids that are missing or whose markup differs from the English

Run from the repository root:  python3 tools/i18n.py extract && python3 tools/i18n.py build
"""
import hashlib, html, json, pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
PAGES = ['index.html', 'letters.html']
LANGS = ['ru', 'zh', 'ar']
SITE = 'https://singulardroid.github.io/ideal-money/'

VOID = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'source', 'track', 'wbr'}
INLINE = {'a', 'i', 'b', 'em', 'strong', 'sup', 'sub', 'br', 'abbr', 'q', 'code', 'span', 'small', 'u'}
ATTRS = {'aria-label', 'alt', 'title', 'placeholder', 'data-l'}
LETTER = re.compile(r'[^\W\d_]')
TOKEN = re.compile(r'<!--.*?-->|<script\b[^>]*>.*?</script>|<style\b[^>]*>.*?</style>|<[^>]+>|[^<]+', re.S)
ATTR = re.compile(r'([\w:-]+)\s*=\s*"([^"]*)"')


def sid(kind, text):
    return hashlib.sha1((kind + '\0' + text).encode()).hexdigest()[:10]


class Node:
    def __init__(self, tag, start, attrs, raw):
        self.tag, self.start, self.attrs, self.raw = tag, start, attrs, raw
        self.children, self.end, self.inner = [], None, None


def parse(src):
    """A small tree builder for our own well-formed pages. Text nodes are (start, end) tuples."""
    root = Node('#root', 0, {}, '')
    stack = [root]
    for m in TOKEN.finditer(src):
        t = m.group(0)
        if t.startswith('<!--'):
            continue
        if t.startswith('<script') or t.startswith('<style'):
            n = Node('script' if t.startswith('<script') else 'style', m.start(), dict(ATTR.findall(t[:t.index('>')])), t)
            n.end = m.end()
            stack[-1].children.append(n)
            continue
        if t.startswith('</'):
            tag = t[2:-1].strip().lower()
            n = stack.pop()
            assert n.tag == tag, f'unbalanced </{tag}> at {m.start()}, open <{n.tag}> from {n.start}'
            n.inner = (n.inner_start, m.start())
            n.end = m.end()
            continue
        if t.startswith('<!') or t.startswith('<?'):
            continue
        if t.startswith('<'):
            tag = re.match(r'<([\w:-]+)', t).group(1)
            ltag = tag.lower() if tag.lower() in VOID or tag.islower() else tag
            n = Node(ltag, m.start(), dict(ATTR.findall(t)), t)
            stack[-1].children.append(n)
            if t.endswith('/>') or ltag in VOID:
                n.end = m.end()
            else:
                n.inner_start = m.end()
                stack.append(n)
            continue
        stack[-1].children.append((m.start(), m.end()))
    assert len(stack) == 1, f'unclosed <{stack[-1].tag}>'
    return root


def is_inline(n):
    if isinstance(n, tuple):
        return True
    if n.tag not in INLINE or 'id' in n.attrs or n.attrs.get('translate') == 'no':
        return False
    if n.tag in ('i', 'span') and 'class' in n.attrs and n.attrs['class'] != 'wideonly':
        return False
    if n.tag == 'span' and not n.attrs:
        return False
    return all(is_inline(c) for c in n.children)


def has_text(n, src):
    if isinstance(n, tuple):
        return bool(LETTER.search(html.unescape(src[n[0]:n[1]])))
    return any(has_text(c, src) for c in n.children)


def empty(n, src):
    """An element with no text at all, such as an icon <i></i>."""
    def any_text(x):
        if isinstance(x, tuple):
            return bool(src[x[0]:x[1]].strip())
        return any(any_text(c) for c in x.children)
    return not isinstance(n, tuple) and not any_text(n)


def segments(src):
    """Yield (kind, start, end, text, context). kind is 'html' for markup runs, 'attr' for attribute values."""
    out = []
    tree = parse(src)

    def ctx_of(stack):
        for n in reversed(stack):
            if n.tag == 'svg' or n.tag == 'text':
                return 'svg'
        return ''

    def walk(n, stack):
        if isinstance(n, tuple) or n.tag in ('script', 'style'):
            return
        # attribute values
        for name, val in ATTR.findall(n.raw):
            if (name in ATTRS or (name == 'content' and n.attrs.get('name') == 'description')) and LETTER.search(html.unescape(val)):
                vs = n.start + n.raw.index(f'{name}="{val}"') + len(name) + 2
                out.append(('attr', vs, vs + len(val), html.unescape(val), ''))
        if n.attrs.get('translate') == 'no':
            return
        kids = n.children
        i = 0
        while i < len(kids):
            if is_inline(kids[i]):
                j = i
                while j < len(kids) and is_inline(kids[j]):
                    j += 1
                run = kids[i:j]
                direct = any(isinstance(c, tuple) and has_text(c, src) for c in run)
                if direct:
                    # trim empty inline elements and whitespace at both ends
                    while run and (empty(run[0], src) or (isinstance(run[0], tuple) and not src[run[0][0]:run[0][1]].strip())):
                        run = run[1:]
                    while run and (empty(run[-1], src) or (isinstance(run[-1], tuple) and not src[run[-1][0]:run[-1][1]].strip())):
                        run = run[:-1]
                    a = run[0][0] if isinstance(run[0], tuple) else run[0].start
                    b = run[-1][1] if isinstance(run[-1], tuple) else run[-1].end
                    raw = src[a:b]
                    lead = len(raw) - len(raw.lstrip())
                    trail = len(raw) - len(raw.rstrip())
                    a, b = a + lead, b - trail
                    out.append(('html', a, b, src[a:b], ctx_of(stack + [n])))
                    # attributes inside the run (alt on an inline image, title on a link)
                    for c in run:
                        if not isinstance(c, tuple):
                            walk_attrs_only(c)
                else:
                    for c in run:
                        if not isinstance(c, tuple):
                            walk(c, stack + [n])
                i = j
            else:
                walk(kids[i], stack + [n])
                i += 1

    def walk_attrs_only(n):
        for name, val in ATTR.findall(n.raw):
            if name in ATTRS and LETTER.search(html.unescape(val)):
                vs = n.start + n.raw.index(f'{name}="{val}"') + len(name) + 2
                out.append(('attr', vs, vs + len(val), html.unescape(val), ''))
        for c in n.children:
            if not isinstance(c, tuple):
                walk_attrs_only(c)

    walk(tree, [])
    out.sort(key=lambda x: x[1])
    return out


def js_strings(src):
    m = re.search(r'<script id="i18n" type="application/json">(.*?)</script>', src, re.S)
    return (json.loads(m.group(1)), m.start(1), m.end(1)) if m else (None, 0, 0)


def flatten(obj, path=''):
    """Leaves are strings, or plural objects (dicts with an 'other' key)."""
    if isinstance(obj, str):
        yield path, obj
    elif isinstance(obj, dict) and 'other' in obj:
        yield path, obj
    elif isinstance(obj, dict):
        for k, v in obj.items():
            yield from flatten(v, f'{path}.{k}' if path else k)
    elif isinstance(obj, list):
        for k, v in enumerate(obj):
            yield from flatten(v, f'{path}.{k}')


def set_path(obj, path, val):
    keys = path.split('.')
    for k in keys[:-1]:
        obj = obj[int(k)] if isinstance(obj, list) else obj[k]
    last = keys[-1]
    if isinstance(obj, list):
        obj[int(last)] = val
    else:
        obj[last] = val


def tags_of(s):
    """The markup of a fragment, for checking that a translation kept it."""
    return sorted(re.findall(r'<[^>]+>', s))


def extract():
    entries, seen = [], set()
    for page in PAGES:
        src = (ROOT / page).read_text()
        for kind, a, b, text, ctx in segments(src):
            k = sid(kind, text)
            if k in seen:
                continue
            seen.add(k)
            e = {'id': k, 'page': page, 'kind': kind, 'en': text}
            if ctx:
                e['note'] = f'label inside a drawing: keep it about as long as the English ({len(html.unescape(re.sub("<[^>]+>", "", text)))} characters) or shorter'
            entries.append(e)
        js, _, _ = js_strings(src)
        if js:
            for path, val in flatten(js):
                if path in ('lang', 'cpm'):
                    continue
                e = {'id': 'js.' + path, 'page': page, 'kind': 'js', 'en': val}
                if isinstance(val, dict):
                    e['note'] = 'plural forms: return an object with the plural categories of your language (Intl.PluralRules), # is the number'
                elif path.startswith(('icpi', 'hz', 'corr', 'btcEvents', 'btcNow', 'btcLowest', 'btcRecord')):
                    e['note'] = 'chart label: keep it about as long as the English or shorter'
                if '{' in str(val):
                    e['note'] = (e.get('note', '') + '; keep the {placeholders} exactly').lstrip('; ')
                entries.append(e)
    out = ROOT / 'i18n' / 'en.json'
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(entries, ensure_ascii=False, indent=1) + '\n')
    n = sum(len(json.dumps(e['en'], ensure_ascii=False)) for e in entries)
    print(f'{len(entries)} entries, {n} characters -> {out.relative_to(ROOT)}')


def load(lang):
    p = ROOT / 'i18n' / f'{lang}.json'
    return json.loads(p.read_text()) if p.exists() else {}


def check(lang, quiet=False):
    en = json.loads((ROOT / 'i18n' / 'en.json').read_text())
    tr = load(lang)
    missing, bad = [], []
    for e in en:
        t = tr.get(e['id'])
        if t is None:
            missing.append(e['id'])
        elif e['kind'] == 'html' and tags_of(t) != tags_of(e['en']):
            bad.append(e['id'])
        elif e['kind'] == 'js' and isinstance(e['en'], str) and sorted(re.findall(r'\{\w+\}', t)) != sorted(re.findall(r'\{\w+\}', e['en'])):
            bad.append(e['id'])
    if not quiet:
        print(f'{lang}: {len(en) - len(missing)}/{len(en)} translated, {len(bad)} with changed markup or placeholders')
        for k in bad:
            print('  markup differs:', k)
        for k in missing[:20]:
            print('  missing:', k)
    return missing, bad


# ---------------------------------------------------------------- right-to-left

def rtl_css(css):
    """Mirror physical left/right in a stylesheet or a style attribute."""
    def swap_words(m):
        return {'left': 'right', 'right': 'left'}[m.group(0)]

    def decl(prop, val):
        p = prop.strip()
        v = val
        # property names
        np = re.sub(r'(?<![\w-])(left|right)(?![\w-])', swap_words, p) if p in ('left', 'right') else p
        np = re.sub(r'^(margin|padding|border)-(left|right)', lambda m: m.group(1) + '-' + {'left': 'right', 'right': 'left'}[m.group(2)], np)
        np = re.sub(r'^border-(top|bottom)-(left|right)-radius', lambda m: f'border-{m.group(1)}-{"right" if m.group(2) == "left" else "left"}-radius', np)
        if p in ('text-align', 'float', 'clear'):
            v = re.sub(r'\b(left|right)\b', swap_words, v)
        if p in ('margin', 'padding', 'border-width', 'border-color', 'border-style'):
            parts = v.split()
            if len(parts) == 4 and '!important' not in v:
                v = ' '.join([parts[0], parts[3], parts[2], parts[1]])
        if p == 'border-radius' and '/' not in v:
            parts = v.split()
            if len(parts) == 4:
                v = ' '.join([parts[1], parts[0], parts[3], parts[2]])
            elif len(parts) == 3:
                v = ' '.join([parts[1], parts[0], parts[1], parts[2]])
            elif len(parts) == 2:
                v = ' '.join([parts[1], parts[0]])
        if p == 'transform-origin':
            parts = v.split()
            x = parts[0]
            if x.endswith('%'):
                parts[0] = f'{100 - float(x[:-1]):g}%'
            elif x == '0':
                parts[0] = '100%'
            elif x in ('left', 'right'):
                parts[0] = swap_words(re.match(r'left|right', x))
            v = ' '.join(parts)
        if p in ('transform',) or 'translateX' in v:
            v = re.sub(r'translateX\((-?)([\d.]+%)\)', lambda m: f'translateX({"" if m.group(1) else "-"}{m.group(2)})', v)
        if 'gradient(' in v:
            v = re.sub(r'linear-gradient\(90deg', 'linear-gradient(270deg', v)
            v = re.sub(r'linear-gradient\(to right', 'linear-gradient(to @@L', v)
            v = re.sub(r'linear-gradient\(to left', 'linear-gradient(to right', v)
            v = v.replace('to @@L', 'to left')
        if p.startswith('background') and 'url(' not in v:
            v = re.sub(r'\b(left|right) center\b', lambda m: swap_words(re.match(r'left|right', m.group(1))) + ' center', v)
        if p.startswith('background-position') or (p == 'background' and 'url(' in v and ('left center' in v or 'right center' in v)):
            v = re.sub(r'\b(left|right) center\b', lambda m: {'left': 'right', 'right': 'left'}[m.group(1)] + ' center', v)
        if p == 'clip-path' and 'inset(' in v:
            pass
        return np, v

    def one(block):
        # split a declaration list, keeping data: URLs intact
        parts, depth, cur = [], 0, ''
        for ch in block:
            if ch == '(':
                depth += 1
            elif ch == ')':
                depth -= 1
            if ch == ';' and depth == 0:
                parts.append(cur)
                cur = ''
            else:
                cur += ch
        parts.append(cur)
        res = []
        for d in parts:
            if ':' not in d or d.strip().startswith('--'):
                res.append(d)
                continue
            k, v = d.split(':', 1)
            lead = k[:len(k) - len(k.lstrip())]
            nk, nv = decl(k, v)
            res.append(lead + nk + ':' + nv)
        return ';'.join(res)

    if '{' not in css:
        return one(css)
    return re.sub(r'\{([^{}]*)\}', lambda m: '{' + one(m.group(1)) + '}', css)


FONTS = {
    'ru': ('https://fonts.googleapis.com/css2?family=Playfair+Display:ital,wght@0,500;0,700;1,500&family=Inter:wght@400;500;600&display=swap',
           '"Playfair Display",Georgia,serif', '"Inter",system-ui,-apple-system,"Segoe UI",sans-serif'),
    'zh': ('https://fonts.googleapis.com/css2?family=Bodoni+Moda:ital,opsz,wght@0,6..96,500;0,6..96,700;1,6..96,500&family=Instrument+Sans:wght@400;500;600&family=Noto+Serif+SC:wght@500;700&family=Noto+Sans+SC:wght@400;500;700&display=swap',
           '"Bodoni Moda","Noto Serif SC","Songti SC",serif', '"Instrument Sans","Noto Sans SC","PingFang SC","Microsoft YaHei",sans-serif'),
    'ar': ('https://fonts.googleapis.com/css2?family=Noto+Naskh+Arabic:wght@500;700&family=IBM+Plex+Sans+Arabic:wght@400;500;600&display=swap',
           '"Noto Naskh Arabic","Geeza Pro",serif', '"IBM Plex Sans Arabic","Geeza Pro",Tahoma,sans-serif'),
}

LANG_CSS = {
    'ru': '',
    'zh': """
html[lang=zh]{font-synthesis-style:none}
html[lang=zh] body{line-height:1.75}
html[lang=zh] h1,html[lang=zh] h2,html[lang=zh] h3{letter-spacing:0;line-height:1.25}
""",
    'ar': """
html[lang=ar]{font-synthesis-style:none}
html[lang=ar] body{line-height:1.85}
html[lang=ar] h1,html[lang=ar] h2,html[lang=ar] h3,html[lang=ar] .langs{letter-spacing:0}
html[lang=ar] h1,html[lang=ar] h2,html[lang=ar] h3{line-height:1.35}
html[lang=ar] .yrs,html[lang=ar] blockquote,html[lang=ar] .cap,html[lang=ar] em,html[lang=ar] i{font-style:normal}
/* mirrored drawings: the picture flips, each label flips back */
[dir=rtl] svg{direction:ltr}
[dir=rtl] svg.mir{transform:scaleX(-1)}
[dir=rtl] svg.mir text{transform-box:fill-box;transform-origin:50% 50%;transform:scaleX(-1)}
[dir=rtl] .tnav svg{transform:scaleX(-1)}
[dir=rtl] .life .lt{background:linear-gradient(var(--line),var(--line)) 84.62% 0/1px 100% no-repeat,linear-gradient(var(--line),var(--line)) 58.97% 0/1px 100% no-repeat,linear-gradient(var(--line),var(--line)) 33.33% 0/1px 100% no-repeat,linear-gradient(var(--line),var(--line)) 7.69% 0/1px 100% no-repeat}
[dir=rtl] .life .eras .lt,[dir=rtl] .life .axis .lt{background:none}
[dir=rtl] .math{direction:ltr;text-align:right}
[dir=rtl] .falls b,[dir=rtl] .ctrl output,[dir=rtl] .usd .un,[dir=rtl] .jar .jn b,[dir=rtl] .jar .plus,[dir=rtl] .btcstats b{direction:ltr;unicode-bidi:isolate}
[dir=rtl] .falls b{text-align:right}
""",
}

LANG_NAMES = [('en', 'English'), ('ru', 'Русский'), ('zh', '中文'), ('ar', 'العربية')]


def lang_bar(lang, page):
    """Links to the same page in each language, from a page in folder <lang>/ (or the root for English)."""
    up = '' if lang == 'en' else '../'
    name = '' if page == 'index.html' else page
    links = []
    for code, label in LANG_NAMES:
        href = (up + name or './') if code == 'en' else (up + code + '/' + name)
        if code == lang:
            href = './' + name if name else './'
        cur = ' aria-current="page"' if code == lang else ''
        d = ' dir="rtl"' if code == 'ar' else ''
        links.append(f'<a href="{href}" hreflang="{code}" lang="{code}"{d}{cur}>{label}</a>')
    return ''.join(links)


def build_page(page, lang, tr, warn):
    src = (ROOT / page).read_text()
    segs = segments(src)
    js, js_a, js_b = js_strings(src)
    edits = []
    for kind, a, b, text, ctx in segs:
        k = sid(kind, text)
        t = tr.get(k)
        if t is None:
            warn.add(k)
            continue
        if kind == 'attr':
            t = html.escape(t, quote=False).replace('"', '&quot;')
        edits.append((a, b, t))
    if js:
        js = json.loads(json.dumps(js))
        js['lang'] = lang
        js['cpm'] = {'ru': 1100, 'zh': 420, 'ar': 900}[lang]
        for path, _ in flatten(js):
            if path in ('lang', 'cpm'):
                continue
            t = tr.get('js.' + path)
            if t is None:
                warn.add('js.' + path)
            else:
                set_path(js, path, t)
        edits.append((js_a, js_b, '\n' + json.dumps(js, ensure_ascii=False, indent=1).replace('</', '<\\/') + '\n'))
    edits.sort()
    out, pos = [], 0
    for a, b, t in edits:
        assert a >= pos, 'overlapping edits'
        out.append(src[pos:a])
        out.append(t)
        pos = b
    out.append(src[pos:])
    s = ''.join(out)

    # language, direction, fonts
    rtl = lang == 'ar'
    s = re.sub(r'<html lang="en">', f'<html lang="{lang}"' + (' dir="rtl"' if rtl else '') + '>', s, count=1)
    furl, disp, body = FONTS[lang]
    s = re.sub(r'<link href="https://fonts\.googleapis\.com/css2\?[^"]*" rel="stylesheet">', f'<link href="{furl}" rel="stylesheet">', s, count=1)
    s = re.sub(r'--display:[^;]*;', f'--display:{disp};', s, count=1)
    s = re.sub(r'--body:[^;}]*([;}])', lambda m: f'--body:{body}' + m.group(1), s, count=1)

    # paths: the page now lives one folder down
    s = re.sub(r'(src|href)="(portraits|letters)/', r'\1="../\2/', s)

    # language bar: same page in each language
    s = re.sub(r'(<nav class="langs"[^>]*>(?:<svg.*?</svg>)?)(.*?)(</nav>)', lambda m: m.group(1) + lang_bar(lang, page) + m.group(3), s, count=1, flags=re.S)
    s = re.sub(r'<link rel="alternate" hreflang="(\w+)" href="[^"]*">',
               lambda m: f'<link rel="alternate" hreflang="{m.group(1)}" href="{SITE}{"" if m.group(1) == "en" else m.group(1) + "/"}{"" if page == "index.html" else page}">', s)

    # stylesheet: per-language rules, mirrored for right-to-left
    def style(m):
        css = m.group(2)
        if rtl:
            css = rtl_css(css)
        return m.group(1) + css + LANG_CSS[lang] + m.group(3)
    s = re.sub(r'(<style>)(.*?)(</style>)', style, s, count=1, flags=re.S)
    if rtl:
        s = re.sub(r'style="([^"]*)"', lambda m: 'style="' + rtl_css(m.group(1)) + '"', s)
    return s


def build():
    for lang in LANGS:
        tr = load(lang)
        warn = set()
        for page in PAGES:
            out = ROOT / lang / page
            out.parent.mkdir(exist_ok=True)
            out.write_text(build_page(page, lang, tr, warn))
        print(f'{lang}: built' + (f', {len(warn)} strings still in English' if warn else ''))


BANNED = '\u2014\u2013\u2212\u00b7\u2012\u2015\u30fb\u2027\u2E3A\u2E3B'


def check_part(path):
    """Check a translated part file against the English entries it answers."""
    en = {e['id']: e for e in json.loads((ROOT / 'i18n' / 'en.json').read_text())}
    p = pathlib.Path(path)
    src = json.loads((p.parent / ('en-' + p.stem.split('-')[1] + '.json')).read_text())
    tr = json.loads(p.read_text())
    problems = []
    for e in src:
        t = tr.get(e['id'])
        if t is None:
            problems.append(f"{e['id']}: missing")
            continue
        flat = json.dumps(t, ensure_ascii=False)
        bad = [c for c in BANNED if c in flat]
        if bad:
            problems.append(f"{e['id']}: banned character {' '.join('U+%04X' % ord(c) for c in bad)}")
        if e['kind'] == 'html' and tags_of(t) != tags_of(e['en']):
            problems.append(f"{e['id']}: markup differs from the English")
        if e['kind'] == 'js' and isinstance(e['en'], str):
            if not isinstance(t, str):
                problems.append(f"{e['id']}: should be a string")
            elif sorted(re.findall(r'\{\w+\}', t)) != sorted(re.findall(r'\{\w+\}', e['en'])):
                problems.append(f"{e['id']}: placeholders differ")
            elif '<' in e['en'] and tags_of(t) != tags_of(e['en']):
                problems.append(f"{e['id']}: markup differs from the English")
        if e['kind'] == 'js' and isinstance(e['en'], dict):
            if not isinstance(t, dict) or 'other' not in t or not all('#' in v for v in t.values()):
                problems.append(f"{e['id']}: plural object needs an 'other' key and # in every form")
    extra = set(tr) - {e['id'] for e in src}
    if extra:
        problems.append(f'{len(extra)} ids not in the English part: ' + ', '.join(sorted(extra)[:5]))
    print(f'{p.name}: {len(src)} entries, ' + ('OK' if not problems else f'{len(problems)} problems'))
    for x in problems:
        print('  ' + x)
    return not problems


def split_parts():
    """Split i18n/en.json into three parts of similar size for translation."""
    en = json.loads((ROOT / 'i18n' / 'en.json').read_text())
    idx = [e for e in en if e['page'] == 'index.html' and e['kind'] != 'js']
    js = [e for e in en if e['kind'] == 'js']
    let = [e for e in en if e['page'] == 'letters.html']
    size = lambda es: sum(len(json.dumps(e['en'], ensure_ascii=False)) for e in es)
    half, acc, cut = size(idx) / 2, 0, 0
    for i, e in enumerate(idx):
        acc += len(json.dumps(e['en'], ensure_ascii=False))
        if acc >= half:
            cut = i + 1
            break
    parts = [idx[:cut], idx[cut:] + js, let]
    d = ROOT / 'i18n' / 'parts'
    d.mkdir(exist_ok=True)
    for n, part in enumerate(parts, 1):
        (d / f'en-{n}.json').write_text(json.dumps([{k: v for k, v in e.items() if k != 'page'} for e in part], ensure_ascii=False, indent=1) + '\n')
        print(f'part {n}: {len(part)} entries, {size(part)} characters')


def merge_parts():
    """Combine i18n/parts/<lang>-N.json into i18n/<lang>.json."""
    d = ROOT / 'i18n' / 'parts'
    for lang in LANGS:
        out = {}
        for f in sorted(d.glob(f'{lang}-*.json')):
            out.update(json.loads(f.read_text()))
        if out:
            (ROOT / 'i18n' / f'{lang}.json').write_text(json.dumps(out, ensure_ascii=False, indent=1) + '\n')
            print(f'{lang}: {len(out)} strings')


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'build'
    if cmd == 'extract':
        extract()
    elif cmd == 'split':
        split_parts()
    elif cmd == 'checkpart':
        sys.exit(0 if all([check_part(f) for f in sys.argv[2:]]) else 1)
    elif cmd == 'merge':
        merge_parts()
    elif cmd == 'check':
        for lang in (sys.argv[2:] or LANGS):
            check(lang)
    else:
        build()
