// Copyright 2026 Simon Ostendorf
// SPDX-License-Identifier: Apache-2.0

import {
  defaultInstallMethod,
  installStorageKey,
  isInstallMethod,
  type InstallMethod,
} from '../../shared/install'

// The chosen way to install, shared by every part of the page. The prerendered page shows the
// default. In the browser the stored choice replaces it after the page is mounted, and a change
// is stored. A browser without storage keeps the choice for the visit only.
export function useInstallMethod() {
  const method = useState<InstallMethod>('install-method', () => defaultInstallMethod)

  onMounted(() => {
    try {
      const stored = localStorage.getItem(installStorageKey)
      if (isInstallMethod(stored)) method.value = stored
    } catch {
      // Storage is blocked: the default stays.
    }
  })

  function choose(value: unknown) {
    if (!isInstallMethod(value)) return
    method.value = value
    try {
      localStorage.setItem(installStorageKey, value)
    } catch {
      // Storage is blocked: the choice holds until the page is closed.
    }
  }

  return { method, choose }
}
