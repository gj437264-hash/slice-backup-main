# Plan: consent banner, privacy policy page, agency page

Scope: the marketing site only (GitHub Pages, static HTML). The WordPress plugin is not touched.
Nothing in this plan is built yet.

## 1. Privacy policy page (`privacy.html`), build first

The site loads Google Analytics (`G-0S4RPLMDXV`), so a policy is needed before the banner.

- Content:
  - who runs the site and a contact address
  - what GA4 collects: page views, approximate location, device and browser, cookies `_ga` and `_ga_*`
  - the purpose (counting visitors), the legal basis (consent), and the retention period set in GA4
  - Google as a processor, with a link to Google's own policy and the opt-out add-on
  - how to withdraw consent (a "Cookie settings" link in the footer)
  - visitor rights under GDPR/UK GDPR and who to contact
- State clearly that the plugin itself does not track users. This must match `readme.txt`.
- Add `privacy.html` to the footer of every page, to `sitemap.xml`, and to the page generator in `scripts/`.
- Do not copy a template blindly. The owner (or a lawyer) should review the final text.

## 2. Consent banner, build second

Goal: GA4 does not load or set cookies until the visitor accepts.

- Use a small self-written script in `site.js`, with no third-party consent library, so nothing external is added.
- Replace the current always-on gtag snippet in every page with Google Consent Mode v2:
  - Set `gtag('consent','default',{analytics_storage:'denied', ad_storage:'denied', ad_user_data:'denied', ad_personalization:'denied'})` before loading gtag.js.
  - Load gtag.js, then call `gtag('consent','update',{analytics_storage:'granted'})` only after the visitor clicks Accept.
  - Store the choice in `localStorage` with a timestamp, and ask again after 6 to 12 months.
- Banner design:
  - Accept and Reject buttons with equal weight, and a link to `privacy.html`.
  - Real `<button>` elements, keyboard operable, focus managed, `role="dialog"` with a label.
  - No pre-ticked boxes, and the site works fully if the visitor rejects.
- Footer link "Cookie settings" reopens the banner so consent can be withdrawn.
- Test cases:
  - first visit sends no GA requests
  - after Accept, `_ga` cookies and hits appear
  - after Reject or Withdraw, no further hits, and old `_ga` cookies are removed
- Keep one injected snippet via the page generator, so all pages stay identical.

## 3. Agency page (`agencies.html`), build third

Goal: a landing page for agencies and freelancers who manage many client sites.

- Before writing, confirm with the owner which add-ons exist and what they do. Nothing should be promised that the plugin does not ship, and everything stays free per WordPress.org rules.
- Proposed sections:
  1. Hero: "Slice Backup for agencies"
  2. Pain points: many client sites, host moves, failed large backups, handover to clients
  3. Add-on features relevant to agencies (list to be confirmed): for example scheduled off-site backups per site, encrypted archives, WP-CLI automation, staging-to-live and host-to-host migration, multisite subsite export
  4. A workflow walk-through (set up once, schedule, verify, restore) that reuses the existing flow-diagram component
  5. FAQ (licensing, support, white-label question if relevant)
  6. Call to action to WordPress.org and the docs
- SEO: unique `<title>` and meta description, one `<h1>`, headings in order, canonical URL, Open Graph tags, an entry in `sitemap.xml`, nav and footer links, and internal links from the home page, docs and blog.
- Add an "Agencies" link to the main nav on every page and to the page generator.
- Reuse existing CSS components, with no new libraries.

## Suggested order

1. `privacy.html` (needs content review)
2. Consent banner and Consent Mode v2 (depends on the policy link)
3. `agencies.html` (needs the add-on list from the owner)

Each step on its own branch, one PR each.

## Open questions

- Contact email and legal entity name for the privacy policy.
- GA4 data retention setting (2 or 14 months), and whether Google Signals is on. It should be off.
- The exact list of agency add-ons and any pricing statements.
- Whether EU/UK visitors matter enough to show the banner everywhere (recommended: yes, show it to all).
