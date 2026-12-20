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

.sidebar {
  position: sticky;
  top: 0;
  z-index: 30;
  display: flex;
  flex-direction: column;
  gap: 17px;
  height: 100vh;
  overflow-y: auto;
  padding: 24px 14px 18px;
  color: #d5e2f5;
  background:
    radial-gradient(circle at 0% 0%, rgba(76, 137, 240, 0.27), transparent 34%),
    linear-gradient(180deg, #0b203a 0%, #0a1b30 100%);
}

.brand {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 0 8px;
  color: #ffffff;
}

.brand-mark {
  display: grid;
  place-items: center;
  width: 38px;
  height: 38px;
  flex: 0 0 auto;
  border-radius: 12px;
  background: linear-gradient(145deg, #3a7ff0, #1c50af);
  color: #ffffff;
  font-size: 12px;
  font-weight: 800;
  letter-spacing: -0.05em;
  box-shadow: 0 6px 16px rgba(26, 79, 175, 0.35);
}

.brand-copy {
  display: grid;
  gap: 2px;
  min-width: 0;
  font-size: 13px;
  line-height: 1.2;
}

.brand-copy strong {
  font-weight: 750;
}

.brand-copy small {
  color: #8ea6c6;
  font-size: 10px;
  letter-spacing: 0.08em;
  text-transform: uppercase;
}

.sidebar-note {
  margin: -7px 8px 0;
  color: #7f97b6;
  font-size: 10px;
  line-height: 1.5;
}

.nav-group {
  display: grid;
  gap: 3px;
}

.nav-heading {
  margin: 0 9px 5px;
  color: #7190b4;
  font-size: 10px;
  font-weight: 800;
  letter-spacing: 0.14em;
  text-transform: uppercase;
}

.nav-link {
  display: flex;
  align-items: center;
  gap: 9px;
  min-width: 0;
  padding: 8px 9px;
  border: 1px solid transparent;
  border-radius: 10px;
  color: #b4c7de;
  font-size: 12px;
  line-height: 1.35;
  transition: background 0.15s ease, color 0.15s ease, border-color 0.15s ease;
}

.nav-link:hover {
  color: #ffffff;
  background: rgba(92, 145, 230, 0.15);
}

.nav-link.active {
  border-color: rgba(124, 172, 249, 0.2);
  background: rgba(73, 130, 226, 0.24);
  color: #ffffff;
  box-shadow: inset 3px 0 0 #6da2f4;
}

.nav-glyph {
  display: grid;
  place-items: center;
  width: 25px;
  height: 25px;
  flex: 0 0 auto;
  border-radius: 8px;
  background: rgba(130, 171, 236, 0.13);
  color: #c4d6ef;
  font-size: 10px;
  font-weight: 800;
}

.nav-link.active .nav-glyph {
  background: rgba(137, 182, 250, 0.3);
  color: #ffffff;
}

.nav-link-sub {
  padding-top: 5px;
  padding-bottom: 5px;
  color: #98b0cd;
}

.nav-glyph-dimension {
  font-size: 11px;
  background: rgba(130, 171, 236, 0.08);
}

.nav-label {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.sidebar-footer {
  margin-top: auto;
  padding: 16px 8px 0;
  border-top: 1px solid rgba(132, 167, 218, 0.18);
}

.phase-badge {
  display: inline-flex;
  padding: 4px 7px;
  border: 1px solid rgba(133, 181, 251, 0.2);
  border-radius: 6px;
  color: #a8c6f0;
  font-size: 9px;
  font-weight: 800;
  letter-spacing: 0.14em;
}

.sidebar-footer p {
  margin: 8px 0 0;
  color: #7491b4;
  font-size: 10px;
  line-height: 1.55;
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
  z-index: 20;
  display: flex;
  align-items: center;
  gap: 14px;
  min-height: 63px;
  padding: 11px clamp(18px, 3vw, 36px);
  border-bottom: 1px solid rgba(215, 227, 243, 0.9);
  background: rgba(242, 246, 251, 0.9);
  backdrop-filter: blur(12px);
}

.menu-button {
  display: none;
  align-items: center;
  gap: 6px;
  min-height: 34px;
  padding: 6px 10px;
  border: 1px solid #c6d6eb;
  border-radius: 9px;
  background: #ffffff;
  color: #2c4f82;
  font-size: 12px;
  font-weight: 700;
  cursor: pointer;
}

.topbar-copy {
  min-width: 0;
}

.topbar-context {
  margin-bottom: 3px;
  color: #8393a8;
  font-size: 10px;
  font-weight: 600;
  letter-spacing: 0.05em;
}

.topbar-copy h2 {
  color: #18304d;
  font-size: 16px;
  line-height: 1.25;
}

.topbar-status {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-left: auto;
  color: #71839a;
  font-size: 11px;
  white-space: nowrap;
}

.live-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: #2ca472;
  box-shadow: 0 0 0 3px rgba(44, 164, 114, 0.12);
}

.app-content {
  flex: 1;
  width: 100%;
  max-width: 1450px;
  margin: 0 auto;
  padding: clamp(22px, 3vw, 36px);
}

.not-found {
  display: grid;
  justify-items: start;
  gap: 11px;
  max-width: 640px;
  margin-top: 30px;
}

.not-found-code {
  color: #7b93b7;
  font-size: 12px;
  font-weight: 800;
  letter-spacing: 0.15em;
}

.not-found h1 {
  color: #1a3456;
  font-size: 30px;
}

.not-found p {
  color: #6f8097;
  line-height: 1.6;
}

.app-footer {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  gap: 8px 20px;
  padding: 0 clamp(18px, 3vw, 36px) 24px;
  color: #93a1b3;
  font-size: 10px;
  line-height: 1.5;
}

.nav-backdrop {
  position: fixed;
  inset: 0;
  z-index: 25;
  border: 0;
  background: rgba(6, 20, 39, 0.48);
  cursor: pointer;
}

.fade-enter-active,
.fade-leave-active {
  transition: opacity 0.15s ease;
}

.fade-enter-from,
.fade-leave-to {
  opacity: 0;
}

/* a page change is a short rise, not a cut; nothing under reduced motion */
.page-enter-active {
  transition: opacity 220ms ease, translate 220ms ease;
}

.page-leave-active {
  transition: opacity 140ms ease;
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
    transition: transform 0.2s ease;
    box-shadow: 16px 0 36px rgba(5, 19, 38, 0.22);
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
    padding-top: 9px;
    padding-bottom: 9px;
  }

  .topbar-copy h2 {
    font-size: 14px;
  }

  .topbar-status {
    font-size: 10px;
  }

  .topbar-status span:last-child {
    display: none;
  }

  .app-content {
    padding-top: 18px;
    padding-bottom: 24px;
  }
}
</style>
