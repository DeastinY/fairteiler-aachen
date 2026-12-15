<script setup lang="ts">
import { t } from '../i18n'
</script>

<template>
  <div class="demo-banner" role="note" data-test="demo-banner">
    <strong class="demo-tag">{{ t('demo.tag') }}</strong>
    <span class="demo-text">{{ t('demo.text') }}</span>
  </div>
</template>

<style scoped>
.demo-banner {
  position: sticky;
  top: 0;
  z-index: 2000;
  box-sizing: border-box;
  min-height: var(--demo-h);
  display: flex;
  align-items: center;
  gap: 10px;
  padding: calc(6px + env(safe-area-inset-top)) 14px 6px 14px;
  color: #fff;
  background: repeating-linear-gradient(
    -45deg,
    #b3261e 0 14px,
    #c8372d 14px 28px
  );
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.25);
  font-size: 13px;
  line-height: 1.3;
  font-weight: 600;
}

.demo-tag {
  flex: none;
  padding: 3px 9px;
  border: 2px solid #fff;
  border-radius: 6px;
  font-size: 16px;
  font-weight: 800;
  letter-spacing: 0.12em;
}
</style>
