<template>
  <div class="comment-section" style="margin-top: 20px; padding: 0 20px;">
    <v-textarea
      v-model="localComment"
      label="Комментарий к табелю"
      placeholder="Введите произвольные пометки..."
      rows="3"
      outlined
      density="compact"
      @blur="saveComment"
    ></v-textarea>
  </div>
</template>

<script setup>
import { ref, watch } from 'vue'
import api from '../api'

const props = defineProps({
  tabelId: { type: Number, required: true },
  initialComment: { type: String, default: '' }
})

const emit = defineEmits(['saved'])

const localComment = ref(props.initialComment)
const savedComment = ref(props.initialComment)

watch(() => props.initialComment, (newVal) => {
  localComment.value = newVal
  savedComment.value = newVal
})

async function saveComment() {
  if (localComment.value === savedComment.value) return
  try {
    await api.put(`/tabels/${props.tabelId}/comment`, {
      comment: localComment.value || null
    })
    savedComment.value = localComment.value
    emit('saved', localComment.value)
  } catch (e) {
    console.error('Ошибка сохранения комментария:', e)
  }
}
</script>