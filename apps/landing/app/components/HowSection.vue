<!-- Copyright 2026 Simon Ostendorf -->
<!-- SPDX-License-Identifier: Apache-2.0 -->
<script setup lang="ts">
import { Route } from '@lucide/vue'

// Five steps from the install to a running route, then the limits. The text is the text of the README.
const { t } = useI18n()
const steps = ['step1', 'step2', 'step3', 'step4', 'step5'] as const
const limits = ['default', 'devices', 'gain', 'latency'] as const
</script>

<template>
  <section aria-labelledby="how" class="band px-4 py-20 sm:px-6 sm:py-28">
    <SectionHeading id="how" :eyebrow="t('how.eyebrow')" :icon="Route" :title="t('how.title')" />
    <ol class="mx-auto mt-14 grid max-w-6xl gap-10 sm:grid-cols-2 lg:grid-cols-5 lg:gap-8">
      <li v-for="(step, index) in steps" :key="step" class="flex flex-col gap-3">
        <span
          class="flex size-9 items-center justify-center rounded-full border border-primary text-sm font-semibold text-primary tabular-nums"
          aria-hidden="true"
        >
          {{ index + 1 }}
        </span>
        <h3 class="text-lg leading-snug font-semibold">{{ t(`how.${step}.title`) }}</h3>
        <p class="text-muted-foreground">{{ t(`how.${step}.text`) }}</p>
      </li>
    </ol>
    <div class="mx-auto mt-14 max-w-md">
      <SettingsIllustration />
    </div>
    <div class="mx-auto mt-16 max-w-3xl">
      <h3 class="text-lg font-semibold">{{ t('how.limits.title') }}</h3>
      <ul class="mt-4 list-disc space-y-2 pl-6 text-muted-foreground">
        <li v-for="limit in limits" :key="limit">{{ t(`how.limits.${limit}`) }}</li>
      </ul>
    </div>
  </section>
</template>
