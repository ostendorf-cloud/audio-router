# apps/landing

The landing page of audio-router: Nuxt 4, prerendered with `nuxt generate`, served by static-server from the
image `build/landing`. It follows `ostendorf-cloud/skills` `apps/landing`. Imprint and privacy are the central
pages of the owner, set at run time.

## Layout

- `shared/` holds the pure parts: `settings.ts` (addresses), `install.ts` (install methods as data),
  `seo.ts`, `og.ts`, `root-page.ts`, `interface.ts` (the demo state and the app texts of the illustration).
- `app/` holds the page. Library components of `@ostendorf-cloud/ui`, Tailwind for layout only, no `<style>` block.
  Colors live in `app/assets/css/landing.css` and nowhere else. The contrast of each pair is noted there.
- `i18n/locales/` has `en-US` (source) and `de-DE` ("du"). Every visible text and `aria-label` is a key.
- `public/og/` holds the two link preview pictures. `scripts/og-image.ts` makes them. They need a font.

## Settings

- One place reads them: `shared/settings.ts`. `build/landing/build.env` holds placeholders for the build.
- static-server writes the values into the files at container start: `STATIC_SERVER_PUBLIC_URL`,
  `STATIC_SERVER_VAR_REPOSITORY_URL`, `_IMPRINT_URL` and `_PRIVACY_URL`. An empty legal URL removes its link.
- The documentation link is the README: the repository URL plus `#readme`. It has no variable of its own.
- Deviation from the `seo` skill: the host is a run-time value, not a build-time one. Canonical, sitemap,
  `robots.txt` and `og:image` still hold it before the first request.

## Rules

- The page says nothing the README and the English getting started pages in `docs/` do not.
  A "not verified" mark leaves the page in the same pull request
  as in the README. `tests/content.test.ts` checks the marks and the requirements.
- The menu and the settings window are an illustration in HTML and CSS (`MenuIllustration.vue`,
  `SettingsIllustration.vue`), drawn from the SwiftUI source. The texts and the demo state are in
  `shared/interface.ts`. `tests/content.test.ts` checks the texts against the Swift files. The alt text calls it
  an illustration. No image file of the interface.
- Deviation from the `i18n` skill: the app texts in the drawing are data of `shared/interface.ts`, not i18n keys,
  because the app is English only. Only the alt texts are keys.
- Check scripts for the build and the image are in `scripts/` of the repository root.

## Commands

- `task dev:landing`, `task build:landing`, `task image:landing`.
- A published release pushes the image to `ghcr.io/ostendorf-cloud/audio-router-landing:<version>` through
  `.github/workflows/landing-release.yaml`. Not verified until the first release ran it.
- `task check:landing-build|i18n|lint|test|typecheck` run in `task check`. `check:landing-e2e` and
  `check:landing-image` are CI only. `LANDING_E2E_PORT` moves the ports of the browser tests.
