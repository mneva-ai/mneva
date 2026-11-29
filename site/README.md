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
- Build command `python site/build.py`, build output directory `site/dist`, root directory empty (the repo root, so the build can read `install/`).
- Custom domain `mneva.org`; turn on DNSSEC.
- Web Analytics: switch it on in the Pages project. Cloudflare then adds its cookieless beacon (`static.cloudflareinsights.com`) to the pages, which the CSP already allows. No token goes into this repo.

## Before it goes public

The page describes mneva 0.8.0, not 0.7.1. Each of these must be true before the production deploy is announced:

| The page says | Made true by |
|---|---|
| Works on DeepSeek and Kimi; Doubao works | PR A (adapters, verified on a mainland network) |
| `mneva profile` opens a template | PR B (T5) |
| `mneva uninstall` removes it and keeps your files | PR B (T6) |
| Rerunning the install command upgrades an old install | PR B (`--upgrade` and minimum version) |
| `mneva.org/install.ps1` and `/install.sh` load in mainland China | Phase 1b check by the mainland tester |

When the Edge listing is live, replace step 2 (load unpacked) on both pages with the store link, and keep the unpacked steps for Chrome until the Chrome listing is live. The WeCom group code goes into the feedback links when the founder has it.
