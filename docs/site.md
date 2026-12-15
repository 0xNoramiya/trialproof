# TrialProof preview

[Desktop](landing.webp) · [Mobile](mobile.png) · [Review](check-result.png) · [Graph path](graph-path.png)

From the repository root, run `make demo` and open [localhost on port 4173](http://127.0.0.1:4173/). Use `make demo PORT=4174` if that port is busy. The frontend uses plain HTML, CSS and browser JavaScript modules. Serve the directory over HTTP so the browser can load the modules and recordings.

## Exploring the evidence

- Select **Walkthrough** or one of the three illustration controls to step through a recorded comparison. Each estimate links to an original row in the trial snapshot.
- **Open demo** leads to the recorded checks. Search by trial ID, question or claim. Only an exact recorded match can open a result through claim lookup. Short questions help navigation. The review quotes the original benchmark statement.
- Open **Graph paths** to inspect stored SelfGraph relationships in HydraDB. Follow the source rows and expand the stored fields or identifiers. **Compare methods** separates retrieval from the rows used to justify an answer.
- **Benchmark** shows the 32-claim stratified development comparison separately from the two fixtures. Inspect cases where the graph helped or hurt. The paired interval includes zero. The benchmark forces an answer even when the product marks a claim **Needs review**.
- **Run locally** explains how to reproduce the verification pipeline. The hosted site runs no inference and sends no entered claims to a verifier. Recent history stores up to 20 recording IDs and timestamps in local browser storage.

Use only for research review with human sign-off. Do not enter patient information or use results to make treatment decisions. Source rows reflect the 2023 snapshot. Current registry entries may differ.

## Data and deployment

`make demo-data` reuses existing `site/data`. If absent, [the restore script](../scripts/demo_data.py) fetches the public development export from trialproof.vercel.app. It checks a pinned index digest (excluding the generation time) and a SHA-256 digest covering all recording and report files before installing anything. If the public export changes, the check fails. Rebuild from the original run artifacts or review the new export before updating the pins.

`make site` regenerates the data with the existing Python exporter using the runs named in [the Makefile](../Makefile). This requires those local artifacts. The generated JSON stays out of Git. The [benchmark records](../benchmark/results.md) describe the runs and their limitations.

Deploy the complete `site/` directory including its generated data, fonts, scripts and artwork. The existing `make deploy-site` target re-exports first and publishes to production through the Vercel CLI. A frontend preview does not require deploying. Hash routes work on a static host. [Vercel configuration](../site/vercel.json) keeps scripts, fonts and requests on the same origin.

## Browser checks

The optional test suite uses Node.js and Playwright with Chromium. From the repository root, with Node 22 and npm available, run

```sh
make demo-data
npm install --prefix .cache/ui-tests --no-save playwright@1.66.0
.cache/ui-tests/node_modules/.bin/playwright install chromium
NODE_PATH="$PWD/.cache/ui-tests/node_modules" node tests/site.cjs
```

The [suite](../tests/site.cjs) serves the default export in the browser context with the Vercel security headers. It exercises navigation, keyboard access, source links, claim matching, evidence notes, report filters and every exported review and graph path. Run `make test` separately for the Python suite.

## Artwork and typography

The [brand mark](../site/mark.svg) and interface symbols are SVG. Geist, Instrument Serif Italic and IBM Plex Mono are served locally. The [font directory](../site/fonts/) contains their licenses.

The cell is an artistic illustration. Its callouts navigate to a recorded check. The built-in image generation tool produced the source image, exported to [site/cell.webp](../site/cell.webp) and [site/cell-small.webp](../site/cell-small.webp) for desktop and mobile.

<details>
<summary>Original generation prompt</summary>

Use case: stylized-concept. Generate only the standalone illustration, square composition on PURE WHITE #ffffff paper, for a premium clinical science design publication. A single enormous roughly spherical, slightly irregular, translucent biological cell with a visible dense dark central nucleus offset slightly toward upper left and beautiful ruffled membrane, suspended in space. Iconic, elegant, visually arresting, minimalist fine art made of a million tiny crisp STIPPLED POINTS of ink, point-cloud microscopy. Restrained monochrome in viridian green teal ink, dramatic dark petrol-green shadows through vibrant malachite and delicate seafoam mint midtones on pure white. An ethereal intricate three-dimensional volume rendered entirely in micro-dot stippling and slightly larger discrete halftone particles, an intersection of modern computational generative point-cloud data art and vintage natural history scientific illustration. Intricately folded undulating filigree, gossamer bands over the surface like a diaphanous flowing veil, sparse areas of airy negative space inside, a dark inky teal nucleus visible through it, very tangible depth. Include scattered individual ink dots and sparse drifting particle dust just outside its edges, gracefully dispersing like a fine granular spray. No other cells. The cell is centered, fills 81 percent of square, floating free against absolutely flat PURE WHITE, margins all around. High contrast. No ground plane, no cast shadows. Not a virus, no spikes, no tentacles, no textbook cutaway, no gloss, no plastic, no lens flares, no photographic background, no paper texture. NO type, NO lettering, no lines or callouts, no graphic design elements, no framing.

</details>
