<!-- Copyright 2026 Simon Ostendorf -->
<!-- SPDX-License-Identifier: Apache-2.0 -->
<script setup lang="ts">
import { screenshotHeight, screenshotPath, screenshotWidth } from '../../shared/screenshot'

// The screenshot of the open menu, in a window. A light and a dark file: the one that matches the color
// mode shows. Both have a fixed size, so the page does not jump while they load. The owner captures
// the files, see shared/screenshot.ts.
const { t } = useI18n()
const base = useRuntimeConfig().app.baseURL.replace(/\/$/, '')
</script>

<template>
  <WindowFrame :title="t('screenshot.title')">
    <img
      :src="`${base}${screenshotPath('light')}`"
      :width="screenshotWidth"
      :height="screenshotHeight"
      :alt="t('screenshot.alt')"
      class="block h-auto w-full dark:hidden"
    />
    <img
      :src="`${base}${screenshotPath('dark')}`"
      :width="screenshotWidth"
      :height="screenshotHeight"
      :alt="t('screenshot.alt')"
      class="hidden h-auto w-full dark:block"
    />
  </WindowFrame>
</template>
