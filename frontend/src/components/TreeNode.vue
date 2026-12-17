<template>
  <div>
    <!-- Сам узел -->
    <div
      :style="{
        display: 'flex',
        alignItems: 'center',
        padding: '10px',
        paddingLeft: (depth * 40 + 10) + 'px',
        cursor: 'pointer',
        borderBottom: '1px solid #f0f0f0',
        backgroundColor: hover ? '#f5f5f5' : 'transparent'
      }"
      @mouseenter="hover = true"
      @mouseleave="hover = false"
    >
      <span
        v-if="node.children && node.children.length > 0"
        @click.stop="$emit('toggle', node)"
        style="margin-right: 8px; cursor: pointer; width: 20px; user-select: none;"
      >
        {{ node.expanded ? '▼' : '▶' }}
      </span>
      <span v-else style="width: 20px; display: inline-block;"></span>

      <span style="margin-right: 8px;">📁</span>

      <div style="flex-grow: 1;">
        <strong>{{ node.name }}</strong>
        <span style="color: gray; margin-left: 8px;">({{ node.employee_count }} сотр.)</span>
      </div>

      <button
        @click.stop="showEmployees = !showEmployees"
        style="background: none; border: none; cursor: pointer; margin-right: 8px; font-size: 16px;"
        title="Показать сотрудников"
      >
        👥
      </button>
      <button
        @click.stop="$emit('edit', node)"
        style="background: none; border: none; cursor: pointer; margin-right: 8px; font-size: 16px;"
        title="Редактировать"
      >
        ✏️
      </button>
      <button
        @click.stop="$emit('delete', node)"
        style="background: none; border: none; cursor: pointer; font-size: 16px;"
        title="Удалить"
      >
        🗑️
      </button>
    </div>

    <!-- Список сотрудников -->
    <div v-if="showEmployees">
      <EmployeeList
        :department-id="node.id"
        @updated="$emit('employees-changed', node)"
      />
    </div>

    <!-- Дочерние узлы (рекурсия) -->
    <div v-if="node.expanded && node.children && node.children.length > 0">
      <TreeNode
        v-for="child in node.children"
        :key="child.id"
        :node="child"
        :depth="depth + 1"
        @toggle="$emit('toggle', $event)"
        @edit="$emit('edit', $event)"
        @delete="$emit('delete', $event)"
      />
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import EmployeeList from './EmployeeList.vue'

defineProps({
  node: { type: Object, required: true },
  depth: { type: Number, default: 0 }
})

defineEmits(['toggle', 'edit', 'delete', 'employees-changed'])

const hover = ref(false)
const showEmployees = ref(false)
</script>