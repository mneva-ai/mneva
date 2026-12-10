# mneva.org

The install page for mneva. Static HTML, CSS and one small script, no framework. Design rules: [`DESIGN.md`](DESIGN.md). Spec: `.claude/specs/p1-public-beta.spec.md`.

| Path | What it is |
|---|---|
| `src/en/index.html`, `src/zh/index.html` | The two pages, written separately (the zh copy is not a line-by-line translation) |
| `src/index.html` | `/`: sends the visitor to `/zh/` or `/en/` by browser language, with two links when JavaScript is off |
| `src/site.css`, `src/site.js` | Shared style and behaviour (OS tabs, copy buttons, the demo chat) |
| `src/_headers` | Cloudflare Pages headers: CSP, HSTS, `text/plain` for the install scripts |
| `src/404.html` | Served for unknown paths, so a mistyped script URL never returns a web page |
| `src/fonts/` | Self-hosted woff2 subsets and their OFL licences, built by `tools/build_fonts.py` |
| `build.py` | Copies `src/` to `dist/`, adds `install/install.ps1` and `install/install.sh` byte for byte, fills in their sha256, versions font URLs, writes the CSP hashes |

## Build and preview

```
python site/build.py
python -m http.server 8787 --directory site/dist
```

Then open http://127.0.0.1:8787/en/. The local server ignores `_headers`; Cloudflare applies them. Tests: `pytest tests/unit/test_site_build.py`.

When the zh headlines change, rebuild the Chinese font subset (the test fails until you do); `tools/build_fonts.py` explains how.

## Cloudflare Pages (founder sets this up)

- Connect the GitHub repo, production branch `main`, preview deployments for pull requests.
- Build command `python3 site/build.py`, build output directory `site/dist`, root directory empty (the repo root, so the build can read `install/`). Set the environment variable `PYTHON_VERSION` to `3.12` so the build image does not change Python under us; `build.py` uses the standard library only.
- Custom domain `mneva.org`; turn on DNSSEC.
- Web Analytics: switch it on in the Pages project. Cloudflare then adds its cookieless beacon (`static.cloudflareinsights.com`) to the pages, which the CSP already allows. No token goes into this repo.

## Before it goes public

The page describes mneva 0.8.1, the release after PR B. 0.8.0 (2026-12-01) carries only PR A: the DeepSeek and Kimi adapters and the store IDs. Each of these must be true before the production deploy is announced:

| The page says | Made true by |
|---|---|
| Works on DeepSeek and Kimi; Doubao works | PR A (adapters, verified on a mainland network) |
| `mneva profile` opens a template | PR B (T5) |
| `mneva uninstall` removes it and keeps your files | PR B (T6) |
| Rerunning the install command upgrades an old install | PR B (`--upgrade` and minimum version) |
| `mneva.org/install.ps1` and `/install.sh` load in mainland China | Phase 1b check by the mainland tester |
| "Did it work?" quotes the scripts' last line (`mneva is installed. Open a new terminal...`) | Pinned by `test_pages_quote_the_scripts_real_last_line`; if PR B rewrites the end lines, update both pages |
| "Did it work?" quotes the popup's `Connected to mneva` | PR A may translate the popup (zh_CN); update the zh page to match |
| `install.ps1` and `install.sh` arrive as `text/plain` | Post-deploy check in PR B (`curl -I`): Cloudflare's docs say `_headers` overrides default headers but do not name Content-Type |

Status on 2026-12-10: `mneva profile` shipped in 0.9.0. `mneva uninstall` and the Chinese profile template shipped in 0.10.0 (2026-12-10). The site went live on mneva.org the same day (Cloudflare Pages project `mneva`, production branch `main`, so every merge to main redeploys it). Both store listings are live, so step 2 links to them (pinned by `test_pages_send_people_to_the_store_listings`; the zh page lists Edge first because the Chrome Web Store is usually unreachable from mainland China, and its "装不上？" section has a `#no-chrome-store` alert: use Edge, or load `~/.mneva/extension` in Chrome by hand, pinned by `test_zh_page_has_a_fallback_when_the_chrome_store_is_unreachable`; the en page has no such fallback). The WeCom group code goes into the feedback links when the founder has it.

Not built yet, though the spec asks for them: real screenshots for "Did it work?" and for opening PowerShell or Terminal (need the store build and 0.8.1 to capture), the WeCom group code, and a privacy page on mneva.org itself (the Privacy link goes to GitHub, which is slow or blocked in mainland China). The link-preview images `og-en.png` and `og-zh.png` are screenshots of the first screen; the Product Hunt gallery images come later.
