// Copyright 2026 Simon Ostendorf
// SPDX-License-Identifier: Apache-2.0

import { docsLink, type Settings } from '../../shared/settings'

// The settings of the build: shared/settings.ts. They are written into every page. The file server
// writes the real addresses into the page when it starts, so the page a browser or a crawler gets
// is complete and the page the browser renders agrees with it.
export function useSiteSettings(): Settings {
  return useRuntimeConfig().public as unknown as Settings
}

// A link is null when its address is not set. The component then renders nothing: the file server
// leaves no element in the HTML for it either.
export function useSiteLinks() {
  const settings = useSiteSettings()
  return computed(() => {
    const repository = settings.repositoryUrl || null
    return {
      // The documentation is the README of the repository.
      docs: docsLink(settings),
      repository,
      license: repository ? `${repository}/blob/main/LICENSE` : null,
      // The legal pages have no default: no address, no link.
      imprint: settings.imprintUrl || null,
      privacy: settings.privacyUrl || null,
    }
  })
}
