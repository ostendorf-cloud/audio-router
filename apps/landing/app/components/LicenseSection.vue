<!-- Copyright 2026 Simon Ostendorf -->
<!-- SPDX-License-Identifier: Apache-2.0 -->
<script setup lang="ts">
import { FileText } from '@lucide/vue'

// The license and the security model in two sentences.
const { t } = useI18n()
const links = useSiteLinks()
</script>

<template>
  <section aria-labelledby="license" class="band px-4 py-20 sm:px-6 sm:py-28">
    <div class="mx-auto max-w-6xl">
      <SectionHeading
        id="license"
        align="start"
        :eyebrow="t('license.eyebrow')"
        :icon="FileText"
        :title="t('license.title')"
        :intro="t('license.text')"
      />
      <div class="mt-8 flex flex-wrap gap-3">
        <div v-if="links.repository" :data-ss-any="links.repository">
          <UiButton as-child variant="outline">
            <a :href="links.repository"><GithubMark />{{ t('license.sourceLink') }}</a>
          </UiButton>
        </div>
        <div v-if="links.license" :data-ss-any="links.license">
          <UiButton as-child variant="outline">
            <a :href="links.license">{{ t('license.licenseLink') }}</a>
          </UiButton>
        </div>
      </div>
    </div>
  </section>
</template>
