<template>
  <div class="app-container">
    <router-view v-slot="{ Component }">
      <component :is="Component" />
    </router-view>
  </div>
</template>

<script setup></script>

<style scoped>
/* 修复布局：全屏、可滚动、不限制宽度 */
.app-container {
  width: 100%;
  min-height: 100vh;
  margin: 0;
  padding: 0;
}
</style>
