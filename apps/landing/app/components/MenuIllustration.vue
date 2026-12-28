<!-- Copyright 2026 Simon Ostendorf -->
<!-- SPDX-License-Identifier: Apache-2.0 -->
<script setup lang="ts">
import { product } from '../../shared/product'
import { AudioLines } from '@lucide/vue'
import { appText, demoRoutes, menuLevelLine, menuTitle } from '../../shared/interface'

// The open menu of the app, drawn in HTML and CSS from ShellMenu.swift: a strip of the menu bar with the
// status icon, then the menu. It is one picture for a screen reader. The inside is hidden from it, and it
// has no control. The texts are in shared/interface.ts.
const { t } = useI18n()
</script>

<template>
  <div role="img" :aria-label="t('illustration.menu.alt', { product })" class="select-none text-left">
    <div aria-hidden="true" class="overflow-hidden rounded-xl border bg-(--menu-bar) shadow-sm">
      <div class="flex h-7 items-center justify-end px-3 text-(--menu-secondary)">
        <AudioLines class="size-4" />
      </div>
      <div
        class="mx-2 mb-2 rounded-lg border border-(--menu-separator) bg-(--menu) py-1.5 text-[13px] leading-5 text-(--menu-foreground) shadow-lg"
      >
        <div class="menu-item">
          <span class="menu-check">&#10003;</span>
          <span>{{ appText.routing }}</span>
        </div>
        <div class="menu-divider" />
        <div v-for="route in demoRoutes" :key="route.name" class="menu-item">
          <span class="menu-check">&#10003;</span>
          <span class="truncate">{{ menuTitle(route) }}</span>
        </div>
        <div v-for="route in demoRoutes" :key="`level-${route.name}`" class="menu-item">
          <span class="menu-check" />
          <span class="truncate whitespace-pre">{{ menuLevelLine(route) }}</span>
        </div>
        <div class="menu-divider" />
        <div class="menu-item justify-between">
          <span class="flex gap-2"><span class="menu-check" />{{ appText.settings }}</span>
          <span class="text-(--menu-secondary)">{{ appText.settingsShortcut }}</span>
        </div>
        <div class="menu-item justify-between">
          <span class="flex gap-2"><span class="menu-check" />{{ appText.quit }}</span>
          <span class="text-(--menu-secondary)">{{ appText.quitShortcut }}</span>
        </div>
      </div>
    </div>
  </div>
</template>
