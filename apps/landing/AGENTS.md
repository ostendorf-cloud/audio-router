# apps/landing

The landing page of Audio Router: Nuxt 4, prerendered with `nuxt generate`, served by static-server from the
image `build/landing`. It follows `ostendorf-cloud/static-server` `apps/landing`.

## Layout

- `shared/` holds the pure parts: `settings.ts` (addresses), `install.ts` (install methods as data),
  `product.ts` (display name), `seo.ts` and `og.ts`.
- `app/` holds the page. Library components of `@ostendorf-cloud/ui`, Tailwind for layout only, no `<style>` block.
  Colors live in `app/assets/css/landing.css`. The contrast of each pair is noted there. The token blocks equal
  those of `apps/docs/app/assets/css/main.css`, a test compares them.
- `i18n/locales/` has `en-US` (source) and `de-DE` ("du"). Every visible text and `aria-label` is a key.
- `public/og/` holds the two link preview pictures. `scripts/og-image.ts` makes them. They need a font.

## Shared parts of the library

- Header, footer, start pages (`/`, `/imprint`, `/privacy` without a language), language storage and legal pages
  come from `ui`, see "Shared parts of a site" in its `docs/using-in-an-app.md`. No own menus and no language cookie.
- A link is a list from `useSiteLinks`, rendered with `v-for`, never `v-if`: the file server removes the element of
  an empty address, and `v-if` then breaks the hydration.

## Legal pages

- `app/pages/imprint.vue` and `privacy.vue` use the shared text. The operator comes from the running image.
- `app/legal/text.ts` says what the browser stores for the landing page and the docs. It is content, all rights
  reserved (`NOTICE`), has no license header and is the only text with "Sie". Check a key in a running build
  before you name it, and change both languages.

## Settings

- One place reads them: `shared/settings.ts`. `build/landing/build.env` holds placeholders for the build.
- static-server writes the values into the files at container start: `STATIC_SERVER_PUBLIC_URL` and the
  `STATIC_SERVER_VAR_*` of `build/landing/static-server.yaml` (docs, repository, imprint, privacy, the privacy
  blocks and the operator). An empty address removes its link.
- A build without settings takes `https://audio-router.de` and `https://docs.audio-router.de`.
- The shown version is `version` of `package.json`. release-me raises it with `version` and `appVersion` of the
  chart, and a test compares them.
- Deviation from the `seo` skill: the host is a run-time value, not a build-time one. Canonical, sitemap,
  `robots.txt` and `og:image` still hold it before the first request.

## Rules

- `check:landing-i18n` rejects the old product spelling in prose, mise, Task and source build instructions.
- Check product claims against the README and the English getting started pages in `docs/`. Keep verification
  notes there. On the landing page, show the installation requirements and omit unverified claims.
- The owner’s menu and Settings captures live in `public/screenshots/`. Use the same images in both themes,
  keep them at or below native size and give each localized alt text.
- Check scripts for the build and the image are in `scripts/` of the repository root.

## Commands

- `task dev:landing`, `task build:landing`, `task image:landing`.
- A published release pushes the image to `ghcr.io/ostendorf-cloud/audio-router-landing:<version>` through
  `.github/workflows/sites-release.yaml`. Not verified until the first release ran it.
- `task check:landing-build|i18n|lint|test|typecheck` run in `task check`. `check:landing-e2e` and
  `check:landing-image` are CI only. `LANDING_E2E_PORT` moves the ports of the browser tests.
