<!-- Copyright 2026 Simon Ostendorf -->
<!-- SPDX-License-Identifier: Apache-2.0 -->
<script setup lang="ts">
import { product } from '../../shared/product'
import { BookOpenText } from '@lucide/vue'
import { version } from '../../package.json'
import { downloadArchive, downloadChecksum, installCommands, installMethods } from '../../shared/install'

const { t } = useI18n()
const base = useRuntimeConfig().app.baseURL
const links = useSiteLinks()
const { method, choose } = useInstallMethod()
const downloadNote = computed(() => t('install.download.note', {
  archive: downloadArchive,
  checksum: downloadChecksum,
}))
</script>

<template>
  <section class="hero-backdrop px-4 pt-14 pb-16 sm:px-6 sm:pt-24 sm:pb-24">
    <div class="mx-auto grid max-w-6xl items-center gap-x-16 lg:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)]">
      <div class="mx-auto w-full max-w-2xl text-center lg:mx-0 lg:text-left">
        <h1 class="text-4xl font-semibold tracking-tighter text-balance sm:text-6xl">{{ t('hero.title') }}</h1>
        <p class="mx-auto mt-6 max-w-2xl text-lg text-muted-foreground text-pretty sm:text-xl">
          {{ t('hero.lead', { product }) }}
        </p>
      </div>

      <div class="install-panel mx-auto mt-8 w-full max-w-2xl lg:mx-0 rounded-2xl border bg-card/90 p-3 text-left sm:p-4">
        <UiTabs :model-value="method" @update:model-value="choose">
          <UiTabsList :aria-label="t('install.label')" class="h-auto w-full flex-wrap justify-start gap-1 bg-transparent p-0">
            <UiTabsTrigger v-for="id in installMethods" :key="id" :value="id" class="flex-none px-2.5 py-1.5">
              {{ t(`install.${id}.tab`) }}
            </UiTabsTrigger>
          </UiTabsList>
          <UiTabsContent v-for="id in installMethods" :key="id" :value="id" class="mt-2 flex flex-col gap-3">
            <InstallSnippet :method="id" :title="t(`install.${id}.title`)" />
            <p class="px-1 text-sm text-muted-foreground">{{ id === 'download' ? downloadNote : t('install.homebrew.note') }}</p>
          </UiTabsContent>
        </UiTabs>
        <noscript
          class="mt-3 block px-1 text-sm whitespace-pre-line [overflow-wrap:anywhere] text-muted-foreground"
          v-text="[installCommands.download.join('\n'), downloadNote].join('\n\n')"
        />
        <p class="mt-3 border-t px-1 pt-3 text-sm text-muted-foreground">{{ t('install.requirements') }}</p>
        <p class="px-1 text-sm text-muted-foreground">
          {{ t('install.version', { version }) }}
          <a
            v-for="href in links.releases"
            :key="href"
            :href="href"
            class="ml-1 rounded-sm text-primary underline underline-offset-4 outline-none focus-visible:ring-[3px] focus-visible:ring-ring"
            >{{ t('install.releases') }}</a
          >
        </p>
      </div>

      <div class="mt-8 flex flex-wrap items-center justify-center gap-3 lg:justify-start">
        <UiButton v-for="href in links.docs" :key="href" as-child size="lg">
          <a :href="href"><BookOpenText aria-hidden="true" />{{ t('hero.docs') }}</a>
        </UiButton>
        <UiButton v-for="href in links.repository" :key="href" as-child size="lg" variant="outline">
          <a :href="href"><GithubMark />{{ t('hero.repository') }}</a>
        </UiButton>
      </div>

      <img
        :src="`${base}screenshots/menu.png`"
        :alt="t('screenshots.menu.alt', { product })"
        width="362"
        height="294"
        class="mx-auto mt-10 h-auto max-w-full lg:col-start-2 lg:row-start-1 lg:row-span-3 lg:mt-0"
      >
    </div>
  </section>
</template>
