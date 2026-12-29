# apps/docs

The docs site: a Nuxt app on the duxt layer. It reads the pages from `docs/` (English) and `docs/de/` (German) and
builds static files into `.output/public`. Rules for the pages: the skills `docs` and `duxt`.

- `build/docs` is its image on static-server, run by `task image:docs`. `build/docs/build.env` holds the placeholders
  of the build. `python scripts/site_build.py build docs` and the image read the same file.
  `site.ts` reads the origin from `DOCS_SITE_URL` and defaults to `https://docs.audio-router.de`.
- The site sets no cookie (`detectBrowserLanguage: false`). The privacy page of the landing page names what the theme
  stores in the browser. Check it in a running build when duxt changes.
- The token blocks of `app/assets/css/main.css` equal those of the landing page, a landing test compares them.
- The app is copied from `ostendorf-cloud/static-server` without its landing page and compare table.
- A page change in one language needs the same change in the other. `task check:docs-i18n` compares the file lists,
  the front matter, the headings, the code blocks and the internal links.
- Every page has `title`, `description` and `icon`, no `#` heading and links like `/guides/uninstall`.
- A claim marked "not verified" keeps its mark in both languages.
- The docs commands `brew`, `shasum`, `spctl` and `audio-router-proto` need a Mac and were copied from the old README,
  not run. The docs and check commands were run.
- Checks: `task check:docs-i18n`, `check:docs-lint`, `check:docs-links` (builds first), `check:docs-test` and
  `check:docs-typecheck`. `task build:docs` is the static export. `check:docs-image` is CI only.
- `app/plugins/language-switch.client.ts` reloads the page on a language switch so the navigation follows the
  language. It also removes the default prefix `/en-US`. When duxt handles both, remove the plugin and run
  `task check:docs-e2e` to confirm that the navigation stays in one language and the prefix disappears.
- `check:docs-e2e` runs in CI only. Set `DOCS_E2E_PORT` to move its two consecutive ports.
  Never run it alongside `check:docs-test` or `task check`. The robots test writes its own build into `.output`.
- Develop with `pnpm --filter @audio-router/docs exec nuxt dev`, it serves on `127.0.0.1:3100`.
- `docs/04.reference/4.prototype-findings.md` is a template the owner fills from a real Mac. Never fill it with guesses.
- `docs/05.operations/1.hardware-checklist.md` is what the owner runs on a real Mac before a release.
- The concept paper and the list of what is set outside this repository left the repository. Read them at commit
  `ad4c3f4`: `docs/concepts/audio-router.md` and `docs/infrastructure-dependencies.md`. The open items of the second
  are tracked outside the repository.
