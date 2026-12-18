# BOUNverse deployment · Step 22D

**Live since 18 December 2026.** [Public campus](https://bounverse.github.io/) · [Site repository](https://github.com/bounverse/bounverse.github.io) · [Verified deployment](qa_review/iteration_22c/LIVE.md). HTTPS is enabled. Check the Actions release variable for current gate status. The separate development repository remains unchanged remotely. The initial setup instructions below are retained for historical reference. Skip creation steps for the active site.

Read the [readiness report and release gates](qa_review/iteration_22c/QA_REPORT.md) before publishing. Public source publication also needs approval. Never upload the project root, the regular frontend/dist build, frontend/public or the QA tree.

## Current Production distribution

Use the [Step 22D inventory and validation procedure](qa_review/iteration_22d/AUDIT.md). The separate distribution checkout is [bounverse.github.io](qa_review/iteration_22c/bounverse.github.io). The old 22C copies contain only the Architectural preview. The Production release digest is `4c88934257921edab3113fa31d561720606d4becba50fd97fe95060317c06ec2`. Recalculate it for every change, including changes to attribution. Compare the hosted root and original local build with the same settings before signing off.

## Target choice

Use a new organization named `bounverse` with a separate public repository named `bounverse.github.io` and default branch `main`. GitHub maps this exact pair to https://bounverse.github.io/ under its [organization site rules](https://docs.github.com/en/pages/getting-started-with-github-pages/what-is-github-pages). No domain purchase or CNAME is needed. The existing project stays at its current origin.

The owner created the organization. The unused fallback is the existing repository's project site https://erdemyilmz.github.io/BOUNverse/ and its current default branch `codex/initial-import`. The workflow derives the correct base from the repository name. It rejects every other host repository.

## Local verification

Use Node 24 and the committed lockfile. From the repository root in PowerShell, use a clean checkout of the reviewed inputs for dependency installation. The isolated source directory has its own frontend. Run the full development tests in the main workspace, where their fixture dependencies exist.

```powershell
npm test --prefix frontend
Set-Location frontend
npm ci
node_modules/.bin/tsx.cmd --test src/site.test.ts src/scene-transition.test.ts src/strait22.test.ts
node_modules/.bin/playwright.cmd install chromium
$env:VITE_ASSET_BASE = ''
$env:PAGES_BASE = '/'
npm run build:pages
node deploy/smoke.mjs local-root site-root normal
$env:PAGES_BASE = '/BOUNverse/'
npm run build:pages
node deploy/smoke.mjs local-project site-project slow
node deploy/smoke.mjs local-missing site-project missing
node deploy/smoke.mjs local-unsupported site-project unsupported
```

The optional environment variable BOUNVERSE_CHROMIUM selects an installed Playwright Chromium executable. The static server works without Vite. Run `node deploy/static.mjs site-root / 8080` or `node deploy/static.mjs site-project /BOUNverse/ 8080` in frontend. Open http://127.0.0.1:8080/ or http://127.0.0.1:8080/BOUNverse/ respectively. Production browsers need HTTPS for secure-context features. File URLs are unsuitable.

## Source and asset approval

1. Inspect [review.json](frontend/deploy/review.json), [attribution](frontend/pages-input/campus/ATTRIBUTION.txt) and the [delta](qa_review/iteration_22d/delta.json) against the previous public build.
2. The Production release uses 793 individually hashed inputs. The stage includes no public folder from the development checkout. Keep the deployment repository separate.
3. In an isolated development checkout run `node frontend/deploy/curate.mjs` followed by `node frontend/deploy/production.mjs`. The first step alone omits Production. Both rewrite the review list. Keep them outside CI and review the binary and licence changes.
4. Independently review the original public repository. At audit time the local remote-tracking tree included 27 SPZ paths. Excluding these from Pages has no effect on earlier commits or other publication channels. Do not push unreviewed changes, rewrite history, transfer the repository or change its visibility as part of Pages setup.

The historical Step 22C local root digest was `066ff1bced0735b71e87743c8cad6327846b635fe48eca1598b872d20d192a8b`. The fallback digest is `475f8ad0b205f155596b7c8ada0a6ba45c27090a204b764b613f82adba3e9202`. These are comparison values only. They do not authorize publication.

## Activation procedure after explicit approval only

1. Confirm organization availability while signed into the intended GitHub account. Select the free organization plan if available. Create only the approved empty organization site repository. Keep Pages disabled through source review. Use the prepared clean source directory as the repository root. Check the 416 files against its adjacent SHA-256 manifest before the first push. The commands below apply only to a new, empty organization site repository and a fresh, unchanged export. Do not run them in the development workspace root.

```powershell
Set-Location qa_review/iteration_22c/organization-review
$manifest = Get-Content ../organization-review-sha256.json -Raw | ConvertFrom-Json -AsHashtable
foreach ($file in $manifest.Keys) {
  if ((Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash -ne $manifest[$file]) { throw "Changed file $file" }
}
git init -b main
git remote add origin https://github.com/bounverse/bounverse.github.io.git
foreach ($file in $manifest.Keys) { git add -- $file }
git diff --cached --stat
# After reviewing the staged paths and authorizing public source disclosure
git commit -m "Prepare reviewed BOUNverse Pages prototype"
git push -u origin main
```

2. For the fallback, skip organization creation and the commands above. Use a separate clean clone of erdemyilmz/BOUNverse, branch from its current default branch and apply the reviewed runtime, schema, configuration, workflow and pages-input paths as a reviewed PR. Check for concurrent changes and preserve them. Do not copy .git, the original public folder or other working tree changes. Confirm the historical repository rights review before using it. Merge only after approval. The existing default branch need not change.
3. Under Actions, inspect the automatic **BOUNverse Pages** verification on the default branch. A manual run with an empty digest also only verifies. It does a sparse checkout, lockfile installation, targeted tests, typecheck, allowlisted build, Chromium static test and staging. Check the audit digest in the run summary. Resolve all differences from the approved content before proceeding. GitHub-hosted Linux builds may differ from the local Windows bundle. Treat a new digest as a new candidate.
4. After approval, choose **Settings → Pages → Source → GitHub Actions**. Protect the **github-pages** environment with the default branch and required reviewers where available. Restrict repository variable and workflow editing to trusted maintainers. Set repository variable **PAGES_RELEASE_ENABLED** to **true** only for the authorized release. Leave **VITE_ASSET_BASE** absent for Pages-only hosting.
5. Dispatch **BOUNverse Pages** on the default branch with **release_sha256** equal to the approved CI digest. Only the manual event with the matching digest and enable flag can stage the Pages upload and request deployment. Approve the environment request if configured. Remove the enable variable immediately afterward. Ordinary pushes and PRs cannot deploy.
6. Verify the returned HTTPS URL from a clean browser profile, check credits, asset failures, walking, daylight/evening and quality changes. Keep the successful revision and audit digest. For rollback use a reviewed revert PR restoring the previous input set and workflow, then verify and approve its digest. To take the site offline use the Pages unpublish control only with approval. Clearing the release flag stops future deployments but does not remove a live site.

## Optional CDN later

The app bundle uses Vite's site base. Map, texture, vegetation and audio requests resolve under `content/<inventory hash>/` on that origin by default. The release currently uses content version `d260c55b9348575a3423`. Changing any reviewed bytes changes the prefix. GitHub Pages controls its own cache lifetimes and MIME defaults. Keep the HTML and JS on Pages. Fetch binary files as bytes when the host supplies a generic MIME type. WASM is embedded and the public candidate contains no external KTX2 or SPZ payloads.

For future **approved** large assets use an existing HTTPS CDN origin or R2 with a public read endpoint, without private credentials in JavaScript. Stage locally with `node deploy/stage.mjs site-root` after a root build in a fresh frontend workspace. The stage script writes `site-root.objects.json` with object keys, byte lengths, SHA-256, MIME and cache metadata. Upload the listed bytes from site-root to the **same keys** at the CDN root using a separate approved publisher. Preserve old prefixes while old HTML can be cached. Do not label a .gz control file or an SPZ data stream with HTTP Content-Encoding unless the HTTP representation was separately encoded. Set model/gltf-binary, image/ktx2, application/wasm and application/octet-stream for GLB, KTX2, WASM and SPZ respectively. Serve immutable content for one year. Avoid caching failures.

Use a [bucket CORS policy](https://developers.cloudflare.com/r2/buckets/cors/) like the following and allow public GET and HEAD without credentials. Include Timing-Allow-Origin on the serving endpoint if transfer accounting is needed.

```json
[{
  "AllowedOrigins": ["https://bounverse.github.io", "https://erdemyilmz.github.io"],
  "AllowedMethods": ["GET", "HEAD"],
  "AllowedHeaders": ["Range"],
  "ExposeHeaders": ["ETag", "Content-Length", "Content-Range"],
  "MaxAgeSeconds": 3600
}]
```

Verify public access and CORS from the intended origin before setting **VITE_ASSET_BASE** to the HTTPS base ending in a slash. The smoke server uses localhost, so CI against a restricted external CDN also needs an approved test origin or a local replica. An isolated local two-origin check used http://127.0.0.1:8190/ and `node deploy/smoke.mjs test-cdn site-project cdn`. No CDN-hosted files or service were provisioned. A remote base causes staging to omit the content subtree from Pages. Unset the variable, rebuild and approve a self-contained artifact to switch back.

