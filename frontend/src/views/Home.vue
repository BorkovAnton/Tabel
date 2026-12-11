<template>
  <v-container>
    <!-- Заголовок и кнопка добавления -->
    <div class="d-flex align-center justify-space-between mb-6">
      <h1 class="text-h4" style="color: #2d5a3d; font-weight: bold;">
        <v-icon start color="#2d5a3d">mdi-newspaper-variant</v-icon>
        Новости
      </h1>
      <v-btn
        v-if="auth.isAdmin"
        color="#2d5a3d"
        prepend-icon="mdi-plus"
        @click="openCreateDialog"
      >
        Добавить новость
      </v-btn>
    </div>

    <!-- Лента новостей -->
    <div v-if="loading" class="text-center pa-8">
      <v-progress-circular indeterminate color="#2d5a3d" size="64" />
    </div>

    <div v-else-if="news.length === 0" class="text-center pa-8">
      <v-icon size="64" color="grey-lighten-1">mdi-newspaper-variant-outline</v-icon>
      <p class="text-h6 text-grey mt-4">Новостей пока нет</p>
      <p v-if="auth.isAdmin" class="text-body-2 text-grey">
        Нажмите "Добавить новость", чтобы создать первую публикацию
      </p>
    </div>

    <div v-else>
      <v-card
        v-for="item in news"
        :key="item.id"
        class="mb-4"
        elevation="2"
      >
        <v-card-text class="pa-4">
          <!-- Дата и автор -->
          <div class="d-flex align-center text-caption text-grey mb-2">
            <v-icon size="small" class="mr-1">mdi-calendar</v-icon>
            {{ formatDate(item.published_at || item.created_at) }}
            <v-icon size="small" class="ml-4 mr-1">mdi-account</v-icon>
            {{ item.author_name || 'Администратор' }}
          </div>

          <!-- Заголовок -->
          <h2 class="text-h6 mb-2" style="color: #2d5a3d;">{{ item.title }}</h2>

          <!-- Фото -->
          <v-img
            v-if="item.image_path"
            :src="getImageUrl(item.image_path)"
            max-height="400"
            contain
            class="mb-3 rounded"
            @click="openImageDialog(item.image_path)"
            style="cursor: pointer;"
          />

          <!-- Текст -->
          <p class="text-body-1" style="white-space: pre-wrap;">{{ item.content }}</p>
        </v-card-text>

        <!-- Кнопки редактирования/удаления (только админ) -->
        <v-card-actions v-if="auth.isAdmin" class="pa-2 pt-0">
          <v-spacer />
          <v-btn
            variant="text"
            size="small"
            prepend-icon="mdi-pencil"
            @click="openEditDialog(item)"
          >
            Редактировать
          </v-btn>
          <v-btn
            variant="text"
            size="small"
            prepend-icon="mdi-delete"
            color="error"
            @click="confirmDelete(item)"
          >
            Удалить
          </v-btn>
        </v-card-actions>
      </v-card>

      <!-- Пагинация -->
      <div class="d-flex justify-center mt-6">
        <v-pagination
          v-model="page"
          :length="totalPages"
          :total-visible="7"
          color="#2d5a3d"
          @update:model-value="loadNews"
        />
      </div>
    </div>

    <!-- Диалог создания/редактирования -->
    <v-dialog v-model="dialog" max-width="600">
      <v-card>
        <v-card-title class="text-h6" style="color: #2d5a3d;">
          {{ isEditing ? 'Редактировать новость' : 'Новая новость' }}
        </v-card-title>
        <v-card-text>
          <v-form ref="formRef" @submit.prevent="saveNews">
            <v-text-field
              v-model="form.title"
              label="Заголовок"
              :rules="[v => !!v || 'Заголовок обязателен']"
              required
              class="mb-3"
            />
            <v-textarea
              v-model="form.content"
              label="Текст новости"
              :rules="[v => !!v || 'Текст обязателен']"
              required
              rows="6"
              auto-grow
              class="mb-3"
            />
            <v-text-field
              v-model="form.published_at"
              label="Дата публикации (необязательно)"
              type="datetime-local"
              hint="Если не указана — используется текущая дата"
              persistent-hint
              class="mb-3"
            />
            <v-file-input
              v-model="form.image"
              label="Фото (необязательно)"
              accept="image/*"
              prepend-icon="mdi-camera"
              show-size
              clearable
            />
            <v-img
              v-if="form.imagePreview"
              :src="form.imagePreview"
              max-height="200"
              contain
              class="mb-3 rounded"
            />
          </v-form>
        </v-card-text>
        <v-card-actions>
          <v-spacer />
          <v-btn variant="text" @click="dialog = false">Отмена</v-btn>
          <v-btn color="#2d5a3d" :loading="saving" @click="saveNews">
            {{ isEditing ? 'Сохранить' : 'Создать' }}
          </v-btn>
        </v-card-actions>
      </v-card>
    </v-dialog>

    <!-- Диалог просмотра фото -->
    <v-dialog v-model="imageDialog" max-width="800">
      <v-img :src="imageDialogUrl" contain />
    </v-dialog>

    <!-- Диалог подтверждения удаления -->
    <v-dialog v-model="deleteDialog" max-width="400">
      <v-card>
        <v-card-title class="text-h6">Удалить новость?</v-card-title>
        <v-card-text>
          Это действие нельзя отменить.
        </v-card-text>
        <v-card-actions>
          <v-spacer />
          <v-btn variant="text" @click="deleteDialog = false">Отмена</v-btn>
          <v-btn color="error" :loading="deleting" @click="deleteNews">Удалить</v-btn>
        </v-card-actions>
      </v-card>
    </v-dialog>
  </v-container>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import api from '../api'
import { auth } from '../auth'

const news = ref([])
const loading = ref(false)
const page = ref(1)
const totalPages = ref(1)
const perPage = 10

const dialog = ref(false)
const isEditing = ref(false)
const editingId = ref(null)
const saving = ref(false)
const formRef = ref(null)

const form = ref({
  title: '',
  content: '',
  published_at: '',
  image: null,
  imagePreview: null,
})

const deleteDialog = ref(false)
const deleting = ref(false)
const deleteItem = ref(null)

const imageDialog = ref(false)
const imageDialogUrl = ref('')

function getImageUrl(path) {
  if (!path) return ''
  if (path.startsWith('http')) return path
  const baseURL = api.defaults.baseURL || 'http://localhost:8000'
  return `${baseURL}/${path}`
}

function formatDate(dateStr) {
  if (!dateStr) return ''
  const d = new Date(dateStr)
  return d.toLocaleDateString('ru-RU', {
    day: '2-digit',
    month: 'long',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}

function toLocalDatetimeString(date) {
  if (!date) return ''
  const d = new Date(date)
  const pad = (n) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`
}

async function loadNews() {
  loading.value = true
  try {
    const { data } = await api.get('/news/', {
      params: { page: page.value, per_page: perPage }
    })
    news.value = data.items
    totalPages.value = data.pages
  } catch (e) {
    console.error('Ошибка загрузки новостей:', e)
  } finally {
    loading.value = false
  }
}

function openCreateDialog() {
  isEditing.value = false
  editingId.value = null
  form.value = {
    title: '',
    content: '',
    published_at: toLocalDatetimeString(new Date()),
    image: null,
    imagePreview: null,
  }
  dialog.value = true
}

function openEditDialog(item) {
  isEditing.value = true
  editingId.value = item.id
  form.value = {
    title: item.title,
    content: item.content,
    published_at: toLocalDatetimeString(item.published_at || item.created_at),
    image: null,
    imagePreview: item.image_path ? getImageUrl(item.image_path) : null,
  }
  dialog.value = true
}

async function saveNews() {
  if (!form.value.title.trim() || !form.value.content.trim()) {
    return
  }

  saving.value = true
  try {
    const formData = new FormData()
    formData.append('title', form.value.title)
    formData.append('content', form.value.content)
    if (form.value.published_at) {
      formData.append('published_at', form.value.published_at)
    }
    if (form.value.image) {
      formData.append('image', form.value.image)
    }

    if (isEditing.value) {
      await api.put(`/news/${editingId.value}`, formData, {
        headers: { 'Content-Type': 'multipart/form-data' }
      })
    } else {
      await api.post('/news/', formData, {
        headers: { 'Content-Type': 'multipart/form-data' }
      })
    }

    dialog.value = false
    await loadNews()
  } catch (e) {
    console.error('Ошибка сохранения:', e)
    alert(e.response?.data?.detail || 'Ошибка сохранения новости')
  } finally {
    saving.value = false
  }
}

function confirmDelete(item) {
  deleteItem.value = item
  deleteDialog.value = true
}

async function deleteNews() {
  if (!deleteItem.value) return
  deleting.value = true
  try {
    await api.delete(`/news/${deleteItem.value.id}`)
    deleteDialog.value = false
    deleteItem.value = null
    await loadNews()
  } catch (e) {
    console.error('Ошибка удаления:', e)
    alert(e.response?.data?.detail || 'Ошибка удаления новости')
  } finally {
    deleting.value = false
  }
}

function openImageDialog(path) {
  imageDialogUrl.value = getImageUrl(path)
  imageDialog.value = true
}

onMounted(() => {
  loadNews()
})
</script>

<style scoped>
.v-card {
  border: 2px solid #e0e0e0 !important;
  border-radius: 12px !important;
  transition: all 0.2s ease;
  background: white;
  margin-bottom: 20px;
}

.v-card:hover {
  border-color: #2d5a3d !important;
  box-shadow: 0 4px 12px rgba(45, 90, 61, 0.15) !important;
  transform: translateY(-2px);
}

.v-card-text {
  padding: 20px !important;
}

.v-card-actions {
  border-top: 1px solid #f0f0f0 !important;
  padding: 12px 20px !important;
}
</style>
