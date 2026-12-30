<!-- Copyright 2026 Simon Ostendorf -->
<!-- SPDX-License-Identifier: Apache-2.0 -->
<script setup lang="ts">
import { installCommands, type InstallMethod } from '../../shared/install'

// The checksum template needs a release version before it can run.
const props = defineProps<{ method: InstallMethod; title: string }>()
const { t } = useI18n()
const text = computed(() => installCommands[props.method].join('\n'))
</script>

<template>
  <WindowFrame :title="title">
    <template #actions>
      <CopyButton v-if="method === 'homebrew'" :text="text" :label="t('copy.label', { name: title })" />
    </template>
    <pre
      class="p-4 font-mono text-sm leading-relaxed whitespace-pre-wrap [overflow-wrap:anywhere] focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-ring sm:p-5"
      tabindex="0"
      :aria-label="title"
    >{{ text }}</pre>
  </WindowFrame>
</template>
