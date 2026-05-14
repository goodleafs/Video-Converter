import { ref, computed } from 'vue'
import { defineStore } from 'pinia'
import { taskApi } from '@/api/task'

export const useTaskStore = defineStore('task', () => {
  // State
  const tasks = ref([])
  const loading = ref(false)

  // Getters
  const pendingTasks = computed(() => 
    tasks.value.filter(t => t.status === 'pending' || t.status === 'processing')
  )
  
  const completedTasks = computed(() => 
    tasks.value.filter(t => t.status === 'completed')
  )

  // Actions
  const fetchTasks = async (params = {}) => {
    loading.value = true
    try {
      const response = await taskApi.getTasks(params)
      tasks.value = response
      return response
    } finally {
      loading.value = false
    }
  }

  const createTask = async (data) => {
    const response = await taskApi.createTask(data)
    return response
  }

  const cancelTask = async (id) => {
    await taskApi.cancelTask(id)
    const task = tasks.value.find(t => t.id === id)
    if (task) {
      task.status = 'cancelled'
    }
  }

  const deleteTask = async (id) => {
    await taskApi.deleteTask(id)
    tasks.value = tasks.value.filter(t => t.id !== id)
  }

  return {
    tasks,
    loading,
    pendingTasks,
    completedTasks,
    fetchTasks,
    createTask,
    cancelTask,
    deleteTask
  }
})
