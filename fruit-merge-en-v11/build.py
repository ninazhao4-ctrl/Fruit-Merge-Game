
"""Build editable sources into offline previews and a static publish directory.
python3 build.py — no third-party dependencies or network calls.
"""
from pathlib import Path
import base64, json, html, shutil, re

ROOT = Path(__file__).resolve().parent

# Google Analytics 4
GA4_ID = "G-11YTF1TDF8"

GA4 = f'''
<!-- Google tag (gtag.js) -->
<script async src="https://www.googletagmanager.com/gtag/js?id={GA4_ID}"></script>
<script>
  window.dataLayer = window.dataLayer || [];
  function gtag(){{dataLayer.push(arguments);}}
  gtag('js', new Date());
  gtag('config', '{GA4_ID}');
</script>
'''

def add_ga4(page):
    """Insert GA4 once inside the HTML head."""
    if GA4_ID in page:
        return page
    return page.replace("<head>", "<head>" + GA4, 1)


# Umami Cloud tracker for fruitmergegame.net (website: 水果合成).
UMAMI_ID = "f4518be1-1fc0-432d-94f1-93539ab075d3"
UMAMI = '<script defer src="https://cloud.umami.is/script.js" data-website-id="f4518be1-1fc0-432d-94f1-93539ab075d3"></script>'


def add_umami(page):
    """Insert the Umami Cloud snippet once inside the HTML head."""
    if UMAMI_ID in page:
        return page
    return page.replace("<head>", "<head>" + UMAMI, 1)


faq = json.loads((ROOT / 'content/faq.en.json').read_text())
steps = json.loads((ROOT / 'content/howto.en.json').read_text())
article = (ROOT / 'content/article.en.html').read_text()

faq_html = '\n'.join(
    '<h3>' + html.escape(item['question']) + '</h3><p>' +
    html.escape(item['answer']) + '</p>'
    for item in faq
)

article = article.replace('<!-- FAQ_CONTENT -->', faq_html)

schemas = [
    {
        '@context': 'https://schema.org',
        '@type': 'FAQPage',
        'mainEntity': [
            {
                '@type': 'Question',
                'name': i['question'],
                'acceptedAnswer': {
                    '@type': 'Answer',
                    'text': i['answer']
                }
            }
            for i in faq
        ]
    },
    {
        '@context': 'https://schema.org',
        '@type': 'HowTo',
        'name': 'How to Play Fruit Merge Game',
        'step': [
            {'@type': 'HowToStep', **i}
            for i in steps
        ]
    }
]

markup = '\n'.join(
    '<script type="application/ld+json">' +
    json.dumps(s, ensure_ascii=False).replace('<', '\\u003c') +
    '</script>'
    for s in schemas
)

page = (
    (ROOT / 'index.template.html')
    .read_text()
    .replace('<!-- ARTICLE_CONTENT -->', article)
    .replace('</head>', markup + '</head>')
)

# Automatically add GA4 and Umami to homepage
page = add_umami(add_ga4(page))

children = {
    'fruit-merge-game-strategy': (
        'Fruit Merge Game Strategy Guide',
        'strategy.en.html'
    ),
    'fruit-merge-game-unblocked': (
        'Fruit Merge Game Unblocked',
        'unblocked.en.html'
    )
}

site = ROOT / 'site'
site.mkdir(exist_ok=True)

# The published homepage is fruit-merge-en-v11/site/index.html.
# Regenerating it from the template would drop the guide links and the
# homepage section order that fruitmergegame.net serves. The template
# still builds the offline previews below.
if not (site / 'index.html').exists():
    (site / 'index.html').write_text(page)

# Copy static assets only when site/ does not already have them.
# The copies under site/ are what the public site serves, and they have
# drifted from the package-root files used for the offline preview.
for name in [
    'style.css',
    'fruits.js',
    'engine.js',
    'leaderboard.js',
    'audio.js',
    'share.js',
    'game.js'
]:
    dest = site / name
    if not dest.exists():
        shutil.copyfile(ROOT / name, dest)

shutil.copytree(
    ROOT / 'assets',
    site / 'assets',
    dirs_exist_ok=True
)

shutil.copytree(
    ROOT / 'rankings',
    site / 'rankings',
    dirs_exist_ok=True
)

ranking_page = site / 'rankings' / 'index.html'
ranking_page.write_text(add_umami(ranking_page.read_text()))

def child_page(title, body, css):
    page_html = (
        '<!doctype html><html lang="en"><head>'
        '<meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        '<title>' + html.escape(title) + '</title>'
        '<meta name="description" content="' +
        html.escape(title) +
        ': controls, fruit merging and practical guidance for this browser game.">'
        '<link rel="stylesheet" href="' + css + '">'
        '</head><body><main class="app"><article class="article">' +
        body +
        '</article></main></body></html>'
    )

    return add_umami(add_ga4(page_html))


# Build strategy and unblocked pages
for slug, (title, file) in children.items():
    body = (ROOT / 'content' / file).read_text()

    (site / slug).mkdir(exist_ok=True)
    (ROOT / slug).mkdir(exist_ok=True)

    # site/<slug>/index.html is the published page when it already exists.
    # The unblocked page includes the playable game, and the strategy page
    # includes the score table. The short content fragments must not replace them.
    published = site / slug / 'index.html'
    if not published.exists():
        published.write_text(child_page(title, body, '/style.css'))

    (ROOT / slug / 'index.html').write_text(
        child_page(
            title,
            body.replace('href="/"', 'href="../index.html"'),
            '../style.css'
        )
    )


# Local source preview with relative internal links
local = page

for slug in children:
    local = local.replace(
        'href="/' + slug + '/"',
        'href="' + slug + '/index.html"'
    )

(ROOT / 'index.html').write_text(local)


# Generate standalone HTML preview
standalone = page.replace(
    '<link rel="stylesheet" href="style.css">',
    '<style>\n' + (ROOT / 'style.css').read_text() + '\n</style>'
)

for name in [
    'fruits.js',
    'engine.js',
    'leaderboard.js',
    'audio.js',
    'share.js',
    'game.js'
]:
    inline = '<script>\n' + (ROOT / name).read_text() + '\n</script>'
    standalone = standalone.replace(
        '<script defer src="' + name + '"></script>',
        inline
    )
    standalone = standalone.replace(
        '<script src="' + name + '"></script>',
        inline
    )

def data_uri(name, mime):
    return (
        'data:' + mime + ';base64,' +
        base64.b64encode((ROOT / 'assets' / name).read_bytes()).decode()
    )

# Absolute paths first so a leading slash is not left in front of a data URI.
for token, uri in [
    ('/assets/fruit-bodies.webp', data_uri('fruit-bodies.webp', 'image/webp')),
    ('/assets/fruit-bodies.png', data_uri('fruit-bodies.png', 'image/png')),
    ('assets/fruit-bodies.webp', data_uri('fruit-bodies.webp', 'image/webp')),
    ('assets/fruit-bodies.png', data_uri('fruit-bodies.png', 'image/png')),
    ('assets/share-template.png', data_uri('share-template.png', 'image/png')),
    ('assets/qr.png', data_uri('qr.png', 'image/png')),
]:
    standalone = standalone.replace(token, uri)

ranking_doc = (
    (ROOT / 'rankings/index.html')
    .read_text()
    .replace(
        '<script src="rankings.js"></script>',
        '<script>' +
        (ROOT / 'rankings/rankings.js').read_text() +
        '</script>'
    )
)

standalone = standalone.replace(
    'data-src="rankings/index.html"',
    'data-src="data:text/html;base64,' +
    base64.b64encode(ranking_doc.encode()).decode() +
    '"'
)

for slug, (title, file) in children.items():
    standalone = standalone.replace(
        'href="/' + slug + '/"',
        'href="#' + slug + '"'
    )

    body = (
        (ROOT / 'content' / file)
        .read_text()
        .replace('<h1>', '<h2>')
        .replace('</h1>', '</h2>')
        .replace('href="/"', 'href="#game"')
    )

    standalone = standalone.replace(
        '</main>',
        '<section class="article" id="' +
        slug + '">' + body + '</section></main>'
    )

(ROOT / 'Fruit-Merge-Game-English.html').write_text(standalone)

(ROOT / 'content/structured-data.json').write_text(
    json.dumps(schemas, ensure_ascii=False, indent=2)
)

print(
    'Built offline previews, two child pages, and site/ '
    'with root-relative bidirectional links, GA4, and Umami Cloud tracking.'
)
