<!-- Copyright 2026 Simon Ostendorf -->
<!-- SPDX-License-Identifier: Apache-2.0 -->
<script setup lang="ts">
import { installCommands, type InstallMethod } from '../../shared/install'

// The commands of one way to install, in a window with a copy button. The caller says the title.
const props = defineProps<{ method: InstallMethod; title: string }>()
const { t } = useI18n()
const text = computed(() => installCommands[props.method].join('\n'))
</script>

<template>
  <WindowFrame :title="title">
    <template #actions>
      <CopyButton :text="text" :label="t('copy.label', { name: title })" />
    </template>
    <pre
      class="p-4 font-mono text-sm leading-relaxed whitespace-pre-wrap [overflow-wrap:anywhere] sm:p-5"
      tabindex="0"
      :aria-label="title"
    >{{ text }}</pre>
  </WindowFrame>
</template>
