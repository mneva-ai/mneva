# Spec: public beta and the mneva.org website (p1-public-beta)

Status: pending gate (gstack `/autoplan`). Decided by the founder in a grilling session on 2026-11-28. Nothing here is built until the gate passes.

## Problem

mneva has shipped Release 1 code (0.7.0, one-line install, extension, Claude desktop) but nobody outside the founder has installed it. Three things stand between it and a stranger:

1. The install entry is the GitHub README. Ordinary workers, the target since 2026-10-20, rarely read a README, and in mainland China `raw.githubusercontent.com` is often unreachable, so the one-line command fails before it starts (Release 1 criterion 2 never passed).
2. The extension loads only unpacked, with Developer mode on. For a stranger this is the step most likely to end the install.
3. The product has no telemetry by design (Architecture Rule 6), so a public beta gives no signal unless feedback channels and a few outside counters exist.

The private five-tester plan from 2026-11-12 was never run. The founder chose a direct public beta instead.

## Strategy change (to be written into CLAUDE.md only if the gate passes)

A website at mneva.org becomes the install entry for ordinary users, and the install scripts are served from it. Reddit outreach and a desktop app stay out. The five differentiators and the moat are unchanged; the site must lead with them (Markdown, no account, local, open source).

## Solution

1. **Gate**: `/autoplan` (CEO, design, eng, DX) on this spec. Go means no CEO finding that the beta should not happen now, and every blocking eng/DX finding has a fix written into this spec.
2. **Mainland reachability first**: a placeholder page plus `/install.ps1` and `/install.sh` on Cloudflare Pages at mneva.org, fetched from a real mainland network. Fallback: the scripts on Tencent CloudBase static hosting (default domain, no ICP), README keeps the GitHub URL as a second option.
3. **Mainland site coverage before store submission** (added by /autoplan premise gate D1, founder chose A): verify the Doubao adapter on a real mainland network (it has `composer: null` today), add DeepSeek web (chat.deepseek.com) and Kimi web (kimi.com / kimi.moonshot.cn, confirm the live host) adapters, and extend `host_permissions`, `content_scripts.matches`, the popup site list, `docs/privacy.md` and `store/listing.md` in the same change. Host permissions must land before the first store submission: adding them later forces a new review and a permission prompt for every installed user.
4. **Store**: Edge Add-ons listing (free, reachable in mainland); Chrome Web Store submitted at the same time, not waited for. Both store IDs go into `STORE_EXTENSION_IDS` in one release (0.8.0).
5. **Install scripts from mneva.org**: `install/` stays the only source; the site build copies the files. README (EN, zh-CN) and the site show the mneva.org commands.
6. **Website**: one bilingual page (zh-CN, EN), mneva's own visual system from `/design-consultation` (not the Claude brand protocol, which would imply Anthropic made mneva). Install is the primary action; the GitHub link sits in an open-source and privacy section and the footer.
7. **Signals**: Cloudflare Web Analytics on the site only (cookieless); PyPI downloads; store install counts; GitHub Issues; a permanent WeCom (企业微信) group code (ordinary WeChat group QRs expire after about 7 days; the founder's personal QR stays off a public page) (T3).
8. **Launch**: once the Edge listing is live (if review passes 3 weeks after submission, open with unpacked loading and announce the store link when it lands, T1) and 0.8.0 has synced to the Tsinghua and Tencent mirrors. Week 1, all at once (founder D9, 2026-11-28, replaces the earlier Chinese-first order): the founder's X, Jike, Xiaohongshu, V2EX, Show HN and Product Hunt (founder, 2026-11-28) (Claude drafts every post and the Product Hunt listing: tagline, description, first comment, gallery images at 1270x760 and a 240x240 thumbnail from the site; the founder posts and launches). The mainland adapters still land before the first store submission, but the mainland tester's checks (criteria 5 and 9) gate only the Chinese-channel posts, not the whole launch.

### Why not the alternatives

- Hide the GitHub link: the repo is public, AGPL, PyPI ships the source, so hiding it protects nothing and costs trust (moat item 4).
- Launch with unpacked loading only: fastest, but the step most likely to lose a stranger.
- A mainland ICP-hosted mirror of the site: fastest in mainland, but needs ICP filing and two copies to maintain. Kept as the escalation if Cloudflare is too slow.
- Claude brand styling: the workspace default, but it would make mneva look like an Anthropic product.

## User stories

- (Site audience, founder 2026-11-28 during /design-consultation: people worldwide who use AI daily, mostly non-developers; English is the default language and Chinese the second. The mainland stories below stay because the zh page and week-1 channels serve them.)
- As an office worker in mainland China who uses Doubao, DeepSeek or Kimi in Edge, I want to install mneva from one page in Chinese without opening GitHub, so that new chats know who I am.
- As a privacy-minded developer, I want to find the source and the privacy policy from the site, so that I can check that nothing leaves my machine.
- As a Chrome user before the Chrome listing is live, I want clear unpacked-loading steps, so that I am not stuck.
- As an existing user, I want to know that `mneva upgrade` connects the store extension, so that the switch is one command.
- As the founder, I want to see visits, downloads and installs, and get feedback in WeChat or Issues, so that I can tell whether the beta works without adding telemetry to the product.

## Module breakdown

| Part | Files | Notes |
|---|---|---|
| Store IDs | `src/mneva/native_host.py` (`STORE_EXTENSION_IDS`) | allowed_origins for the store builds; tests in the existing registration tests |
| Store package | `store/build.py`, `store/listing.md` | existing; icons and screenshots needed |
| Privacy | `docs/privacy.md` | add: the website uses cookieless analytics; the product collects nothing |
| Install scripts | `install/install.ps1`, `install/install.sh` | unchanged except the comment line with the URL |
| CI | `.github/workflows/install-scripts.yml` | new post-deploy job: install from mneva.org on 3 OS, compare sha256 with `install/` |
| Site | `site/` (new): `DESIGN.md`, `index.html`, `zh/` or a language switch, CSS, small JS, copied install scripts | static; no fonts, scripts or video from hosts blocked in mainland |
| Docs | `README.md`, `README.zh-CN.md` | mneva.org commands; two extension branches (Edge store link, Chrome unpacked until listed) |
| Release | `src/mneva/__init__.py`, `CHANGELOG.md`, `.github/workflows/release.yml` | 0.8.0; release job builds the store zip (ENG-7) |
| Setup text | `src/mneva/setup.py` (`_next_steps`) | lead with the profile and store link (DX-2) |
| Extension UI | `src/mneva/extension/_locales/en/messages.json`, `_locales/zh_CN/messages.json`, `popup.*`, `background.js`, `start.html` (new, bundled) | Chinese UI (E2); popup errors and per-site status (CEO-4, CEO-5); store-first start page is a page inside the extension, not mneva.org, so the extension still makes no network request and opens no page with the site's analytics (Architecture Rule 6, privacy.md) |
| Line endings | `.gitattributes` | `*.ps1 text eol=lf` (ENG-5) |
| Profile command | `src/mneva/cli.py` (`profile`), tests | T5: opens the profile template in the default editor, imports sections on save |
| Uninstall | `src/mneva/cli.py` (`uninstall`), `src/mneva/setup.py`, `native_host.py`, tests | T6: removes MCP entries, host registration, extension copy, PATH entry; keeps `~/.mneva/store` unless `--purge` |
| Store reviewer notes | `store/listing.md` | how a reviewer installs the native host and sees an insert (a short video), since without the host the extension shows nothing testable |

## Acceptance criteria

1. `/autoplan` returns go as defined above, or every fix it lists is done.
2. Placeholder `https://mneva.org/`, `/install.ps1` and `/install.sh` load from a real mainland network before the README switches.
3. An Edge store install connects to the native host after `mneva setup` from 0.8.0 (popup shows "Connected to mneva"), and a new ChatGPT chat gets the profile.
4. `irm https://mneva.org/install.ps1 | iex` and `curl -LsSf https://mneva.org/install.sh | sh` install in CI on Windows, macOS and Linux; the served files match `install/` by sha256.
5. One install with GitHub hosts blocked succeeds (closes Release 1 criterion 2).
6. The site passes `/qa` with no high-severity issue, in both languages, on mobile and desktop.
7. The site sets no cookie and makes no request to GitHub-only or Google-only hosts on first load.
8. 0.8.0 is on PyPI and on the Tsinghua and Tencent mirrors before the Edge listing is announced.
9. On a real mainland network, the store-installed extension inserts the profile exactly once into a new chat on Doubao, DeepSeek and Kimi (recorded with date and selector version in `content.js`).
10. Within the first week, one ordinary user installs from the site alone (closes Release 1 criterion 6), recorded in the progress log.

## Out of scope

Reddit outreach, desktop app, accounts, product telemetry, Release 2 features (web chat recording, in-extension review), a mainland ICP-hosted site.

## Owner actions (the founder; Claude never logs in, pays or enters keys)

Product Hunt maker account and launch-day choice, Namecheap DNS to Cloudflare, Cloudflare Pages project and Web Analytics, Edge Partner Center draft and submission (note the extension ID the draft shows), Chrome developer account (one-time fee) and submission, a WeCom permanent group code (confirm WeCom registration works from the US; fall back to a WeChat Official Account if not), 2FA on Namecheap, Cloudflare, GitHub and PyPI, posting on each platform.

**Mainland tester (owner to name):** Phase 1b (fetch mneva.org and both scripts), acceptance criterion 5 (install with GitHub blocked) and criterion 9 (Doubao, DeepSeek, Kimi inserts) all need someone on a mainland network with a Windows PC and Edge. The founder names this person before PR A's store submission.

## /autoplan review (2026-11-28)

Voices: Codex unavailable (auth probe failed); Claude subagent only, tagged `[subagent-only]`.
Scope detected: UI yes (website), DX yes (CLI install, extension, MCP).

### Phase 1, CEO review (mode: SELECTIVE EXPANSION, set by /autoplan)

#### 0A. Premises

| # | Premise | Stated or assumed | Evidence | Verdict |
|---|---|---|---|---|
| P1 | The week-1 audience (Xiaohongshu, Jike, V2EX) can use the AI sites the extension supports | Assumed | ChatGPT, Claude, Gemini, Grok need a VPN in mainland China. Doubao is the only supported site reachable there, and its adapter is unverified: `content.js` has `composer: null` for www.doubao.com and falls back to the largest text field; progress log 10/16 says "Doubao unverified (region ban from this network)". DeepSeek, Kimi, Yuanbao, Tongyi are not supported. | Weak. For most mainland users the beta would do nothing visible on the AI site they use. |
| P2 | An ordinary worker will paste `irm ... | iex` into PowerShell | Assumed | No user has done it yet (Release 1 criterion 6 open). | Unproven; the site has to teach "open a terminal" with screenshots per OS. |
| P3 | Edge Add-ons is reachable in mainland | Stated (grilling) | microsoftedge.microsoft.com is served from Microsoft's China-reachable CDN; Chrome Web Store is not. | Holds. |
| P4 | A Cloudflare-hosted custom domain loads in mainland | Stated, untested | Phase 1b tests it before README switches. | Holds as a gated premise. |
| P5 | Issues plus a WeChat QR give enough signal without product telemetry | Stated | Release 1 has no counters besides PyPI and store installs. | Acceptable for a beta; needs a written check-in rhythm. |
| P6 | 0.8.0 reaches the Tsinghua and Tencent mirrors in time | Stated | 0.7.0 had not synced after ~30 min (memory, 10/21). | Holds as a gated launch criterion (criterion 8). |
| P7 | A store user installs mneva itself | Assumed | A user who installs the extension from the store first sees the popup text "mneva is not reachable. Run `mneva setup`." in English with no link (`popup.js` showStatus). | Weak for store-first users. |

#### 0B. What already exists

| Sub-problem | Existing code |
|---|---|
| Store package without `key` | `store/build.py` (drops `key`, zips the rest) |
| Store ID allow list | `native_host.py` `STORE_EXTENSION_IDS`, `extension_ids()` |
| Store builds do not self-reload | `background.js:34` returns early when `manifest.update_url` is set |
| Install with mainland mirrors | `install/install.ps1`, `install/install.sh` (`MNEVA_MIRROR=cn`, Tsinghua then Tencent) |
| Install CI on 3 OS | `.github/workflows/install-scripts.yml` jobs `wheel`, `shellcheck`, `install` |
| Store listing text and privacy | `store/listing.md`, `docs/privacy.md` (lists the five sites by name) |
| Install copy for the site | `README.md` / `README.zh-CN.md` first screen, what-works-where table |

#### 0C. Dream state

```
CURRENT                         THIS PLAN                              12-MONTH IDEAL
README on GitHub, unpacked  --> mneva.org + Edge store, scripts on --> one-click store installs in Chrome
extension, founder is the       mneva.org, bilingual page, beta         and Edge, adapters for the AI sites
only user, no signal            open to anyone, feedback by WeChat      people in China and abroad use,
                                and Issues                               profile keeps itself current (R2),
                                                                         phone apps via account settings (R3)
```
The plan moves toward the ideal on install and reach. It does not move on "which AI sites work in mainland", which the week-1 channel choice makes the first thing users hit.

#### 0C-bis. Approaches

| Approach | Effort (human / CC) | Risk | Pros | Cons |
|---|---|---|---|---|
| A. Spec as written | ~2 weeks / ~1 day | Medium | Smallest change, founder decisions intact | Mainland week-1 users mostly find no working site |
| B. Spec + mainland site coverage before store submission (verified Doubao adapter, DeepSeek and Kimi web adapters) and a Chinese extension UI | ~3 weeks / ~1.5 days | Low-medium | Week-1 audience gets a visible result; host permissions land before store review, so no second review or permission prompt later | Adapters need a mainland network to verify selectors |
| C. Swap week-1 channels to an English audience | n/a | n/a | Supported sites all work | Reverses decision 10; not ours to change |

Chosen: **B** (P1 completeness; C would re-litigate a settled decision). Close call against A on effort, so it is surfaced at the gate as a taste decision.

#### Premise gate
D1, founder answered A: premises P2 to P7 accepted (P2, P4, P6 stay as launch gates); P1 fixed by adding mainland site coverage before store submission (Solution item 3, acceptance criterion 9).

#### Outside voice, CEO `[subagent-only]`
Independent subagent findings: (1) critical, week-1 audience cannot use 4 of 5 sites and Doubao is unverified; (2) high, one domestic site is not a China strategy, add Kimi and DeepSeek at minimum; (3) high, no acceptance criterion verifies Doubao; (4) medium, Edge review can take 1 to 6 weeks and the launch has no deadline or fallback; (5) medium, 6-month regret is a site nobody returns to because the product did not work for its audience; (6) medium, no current competitive check (memmy-agent four months on; native memory in Kimi, DeepSeek, Doubao); (7) medium, "launch to HN first" was never considered.

```
CEO DUAL VOICES — CONSENSUS TABLE [subagent-only]:
  Dimension                             Claude(primary)  Subagent  Consensus
  1. Premises valid?                    P1 weak           P1 false  CONFIRMED (fixed via D1)
  2. Right problem to solve?            yes, with B       yes, if sites fixed  CONFIRMED
  3. Scope calibration correct?         add CN sites      add CN sites  CONFIRMED
  4. Alternatives explored?             A/B/C table       HN-first missing  DISAGREE -> taste T2
  5. Competitive/market risks covered?  not in spec       missing   CONFIRMED gap -> fixed (CEO-6)
  6. 6-month trajectory sound?          yes after D1      at risk   CONFIRMED after D1
Codex unavailable; the table compares the primary review with the subagent.
```

#### Section 1, architecture

```
             ┌──────────── mneva.org (Cloudflare Pages, new) ────────────┐
 phone/PC ──►│ /  /zh/  /en/   static page, Web Analytics beacon         │
 browser     │ /install.ps1  /install.sh  (copied from install/ at build)│
             └───────────────┬───────────────────────────────────────────┘
                             │ irm | iex   /   curl | sh
                             ▼
              install script ──► PyPI or Tsinghua/Tencent mirror ──► uv tool install mneva>=0.8.0
                             │
                             ▼
                      mneva setup ──► native host manifest, allowed_origins =
                             │         [dev ID from manifest key, Edge store ID, Chrome store ID]
                             ▼
 Edge Add-ons (new) ──► store extension ──native messaging──► mneva-native-host ──► profile brief
 ~/.mneva/extension ──► unpacked extension (Chrome until listed) ──┘
                             │
                             ▼
 content.js adapters: chatgpt, claude, gemini, grok, doubao (verify), deepseek (new), kimi (new)
```
- New coupling: the install command now depends on mneva.org DNS and the Cloudflare account. Justified by mainland reach; it makes those two accounts part of the supply chain (Section 3).
- SPOFs: Namecheap account, Cloudflare account, PyPI mirrors' sync lag, Edge review queue.
- Rollback: site, instant through a Cloudflare Pages rollback; scripts, revert the commit and redeploy (minutes); PyPI, yank 0.8.0, and the scripts' minimum version (CEO-3) keeps installs off the yanked build; store, resubmit the previous package (days). The store is the slow path, so adapters keep the per-site off switch and Alt+Shift+M as user-side escape hatches.
- Data flow shadow paths for the install command: nil (DNS fails) shows a PowerShell or curl error with no guidance; empty or wrong body (a missing path served as the HTML 404 or an SPA fallback) gets piped into `iex` or `sh`. Fix CEO-1: no SPA fallback, explicit `404.html`, `_headers` with `Content-Type: text/plain; charset=utf-8` for both scripts, and the post-deploy CI job asserts status 200, content type and sha256.

#### Section 2, error and rescue map

```
CODEPATH                      | WHAT CAN GO WRONG                          | SIGNAL TODAY
------------------------------|--------------------------------------------|-------------------------
fetch mneva.org/install.*     | DNS/TLS blocked or slow in mainland        | raw shell error
                              | 404 served as HTML                         | HTML executed as script
install script -> mirror      | mirror lacks 0.8.0                         | installs 0.7.1 silently
store extension ping          | mneva not installed                        | English "Run mneva setup"
                              | mneva too old (no store ID in origins)     | same message, wrong advice
content.js adapter            | site redesign, selector gone               | nothing happens
unpacked + store both loaded  | both try to insert                         | possible double insert
```
```
FAILURE                      | RESCUED? | RESCUE ACTION                                              | USER SEES
-----------------------------|----------|------------------------------------------------------------|-----------------------------
mainland fetch fails         | N <- GAP | site "didn't work?" block: GitHub raw URL, cn mirror flag   | an alternate command
HTML as script               | N <- GAP | CEO-1 headers + 404 + CI assertion                          | a clear 404, never HTML exec
mirror lacks 0.8.0           | N <- GAP | CEO-3: scripts install `mneva>=0.8.0`; on miss try next index, then PyPI | still gets 0.8.0
mneva not installed          | N <- GAP | CEO-4: background.js maps "host not found" to a bilingual popup line with a mneva.org link; onInstalled opens mneva.org/start when ping fails | how to install
mneva too old                | N <- GAP | CEO-4: map "access forbidden" to "run mneva upgrade"        | the right fix
selector gone                | N <- GAP | CEO-5: per-site last-insert status kept in chrome.storage.local and shown in the popup ("inserted 2 days ago" / "chat box not found"); Issue template "site stopped working" | something to screenshot
double insert                | partial  | content.js already skips a non-empty composer; README/site tell store users to remove the unpacked copy | one profile
```

#### Section 3, security and threat model

| Threat | Likelihood | Impact | Mitigation in plan |
|---|---|---|---|
| Namecheap or Cloudflare account takeover swaps install scripts (remote code execution on every new installer) | Low | High | CEO-2: 2FA on Namecheap, Cloudflare, GitHub, PyPI (founder action); Pages deploys only from `main` through the GitHub integration; DNSSEC and HSTS on mneva.org; post-deploy plus daily scheduled CI sha256 check against `install/`; the page shows the sha256 and the source link |
| Store extension permissions grow | Low | Medium | Only the 8 named hosts; privacy.md and listing updated in the same change |
| Third-party analytics script | Low | Low | Cloudflare beacon only, cookieless, disclosed in privacy.md |
| Founder's personal WeChat on a public page draws spam | Medium | Low | Taste T3 at the gate |
| Prompt injection | n/a | n/a | No new input path: the profile still comes only from local files |

#### Section 4, interaction edge cases

| Interaction | Edge case | Handled? | Fix |
|---|---|---|---|
| Arrive from Xiaohongshu on a phone | Cannot install on a phone | No <- GAP | CEO-7: mobile view leads with "open mneva.org on your computer" and a copy-link button; phone apps listed honestly as not yet supported |
| OS-detected command | Wrong guess (Windows on ARM, Linux) | Partial | Tabs for all three OS; no-JS shows all three |
| Paste into cmd.exe instead of PowerShell | `irm` not recognized | No <- GAP | Step text names PowerShell, with a screenshot of opening it |
| Corporate PC blocks scripts | Constrained Language Mode, AppLocker | No | FAQ line: use a personal computer or ask IT; tracked through feedback |
| Copy button | Clipboard API denied | No | Select-all fallback and visible command text |
| Language | Mainland visitor sees English | No | `/zh/` and `/en/` paths, default by `navigator.language`, no cookie or storage |

#### Section 5, code quality
The site list lives in six places (manifest `host_permissions`, `content_scripts.matches`, `content.js` SITES, `popup.js` SITES, `docs/privacy.md`, `store/listing.md`), and this plan adds two sites to each. CEO-8: a pytest that loads the manifest and asserts the same host set appears in content.js and popup.js; privacy.md and listing.md checked by the same test with a string match. The site copies install commands from the README; CEO-9: a test asserts the README and `site/` contain the same two mneva.org command strings.

#### Section 6, tests
New items and coverage: three adapters (opt-in Playwright e2e with saved composer fixtures per site, plus the mainland manual run of criterion 9); store ID in `allowed_origins` (extend the existing registration tests); popup error mapping (e2e with a missing host and with a host lacking the store ID); script serving (post-deploy CI job); minimum-version pin (install-scripts CI on a mirror that lacks the version, simulated by an index without it); site (`/qa`, both languages, mobile and desktop). Hostile QA test: rename the composer element on a fixture page and confirm the popup reports "chat box not found" instead of failing silently.

#### Section 7, performance
Site first load under 200 KB, system Chinese fonts (PingFang SC, Microsoft YaHei) and no web fonts from Google or other hosts blocked in mainland; no video. Native host cold start can take up to ~10 s on the first insert (progress log 10/16); the site says the first insert can take a few seconds.

#### Section 8, observability
Weekly beta check, appended to the progress log: PyPI downloads (pypistats), Edge and Chrome dashboard installs, Cloudflare visits by country, Issues opened, WeChat messages, and per-site problem reports. The "didn't work?" block asks for `mneva diagnose` output and a popup screenshot (CEO-5 makes the popup useful for this).

#### Section 9, deployment and rollout
Order: (1) adapters, Chinese UI, popup errors, minimum-version pin; (2) Edge draft upload to obtain the store ID, Chrome draft likewise; (3) 0.8.0 with both IDs to PyPI; (4) wait for Tsinghua and Tencent sync; (5) Phase 1b placeholder and mainland check, then site; (6) submit Edge for review; (7) on approval, announce. Post-deploy: CI fetch and sha256 compare, one mainland fetch. Taste T1 decides what happens if Edge review runs long.

#### Section 10, long-term trajectory
Debt: eight adapters to keep working (intended, moat item 1), and every adapter fix for store users now waits on store review. Deferred idea (TODOS): ship selectors as data from the native host so fixes reach store users through `mneva upgrade` without review. Reversibility: site 5, scripts 4, store listing 3, install URLs 2 (commands posted publicly must keep working, so mneva.org must serve the scripts for as long as anyone may paste them).

#### Section 11, design and UX (CEO level; full pass in Phase 2)
First screen: one sentence on what it does, the install action, and the sites it works with (zh page lists Doubao, DeepSeek, Kimi first). Then three steps, privacy and open source, FAQ (phone, browsers, uninstall, corporate PCs), feedback. The mobile visitor flow is the main gap (CEO-7).

```
 phone visitor ──► zh hero ──► "open on your computer" + copy link ──► (later, on PC) ──► install
 PC visitor ──► hero ──► OS tab ──► copy command ──► PowerShell/Terminal ──► success line
            ──► Edge store link ──► popup "Connected" ──► new Doubao/DeepSeek/Kimi chat shows profile
            └─► failure ──► "didn't work?" block ──► alternate command / diagnose / WeChat or Issue
```

#### NOT in scope (CEO)
Reddit outreach, desktop app, accounts, product telemetry, Release 2 features, ICP-hosted mirror, Tongyi and Yuanbao adapters (deferred, CEO-10), selectors-as-data (deferred), HN-first reordering (taste T2).

#### Dream state delta
After this plan: strangers in and outside China can install from one page and see the profile on the AI sites they use, including three domestic ones. Still missing against the 12-month ideal: a profile that updates itself from web chats (Release 2), phone apps (Release 3), adapter fixes without store review.

#### Failure modes registry

| Failure | Probability | Detect | Critical gap? |
|---|---|---|---|
| Doubao/DeepSeek/Kimi selectors wrong at launch | Medium | criterion 9, CEO-5 popup status | Yes until criterion 9 passes |
| mneva.org slow or blocked in mainland | Medium | Phase 1b | Yes until Phase 1b passes |
| Edge review takes weeks | Medium | Partner Center status | Taste T1 |
| Mirrors serve 0.7.1 | Medium | CEO-3 pin | No after CEO-3 |
| Script swap via account takeover | Low | daily sha256 CI | No after CEO-2 |
| Phone visitors bounce | High | Cloudflare device split | No after CEO-7 |

#### Scope decisions (selective expansion)

| # | Proposal | Effort | Decision | Reason |
|---|---|---|---|---|
| E1 | Verify Doubao, add DeepSeek and Kimi | M | ACCEPTED (founder, D1) | Week-1 audience |
| E2 | Chinese extension UI (`_locales/zh_CN`, popup) and zh store listing | S | ACCEPTED (P1, blast radius) | Audience is Chinese |
| E3 | Popup error mapping + onInstalled welcome page (CEO-4) | S | ACCEPTED (P1), start page bundled in the extension (see Module breakdown) | Store-first users |
| E4 | Per-site last-insert status in popup (CEO-5) | S | ACCEPTED (P1) | Only local signal of breakage; no network |
| E5 | Script hardening (CEO-1, CEO-2, CEO-3) | S | ACCEPTED (P2) | Supply chain and mirror lag |
| E6 | Mobile visitor flow (CEO-7) | S | ACCEPTED (P1) | Xiaohongshu traffic is mostly phones |
| E7 | Site-list consistency tests (CEO-8, CEO-9) | S | ACCEPTED (P4) | Six copies of the list |
| E8 | Competitive check before launch posts (CEO-6): memmy-agent, MemHub, native memory in Doubao/Kimi/DeepSeek | S | ACCEPTED (P1) | Posts must not claim a gap that closed |
| E9 | Tongyi and Yuanbao adapters (CEO-10) | M | DEFERRED to TODOS | Wait for week-1 requests |
| E10 | Selectors as data from the native host | M | DEFERRED to TODOS | Store review latency, not a launch blocker |

#### CEO completion summary
Premises: 7 examined, 1 fixed at the gate. Sections 1 to 11 run. Accepted additions E1 to E8, deferred E9 and E10. Critical gaps open until verified: criterion 9 (mainland adapters) and Phase 1b (mainland reach). Taste decisions for the gate: T1 Edge deadline, T2 HN first, T3 WeChat contact.

### Phase 2, design review

Step 0: initial design completeness 3/10 (the spec names sections, not states, hierarchy or visual decisions). `site/DESIGN.md` does not exist yet; it is produced by `/design-consultation` after this gate, so Pass 5 is scored against the plan's own constraints. Mockups (Step 0.5) not generated: no DESIGN.md to generate from; the consultation preview replaces them. Classifier: PERSUADE for hero and steps, READ for FAQ and privacy (HYBRID per section).

#### Pass 1, information architecture: 4/10 -> 8/10
Constraint worship, if the page could show three things: (1) what changes for you, shown, not told: a real new Doubao or DeepSeek chat whose first message already holds the profile; (2) the install action for your OS; (3) "your files, your computer": open source, no account. Everything else goes below the fold.
```
 [brand mneva]                                    [中文 | EN]
 ─────────────────────────────────────────────────────────────
 HERO   headline (what changes) + one sentence
        live demo strip: a new chat on Doubao/DeepSeek/Kimi (zh) or ChatGPT/Claude (en)
        receiving the profile, real UI recorded as an image sequence, not a drawing
        install group: OS tabs + command + copy, Edge store button
 ─────────────────────────────────────────────────────────────
 WORKS WITH   the 8 sites as a plain list, domestic first on /zh/
 THREE STEPS  install · add the extension · write your profile (mneva capture)
 YOUR FILES   Markdown on your disk, open in Obsidian, GitHub link, sha256 of scripts
 DIDN'T WORK? alternate commands, diagnose, feedback
 FAQ          phone? which browsers? uninstall? company PC? what is sent where?
 FOOTER       GitHub · privacy · AGPL · contact
```

#### Pass 2, interaction states: 2/10 -> 8/10
```
 FEATURE        | LOADING            | EMPTY                    | ERROR                          | SUCCESS                  | PARTIAL
 OS tabs        | n/a (static)       | no JS: all 3 commands     | unknown OS: Windows tab active  | detected tab active      | Windows on ARM: note line
 copy button    | n/a                | n/a                       | clipboard denied: text selected, "press Ctrl+C" | "Copied" for 2 s, aria-live | n/a
 Edge button    | n/a                | non-Edge browser: "open in Edge" note + Chrome unpacked steps | store down: link still shows the listing URL | opens listing | Chrome listing pending: label says so
 demo strip     | first frame shown  | reduced motion: static final frame | image fails: alt text describes it | plays once, then rests | n/a
 language switch| n/a                | default from navigator.language | n/a                     | /zh/ or /en/            | n/a
 "didn't work?" | collapsed          | n/a                       | n/a                            | expanded on click        | n/a
```

#### Pass 3, journey and emotional arc: 3/10 -> 7/10
```
 STEP | USER DOES                          | USER FEELS                 | PLAN SPECIFIES?
 1    | taps link on Xiaohongshu (phone)   | curious, low commitment    | CEO-7 mobile flow
 2    | opens mneva.org on PC              | "is this safe?"            | YOUR FILES section, open source, sha256
 3    | opens PowerShell                   | fear of the terminal       | screenshot + "paste, press Enter, about 1 minute"
 4    | waits for install                  | doubt                      | script prints numbered progress lines (DX)
 5    | installs extension from Edge store | relief, familiar flow      | Edge button
 6    | writes profile                     | "what do I write?"         | starter template (DX)
 7    | opens new Doubao chat              | the payoff                 | criterion 9
```
5-second test: the demo strip has to say "the AI already knows you" before any text is read. 5-minute: steps 3 and 6 are where people stop. 5-year: the page keeps promising "your own files", so no later feature may contradict it.

#### Pass 4, AI slop risk: 3/10 -> 7/10 (capped below 8 until DESIGN.md exists)
Risk is high because "high-end, cool" with no asset invites the defaults. Hard rules applied to the plan: no 3-column feature grid for the three steps (render them as a numbered horizontal sequence with the real command and a real screenshot each); no dark-with-neon-glow, no cream-and-serif, no hairline-broadsheet (the three looks); no gradient text, no eyebrow chip, no logo marquee for "works with"; one authored motion moment only (the demo strip); themed browser surfaces (selection, focus ring, scrollbar). Litmus on the plan: brand in first screen YES (after Pass 1), one visual anchor YES (demo strip), headlines-only scan YES, one job per section YES, cards needed NO, motion improves hierarchy YES, premium without shadows UNKNOWN until DESIGN.md.

#### Pass 5, design system alignment: 2/10 -> 6/10
No DESIGN.md yet: `/design-consultation` is already step 1 of Phase 3. Constraints it must respect, written now so the consultation does not drift: mainland performance budget (first load under 200 KB); Chinese text in system faces (PingFang SC, Microsoft YaHei, Noto Sans CJK SC) because full CJK web fonts run to megabytes; Latin display face self-hosted from mneva.org, subset woff2; light or dark chosen from the use scene (office worker at a desk in daytime), not the category; no Claude brand tokens.

#### Pass 6, responsive and accessibility: 2/10 -> 8/10
Viewports: 360 to 480 px (phone, from Xiaohongshu): hero headline, demo strip, "open on your computer" with copy-link; install commands collapsed under "on your computer"; 768 px: single column with commands visible; 1280 px+: hero composition with demo strip beside the install group. Accessibility: landmarks (`header`, `main`, `footer`, `nav` for language), `lang="zh-CN"` / `lang="en"`, copy result via `aria-live="polite"`, focus ring themed and always visible, all targets at least 44 px, body text 16 px or larger and 4.5:1 contrast, commands in a real `<code>` element that can be selected, `prefers-reduced-motion` honored, demo strip has a text alternative.

#### Pass 7, unresolved design decisions
```
 DECISION NEEDED                             | IF DEFERRED
 Chinese display face: system vs subset font | consultation picks a web CJK font and blows the size budget -> taste T4
 Demo strip asset: recorded real UI vs drawn | a drawn mock reads as fake -> auto-decided: recorded real UI (P5)
 Headline copy per language                  | translated EN copy reads as a translation -> write zh and en separately (auto, P1)
```

#### Outside voice, design `[subagent-only]`
Subagent findings: (1) critical, no section order or hero copy; (2) critical, OS choice, copy button, mobile, language mechanism unspecified; (3) high, terminal teaching and "did it work?" missing from the site; (4) high, no visual spec, DESIGN.md must name faces, colors, motif; (5) medium, WeChat QR rotation and the JS's responsibilities unspecified. It also proposed "extension first, terminal second" and an "ink-on-paper, monospace" motif.

Dispositions:
- D-1 Install order: **terminal first, extension second** (auto, P5). A store extension without mneva only shows an error; `mneva setup` registers the host and copies the unpacked folder Chrome users need. Disagrees with the subagent, logged.
- D-2 "Did it work?": the site describes success in three checks (script's last line says "mneva is installed", the popup says "Connected to mneva", a new chat on a listed site starts with the profile), each with a small real screenshot (auto, P1).
- D-3 Terminal teaching: an expandable "how to open PowerShell / Terminal" inside step 1, two screenshots per OS (auto, P1).
- D-4 JS responsibilities, one file under 5 KB: OS detection and tabs, copy with fallback, language default redirect from `/` (no cookie or storage), "didn't work?" expand, demo strip play-once with reduced-motion stop (auto, P5).
- D-5 Language mechanism: path-based `/zh/` and `/en/`, `/` redirects by `navigator.language` with a no-JS link pair (auto, P5; also in Pass 6).
- D-6 Motif: rejected the "ink-on-paper, monospace" suggestion, which is the broadsheet look on the slop calibration list; the motif is decided in `/design-consultation` from the real asset (the demo strip of a real chat) (auto, P5).
- D-7 DESIGN.md minimum before any `site/` code: display face (self-hosted, mainland-safe), body stack, background and accent as tokens, one motif, motion rule, light/dark from use scene (auto, P1).
- D-8 Feedback contact: taste T3 (personal WeChat QR vs a permanent WeCom group code).

```
DESIGN LITMUS SCORECARD [subagent-only]:
  Check                                  Primary  Subagent  Consensus
  1. Brand unmistakable in first screen  YES*     NO        CONFIRMED gap, fixed by Pass 1
  2. One strong visual anchor            YES*     NO        CONFIRMED gap, fixed (demo strip)
  3. Scannable by headlines              YES*     n/a       N/A
  4. One job per section                 YES*     NO        CONFIRMED gap, fixed by section order
  5. Cards necessary                     NO       n/a       N/A
  6. Motion improves hierarchy           YES*     n/a       N/A
  7. Premium without shadows             UNKNOWN  UNKNOWN   CONFIRMED open until DESIGN.md
  * after this review's fixes
```

#### Design completion summary
Passes: IA 8, states 8, journey 7, slop 7 (capped until DESIGN.md), system 6 (DESIGN.md pending), responsive/a11y 8, unresolved 3 items (1 taste T4, 2 auto-decided). Overall 3/10 -> 7/10. Post-implementation: run `/design-review` on the live site.

### Phase 3, eng review

#### Step 0, scope challenge (read against the code)
Estimated changed files: about 26 (extension 7 incl. two `_locales` files, `native_host.py`, two install scripts, two workflows, privacy and listing, two READMEs, CHANGELOG, `__init__.py`, about 4 test files, `site/` about 8). Above the 15-file line, but /autoplan never reduces scope (P2), so the fix is delivery shape: three PRs, see "Worktree parallelization". New components: none on the Python side; `site/` is new and static.

| Sub-problem | Existing code reused | New code |
|---|---|---|
| Store IDs in allowed_origins | `native_host.extension_ids()`, registration writers for Chrome/Edge/Chromium, `test_native_host_register.py` | two string constants |
| Store package | `store/build.py`, `test_store_build.py` | none |
| Store builds skip self-reload | `background.js:34` `manifest.update_url` guard | none |
| Mirror choice | `install.sh` `reachable "$candidate/mneva/"` loop (line ~113), same in `install.ps1` | version-aware check: the simple index page must list a file for `MNEVA_MIN_VERSION` or newer |
| Install CI | `install-scripts.yml` `install` matrix (3 OS x default/cn, run twice) | post-deploy job against mneva.org + daily schedule |
| Site list | manifest, `content.js` SITES, `popup.js` SITES | consistency test (CEO-8) |

#### Section 1, architecture
Diagram: see CEO Section 1 (same components; not repeated). Eng-level points:
- E-ARCH-1 Two extension channels. Unpacked (dev key ID `bkffkclmkcjonpablhoeoaejmkkdbchh`) self-reloads after `mneva upgrade`; store builds never do (`update_url` guard) and update on the store's schedule. Adapter fixes therefore reach store users only after review. Accepted for the beta; selectors-as-data deferred (E10).
- E-ARCH-2 Host-extension version skew: a store extension can be newer or older than the local host. `ping` already returns `supports`; the new popup messages must key off `supports`, not version strings.
- E-ARCH-3 Second origin for scripts: `install/` stays the only source; `site/` build copies at deploy time, never committed twice (P4).

#### Section 2, code quality
- Six copies of the site list (CEO-8 test).
- `MNEVA_MIN_VERSION` appears in two scripts: one test asserts both scripts carry the same value and that it is not above `mneva.__version__`.
- Popup error text: one message table in `_locales/*/messages.json`, no strings duplicated in JS.
- No new abstraction: the adapters keep the current `SITES` object shape (`composer`, `isNewChat`).

#### Section 3, test review
```
NEW ITEM                                   | TEST TYPE          | EXISTS? | ADD
store IDs in allowed_origins (3 browsers)  | unit               | partial | extend test_native_host_register: ids[1:] == STORE_EXTENSION_IDS, every manifest lists all
manifest/content/popup site sets equal     | unit               | no      | test_extension_sites.py (CEO-8)
README and site carry the same commands    | unit               | no      | test_site_commands.py (CEO-9), skips if site/ absent
MNEVA_MIN_VERSION consistent, <= version   | unit               | no      | test_install_scripts.py
version-aware mirror choice                | integration (CI)   | no      | install job with a local index that lacks the version (fake index dir served by python -m http.server)
deepseek/kimi/doubao adapters              | e2e opt-in         | partial | fixtures per site in test_extension_e2e (MNEVA_E2E_EXTENSION=1): new-chat URL inserts once, existing-chat URL does not
popup: host missing / forbidden / ok       | e2e opt-in         | no      | run with no host registered, then with a host whose origins lack the test ID
per-site last-insert status                | e2e opt-in         | no      | fixture with renamed composer -> "not found" status
zh_CN locale                               | unit               | no      | messages.json keys identical across en and zh_CN
served scripts byte-identical              | CI post-deploy     | no      | curl mneva.org/install.{sh,ps1}, assert 200, text/plain, sha256 == repo
site pages                                 | /qa                | no      | test plan artifact above
mainland adapters + reach                  | manual             | no      | criterion 9 and Phase 1b, recorded in the progress log
```
2am Friday test: the daily sha256 check against mneva.org, because a swapped script hurts every new installer and nobody would notice otherwise. Hostile QA: a page whose composer has text already, plus both extension copies enabled. Chaos: Tsinghua index down and Tencent missing the version at the same time; the script must reach PyPI. Flaky risk: e2e against live AI sites is not attempted (login walls, region); fixtures only. Test plan artifact: kept locally in the gstack project folder (not in the repo).

#### Section 4, performance
No database or hot path changes. Native host: unchanged per request (a few dozen bytes in, brief out, `_MAX_BRIEF_CHARS` 20 000). Install: one extra index fetch per mirror for the version check (a few KB). Site: first load budget 200 KB, measured in `/qa`. Cold start of the host (~10 s first insert on Windows, progress log 10/16) is unchanged; noted on the site.

#### Outside voice, eng `[subagent-only]` (all 8 findings checked against the code)
| # | Finding | Evidence | Severity | Disposition |
|---|---|---|---|---|
| ENG-1 | Re-running the one-liner never upgrades: `uv tool install` is a no-op for an installed tool, so a 0.7.x user stays on 0.7.x and the store extension cannot connect | `install.ps1:114`, `install.sh:136` | critical | ACCEPTED (P1): install `mneva>=$MNEVA_MIN_VERSION` with `--upgrade`; setup still runs after; CI case "0.7.1 installed, run script, end on >=0.8.0" |
| ENG-2 | Store ID chicken-and-egg: IDs exist only after submission, but 0.8.0 must contain them | `native_host.py:39`, `extension_ids()` | critical | ACCEPTED (P5): sequence is (a) build the zip with `store/build.py` from the adapter PR, (b) upload to Edge and Chrome to get IDs, (c) add both to `STORE_EXTENSION_IDS`, release 0.8.0, (d) announce only after the listing is live and the mirrors carry 0.8.0. The extension zip does not depend on the IDs, so no rebuild is needed |
| ENG-3 | One catch-all error in `askHost` | `background.js:11-18` | high | Same as CEO-4; map "not found" vs "forbidden" and use `ping.supports` |
| ENG-4 | Site lists hand-synced, silent exit on a missing hostname | `content.js:34-35` | high | Same as CEO-8 |
| ENG-5 | `.gitattributes` forces LF for `*.sh` only, so `install.ps1` hashes differ on a CRLF checkout | `.gitattributes` | high | ACCEPTED (P1): add `*.ps1 text eol=lf`; the sha256 job hashes the committed blob (`git show HEAD:install/install.ps1`) |
| ENG-6 | `install_extension()` copies only top-level files; store icons in a subfolder would be missing from the unpacked copy | `native_host.py:230-233` | medium | ACCEPTED (P5): make the copy and leftover cleanup recursive, with a test |
| ENG-7 | `release.yml` never builds the store zip or checks manifest version | `release.yml` | medium | ACCEPTED (P2): release job builds the zip, uploads it as a release asset, asserts the manifest version is set |
| ENG-8 | No test that store IDs are well-formed and land in every manifest | `test_native_host_register.py:39` | medium | ACCEPTED: monkeypatch `STORE_EXTENSION_IDS`, assert `^[a-p]{32}$` and presence in Chrome, Edge, Chromium manifests |

```
ENG DUAL VOICES — CONSENSUS TABLE [subagent-only]:
  Dimension                        Primary          Subagent          Consensus
  1. Architecture sound?           yes, 2 channels  ID ordering gap   CONFIRMED gap -> ENG-2
  2. Test coverage sufficient?     gaps listed      gaps (ENG-8)      CONFIRMED
  3. Performance risks addressed?  none material    not raised        N/A
  4. Security threats covered?     CEO-2 hardening  not raised        N/A
  5. Error paths handled?          CEO-4, CEO-3     ENG-1, ENG-3      CONFIRMED (subagent found ENG-1, primary missed it)
  6. Deployment risk manageable?   order in CEO S9  ENG-2, ENG-7      CONFIRMED
```

#### Failure modes (eng)
| Codepath | Failure | Test? | Handled? | Silent? | Critical gap |
|---|---|---|---|---|---|
| install script on 0.7.x | stays on 0.7.x | CI case (new) | after ENG-1 | yes today | yes until ENG-1 |
| mirror lacks version | installs old | CI fake index (new) | after CEO-3 | yes today | yes until CEO-3 |
| store ID typo | store extension never connects | ENG-8 | after ENG-8 | yes | yes until ENG-8 |
| served script differs | wrong code runs | post-deploy + daily sha256 | after CEO-2/ENG-5 | yes today | no after |
| adapter selector gone | no insert | e2e fixture | popup status (CEO-5) | no after | no |
| unpacked icons missing | broken icon | ENG-6 test | after ENG-6 | yes | no |

#### Worktree parallelization
| PR | Content | Depends on |
|---|---|---|
| A, extension and host | adapters (CEO-8 test), zh_CN locale, popup errors and status, onInstalled start page, recursive copy, store IDs (after upload), release zip job | founder uploads to Edge/Chrome between the adapter commit and the ID commit |
| B, install path | `MNEVA_MIN_VERSION` + `--upgrade`, automatic mirror fallback (DX-3), version-aware mirror check, `.gitattributes`, post-deploy and daily CI, script end lines and error texts (DX-2, DX-6), `setup.py` next steps, `mneva profile` (T5), `mneva uninstall` (T6), README commands | Phase 1b placeholder live |
| C, site | `site/DESIGN.md` (consultation), pages, `_headers`, `404.html`, copy step for scripts, Cloudflare config | B for the commands; A for screenshots |
A and C can run in parallel worktrees; B before C's final copy. 0.8.0 ships A + B.

#### NOT in scope (eng)
Selectors as data (E10), live-site e2e (login walls), a mainland CI runner (manual check instead).

#### Eng completion summary
Scope challenge: about 26 files, split into three PRs. Architecture: two extension channels and a second origin, both accepted with mitigations. Tests: 9 new automated checks plus `/qa` and two manual mainland checks; test plan artifact written. Performance: no material risk. Critical gaps open until built: ENG-1, ENG-2 sequence, CEO-3, ENG-8.

### Phase 3.5, DX review (mode: DX POLISH)

Product type: CLI-installed local tool plus browser extension; two personas. Persona A (launch week 1): office worker in mainland China, Windows, Edge, uses Doubao/DeepSeek/Kimi, has never opened PowerShell. Persona B (week 2, HN): developer on macOS with Claude Code.

#### Developer journey (persona A, today vs after this plan)
| Stage | Today | After plan |
|---|---|---|
| 1 Discover | Xiaohongshu post links GitHub | links mneva.org/zh/ |
| 2 Understand | README, English-first dev material below | zh hero + demo strip |
| 3 Trust | GitHub repo | "your files" section, sha256, source link |
| 4 Install CLI | must know to set `MNEVA_MIRROR=cn` | one command, script falls back to mirrors by itself (DX-3) |
| 5 Read result | setup's developer-first next steps scroll away | three final lines from the script (DX-2) |
| 6 Extension | Developer mode + Load unpacked | Edge store button |
| 7 Write profile | `mneva capture --scope profile --lifespan permanent "..."` per section in PowerShell | `mneva profile` opens the template, imports on save (DX-1, taste T5) |
| 8 First payoff | new chat on a site that may be blocked | new Doubao/DeepSeek/Kimi chat |
| 9 Leave or stay | no uninstall | `mneva uninstall` (DX-4, taste T6) |

#### Empathy narrative (persona A)
"I saw the post on Xiaohongshu at lunch and saved it. At my desk I opened mneva.org in Edge. It showed a Doubao chat that already knew my job, which is what I wanted. Step one said to open PowerShell; the little screenshot helped. I pasted the line and it printed numbered steps for about a minute. It ended with three lines; the first one said `mneva profile`, so I typed it and Notepad opened with headings in Chinese. I filled in my job and how I like answers, saved, closed. Then I clicked the Edge button, installed the extension, and opened a new Doubao chat. My profile was in the box. If step seven had asked me to type quotes and flags in PowerShell, I would have stopped there."

#### TTHW
Persona A: today 25 to 45 minutes with likely drop-off at step 7 (subagent estimate, consistent with the step count); target under 10 minutes. Persona B: today 8 to 12 minutes; target under 5.

#### Outside voice, DX `[subagent-only]` (checked against the code)
| # | Finding | Evidence | Severity | Disposition |
|---|---|---|---|---|
| DX-1 | Biggest drop-off is writing the profile with `capture` flags in PowerShell, not the extension | `cli.py` `capture`: `--scope` required, `--lifespan` default transient | critical | TASTE T5: add `mneva profile` (open the template in the default editor, import sections on save); recommend include |
| DX-2 | setup's next steps are developer-first, still say Developer mode, scroll away | `setup.py:191` | high | ACCEPTED (P1): add `setup.py` to the module table; next steps lead with the profile and the store link; scripts end with three lines (profile command, store link, "open a new chat on Doubao/ChatGPT") |
| DX-3 | Mainland users must set `MNEVA_MIRROR=cn` by hand | `install.ps1:5,20` | high | ACCEPTED (P1, zero-config memory): default mode probes PyPI and astral with a short timeout and falls back to the mirrors by itself; `MNEVA_MIRROR` stays as an override; one command for everyone |
| DX-4 | No uninstall path | no `uninstall` in `src/mneva` | high | TASTE T6: `mneva uninstall` removes MCP entries, host registration, the extension copy, PATH entry; keeps `~/.mneva/store` unless `--purge`; recommend include |
| DX-5 | Upgrade with both extension copies; criterion 9 tests fresh installs only | — | high | ACCEPTED: `mneva upgrade` prints "remove the unpacked copy" when a store ID is registered; acceptance criterion 11 added |
| DX-6 | Errors lack cause or fix ("Installing uv failed (exit code N)", "setup reported a problem above") | install scripts | medium | ACCEPTED (P1): problem + likely cause + exact next command for each script failure |
| DX-7 | "some agents could not be registered" may fire without Claude Code | `setup.py:120` prints "not found on PATH, skipped" | medium | NOT A BUG: a missing client is skipped, not failed |
| DX-8 | `capture --scope profile` prints only an id | `cli.py` capture | medium | ACCEPTED: print "Saved to your profile. Check it: mneva brief" |
| DX-9 | Managed laptops may block `irm | iex` | — | medium | ACCEPTED: "didn't work?" offers download-and-run of the same file |
| DX-10 | Mirror choice cannot be changed later | — | medium | ACCEPTED: document `UV_DEFAULT_INDEX` in the FAQ |
| DX-11 | README mainland link points at GitHub | README | medium | Covered by Solution 5 (README links mneva.org) |

```
DX DUAL VOICES — CONSENSUS TABLE [subagent-only]:
  Dimension                         Primary              Subagent               Consensus
  1. Getting started < 5 min?       no (A), close (B)    no, 25-45 min (A)      CONFIRMED
  2. API/CLI naming guessable?      capture ok for devs  flags hostile for A    CONFIRMED -> T5
  3. Error messages actionable?     popup gap (CEO-4)    scripts + popup        CONFIRMED
  4. Docs findable & complete?      site plan            no "check it worked"   CONFIRMED (D-2 covers)
  5. Upgrade path safe?             ENG-1                double copy, mirror    CONFIRMED
  6. Dev environment friction-free? mirror by hand       mirror by hand         CONFIRMED -> DX-3
```

#### DX scorecard
| Dimension | Now | After plan |
|---|---|---|
| Getting started | 3 | 7 (8 with T5) |
| CLI/API design | 5 | 7 |
| Errors and debugging | 3 | 7 |
| Docs and learning | 4 | 7 |
| Upgrade and migration | 3 | 7 |
| Environment and tooling | 4 | 8 |
| Community and ecosystem | 2 | 5 (WeChat, Issues, store page) |
| Measurement and feedback | 2 | 5 (weekly check, popup status) |
| Overall | 3.3 | 6.6 |

#### DX implementation checklist
- [ ] One install command for everyone, mirrors chosen by the script (DX-3)
- [ ] `--upgrade` and `MNEVA_MIN_VERSION` (ENG-1, CEO-3)
- [ ] Script ends with three next-step lines; setup next steps rewritten (DX-2)
- [ ] Every script failure: problem + cause + command (DX-6)
- [ ] Popup: not installed / too old / connected / per-site status, en + zh_CN (CEO-4, CEO-5, E2)
- [ ] `mneva profile` (T5) and `mneva uninstall` (T6) if approved
- [ ] capture success line (DX-8)
- [ ] FAQ: phone, browsers, uninstall, company PC, mirror switch (DX-9, DX-10)

## Cross-phase themes
- **Mainland reality**: CEO (P1 premise, sites), design (system CJK fonts, phone visitors), eng (mirror version check), DX (mirror by hand). High confidence.
- **Upgrade from 0.7.x**: CEO (mirror lag), eng (ENG-1 no-op install, ENG-2 IDs), DX (double extension copy). High confidence.
- **Silent failure**: CEO (adapter breakage), eng (store ID typo), DX (errors without a fix). Addressed by CEO-5, ENG-8, DX-6.

## Deferred (recorded in `.claude/feature_list.json` as p2 items; this repo keeps its backlog there, not in TODOS.md)
- E9 Tongyi and Yuanbao adapters, after week-1 requests
- E10 selectors as data from the native host, so adapter fixes skip store review
- HN-first ordering (only if T2 is overridden)

<!-- AUTONOMOUS DECISION LOG -->
## Decision Audit Trail

| # | Phase | Decision | Classification | Principle | Rationale | Rejected |
|---|---|---|---|---|---|---|
| 1 | CEO | Mode SELECTIVE EXPANSION | Mechanical | autoplan rule | fixed by /autoplan | other modes |
| 2 | CEO | Approach B (spec + mainland sites) | Taste -> founder chose via D1 | P1 | week-1 audience | A, C |
| 3 | CEO | E2 Chinese extension UI | Mechanical | P1, P2 | Chinese audience, 4 files | defer |
| 4 | CEO | E3/CEO-4 popup error mapping + start page | Mechanical | P1 | store-first users | generic message |
| 5 | CEO | E4/CEO-5 per-site status in popup | Mechanical | P1 | only local breakage signal | none |
| 6 | CEO | E5/CEO-1..3 script hardening | Mechanical | P2 | supply chain, mirror lag | none |
| 7 | CEO | E6/CEO-7 mobile flow | Mechanical | P1 | phone traffic | none |
| 8 | CEO | E7/CEO-8,9 consistency tests | Mechanical | P4 | six copies | none |
| 9 | CEO | E8/CEO-6 competitive check before posts | Mechanical | P1 | claims must hold | skip |
| 10 | CEO | E9, E10 deferred | Mechanical | P3 | outside launch path | include |
| 11 | Design | D-1 terminal first, extension second | Mechanical | P5 | store extension needs host | extension first (subagent) |
| 12 | Design | D-2..D-5, D-7 states, teaching, JS list, paths, DESIGN.md minimum | Mechanical | P1, P5 | implementer ambiguity | none |
| 13 | Design | D-6 reject ink-on-paper motif | Mechanical | P5 | slop calibration look | subagent motif |
| 14 | Design | Demo strip from recorded real UI | Mechanical, superseded | P5 | superseded on 2026-11-28 by the founder-approved design: a typeable demo chat rendered as live text (site/DESIGN.md, components: demo chat) | illustration |
| 15 | Eng | Split into PRs A, B, C | Mechanical | P3 | 26 files, never reduce | one PR |
| 16 | Eng | ENG-1 `--upgrade` + min version | Mechanical | P1 | 0.7.x users stuck | none |
| 17 | Eng | ENG-2 upload-then-release sequence | Mechanical | P5 | IDs only after upload | rebuild after IDs |
| 18 | Eng | ENG-5..8 gitattributes, recursive copy, release zip, ID test | Mechanical | P1, P2 | verified in code | none |
| 19 | DX | DX-2, DX-3, DX-5, DX-6, DX-8..10 | Mechanical | P1 | zero-config, actionable errors | none |
| 20 | DX | DX-7 not a bug | Mechanical | evidence | `setup.py:120` skips | fix |
| 21 | DX | T5 `mneva profile` recommend include | Taste | P1 | biggest drop-off | defer |
| 22 | DX | T6 `mneva uninstall` recommend include | Taste | P1 | trust for strangers | defer |
| 23 | CEO | T1 Edge review: wait, fallback after 3 weeks | Taste | P6 | decision 5 vs stall | open now |
| 24 | CEO | T2 keep Chinese channels first | Taste | user decision 10 | D1 fixes sites | HN first |
| 25 | Design | T3 permanent WeCom group code vs personal QR | Taste | P5 | group QR expiry, privacy | personal QR |
| 26 | Design | T4 Chinese display: subset headline font | Taste | P1 | budget vs "high-end" | system only |

## Added acceptance criteria from this review
11. Upgrade case: a machine with 0.7.1 and the unpacked extension runs the one-liner, ends on >=0.8.0, adds the store extension, removes the unpacked copy as told, and a new chat gets the profile once.
12. Re-running the one-liner on 0.7.x upgrades to >=0.8.0 (CI).
13. A mirror without the minimum version is skipped (CI with a fake index).
14. Served `install.ps1` and `install.sh` match the committed blobs by sha256, checked after each deploy and daily.
15. Store IDs: well-formed and present in every browser's host manifest (pytest).
16. `mneva profile` (T5): on a machine with no profile, opens the template in the default editor; after save, `mneva brief` shows each filled section and empty sections are not imported (pytest with a fake editor).
17. `mneva uninstall` (T6): after it runs, no mneva entry remains in Claude Code, Codex and Claude desktop config, the host registration is gone for all three browsers, `~/.mneva/extension` is removed, `~/.mneva/store` is kept; with `--purge` the store is removed after a typed confirmation (pytest with a fake home and fake registry).
18. The store build opens its bundled start page, never a web page, when the host is missing; the extension makes no network request (e2e asserts no request leaves the browser during install and first popup).

## GSTACK REVIEW REPORT

| Review | Runs | Status | Findings |
|---|---|---|---|
| CEO (plan-ceo-review via autoplan) | 1 | issues_open (taste T1, T2) | 7 premises, 1 fixed at gate D1; E1-E8 accepted, E9-E10 deferred |
| Design (plan-design-review via autoplan) | 1 | issues_open (taste T3, T4) | 3/10 -> 7/10; DESIGN.md pending consultation |
| Eng (plan-eng-review via autoplan) | 1 | clean after fixes | 8 subagent findings verified and accepted; test plan written |
| DX (plan-devex-review via autoplan) | 1 | issues_open (taste T5, T6) | 3.3 -> 6.6; TTHW A 25-45 min -> <10 min target |
| Outside voices | 4 | subagent-only | Codex unavailable (auth probe failed) |

Founder gate D2 (2026-11-28): A, approve as-is; T1 to T6 settled as recommended (T1 3-week fallback, T2 Chinese channels first, T3 WeCom permanent group code, T4 subset headline font with system body fonts, T5 `mneva profile`, T6 `mneva uninstall`).

VERDICT: GO, conditional. No CEO finding says the beta should not happen now. Every blocking eng and DX finding has a fix written into this spec. Launch stays gated on criteria 2 (mainland reach), 8 (mirrors), 9 (mainland adapters).

Founder D9 (2026-11-28): launch to all channels in week 1; T2 is superseded.

**UNRESOLVED DECISIONS:**
- Mainland tester not yet named (owner action, blocks Phase 1b and criteria 5 and 9, not the build)
