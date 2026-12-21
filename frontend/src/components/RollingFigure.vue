<script setup lang="ts">
/* ══ Rolling figure ══════════════════════════════════════════════════════
   A number that rolls digit by digit instead of jumping. Every character
   sits in its own wheel, keyed from the right so a figure that grows or
   shrinks keeps its ones and tenths and only adds or drops the leading
   one. When a character changes, the old glyph fades out where it was
   while the new one rolls up into place from below, each wheel 30 ms
   after the one to its left. The first render is plain: nothing to roll
   from.

   Ported from the Figure in Bencho "Budget donut" (MIT): the same wheel
   keying, the same 0.3em roll, the same 0.45s overshoot easing, the same
   30 ms stagger, done with Vue's <Transition> and CSS instead of
   framer-motion's AnimatePresence. The blur of the original is left out: it
   makes the figure muddy at the size it is used here, and it costs a filter
   pass on a box that is repainting anyway. Under reduced motion the wheel
   simply shows the new glyph. */

import { computed } from 'vue'

const props = defineProps<{ value: string }>()

const chars = computed(() => props.value.split(''))
/* a word (数据不足) is not a figure and needs a smaller size to fit the hole;
   a lone dash stays full size */
const word = computed(() => props.value.length > 1 && !/^[\d.]+$/.test(props.value))
</script>

<template>
  <span class="roll" :class="{ word }" aria-hidden="true">
    <span
      v-for="(char, i) in chars"
      :key="chars.length - i"
      class="wheel"
      :class="{ narrow: char === '.' }"
    >
      <Transition name="digit">
        <span :key="char" class="digit" :style="{ '--d': `${i * 30}ms` }">{{ char }}</span>
      </Transition>
    </span>
  </span>
</template>

<style scoped>
.roll {
  /* not a flex row: flex items are block boxes, and a block box per digit
     makes anything that reads the text (copy, find, innerText) see the
     figure as one glyph per line */
  display: inline-block;
  white-space: nowrap;
  font-variant-numeric: tabular-nums;
}

.wheel {
  position: relative;
  display: inline-block;
  height: 1.15em;
  overflow: hidden;
  vertical-align: top;
}

/* the decimal point is not digit-wide; its wheel takes its own width */
.wheel.narrow {
  width: 0.32em;
}

.digit {
  display: inline-block;
  height: 1.15em;
  line-height: 1.15em;
  text-align: center;
}

/* a touch past the mark, then back: the number settles like the slice does */
.digit-enter-active {
  transition: translate 450ms cubic-bezier(0.34, 1.45, 0.64, 1),
    opacity 450ms ease;
  transition-delay: var(--d, 0ms);
}

.digit-enter-from {
  translate: 0 0.3em;
  opacity: 0;
}

/* the old glyph leaves where it was, out of the flow, so the new one does
   not shift sideways while it comes in */
.digit-leave-active {
  position: absolute;
  left: 0;
  top: 0;
  transition: opacity 140ms ease;
}

.digit-leave-to {
  opacity: 0;
}

/* a word is not a figure; it is smaller so it fits the hole */
.roll.word {
  font-size: 0.5em;
  font-weight: var(--font-weight-semibold);
  letter-spacing: 0;
}

@media (prefers-reduced-motion: reduce) {
  .digit-enter-active,
  .digit-leave-active {
    transition: none;
  }
}
</style>
