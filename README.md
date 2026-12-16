# jacobbronstein.com

Jacob Bronstein's work site. The content comes from the Google Sheet
"Jacob Bronstein Work Site Content" (jacob@cousinjacob.com Drive, shared as
"anyone with the link can view"). Edit the sheet, then redeploy.

## How it builds

`python3 build.py` reads each tab of the sheet and writes the finished site into `dist/`.

- `python3 build.py --local` builds from the snapshot CSVs in `data/` (no internet needed).
- `python3 build.py --snapshot` builds from the live sheet and refreshes `data/`.

If the sheet can't be read, the build stops, and Cloudflare keeps the last good version online.

## Folders

| Path | What it holds |
| --- | --- |
| build.py | The build script (Python standard library only) |
| src/site.css | All styles |
| src/_redirects | Old Squarespace addresses sent to the new pages |
| src/_headers | Security and caching headers |
| img/ | Every image; the sheet names them in Cover Image and Logo Image |
| src/worker.js | Serves the site and handles the contact form (spam checks, Turnstile, email via Resend) |
| wrangler.jsonc | Cloudflare Workers settings |
| data/ | Snapshot of the sheet, used for local builds |

## Cloudflare settings

Hosted as a Cloudflare Worker with static assets, connected to this repository.

- Build command: `python3 build.py`
- Deploy command: `npx wrangler deploy`
- Contact form environment variables (set later): `TURNSTILE_SECRET`, `RESEND_API_KEY`, `CONTACT_TO`, `CONTACT_FROM`
