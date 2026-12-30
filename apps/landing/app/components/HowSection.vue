<!-- Copyright 2026 Simon Ostendorf -->
<!-- SPDX-License-Identifier: Apache-2.0 -->
<script setup lang="ts">
import { Route } from '@lucide/vue'
import { product } from '../../shared/product'

const { t } = useI18n()
const base = useRuntimeConfig().app.baseURL
const steps = ['route', 'output', 'play'] as const
</script>

<template>
  <section aria-labelledby="how" class="band px-4 py-20 sm:px-6 sm:py-28">
    <SectionHeading id="how" :eyebrow="t('how.eyebrow')" :icon="Route" :title="t('how.title')" />
    <div class="mx-auto mt-12 grid max-w-6xl items-center gap-10 lg:grid-cols-2 lg:gap-16">
      <ol class="grid gap-8">
        <li v-for="(step, index) in steps" :key="step" class="grid grid-cols-[auto_1fr] items-start gap-x-4 gap-y-1">
          <span
            class="row-span-2 flex size-9 items-center justify-center rounded-full border border-primary text-sm font-semibold text-primary tabular-nums"
            aria-hidden="true"
          >
            {{ index + 1 }}
          </span>
          <h3 class="text-lg leading-snug font-semibold">{{ t(`how.${step}.title`) }}</h3>
          <p class="text-muted-foreground">{{ t(`how.${step}.text`) }}</p>
        </li>
      </ol>
      <img
        :src="`${base}screenshots/settings.png`"
        :alt="t('screenshots.settings.alt', { product })"
        width="572"
        height="562"
        loading="lazy"
        class="mx-auto h-auto max-w-full"
      >
    </div>
  </section>
</template>
