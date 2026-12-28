<!-- Copyright 2026 Simon Ostendorf -->
<!-- SPDX-License-Identifier: Apache-2.0 -->
<script setup lang="ts">
import { product } from '../../shared/product'
import { BookOpenText } from '@lucide/vue'
import { version } from '../../package.json'
import { installMethods } from '../../shared/install'

// The headline, one sentence on what the app does, the ways to install it with the requirements
// below, two buttons and the illustration of the menu. The choice of the way is kept for the visit and
// for the next one. release-me raises the version in package.json with each release.
const { t } = useI18n()
const links = useSiteLinks()
const { method, choose } = useInstallMethod()
</script>

<template>
  <section class="hero-backdrop px-4 pt-14 pb-16 sm:px-6 sm:pt-24 sm:pb-24">
    <div class="mx-auto max-w-3xl text-center">
      <p
        class="mx-auto inline-flex items-center gap-2 rounded-full border bg-background/70 px-3 py-1 text-sm text-muted-foreground"
      >
        <BrandMark small />
        {{ t('hero.eyebrow') }}
      </p>
      <h1 class="mt-6 text-4xl font-semibold tracking-tighter text-balance sm:text-6xl">{{ t('hero.title') }}</h1>
      <p class="mx-auto mt-6 max-w-2xl text-lg text-muted-foreground text-pretty sm:text-xl">
        {{ t('hero.lead', { product }) }}
      </p>
    </div>

    <div class="install-panel mx-auto mt-10 max-w-2xl rounded-2xl border bg-card/90 p-3 text-left sm:p-4">
      <UiTabs :model-value="method" @update:model-value="choose">
        <UiTabsList :aria-label="t('install.label')" class="h-auto w-full flex-wrap justify-start gap-1 bg-transparent p-0">
          <UiTabsTrigger v-for="id in installMethods" :key="id" :value="id" class="flex-none px-2.5 py-1.5">
            {{ t(`install.${id}.tab`) }}
          </UiTabsTrigger>
        </UiTabsList>
        <UiTabsContent v-for="id in installMethods" :key="id" :value="id" class="mt-2 flex flex-col gap-3">
          <InstallSnippet :method="id" :title="t(`install.${id}.title`)" />
          <p class="px-1 text-sm text-muted-foreground">{{ t(`install.${id}.note`) }}</p>
        </UiTabsContent>
      </UiTabs>
      <p class="mt-3 border-t px-1 pt-3 text-sm text-muted-foreground">{{ t('install.requirements') }}</p>
      <p class="px-1 text-sm text-muted-foreground">
        {{ t('install.version', { version }) }}
        <a
          v-for="href in links.releases"
          :key="href"
          :href="href"
          class="ml-1 rounded-sm text-primary underline underline-offset-4 outline-none focus-visible:ring-[3px] focus-visible:ring-ring/50"
          >{{ t('install.releases') }}</a
        >
      </p>
    </div>

    <div class="mt-8 flex flex-wrap items-center justify-center gap-3">
      <UiButton v-for="href in links.docs" :key="href" as-child size="lg">
        <a :href="href"><BookOpenText aria-hidden="true" />{{ t('hero.docs') }}</a>
      </UiButton>
      <UiButton v-for="href in links.repository" :key="href" as-child size="lg" variant="outline">
        <a :href="href"><GithubMark />{{ t('hero.repository') }}</a>
      </UiButton>
    </div>

    <div class="mx-auto mt-14 max-w-sm">
      <MenuIllustration />
    </div>
  </section>
</template>
