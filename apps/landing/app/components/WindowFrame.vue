<!-- Copyright 2026 Simon Ostendorf -->
<!-- SPDX-License-Identifier: Apache-2.0 -->
<script setup lang="ts">
// A window with a title bar for a picture or a piece of code. It holds no text of its own: the
// title comes from the caller, and so do the actions on the right of the bar. The three dots only
// decorate.
defineProps<{ title?: string }>()
</script>

<template>
  <div class="overflow-hidden rounded-xl border bg-card shadow-sm">
    <div class="flex flex-wrap items-center gap-3 border-b bg-muted/60 py-1.5 pr-2 pl-4">
      <span class="flex gap-1.5" aria-hidden="true">
        <span class="size-2.5 rounded-full bg-muted-foreground/30" />
        <span class="size-2.5 rounded-full bg-muted-foreground/30" />
        <span class="size-2.5 rounded-full bg-muted-foreground/30" />
      </span>
      <span v-if="title" class="min-w-0 flex-1 font-mono text-xs text-muted-foreground [overflow-wrap:anywhere]">{{ title }}</span>
      <slot name="actions" />
    </div>
    <slot />
  </div>
</template>
