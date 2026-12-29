<!-- Copyright 2026 Simon Ostendorf -->
<!-- SPDX-License-Identifier: Apache-2.0 -->
<script setup lang="ts">
import { Check, CircleAlert, Copy } from '@lucide/vue'

// The status announces the result and leaves a clipboard error visible until the next attempt.
const props = defineProps<{ text: string; label: string }>()
const { t } = useI18n()
const status = ref<'idle' | 'copying' | 'done' | 'failed'>('idle')
let timer: ReturnType<typeof setTimeout> | undefined

async function copy() {
  if (status.value === 'copying') return
  clearTimeout(timer)
  status.value = 'copying'
  try {
    await navigator.clipboard.writeText(props.text)
  } catch {
    status.value = 'failed'
    return
  }
  status.value = 'done'
  timer = setTimeout(() => {
    status.value = 'idle'
  }, 2000)
}

onBeforeUnmount(() => clearTimeout(timer))
</script>

<template>
  <UiButton variant="ghost" size="icon" :aria-label="label" :title="label" @click="copy">
    <Check v-if="status === 'done'" aria-hidden="true" />
    <CircleAlert v-else-if="status === 'failed'" aria-hidden="true" />
    <Copy v-else aria-hidden="true" />
  </UiButton>
  <span :class="status === 'failed' ? 'basis-full text-xs text-muted-foreground' : 'sr-only'" role="status">
    {{ status === 'done' ? t('copy.done') : status === 'failed' ? t('copy.failed') : '' }}
  </span>
</template>
