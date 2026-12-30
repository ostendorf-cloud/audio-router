<!-- Copyright 2026 Simon Ostendorf -->
<!-- SPDX-License-Identifier: Apache-2.0 -->
<script setup lang="ts">
import { product } from '../../shared/product'
import { Download } from '@lucide/vue'
import { homebrewCommand } from '../../shared/install'

// The closing call to action: the Homebrew command again, with its copy button, and the repository.
const { t } = useI18n()
const links = useSiteLinks()
</script>

<template>
  <section aria-labelledby="cta" class="band px-4 py-20 sm:px-6 sm:py-28">
    <SectionHeading id="cta" :icon="Download" :title="t('cta.title')" :intro="t('cta.text', { product })" />
    <div class="mx-auto mt-10 max-w-2xl">
      <WindowFrame :title="t('install.homebrew.title')">
        <template #actions>
          <CopyButton :text="homebrewCommand" :label="t('copy.label', { name: t('install.homebrew.title') })" />
        </template>
        <pre
          class="p-4 font-mono text-sm leading-relaxed whitespace-pre-wrap [overflow-wrap:anywhere] focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-ring sm:p-5"
          tabindex="0"
          :aria-label="t('install.homebrew.title')"
        >{{ homebrewCommand }}</pre>
      </WindowFrame>
    </div>
    <div v-for="href in links.repository" :key="href" :data-ss-any="href" class="mt-8 flex justify-center">
      <UiButton as-child size="lg" variant="outline">
        <a :href="href"><GithubMark />{{ t('cta.repository') }}</a>
      </UiButton>
    </div>
  </section>
</template>
