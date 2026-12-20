<!-- Copyright 2026 Simon Ostendorf -->
<!-- SPDX-License-Identifier: Apache-2.0 -->
<script setup lang="ts">
import { Check, Copy } from '@lucide/vue'

// Copies a text to the clipboard. The button names what it copies, and a hidden status line tells
// a screen reader that the copy worked.
const props = defineProps<{ text: string; label: string }>()
const { t } = useI18n()
const done = ref(false)
let timer: ReturnType<typeof setTimeout> | undefined

async function copy() {
  try {
    await navigator.clipboard.writeText(props.text)
  } catch {
    return
  }
  done.value = true
  clearTimeout(timer)
  timer = setTimeout(() => {
    done.value = false
  }, 2000)
}

onBeforeUnmount(() => clearTimeout(timer))
</script>

<template>
  <UiButton variant="ghost" size="icon" :aria-label="label" :title="label" @click="copy">
    <Check v-if="done" aria-hidden="true" />
    <Copy v-else aria-hidden="true" />
    <span class="sr-only" role="status">{{ done ? t('copy.done') : '' }}</span>
  </UiButton>
</template>
