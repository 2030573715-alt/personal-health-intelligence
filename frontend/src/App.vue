<script setup lang="ts">
import { ElTag } from 'element-plus'

import HealthStatus from './components/HealthStatus.vue'
</script>

<template>
  <main class="app-shell">
    <header class="app-header">
      <div class="header-copy">
        <p class="eyebrow">PERSONAL HEALTH INTELLIGENCE</p>
        <h1>个人健康智能分析系统</h1>
        <p class="subtitle">Phase 1 · 工程骨架与前后端连通验证</p>
      </div>
      <el-tag type="info" effect="plain">V2.0 MVP</el-tag>
    </header>

    <HealthStatus />

    <section class="phase-note">
      <h2>当前阶段</h2>
      <p>
        Phase 1 只验证项目骨架与前后端健康检查；数据导入、SQLite、趋势评估和 AI
        将在后续阶段实现。当前未导入任何健康原始数据。
      </p>
    </section>
  </main>
</template>

<style scoped>
.app-shell {
  width: min(100% - 32px, 980px);
  margin: 0 auto;
  padding: 48px 0 64px;
  display: grid;
  gap: 24px;
}

.app-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 24px;
  padding: 8px 2px 12px;
}

.header-copy {
  display: grid;
  gap: 8px;
}

.eyebrow {
  color: #2f6bff;
  font-size: 11px;
  font-weight: 800;
  letter-spacing: 0.18em;
}

h1 {
  font-size: clamp(30px, 5vw, 46px);
  line-height: 1.18;
  letter-spacing: -0.03em;
}

.subtitle {
  color: #60708d;
  font-size: 14px;
}

.phase-note {
  background: #ffffff;
  border: 1px solid #e3eaf5;
  border-radius: 18px;
  padding: 22px 24px;
}

.phase-note h2 {
  font-size: 16px;
  margin-bottom: 8px;
}

.phase-note p {
  color: #60708d;
  font-size: 14px;
  line-height: 1.7;
}

@media (max-width: 600px) {
  .app-shell {
    padding-top: 28px;
  }

  .app-header {
    flex-direction: column;
  }
}
</style>
