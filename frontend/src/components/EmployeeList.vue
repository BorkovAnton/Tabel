<template>
  <div style="padding: 10px 0;">
    <div v-if="loading" style="padding: 10px; color: gray;">Загрузка сотрудников...</div>
    
    <div v-else-if="employees.length === 0" style="padding: 10px; color: gray; font-style: italic;">
      Нет сотрудников в этом подразделении
    </div>
    
    <div v-else>
      <div
        v-for="emp in employees"
        :key="emp.id"
        style="display: flex; align-items: center; padding: 8px 10px 8px 20px; border-bottom: 1px solid #f0f0f0;"
      >
        <!-- Режим просмотра -->
        <template v-if="editingId !== emp.id">
          <div style="flex: 1;">
            <strong>{{ emp.full_name }}</strong>
            <span style="color: gray; margin-left: 8px; font-size: 12px;">Таб. {{ emp.tab_number }}</span>
          </div>
          <div style="flex: 1; color: gray;">{{ emp.position || '—' }}</div>
          <button
            @click="startEdit(emp)"
            style="background: none; border: none; cursor: pointer; font-size: 14px;"
            title="Редактировать"
          >
            ✏️
          </button>
        </template>

        <!-- Режим редактирования -->
        <template v-else>
          <input
            v-model="editForm.full_name"
            type="text"
            placeholder="ФИО"
            style="flex: 1; padding: 4px 8px; border: 1px solid #ccc; border-radius: 4px; margin-right: 8px;"
          />
          <input
            v-model="editForm.tab_number"
            type="text"
            placeholder="Таб. номер"
            style="width: 80px; padding: 4px 8px; border: 1px solid #ccc; border-radius: 4px; margin-right: 8px;"
          />
          <input
            v-model="editForm.position"
            type="text"
            placeholder="Должность"
            style="flex: 1; padding: 4px 8px; border: 1px solid #ccc; border-radius: 4px; margin-right: 8px;"
          />
          <button
            @click="saveEdit"
            :disabled="saving"
            style="padding: 4px 12px; border: none; background: #4caf50; color: white; border-radius: 4px; cursor: pointer; margin-right: 4px;"
          >
            ✓
          </button>
          <button
            @click="cancelEdit"
            style="padding: 4px 12px; border: 1px solid #ccc; background: white; border-radius: 4px; cursor: pointer;"
          >
            ✗
          </button>
        </template>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import api from '../api'

const props = defineProps({
  departmentId: { type: Number, required: true }
})

defineEmits(['updated'])

const employees = ref([])
const loading = ref(false)
const saving = ref(false)
const editingId = ref(null)
const editForm = ref({})

async function loadEmployees() {
  loading.value = true
  try {
    const response = await api.get('/employees/', {
      params: { department_id: props.departmentId }
    })
    employees.value = response.data
  } catch (e) {
    console.error('Ошибка загрузки сотрудников:', e)
  } finally {
    loading.value = false
  }
}

function startEdit(emp) {
  editingId.value = emp.id
  editForm.value = {
    full_name: emp.full_name,
    tab_number: emp.tab_number,
    position: emp.position
  }
}

function cancelEdit() {
  editingId.value = null
  editForm.value = {}
}

async function saveEdit() {
  saving.value = true
  try {
    await api.patch(`/employees/${editingId.value}`, editForm.value)
    editingId.value = null
    editForm.value = {}
    await loadEmployees()
    emit('updated')
  } catch (e) {
    alert(e.response?.data?.detail || 'Ошибка сохранения')
  } finally {
    saving.value = false
  }
}

onMounted(() => {
  loadEmployees()
})
</script>