<!-- Copyright 2026 Simon Ostendorf -->
<!-- SPDX-License-Identifier: Apache-2.0 -->
<script setup lang="ts">
import { product } from '../../shared/product'
import {
  appText,
  aboutVersion,
  barPercent,
  demoRoutes,
  peakText,
  routeDetail,
  settingsWindowTitle,
} from '../../shared/interface'

// The settings window of the app, drawn in HTML and CSS from ShellSettings.swift: a grouped form with the
// sections Routes, Levels, Startup and About. It is one picture for a screen reader. The inside is
// hidden from it, and it has no control: a button is a span. The texts are in shared/interface.ts.
const { t } = useI18n()
</script>

<template>
  <div role="img" :aria-label="t('illustration.settings.alt', { product })" class="select-none text-left">
    <WindowFrame :title="settingsWindowTitle" aria-hidden="true">
      <div class="flex flex-col gap-4 bg-(--menu-bar) p-4 text-[13px] leading-5 text-(--menu-foreground)">
        <section>
          <h4 class="form-title">{{ appText.routes }}</h4>
          <div class="form-card">
            <div v-for="route in demoRoutes" :key="route.name" class="form-row gap-3">
              <div class="min-w-0 flex-1">
                <div>{{ route.name }}</div>
                <div class="text-xs break-words text-(--menu-secondary)">{{ routeDetail(route) }}</div>
              </div>
              <span class="push-button">{{ appText.edit }}</span>
              <span class="push-button text-destructive">{{ appText.delete }}</span>
            </div>
            <div class="form-row"><span class="push-button">{{ appText.addRoute }}</span></div>
          </div>
        </section>
        <section>
          <h4 class="form-title">{{ appText.levels }}</h4>
          <div class="form-card">
            <div v-for="route in demoRoutes" :key="route.name" class="form-row gap-3">
              <span class="w-16 truncate">{{ route.name }}</span>
              <span class="relative h-1.5 min-w-12 flex-1 overflow-hidden rounded-full bg-(--menu-separator)">
                <span
                  class="absolute inset-y-0 left-0 rounded-full bg-primary/35"
                  :style="{ width: barPercent(route.peakDBFS) }"
                />
                <span
                  class="absolute inset-y-0 left-0 rounded-full bg-primary"
                  :style="{ width: barPercent(route.rmsDBFS) }"
                />
              </span>
              <span class="w-20 text-right text-(--menu-secondary) tabular-nums">
                {{ peakText(route) }}{{ appText.unit }}
              </span>
            </div>
          </div>
        </section>
        <section>
          <h4 class="form-title">{{ appText.startup }}</h4>
          <div class="form-card">
            <div class="form-row justify-between">
              <span>{{ appText.startAtLogin }}</span>
              <span class="flex h-5 w-9 items-center justify-end rounded-full bg-primary p-0.5">
                <span class="size-4 rounded-full bg-primary-foreground" />
              </span>
            </div>
          </div>
        </section>
        <section>
          <h4 class="form-title">{{ appText.about }}</h4>
          <div class="form-card">
            <div class="form-row justify-between">
              <span>{{ appText.appName }}</span>
              <span class="text-(--menu-secondary)">{{ aboutVersion }}</span>
            </div>
          </div>
        </section>
      </div>
    </WindowFrame>
  </div>
</template>
