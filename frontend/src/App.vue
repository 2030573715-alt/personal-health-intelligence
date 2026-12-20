<script setup lang="ts">
import { computed, defineAsyncComponent, type Component } from 'vue'
import { ChartLine, Donut, Sparkles, UserRound } from 'lucide-vue-next'

import { isV3DimensionKey as isDimensionCode } from './v3Constants'
import { buildHash, useRoute } from './router'

const AiView = defineAsyncComponent(() => import('./views/AiView.vue'))
const CurrentStatusView = defineAsyncComponent(() => import('./views/CurrentStatusView.vue'))
const DimensionDetailView = defineAsyncComponent(() => import('./views/DimensionDetailView.vue'))
const FactorDetailView = defineAsyncComponent(() => import('./views/FactorDetailView.vue'))
const LongevityView = defineAsyncComponent(() => import('./views/LongevityView.vue'))
const MetricDetailView = defineAsyncComponent(() => import('./views/MetricDetailView.vue'))
const ProfileView = defineAsyncComponent(() => import('./views/ProfileView.vue'))

const route = useRoute()

/* Four destinations, one word each. The icon carries the meaning; the word
   confirms it. The Chinese page names stay in each page's own heading, so the
   same page is not named twice on screen. */
const mainNav = [
  { path: '/dashboard', label: 'Now', description: '当前状态：总分与四维圆环', icon: Donut },
  { path: '/longevity', label: 'Trends', description: '长期趋势：各类指标的变化', icon: ChartLine },
  { path: '/ai', label: 'AI', description: 'AI 洞察：结论、依据与问答', icon: Sparkles },
  { path: '/profile', label: 'Profile', description: '健康档案：数据来源、覆盖与导入', icon: UserRound },
] as const

const currentView = computed<Component | null>(() => {
  const path = route.value.path
  if (path === '/' || path === '/dashboard') return CurrentStatusView
  if (path === '/longevity' || path === '/trends') return LongevityView
  if (path === '/ai') return AiView
  if (path === '/profile') return ProfileView
  if (path.startsWith('/assessment/')) {
    const code = path.split('/')[2] ?? ''
    return isDimensionCode(code) ? DimensionDetailView : null
  }
  if (path.startsWith('/factor/')) return FactorDetailView
  if (path.startsWith('/metric/')) return MetricDetailView
  return null
})

/* A secondary page belongs to the workspace it was opened from, so the rail
   still shows where the user is. */
const activePath = computed(() => {
  const path = route.value.path
  if (path.startsWith('/assessment/') || path.startsWith('/factor/') || path.startsWith('/metric/')) return '/dashboard'
  return path
})

function isActive(path: string): boolean {
  if (path === '/dashboard') return activePath.value === '/' || activePath.value === '/dashboard'
  return activePath.value === path
}
</script>

<template>
  <div class="app-layout">
    <aside id="primary-navigation" class="rail" aria-label="主导航">
      <a class="rail-brand" href="#/dashboard" aria-label="Personal Health Intelligence，回到当前状态">
        <span class="rail-mark" aria-hidden="true">PHI</span>
      </a>

      <nav class="rail-nav" aria-label="页面导航">
        <a
          v-for="item in mainNav"
          :key="item.path"
          class="rail-link"
          :class="{ active: isActive(item.path) }"
          :href="buildHash(item.path)"
          :aria-current="isActive(item.path) ? 'page' : undefined"
          :aria-label="item.description"
          :title="item.description"
        >
          <component :is="item.icon" class="rail-icon" :size="20" :stroke-width="1.75" aria-hidden="true" />
          <span class="rail-label">{{ item.label }}</span>
        </a>
      </nav>
    </aside>

    <div class="app-main">
      <main id="main-content" class="app-content" tabindex="-1">
        <transition name="page" mode="out-in">
          <component :is="currentView" v-if="currentView" :key="route.path" />
          <section v-else key="not-found" class="not-found panel">
            <p class="not-found-code">404</p>
            <h1>页面不存在</h1>
            <p>找不到这个前端路由。请从导航选择一个页面，或返回当前状态。</p>
            <a class="btn btn-primary" href="#/dashboard">返回当前状态</a>
          </section>
        </transition>
      </main>

      <footer class="app-footer">
        Personal Health Intelligence · 评分仅用于个人长期观察，不提供医疗诊断；数据与结论来自本地后端 API。
      </footer>
    </div>
  </div>
</template>

<style scoped>
.app-layout {
  display: grid;
  grid-template-columns: var(--rail-width) minmax(0, 1fr);
  min-height: 100vh;
}

/* ── the rail ──────────────────────────────────────────────────────────── */

/* A glass sheet like the cards, not a dark block: the palette is a white
   canvas, and a navy column would be the largest non-white area in the app.
   Icon above, word below; no group headings, no version, no slogan. */
.rail {
  position: sticky;
  top: 0;
  z-index: var(--z-rail);
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: var(--space-6);
  height: 100vh;
  height: 100dvh;
  padding: var(--space-5) var(--space-2);
  border-right: 1px solid var(--color-border);
  background: var(--glass-bg);
  backdrop-filter: blur(var(--glass-blur));
  -webkit-backdrop-filter: blur(var(--glass-blur));
}

.rail-brand {
  display: grid;
  place-items: center;
  border-radius: var(--radius-sm);
}

.rail-mark {
  display: grid;
  place-items: center;
  width: 36px;
  height: 36px;
  border-radius: var(--radius-sm);
  background: var(--color-accent);
  color: var(--color-text-on-accent);
  font-size: var(--font-size-xs);
  font-weight: var(--font-weight-bold);
  letter-spacing: -0.04em;
}

.rail-nav {
  display: grid;
  gap: var(--space-2);
  width: 100%;
}

.rail-link {
  position: relative;
  display: grid;
  justify-items: center;
  gap: var(--space-1);
  padding: var(--space-3) var(--space-1);
  border-radius: var(--radius-md);
  /* neutral grey, not a faded one: an unselected destination must still read */
  color: var(--color-text-secondary);
  font-size: var(--font-size-xs);
  font-weight: var(--font-weight-medium);
  line-height: var(--line-tight);
  transition: background var(--duration-fast) var(--ease-out),
    color var(--duration-fast) var(--ease-out);
}

.rail-link:hover {
  background: var(--color-surface-muted);
  color: var(--color-text-primary);
}

.rail-link:active {
  background: var(--color-accent-soft);
}

.rail-link:focus-visible {
  outline: 2px solid var(--color-accent);
  outline-offset: 2px;
}

.rail-link.active {
  background: var(--color-accent-soft);
  color: var(--color-accent);
  font-weight: var(--font-weight-semibold);
}

/* a thin bar on the rail edge, not a filled block */
.rail-link.active::before {
  content: '';
  position: absolute;
  left: calc(var(--space-2) * -1);
  top: 22%;
  bottom: 22%;
  width: 3px;
  border-radius: var(--radius-pill);
  background: var(--color-accent);
}

.rail-icon {
  display: block;
}

.rail-label {
  letter-spacing: 0.01em;
}

/* ── the page ──────────────────────────────────────────────────────────── */

.app-main {
  display: flex;
  flex-direction: column;
  min-width: 0;
  min-height: 100vh;
}

.app-content {
  flex: 1;
  width: 100%;
  max-width: var(--content-max);
  margin: 0 auto;
  padding: var(--space-8) var(--page-gutter);
}

.not-found {
  display: grid;
  justify-items: start;
  gap: var(--space-3);
  max-width: 640px;
  margin-top: var(--space-8);
}

.not-found-code {
  color: var(--color-text-tertiary);
  font-size: var(--font-size-xs);
  font-weight: var(--font-weight-semibold);
  letter-spacing: 0.15em;
}

.not-found h1 {
  font-size: var(--font-size-display);
}

.not-found p {
  color: var(--color-text-secondary);
  line-height: var(--line-relaxed);
}

.app-footer {
  max-width: var(--content-max);
  margin: 0 auto;
  padding: 0 var(--page-gutter) var(--space-6);
  color: var(--color-text-tertiary);
  font-size: var(--font-size-xs);
  line-height: var(--line-normal);
}

/* a page change is a short rise, not a cut; nothing under reduced motion */
.page-enter-active {
  transition: opacity var(--duration-base) var(--ease-out),
    translate var(--duration-base) var(--ease-out);
}

.page-leave-active {
  transition: opacity var(--duration-fast) var(--ease-out);
}

.page-enter-from {
  opacity: 0;
  translate: 0 8px;
}

.page-leave-to {
  opacity: 0;
}

/* ── narrow screens: the rail becomes a bottom bar ─────────────────────── */

@media (max-width: 760px) {
  .app-layout {
    grid-template-columns: 1fr;
  }

  .rail {
    position: fixed;
    inset: auto 0 0 0;
    flex-direction: row;
    justify-content: center;
    height: auto;
    gap: 0;
    padding: var(--space-2) var(--space-2) calc(var(--space-2) + env(safe-area-inset-bottom, 0px));
    border-right: 0;
    border-top: 1px solid var(--color-border);
  }

  .rail-brand {
    display: none;
  }

  .rail-nav {
    grid-auto-flow: column;
    grid-auto-columns: 1fr;
    gap: 0;
  }

  .rail-link {
    padding: var(--space-2) var(--space-1);
  }

  .rail-link.active::before {
    inset: 0 30% auto 30%;
    width: auto;
    height: 3px;
  }

  /* keep the footer and the last card clear of the bar */
  .app-main {
    padding-bottom: calc(var(--space-12) + var(--space-6) + env(safe-area-inset-bottom, 0px));
  }

  .app-content {
    padding-top: var(--space-5);
    padding-bottom: var(--space-6);
  }
}
</style>
