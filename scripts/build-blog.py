#!/usr/bin/env python3
"""Build the Slice Backup blog index from the article files.

Run from anywhere:  python3 scripts/build-blog.py
CI runs it before every GitHub Pages deploy (see .github/workflows).

What it does
  1. Reads every blog/*.html (files starting with "_" are templates/drafts and are skipped).
  2. Pulls the metadata out of each article's own <head>/<h1>, and validates it.
  3. Writes   blog-posts.json            machine-readable manifest
              blog.html, blog-page-N.html  static, crawlable index pages (no JavaScript needed)
              sitemap.xml                  core pages are preserved; blog URLs are regenerated
  4. Refreshes the auto-generated blocks inside each article, so you never maintain them by hand:
              <!--auto:toc-->      table of contents (from the <section id><h2> headings)
              <!--auto:related-->  "Keep reading" cards (same category first, then newest)
              <!--auto:share-->    share links
              <!--auto:read-->     reading time

Python standard library only. Exits non-zero if any article has a metadata problem,
so a broken post fails the deploy instead of shipping.
"""
import html
import json
import math
import re
import sys
from datetime import date, datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://gj437264-hash.github.io/slice-backup-main/"
POSTS_PER_PAGE = 12          # the first page's featured post counts towards this
DEFAULT_COVER = "assets/blog/default.svg"
BLOG_DIR = ROOT / "blog"
MONTHS = ["January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December"]
ARROW = '<svg class="ic" width="16" height="16" viewBox="0 0 24 24" aria-hidden="true"><use href="#i-arrow"/></svg>'


class Meta(HTMLParser):
    """Collect the handful of things we need from an article."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title = ""
        self.meta = {}
        self.canonical = ""
        self.h1 = []
        self.h1_count = 0
        self.jsonld = []
        self.body_words = 0
        self.article_words = 0
        self._stack = []
        self._in_article = 0
        self._body_depth = 0
        self._cur_script_ld = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        self._stack.append(tag)
        if tag == "meta":
            key = a.get("name") or a.get("property")
            if key and "content" in a:
                self.meta[key] = a["content"]
        elif tag == "link" and a.get("rel") == "canonical":
            self.canonical = a.get("href", "")
        elif tag == "h1":
            self.h1_count += 1
        elif tag == "article":
            self._in_article += 1
        elif tag == "script" and a.get("type") == "application/ld+json":
            self._cur_script_ld = True
            self.jsonld.append("")
        if tag == "div":
            if self._body_depth:
                self._body_depth += 1
            elif "post-body" in (a.get("class") or "").split():
                self._body_depth = 1

    def handle_endtag(self, tag):
        while self._stack:
            if self._stack.pop() == tag:
                break
        if tag == "article" and self._in_article:
            self._in_article -= 1
        if tag == "script":
            self._cur_script_ld = False
        if tag == "div" and self._body_depth:
            self._body_depth -= 1

    def handle_data(self, data):
        if self._cur_script_ld:
            self.jsonld[-1] += data
            return
        if "title" in self._stack and "head" in self._stack:
            self.title += data
        if "h1" in self._stack:
            self.h1.append(data)
        if "script" in self._stack or "style" in self._stack:
            return
        n = len(data.split())
        if self._in_article:
            self.article_words += n
        if self._body_depth:
            self.body_words += n


def parse_when(value):
    """Accept YYYY-MM-DD or a full ISO 8601 timestamp (used to order several posts on one day)."""
    value = value.strip()
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return datetime.fromisoformat(value).replace(tzinfo=timezone.utc)
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def human_date(iso):
    y, m, d = (int(x) for x in iso.split("-"))
    return f"{MONTHS[m - 1]} {d}, {y}"


def read_posts():
    posts, errors = [], []
    seen = set()
    for path in sorted(BLOG_DIR.glob("*.html")):
        if path.name.startswith("_"):
            continue
        slug = path.stem
        rel = f"blog/{path.name}"
        text = path.read_text(encoding="utf-8")
        p = Meta()
        p.feed(text)
        problems = []

        title = re.sub(r"\s+", " ", p.title).strip()
        h1 = re.sub(r"\s+", " ", "".join(p.h1)).strip()
        desc = p.meta.get("description", "").strip()
        published = p.meta.get("article:published_time", "").strip()
        modified = p.meta.get("article:modified_time", "").strip() or published
        section = p.meta.get("article:section", "").strip()
        cover = p.meta.get("slice:cover", "").strip() or DEFAULT_COVER
        expected = f"{BASE}blog/{path.name}"

        if not title:
            problems.append("missing <title>")
        if p.h1_count != 1:
            problems.append(f"needs exactly one <h1> (found {p.h1_count})")
        if not desc:
            problems.append('missing <meta name="description">')
        elif len(desc) > 170:
            problems.append(f"meta description is {len(desc)} characters; keep it under ~160")
        if not section:
            problems.append('missing <meta property="article:section">')
        when = None
        for label, value in (("article:published_time", published), ("article:modified_time", modified)):
            try:
                parsed = parse_when(value)
                if label == "article:published_time":
                    when = parsed
            except ValueError:
                problems.append(f"{label} must be YYYY-MM-DD or an ISO timestamp (got {value!r})")
        if p.canonical != expected:
            problems.append(f"canonical must be {expected} (got {p.canonical!r})")
        if p.meta.get("og:url") != expected:
            problems.append("og:url must equal the canonical URL")
        if "%%" in text:
            problems.append("unreplaced %%TOKEN%% placeholder")
        if "noindex" in p.meta.get("robots", ""):
            problems.append("robots is noindex: set it to index, follow when you publish (or keep the file name starting with _ while drafting)")
        if not (ROOT / cover).is_file():
            problems.append(f"cover image not found: {cover} (set <meta name=\"slice:cover\"> or add the file)")
        ld_ok = False
        for block in p.jsonld:
            try:
                data = json.loads(block)
            except ValueError as exc:
                problems.append(f"invalid JSON-LD: {exc}")
                continue
            for node in data.get("@graph", [data]):
                if node.get("@type") in ("BlogPosting", "Article"):
                    ld_ok = True
                    if node.get("datePublished") != published:
                        problems.append("JSON-LD datePublished differs from article:published_time")
        if not ld_ok:
            problems.append("no BlogPosting/Article JSON-LD found")
        if slug in seen:
            problems.append("duplicate slug")
        seen.add(slug)

        if problems:
            errors.append((rel, problems))
            continue
        words = p.body_words or p.article_words
        posts.append({
            "title": h1,
            "slug": slug,
            "url": rel,
            "date": published[:10],
            "published": published,
            "modified": modified[:10],
            "excerpt": desc,
            "category": section,
            "cover": cover,
            "readingTimeMinutes": max(1, math.ceil(words / 220)),
            "_when": when,
            "_path": path,
        })
    posts.sort(key=lambda x: (x["_when"], x["slug"]), reverse=True)  # newest first
    return posts, errors


# ---------------------------------------------------------------- rendering

def meta_row(post):
    return (f'<p class="post-meta"><span class="pill">{html.escape(post["category"])}</span>'
            f'<time datetime="{post["published"]}">{human_date(post["date"])}</time>'
            f'<span>{post["readingTimeMinutes"]} min read</span></p>')


def cover_img(post, prefix, eager=False):
    loading = 'fetchpriority="high"' if eager else 'loading="lazy" decoding="async"'
    return (f'<img class="post-cover-img" src="{prefix}{html.escape(post["cover"])}" '
            f'width="1200" height="630" {loading} alt="">')


def card_link(post, prefix):
    t, u = html.escape(post["title"]), prefix + html.escape(post["url"])
    return f'<a class="card-link" href="{u}">Read article<span class="sr-only">: {t}</span>{ARROW}</a>'


def card(post, prefix="", compact=False):
    t = html.escape(post["title"])
    u = prefix + html.escape(post["url"])
    head = "h3"
    parts = [
        '    <li><article class="post-card">',
        f'      {cover_img(post, prefix)}',
        '      <div class="post-card-body">',
        f'        {meta_row(post)}',
        f'        <{head}><a class="stretched" href="{u}">{t}</a></{head}>',
    ]
    if not compact:
        parts.append(f'        <p class="excerpt">{html.escape(post["excerpt"])}</p>')
        parts.append(f'        {card_link(post, prefix)}')
    parts += ["      </div>", "    </article></li>"]
    return "\n".join(parts)


def feature(post):
    t, u = html.escape(post["title"]), html.escape(post["url"])
    return (
        '  <article class="feature">\n'
        f'    {cover_img(post, "", eager=True)}\n'
        '    <div class="feature-body">\n'
        '      <span class="feature-label">Latest article</span>\n'
        f'      {meta_row(post)}\n'
        f'      <h2><a class="stretched" href="{u}">{t}</a></h2>\n'
        f'      <p class="excerpt">{html.escape(post["excerpt"])}</p>\n'
        f'      {card_link(post, "")}\n'
        '    </div>\n'
        '  </article>\n')


def page_name(n):
    return "blog.html" if n == 1 else f"blog-page-{n}.html"


def pagination(n, total):
    if total <= 1:
        return ""
    items = []
    if n > 1:
        items.append(f'<a href="{page_name(n - 1)}" rel="prev">Newer posts</a>')
    for i in range(1, total + 1):
        if i == n:
            items.append(f'<span aria-current="page">{i}<span class="sr-only"> (current page)</span></span>')
        else:
            items.append(f'<a href="{page_name(i)}">{i}<span class="sr-only"> (page {i})</span></a>')
    if n < total:
        items.append(f'<a href="{page_name(n + 1)}" rel="next">Older posts</a>')
    return '  <nav class="pagination" aria-label="Blog pages">\n    ' + "\n    ".join(items) + "\n  </nav>\n"


def render_index(posts):
    template = (ROOT / "scripts" / "blog-index.template.html").read_text(encoding="utf-8")
    total = max(1, math.ceil(len(posts) / POSTS_PER_PAGE))
    out = {}
    for n in range(1, total + 1):
        chunk = posts[(n - 1) * POSTS_PER_PAGE: n * POSTS_PER_PAGE]
        canonical = BASE + page_name(n)
        title = "Slice Backup Blog: WordPress Backup, Restore &amp; Migration Guides"
        desc = ("Practical guides on WordPress backups, restores and migrations: "
                "checklists, troubleshooting large sites and choosing where to store backups.")
        if n > 1:
            title = f"Slice Backup Blog, page {n}"
        head_links = []
        if n > 1:
            head_links.append(f'  <link rel="prev" href="{BASE + page_name(n - 1)}">')
        if n < total:
            head_links.append(f'  <link rel="next" href="{BASE + page_name(n + 1)}">')
        graph = [
            {"@type": "CollectionPage", "@id": canonical + "#webpage", "url": canonical,
             "name": html.unescape(title), "description": desc, "inLanguage": "en",
             "isPartOf": {"@type": "WebSite", "name": "Slice Backup", "url": BASE},
             "mainEntity": {"@type": "ItemList", "itemListElement": [
                 {"@type": "ListItem", "position": (n - 1) * POSTS_PER_PAGE + i + 1,
                  "url": BASE + p["url"], "name": p["title"]} for i, p in enumerate(chunk)]}},
            {"@type": "BreadcrumbList", "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Slice Backup", "item": BASE},
                {"@type": "ListItem", "position": 2, "name": "Blog", "item": BASE + "blog.html"}]},
        ]
        jsonld = json.dumps({"@context": "https://schema.org", "@graph": graph}, indent=2, ensure_ascii=False)
        top = ""
        rest = chunk
        if n == 1 and chunk:
            top = feature(chunk[0])
            rest = chunk[1:]
        grid = ""
        if rest:
            grid = ('  <h2 class="blog-section-title">' + ("More articles" if n == 1 else "Articles") + '</h2>\n'
                    '  <ul class="post-grid">\n' + "\n".join(card(p) for p in rest) + "\n  </ul>\n")
        if not chunk:
            grid = "  <p>No posts yet.</p>\n"
        page = (template
                .replace("%%TITLE%%", title)
                .replace("%%DESCRIPTION%%", html.escape(desc))
                .replace("%%CANONICAL%%", canonical)
                .replace("%%HEAD_LINKS%%", "\n".join(head_links))
                .replace("%%BASE%%", BASE)
                .replace("%%JSONLD%%", jsonld.replace("&", "\\u0026").replace("<", "\\u003c"))
                .replace("%%FEATURE%%", top)
                .replace("%%GRID%%", grid)
                .replace("%%PAGINATION%%", pagination(n, total)))
        page = page.replace('">\n\n  <meta name="robots"', '">\n  <meta name="robots"')
        out[page_name(n)] = page
    return out, total


# ---------------------------------------------------------------- article auto blocks

def auto_block(text, name, content):
    pattern = re.compile(rf"<!--auto:{name}-->.*?<!--/auto:{name}-->", re.S)
    if not pattern.search(text):
        return text
    return pattern.sub(lambda m: f"<!--auto:{name}-->{content}<!--/auto:{name}-->", text, count=1)


def toc_html(text):
    body = text.split('class="docs-content post-body"', 1)[-1]
    items = re.findall(r'<section id="([^"]+)"[^>]*>\s*<h2[^>]*>(.*?)</h2>', body, re.S)
    if not items:
        return ""
    lis = "\n".join(f'    <li><a href="#{i}">{t}</a></li>' for i, t in items)
    return ('\n    <nav class="post-toc" aria-label="In this article"><strong>In this article</strong>\n'
            f'  <ol>\n{lis}\n  </ol></nav>\n    ')


def share_html(post):
    url = quote(BASE + post["url"], safe="")
    title = quote(post["title"], safe="")
    return ('\n      <div class="share"><span>Share</span>'
            f'<a href="https://twitter.com/intent/tweet?url={url}&amp;text={title}" target="_blank" rel="noopener noreferrer">X<span class="sr-only"> (opens in a new tab)</span></a>'
            f'<a href="https://www.linkedin.com/sharing/share-offsite/?url={url}" target="_blank" rel="noopener noreferrer">LinkedIn<span class="sr-only"> (opens in a new tab)</span></a>'
            f'<a href="mailto:?subject={title}&amp;body={url}">Email</a></div>\n      ')


def related_html(post, posts):
    others = [p for p in posts if p["slug"] != post["slug"]]
    others.sort(key=lambda p: (p["category"] != post["category"], -p["_when"].timestamp()))
    pick = others[:3]
    if not pick:
        return ""
    cards = "\n".join(card(p, prefix="../", compact=True) for p in pick)
    return ('\n  <aside class="post-related" aria-labelledby="related-title">\n'
            '    <h2 id="related-title">Keep reading</h2>\n'
            f'    <ul class="post-grid">\n{cards}\n    </ul>\n'
            '    <p><a href="../blog.html">All Slice Backup blog posts</a></p>\n'
            '  </aside>\n  ')


def refresh_articles(posts):
    changed = []
    for post in posts:
        path = post["_path"]
        text = path.read_text(encoding="utf-8")
        new = text
        new = auto_block(new, "toc", toc_html(new))
        new = auto_block(new, "share", share_html(post))
        new = auto_block(new, "related", related_html(post, posts))
        new = auto_block(new, "read", f'{post["readingTimeMinutes"]} min read')
        if new != text:
            path.write_text(new, encoding="utf-8", newline="\n")
            changed.append(f'blog/{path.name}')
    return changed


# ---------------------------------------------------------------- sitemap, output

def build_sitemap(posts, pages_total):
    path = ROOT / "sitemap.xml"
    existing = path.read_text(encoding="utf-8") if path.exists() else ""
    core = []
    for loc, lastmod in re.findall(r"<url><loc>([^<]+)</loc>(?:<lastmod>([^<]*)</lastmod>)?</url>", existing):
        if "/blog/" in loc or re.search(r"/blog(-page-\d+)?\.html$", loc):
            continue
        core.append((loc, lastmod))
    if not core:
        core = [(BASE, date.today().isoformat())]
    newest = max((p["modified"] for p in posts), default=date.today().isoformat())
    entries = list(core)
    for n in range(1, pages_total + 1):
        entries.append((BASE + page_name(n), newest))
    entries += [(BASE + p["url"], p["modified"]) for p in posts]
    seen, lines = set(), []
    for loc, lastmod in entries:
        if loc in seen:
            continue
        seen.add(loc)
        lines.append(f"  <url><loc>{loc}</loc>" + (f"<lastmod>{lastmod}</lastmod>" if lastmod else "") + "</url>")
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "\n".join(lines) + "\n</urlset>\n")


def write(path, text):
    # Only touch a file when its content changes, so builds stay quiet in git.
    if path.exists() and path.read_text(encoding="utf-8") == text:
        return False
    path.write_text(text, encoding="utf-8", newline="\n")
    return True


def main():
    posts, errors = read_posts()
    if errors:
        print("Blog build FAILED. Fix these articles:", file=sys.stderr)
        for rel, problems in errors:
            for prob in problems:
                print(f"  {rel}: {prob}", file=sys.stderr)
        return 1

    pages, total = render_index(posts)
    changed = refresh_articles(posts)
    manifest = [{k: v for k, v in p.items() if not k.startswith("_")} for p in posts]
    if write(ROOT / "blog-posts.json", json.dumps(manifest, indent=2, ensure_ascii=False) + "\n"):
        changed.append("blog-posts.json")
    for name, text in pages.items():
        if write(ROOT / name, text):
            changed.append(name)
    for stale in ROOT.glob("blog-page-*.html"):
        if stale.name not in pages:
            stale.unlink()
            changed.append(f"{stale.name} (removed)")
    if write(ROOT / "sitemap.xml", build_sitemap(posts, total)):
        changed.append("sitemap.xml")

    print(f"{len(posts)} post(s), {total} index page(s).")
    print("Updated: " + (", ".join(changed) if changed else "nothing (already up to date)"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
