<script setup lang="ts">
import { onMounted } from 'vue'
import AppToast from './components/AppToast.vue'
import BottomNav from './components/BottomNav.vue'
import WelcomeOverlay from './components/WelcomeOverlay.vue'
import DemoBanner from './components/DemoBanner.vue'
import { demoMode, loadDemoMode } from './composables/demo'
import { welcomeVisible } from './composables/welcome'

onMounted(() => {
  void loadDemoMode()
})
</script>

<template>
  <div class="app-shell" :inert="welcomeVisible" data-test="app-shell">
    <DemoBanner v-if="demoMode" />
    <main>
      <RouterView />
    </main>
    <BottomNav />
  </div>
  <AppToast />
  <WelcomeOverlay />
</template>

