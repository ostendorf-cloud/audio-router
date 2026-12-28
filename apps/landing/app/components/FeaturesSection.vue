<!-- Copyright 2026 Simon Ostendorf -->
<!-- SPDX-License-Identifier: Apache-2.0 -->
<script setup lang="ts">
import { product } from '../../shared/product'
import { Activity, AudioLines, History, PanelTop, Split, VolumeX } from '@lucide/vue'

// What the app does, one card for each. The text is the text of the README.
const { t } = useI18n()
const features = [
  { key: 'pair', icon: Split },
  { key: 'silent', icon: VolumeX },
  { key: 'stored', icon: History },
  { key: 'state', icon: Activity },
  { key: 'levels', icon: AudioLines },
  { key: 'dock', icon: PanelTop },
] as const
</script>

<template>
  <section aria-labelledby="features" class="px-4 py-20 sm:px-6 sm:py-28">
    <SectionHeading id="features" :eyebrow="t('features.eyebrow')" :icon="AudioLines" :title="t('features.title')" />
    <ul class="mx-auto mt-14 grid max-w-6xl gap-4 sm:grid-cols-2 lg:grid-cols-3">
      <li v-for="feature in features" :key="feature.key">
        <UiCard class="h-full gap-3">
          <UiCardHeader>
            <component :is="feature.icon" class="size-6 text-primary" aria-hidden="true" />
            <h3 class="mt-2 text-lg leading-snug font-semibold">{{ t(`features.${feature.key}.title`) }}</h3>
          </UiCardHeader>
          <UiCardContent>
            <p class="text-muted-foreground">{{ t(`features.${feature.key}.text`, { product }) }}</p>
          </UiCardContent>
        </UiCard>
      </li>
    </ul>
  </section>
</template>
