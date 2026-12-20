<!-- Copyright 2026 Simon Ostendorf -->
<!-- SPDX-License-Identifier: Apache-2.0 -->
<script setup lang="ts">
// The mark of the product: the app icon, drawn inline. The same paths as Resources/Branding/app-icon.svg
// and public/favicon.svg: a wave that splits into two lines, on a rounded square with the gradient of
// the icon. The mark is decoration, the name of the product sits next to it.
withDefaults(defineProps<{ small?: boolean }>(), { small: false })
const id = useId()
</script>

<template>
  <svg
    viewBox="0 0 1024 1024"
    class="shrink-0"
    :class="small ? 'size-4' : 'size-6'"
    aria-hidden="true"
    focusable="false"
  >
    <defs>
      <linearGradient :id="`${id}-body`" x1="100" y1="100" x2="924" y2="924" gradientUnits="userSpaceOnUse">
        <stop offset="0" class="mark-start" />
        <stop offset="1" class="mark-end" />
      </linearGradient>
    </defs>
    <path
      :fill="`url(#${id}-body)`"
      d="M360 100 H664 C864 100 924 160 924 360 V664 C924 864 864 924 664 924 H360 C160 924 100 864 100 664 V360 C100 160 160 100 360 100 Z"
    />
    <g
      transform="translate(512 512) scale(40) translate(-8 -7.5)"
      fill="none"
      stroke="white"
      stroke-width="1.6"
      stroke-linecap="round"
      stroke-linejoin="round"
    >
      <path d="M1 7.5 C1.75 7.5 2 5.5 2.75 5.5 C3.5 5.5 3.75 9.5 4.5 9.5 C5.25 9.5 5.5 7.5 6.25 7.5 H7.5" />
      <path d="M7.5 7.5 C9.5 7.5 9.75 4.25 11.75 4.25 H15" />
      <path d="M7.5 7.5 C9.5 7.5 9.75 10.75 11.75 10.75 H15" />
    </g>
  </svg>
</template>
