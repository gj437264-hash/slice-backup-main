# Publishing a blog post

The Blog index (`blog.html`), the manifest (`blog-posts.json`) and `sitemap.xml` are **generated** from the
articles in this folder by `scripts/build-blog.py`. You never edit them by hand.

## Publish a new article

1. Copy `blog/_template.html` to `blog/<your-slug>.html` (lowercase, hyphens, e.g. `wordpress-backup-vs-migration.html`).
2. Replace every placeholder written in capitals between double percent signs (title, description, slug, date,
   category, headline, intro, body). Change the template-only `noindex` robots tag to
   `index, follow, max-image-preview:large, max-snippet:-1`.
3. Commit and push to `main`.

That is all. The deploy workflow runs `python3 scripts/build-blog.py`, which adds the post to the index, the
manifest and the sitemap, and then publishes the site. The workflow also commits the regenerated files back to
`main`.

## Where each card field comes from

| Blog card field | Read from the article |
| --- | --- |
| Title | the single `<h1>` |
| Excerpt | `<meta name="description">` (keep it under about 160 characters) |
| Date | `<meta property="article:published_time">` (`YYYY-MM-DD`, or a full timestamp to order posts published on the same day) |
| Category | `<meta property="article:section">` |
| Reading time | counted from the text inside `.post-body` |
| Cover image | `<meta name="slice:cover" content="assets/blog/your-image.svg">` (any 1200x630 image in `assets/blog/`; omit it to use `assets/blog/default.svg`) |
| URL | the file name; the canonical URL must be `https://gj437264-hash.github.io/slice-backup-main/blog/<file>.html` |

The build **fails** (and nothing is deployed) if a post has a missing description, a canonical that does not match
its file name, a malformed date, no `BlogPosting` JSON-LD, several `<h1>`s, or leftover placeholders. The error
message names the file and the problem.

## Parts of a post that update themselves

Inside each article the builder refreshes these blocks on every build. Leave the markers in place and never edit what is between them:

- `<!--auto:toc-->`: the table of contents, built from each `<section id="..."><h2>`
- `<!--auto:related-->`: "Keep reading" cards (same category first, then the newest posts)
- `<!--auto:share-->`: share links
- `<!--auto:read-->`: the reading time

Write the body as `<section id="short-id"><h2>Heading</h2>...</section>` blocks and the contents list is built for you.

## Drafts

Files whose name starts with `_` (like `_template.html`) are ignored by the builder, so they never appear in the
index or the sitemap. Keep `noindex` on a draft, because the file is still reachable if someone guesses its URL.

## Run it locally (optional)

```
python3 scripts/build-blog.py
```

Python 3.8 or newer, standard library only. The index shows 12 posts per page; more posts create
`blog-page-2.html`, `blog-page-3.html` and so on automatically.

## Checklist before you push

- One `<h1>`; `<h2>` and `<h3>` in order.
- A unique title and description (not copied from another post).
- At least one link to the landing page (`../index.html`) and one to a related post, with different anchor text each time.
- Every claim about Slice Backup can be found in the plugin readme, docs or changelog.
- If the post has a FAQ, the FAQ JSON-LD matches the visible questions and answers.
