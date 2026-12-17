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
  gap: 22px;
  padding: 2px 0 6px;
}

.heading-copy {
  min-width: 0;
}

.eyebrow {
  margin: 0 0 7px;
  color: #2b66d2;
  font-size: 11px;
  font-weight: 800;
  letter-spacing: 0.15em;
  text-transform: uppercase;
}

h1 {
  margin: 0;
  color: #12233c;
  font-size: clamp(26px, 3.4vw, 37px);
  line-height: 1.18;
  letter-spacing: -0.025em;
}

.description {
  max-width: 68ch;
  margin: 9px 0 0;
  color: #61718a;
  font-size: 14px;
  line-height: 1.65;
}

.heading-actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: flex-end;
  gap: 10px;
  padding-top: 4px;
}

@media (max-width: 760px) {
  .page-heading {
    flex-direction: column;
    gap: 14px;
  }

  .heading-actions {
    justify-content: flex-start;
    padding-top: 0;
  }
}
</style>
