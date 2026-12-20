<script setup lang="ts">
import { computed, defineAsyncComponent, onBeforeUnmount, onMounted, ref, watch, type Component } from 'vue'

import { V3_DIMENSIONS as DIMENSIONS, V3_DIMENSION_BY_KEY as DIMENSION_BY_CODE, isV3DimensionKey as isDimensionCode } from './v3Constants'
import { buildHash, useRoute } from './router'
const AiView = defineAsyncComponent(() => import('./views/AiView.vue'))
const CurrentStatusView = defineAsyncComponent(() => import('./views/CurrentStatusView.vue'))
const DimensionDetailView = defineAsyncComponent(() => import('./views/DimensionDetailView.vue'))
const FactorDetailView = defineAsyncComponent(() => import('./views/FactorDetailView.vue'))
const LongevityView = defineAsyncComponent(() => import('./views/LongevityView.vue'))
const MetricDetailView = defineAsyncComponent(() => import('./views/MetricDetailView.vue'))
const ProfileView = defineAsyncComponent(() => import('./views/ProfileView.vue'))

const route = useRoute()
const mobileNavOpen = ref(false)

const mainNav = [
  { path: '/dashboard', label: '当前状态', glyph: '态', description: '总分、四维圆环与重点变化' },
  { path: '/longevity', label: '长期趋势', glyph: '势', description: '按类别组织的指标卡片墙' },
  { path: '/ai', label: 'AI 洞察', glyph: 'AI', description: '证据、校验与问答' },
  { path: '/profile', label: '健康档案', glyph: '档', description: '覆盖、设备与导入' },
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

const currentTitle = computed(() => {
  const path = route.value.path
  if (path === '/' || path === '/dashboard') return '当前状态'
  if (path === '/longevity' || path === '/trends') return '长期趋势'
  if (path === '/ai') return 'AI 洞察'
  if (path === '/profile') return '健康档案'
  if (path.startsWith('/assessment/')) {
    const code = path.split('/')[2] ?? ''
    return isDimensionCode(code) ? DIMENSION_BY_CODE[code].label : '评估维度'
  }
  if (path.startsWith('/factor/')) return '因子解释'
  if (path.startsWith('/metric/')) return '指标下钻'
  return '页面未找到'
})

const currentContext = computed(() => {
  if (route.value.path === '/' || route.value.path === '/dashboard') return '四维评分'
  if (route.value.path.startsWith('/assessment/')) return '四维评估'
  if (route.value.path.startsWith('/factor/') || route.value.path.startsWith('/metric/')) return '从结论到证据'
  if (route.value.path === '/longevity' || route.value.path === '/trends') return '长期趋势卡片墙'
  if (route.value.path === '/ai') return '后端 AI 证据'
  if (route.value.path === '/profile') return '本地数据、覆盖与设备'
  return 'Personal Health Intelligence'
})

function isActive(path: string): boolean {
  if (path === '/dashboard') return route.value.path === '/' || route.value.path === '/dashboard'
  if (path === '/assessment') return route.value.path.startsWith('/assessment/')
  return route.value.path === path
}

function closeNav(): void {
  mobileNavOpen.value = false
}

function onKeydown(event: KeyboardEvent): void {
  if (event.key === 'Escape') closeNav()
}

watch(
  () => route.value.path,
  () => {
    closeNav()
    document.documentElement.scrollTop = 0
    document.body.scrollTop = 0
  },
)

watch(mobileNavOpen, (open) => {
  document.body.style.overflow = open ? 'hidden' : ''
})

onMounted(() => {
  window.addEventListener('keydown', onKeydown)
})

onBeforeUnmount(() => {
  window.removeEventListener('keydown', onKeydown)
  document.body.style.overflow = ''
})
</script>

<template>
  <div class="app-layout">
    <aside id="primary-navigation" class="sidebar" :class="{ open: mobileNavOpen }" aria-label="主导航">
      <a class="brand" href="#/dashboard" @click="closeNav">
        <span class="brand-mark" aria-hidden="true">PHI</span>
        <span class="brand-copy">
          <strong>Personal Health</strong>
          <small>Intelligence</small>
        </span>
      </a>
      <p class="sidebar-note">本地健康数据 · 趋势与证据</p>

      <nav class="nav-group" aria-label="页面导航">
        <p class="nav-heading">工作台</p>
        <a
          v-for="item in mainNav"
          :key="item.path"
          class="nav-link"
          :class="{ active: isActive(item.path) }"
          :href="buildHash(item.path)"
          :aria-current="isActive(item.path) ? 'page' : undefined"
          :title="item.description"
          @click="closeNav"
        >
          <span class="nav-glyph" aria-hidden="true">{{ item.glyph }}</span>
          <span class="nav-label">{{ item.label }}</span>
        </a>
      </nav>

      <nav class="nav-group" aria-label="四维评估导航">
        <p class="nav-heading">四维评估</p>
        <a
          v-for="dimension in DIMENSIONS"
          :key="dimension.key"
          class="nav-link nav-link-sub"
          :class="{ active: route.path === `/assessment/${dimension.key}` }"
          :href="buildHash(`/assessment/${dimension.key}`)"
          :aria-current="route.path === `/assessment/${dimension.key}` ? 'page' : undefined"
          :title="dimension.description"
          @click="closeNav"
        >
          <span class="nav-glyph nav-glyph-dimension" aria-hidden="true">{{ dimension.glyph }}</span>
          <span class="nav-label">{{ dimension.short }}</span>
        </a>
      </nav>

      <div class="sidebar-footer">
        <span class="phase-badge">V3.2</span>
        <p>四维评估 · 先结论后证据</p>
      </div>
    </aside>

    <transition name="fade">
      <button
        v-if="mobileNavOpen"
        type="button"
        class="nav-backdrop"
        aria-label="关闭导航"
        @click="closeNav"
      />
    </transition>

    <div class="app-main">
      <header class="topbar">
        <button
          type="button"
          class="menu-button"
          aria-controls="primary-navigation"
          :aria-expanded="mobileNavOpen"
          aria-label="打开导航菜单"
          @click="mobileNavOpen = !mobileNavOpen"
        >
          <span aria-hidden="true">{{ mobileNavOpen ? '×' : '☰' }}</span>
          <span>菜单</span>
        </button>
        <div class="topbar-copy">
          <p class="topbar-context">{{ currentContext }}</p>
          <h2>{{ currentTitle }}</h2>
        </div>
        <div class="topbar-status" aria-label="当前系统">
          <span class="live-dot" aria-hidden="true" />
          <span>真实 API 数据</span>
        </div>
      </header>

      <main id="main-content" class="app-content" tabindex="-1">
        <transition name="page" mode="out-in">
          <component :is="currentView" v-if="currentView" :key="route.path" />
          <section v-else key="not-found" class="not-found panel">
            <p class="not-found-code">404</p>
            <h1>页面不存在</h1>
            <p>找不到这个前端路由。请从导航选择一个页面，或返回健康总览。</p>
            <a class="btn btn-primary" href="#/dashboard">返回健康总览</a>
          </section>
        </transition>
      </main>

      <footer class="app-footer">
        <span>Personal Health Intelligence · V3.2 · 评分仅用于个人长期观察，不提供医疗诊断；数据与结论来自本地后端 API。</span>
      </footer>
    </div>
  </div>
</template>

<style scoped>
.app-layout {
  display: grid;
  grid-template-columns: 242px minmax(0, 1fr);
  min-height: 100vh;
}

/* the rail is a glass sheet like the cards, not a dark block: the palette is
   a white canvas, and a navy column would be the largest non-white area in
   the app. Phase 2 narrows it to an icon rail. */
.sidebar {
  position: sticky;
  top: 0;
  z-index: var(--z-rail);
  display: flex;
  flex-direction: column;
  gap: var(--space-5);
  height: 100vh;
  overflow-y: auto;
  padding: var(--space-6) var(--space-4) var(--space-5);
  border-right: 1px solid var(--color-border);
  background: var(--glass-bg);
  backdrop-filter: blur(var(--glass-blur));
  -webkit-backdrop-filter: blur(var(--glass-blur));
}

.brand {
  display: flex;
  align-items: center;
  gap: var(--space-3);
  padding: 0 var(--space-2);
  color: var(--color-text-primary);
}

.brand-mark {
  display: grid;
  place-items: center;
  width: 38px;
  height: 38px;
  flex: 0 0 auto;
  border-radius: var(--radius-sm);
  background: var(--color-accent);
  color: var(--color-text-on-accent);
  font-size: var(--font-size-xs);
  font-weight: var(--font-weight-bold);
  letter-spacing: -0.05em;
}

.brand-copy {
  display: grid;
  gap: var(--space-1);
  min-width: 0;
  font-size: var(--font-size-sm);
  line-height: var(--line-tight);
}

.brand-copy strong {
  font-weight: var(--font-weight-semibold);
}

.brand-copy small {
  color: var(--color-text-tertiary);
  font-size: var(--font-size-xs);
  letter-spacing: 0.08em;
  text-transform: uppercase;
}

.sidebar-note {
  margin: calc(var(--space-3) * -1) var(--space-2) 0;
  color: var(--color-text-tertiary);
  font-size: var(--font-size-xs);
  line-height: var(--line-normal);
}

.nav-group {
  display: grid;
  gap: var(--space-1);
}

.nav-heading {
  margin: 0 var(--space-3) var(--space-1);
  color: var(--color-text-tertiary);
  font-size: var(--font-size-xs);
  font-weight: var(--font-weight-semibold);
  letter-spacing: 0.08em;
  text-transform: uppercase;
}

.nav-link {
  display: flex;
  align-items: center;
  gap: var(--space-3);
  min-width: 0;
  padding: var(--space-2) var(--space-3);
  border: 1px solid transparent;
  border-radius: var(--radius-sm);
  color: var(--color-text-secondary);
  font-size: var(--font-size-sm);
  line-height: var(--line-tight);
  transition: background var(--duration-fast) var(--ease-out),
    color var(--duration-fast) var(--ease-out);
}

.nav-link:hover {
  color: var(--color-text-primary);
  background: var(--color-surface-muted);
}

.nav-link.active {
  background: var(--color-accent-soft);
  color: var(--color-accent);
  font-weight: var(--font-weight-semibold);
  box-shadow: inset 3px 0 0 var(--color-accent);
}

.nav-glyph {
  display: grid;
  place-items: center;
  width: 25px;
  height: 25px;
  flex: 0 0 auto;
  border-radius: var(--radius-sm);
  background: var(--color-surface-muted);
  color: var(--color-text-secondary);
  font-size: var(--font-size-xs);
  font-weight: var(--font-weight-semibold);
}

.nav-link.active .nav-glyph {
  background: var(--color-accent);
  color: var(--color-text-on-accent);
}

.nav-link-sub {
  padding-top: var(--space-1);
  padding-bottom: var(--space-1);
  color: var(--color-text-secondary);
}

.nav-glyph-dimension {
  background: transparent;
}

.nav-label {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.sidebar-footer {
  margin-top: auto;
  padding: var(--space-4) var(--space-2) 0;
  border-top: 1px solid var(--color-border);
}

.phase-badge {
  display: inline-flex;
  padding: var(--space-1) var(--space-2);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-sm);
  color: var(--color-text-tertiary);
  font-size: var(--font-size-xs);
  font-weight: var(--font-weight-semibold);
  letter-spacing: 0.08em;
}

.sidebar-footer p {
  margin: var(--space-2) 0 0;
  color: var(--color-text-tertiary);
  font-size: var(--font-size-xs);
  line-height: var(--line-normal);
}

.app-main {
  display: flex;
  flex-direction: column;
  min-width: 0;
  min-height: 100vh;
}

.topbar {
  position: sticky;
  top: 0;
  z-index: var(--z-sticky);
  display: flex;
  align-items: center;
  gap: var(--space-4);
  min-height: 64px;
  padding: var(--space-3) var(--page-gutter);
  border-bottom: 1px solid var(--color-border);
  background: var(--glass-bg);
  backdrop-filter: blur(var(--glass-blur));
  -webkit-backdrop-filter: blur(var(--glass-blur));
}

.menu-button {
  display: none;
  align-items: center;
  gap: var(--space-2);
  min-height: 36px;
  padding: var(--space-2) var(--space-3);
  border: 1px solid var(--color-border-strong);
  border-radius: var(--radius-sm);
  background: var(--color-surface-solid);
  color: var(--color-text-primary);
  font-size: var(--font-size-sm);
  font-weight: var(--font-weight-semibold);
  cursor: pointer;
}

.topbar-copy {
  min-width: 0;
}

.topbar-context {
  margin-bottom: var(--space-1);
  color: var(--color-text-tertiary);
  font-size: var(--font-size-xs);
  font-weight: var(--font-weight-medium);
  letter-spacing: 0.05em;
}

.topbar-copy h2 {
  font-size: var(--font-size-lg);
}

.topbar-status {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  margin-left: auto;
  color: var(--color-text-tertiary);
  font-size: var(--font-size-xs);
  white-space: nowrap;
}

.live-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--color-success);
  box-shadow: 0 0 0 3px color-mix(in srgb, var(--color-success) 14%, transparent);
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
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  gap: var(--space-2) var(--space-5);
  padding: 0 var(--page-gutter) var(--space-6);
  color: var(--color-text-tertiary);
  font-size: var(--font-size-xs);
  line-height: var(--line-normal);
}

.nav-backdrop {
  position: fixed;
  inset: 0;
  z-index: var(--z-overlay);
  border: 0;
  background: var(--color-overlay);
  cursor: pointer;
}

.fade-enter-active,
.fade-leave-active {
  transition: opacity var(--duration-fast) var(--ease-out);
}

.fade-enter-from,
.fade-leave-to {
  opacity: 0;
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

@media (prefers-reduced-motion: reduce) {
  .page-enter-active,
  .page-leave-active {
    transition: none;
  }

  .page-enter-from,
  .page-leave-to {
    opacity: 1;
    translate: none;
  }
}

@media (max-width: 900px) {
  .app-layout {
    grid-template-columns: 1fr;
  }

  .sidebar {
    position: fixed;
    left: 0;
    top: 0;
    width: min(86vw, 292px);
    transform: translateX(-105%);
    transition: transform var(--duration-base) var(--ease-out);
    box-shadow: var(--shadow-float);
  }

  .sidebar.open {
    transform: translateX(0);
  }

  .menu-button {
    display: inline-flex;
  }
}

@media (max-width: 560px) {
  .topbar {
    min-height: 56px;
    padding-top: var(--space-2);
    padding-bottom: var(--space-2);
  }

  .topbar-copy h2 {
    font-size: var(--font-size-md);
  }

  .topbar-status {
    font-size: var(--font-size-xs);
  }

  .topbar-status span:last-child {
    display: none;
  }

  .app-content {
    padding-top: var(--space-5);
    padding-bottom: var(--space-6);
  }
}
</style>
