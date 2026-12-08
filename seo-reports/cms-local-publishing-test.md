# Congo Prime local CMS publishing test

Date: 2026-11-24

## Outcome

The actual CMS implementation at `D:\prime-main\blog-cms` completed the local
end-to-end publishing workflow:

- CMS login and dashboard verified.
- 50 CMS tests passed.
- Media uploaded through the CMS media library.
- Construction category and requested tags verified.
- Article author created in CMS.
- Article saved as a draft through the CMS editor.
- Article published through **Publish Now**.
- CMS status changed to `Published`.
- CMS publishing engine regenerated `blog.html`.
- CMS publishing engine generated the standalone article HTML.
- CMS publishing engine generated clean URL routing.
- Direct article URL returned HTTP 200.
- Listing and article both contain the later edit and republished content.

## Local URLs

- CMS login: `http://127.0.0.1:8080/cms/login/`
- CMS dashboard: `http://127.0.0.1:8080/cms/dashboard/`
- CMS editor: `http://127.0.0.1:8080/cms/articles/2/edit/`
- Static local listing: `http://127.0.0.1:8081/blog.html`
- Static clean article: `http://127.0.0.1:8081/blog/2026-construction-trends-sustainable-building-smart-technology/`

## Test article

- Title: 2026 Construction Trends: Sustainable Building, Smart Technology and
  Climate-Resilient Infrastructure
- Slug: `2026-construction-trends-sustainable-building-smart-technology`
- Category: Construction
- Author: Congo Prime Editorial Team
- Tags: Architecture, Construction, Green Building, Haut-Katanga,
  Infrastructure, Lubumbashi
- Featured image: `images/blog/blog1-lubumbashi.webp`
- Publication date in CMS: 2026-11-24 17:43 (UTC value shown as 15:43 due to
  timezone conversion)
- Status: Published

The article text was edited after initial publishing. The database and generated
HTML both contain the updated excerpt and introduction paragraph.

## Generated files

- `D:\prime-main\blog.html`
- `D:\prime-main\congo-prime-2026-construction-trends-sustainable-building-smart-technology.html`
- `D:\prime-main\_redirects`
- `D:\prime-main\server.js`
- `D:\prime-main\images\blog\blog1-lubumbashi.webp` (CMS copy selected from existing
  repository media)

The generated standalone article file is also compatible with clean `/blog/<slug>/`
routing in the CMS publishing engine.

## CMS and database

- Database: `D:\prime-main\blog-cms\db.sqlite3`
- CMS media: `D:\prime-main\blog-cms\media\`
- Backup: `D:\prime-main\blog-cms\pre-acceptance-backup-20261124\`
- Backup includes `blog.html`, `_redirects`, `server.js`, `sitemap.xml`, CMS
  database, and existing CMS media.

## Test results

| Test | Result |
|---|---|
| CMS login | Passed |
| Dashboard | Passed |
| 50 CMS test suite | Passed |
| Upload featured image | Passed |
| Create category | Passed |
| Create tags | Passed |
| Create author | Passed |
| Create article in CMS | Passed |
| Save draft | Passed |
| Publish Now | Passed |
| Update blog listing | Passed |
| Generate standalone HTML | Passed |
| Direct clean URL | Passed, HTTP 200 |
| Refresh | Passed |
| Edit and republish | Passed |
| Updated excerpt in listing | Passed |
| Updated paragraph in article | Passed |
| Featured image loads | Passed |
| Mobile viewport overflow check | No horizontal overflow detected |
| Existing static article files | Not overwritten |

## Local account

The actual CMS local account is `admin`. This report intentionally does not
repeat its test password. A local-only password was set for the acceptance run.
It must be changed before any staging or production use.

## Remaining issues

- A port conflict exists when CMS and static servers both use `8080`; use CMS
  `8080` and static preview `8081`.
- The static preview server was the existing Node server and does not serve CMS
  database content dynamically; it verifies the generated static output.
- Mobile screenshot at 390px reported the document and client width as `469px`.
  This is an existing shared width result, not a detected horizontal overflow
  because both values matched.
- The CMS currently uses SQLite. PostgreSQL compatibility is not a staging
  deployment result.
- VPS/DNS/Nginx/PostgreSQL/systemd remain unconfigured and unapproved.

## Production restriction

No production deployment was performed. The static repository generated files
and CMS database were changed only in the local acceptance environment. VPS,
DNS, Cloudflare, Nginx/Apache, systemd, PostgreSQL, and production services were
not modified.
