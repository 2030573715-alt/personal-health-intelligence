<script setup lang="ts">
withDefaults(defineProps<{ eyebrow?: string; title: string; description?: string }>(), {
  eyebrow: '',
  description: '',
})
</script>

<template>
  <header class="page-heading">
    <div class="heading-copy">
      <p v-if="eyebrow" class="eyebrow">{{ eyebrow }}</p>
      <h1>{{ title }}</h1>
      <p v-if="description" class="description">{{ description }}</p>
    </div>
    <div v-if="$slots.actions" class="heading-actions">
      <slot name="actions" />
    </div>
  </header>
</template>

<style scoped>
.page-heading {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: var(--space-6);
  padding: 2px 0 var(--space-2);
}

.heading-copy {
  min-width: 0;
}

.eyebrow {
  margin: 0 0 var(--space-2);
  color: var(--color-accent);
  font-size: var(--font-size-xs);
  font-weight: var(--font-weight-bold);
  letter-spacing: 0.15em;
  text-transform: uppercase;
}

h1 {
  margin: 0;
  color: var(--color-text-primary);
  font-size: clamp(var(--font-size-xl), 3.4vw, 37px);
  line-height: 1.18;
  letter-spacing: -0.025em;
}

.description {
  max-width: 68ch;
  margin: var(--space-3) 0 0;
  color: var(--color-text-secondary);
  font-size: var(--font-size-md);
  line-height: var(--line-relaxed);
}

.heading-actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: flex-end;
  gap: var(--space-3);
  padding-top: var(--space-1);
}

@media (max-width: 760px) {
  .page-heading {
    flex-direction: column;
    gap: var(--space-4);
  }

  .heading-actions {
    justify-content: flex-start;
    padding-top: 0;
  }
}
</style>
