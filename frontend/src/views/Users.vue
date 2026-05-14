<script setup>
import { ref, reactive, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { userApi } from '@/api/user'
import { useAuthStore } from '@/stores/auth'

const authStore = useAuthStore()
const loading = ref(false)
const userList = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(20)
const search = ref('')

// 对话框状态
const dialogVisible = ref(false)
const dialogTitle = ref('')
const dialogMode = ref('') // 'create' | 'edit' | 'reset-password'
const formLoading = ref(false)

// 表单数据
const form = reactive({
  id: null,
  username: '',
  email: '',
  password: '',
  is_active: true,
  role: 'user'
})

// 表单验证规则
const rules = {
  username: [
    { required: true, message: '请输入用户名', trigger: 'blur' },
    { min: 3, max: 50, message: '用户名长度在3-50个字符', trigger: 'blur' }
  ],
  email: [
    { required: true, message: '请输入邮箱', trigger: 'blur' },
    { type: 'email', message: '请输入正确的邮箱格式', trigger: 'blur' }
  ],
  password: [
    { required: true, message: '请输入密码', trigger: 'blur' },
    { min: 6, max: 100, message: '密码长度在6-100个字符', trigger: 'blur' }
  ]
}

const formRef = ref(null)

// 加载用户列表
const loadUsers = async () => {
  loading.value = true
  try {
    const response = await userApi.getUsers({
      page: page.value,
      page_size: pageSize.value,
      search: search.value || undefined
    })
    userList.value = response.items || []
    total.value = response.total || 0
  } catch (error) {
    ElMessage.error('加载用户列表失败')
    console.error(error)
  } finally {
    loading.value = false
  }
}

// 搜索
const handleSearch = () => {
  page.value = 1
  loadUsers()
}

// 重置搜索
const resetSearch = () => {
  search.value = ''
  page.value = 1
  loadUsers()
}

// 分页变更
const handlePageChange = (val) => {
  page.value = val
  loadUsers()
}

// 打开创建用户对话框
const openCreateDialog = () => {
  dialogMode.value = 'create'
  dialogTitle.value = '创建用户'
  form.id = null
  form.username = ''
  form.email = ''
  form.password = ''
  form.is_active = true
  form.role = 'user'
  dialogVisible.value = true
}

// 打开编辑用户对话框
const openEditDialog = (user) => {
  dialogMode.value = 'edit'
  dialogTitle.value = '编辑用户'
  form.id = user.id
  form.username = user.username
  form.email = user.email
  form.password = ''
  form.is_active = user.is_active
  form.role = user.role
  dialogVisible.value = true
}

// 打开重置密码对话框
const openResetPasswordDialog = (user) => {
  dialogMode.value = 'reset-password'
  dialogTitle.value = `重置密码 - ${user.username}`
  form.id = user.id
  form.username = user.username
  form.password = ''
  dialogVisible.value = true
}

// 提交表单
const submitForm = async () => {
  const valid = await formRef.value.validate().catch(() => false)
  if (!valid) return

  formLoading.value = true
  try {
    if (dialogMode.value === 'create') {
      await userApi.createUser({
        username: form.username,
        email: form.email,
        password: form.password,
        is_active: form.is_active,
        role: form.role
      })
      ElMessage.success('用户创建成功')
    } else if (dialogMode.value === 'edit') {
      await userApi.updateUser(form.id, {
        username: form.username,
        email: form.email,
        is_active: form.is_active,
        role: form.role
      })
      ElMessage.success('用户更新成功')
    } else if (dialogMode.value === 'reset-password') {
      await userApi.resetPassword(form.id, {
        password: form.password
      })
      ElMessage.success('密码重置成功')
    }
    dialogVisible.value = false
    loadUsers()
  } catch (error) {
    const msg = error.response?.data?.detail || '操作失败'
    ElMessage.error(msg)
    console.error(error)
  } finally {
    formLoading.value = false
  }
}

// 删除用户
const handleDelete = async (user) => {
  if (user.id === authStore.user?.id) {
    ElMessage.warning('不能删除自己')
    return
  }

  try {
    await ElMessageBox.confirm(
      `确定要删除用户 "${user.username}" 吗？该用户的所有视频数据也会被删除。`,
      '确认删除',
      {
        confirmButtonText: '删除',
        cancelButtonText: '取消',
        type: 'warning'
      }
    )

    await userApi.deleteUser(user.id)
    ElMessage.success('用户已删除')
    loadUsers()
  } catch (error) {
    if (error !== 'cancel') {
      const msg = error.response?.data?.detail || '删除失败'
      ElMessage.error(msg)
    }
  }
}

// 判断是否使用密码验证规则
const passwordRules = (rule, value, callback) => {
  if (dialogMode.value === 'create' || dialogMode.value === 'reset-password') {
    if (!value) {
      callback(new Error('请输入密码'))
    } else if (value.length < 6) {
      callback(new Error('密码长度不能少于6个字符'))
    } else {
      callback()
    }
  } else {
    callback()
  }
}

onMounted(() => {
  loadUsers()
})
</script>

<template>
  <div class="users-page">
    <div class="page-header">
      <h1 class="page-title">用户管理</h1>
      <el-button type="primary" @click="openCreateDialog">
        <el-icon><Plus /></el-icon>
        创建用户
      </el-button>
    </div>

    <!-- 搜索栏 -->
    <el-card class="search-card">
      <el-form :inline="true">
        <el-form-item label="搜索">
          <el-input
            v-model="search"
            placeholder="用户名/邮箱"
            clearable
            @keyup.enter="handleSearch"
          />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="handleSearch">搜索</el-button>
          <el-button @click="resetSearch">重置</el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <!-- 用户列表 -->
    <el-card v-loading="loading">
      <el-table :data="userList" stripe style="width: 100%">
        <el-table-column prop="id" label="ID" width="70" align="center" />

        <el-table-column prop="username" label="用户名" min-width="140" />

        <el-table-column prop="email" label="邮箱" min-width="200" />

        <el-table-column prop="role" label="角色" width="120" align="center">
          <template #default="{ row }">
            <el-tag :type="row.role === 'superadmin' ? 'warning' : 'info'" size="small">
              {{ row.role === 'superadmin' ? '超级管理员' : '一般用户' }}
            </el-tag>
          </template>
        </el-table-column>

        <el-table-column prop="is_active" label="状态" width="100" align="center">
          <template #default="{ row }">
            <el-tag :type="row.is_active ? 'success' : 'danger'" size="small">
              {{ row.is_active ? '启用' : '禁用' }}
            </el-tag>
          </template>
        </el-table-column>

        <el-table-column prop="created_at" label="创建时间" width="180">
          <template #default="{ row }">
            {{ new Date(row.created_at).toLocaleString('zh-CN') }}
          </template>
        </el-table-column>

        <el-table-column label="操作" width="250" fixed="right">
          <template #default="{ row }">
            <el-button size="small" @click="openEditDialog(row)">编辑</el-button>
            <el-button
              size="small"
              @click="openResetPasswordDialog(row)"
            >
              重置密码
            </el-button>
            <el-button
              size="small"
              type="danger"
              @click="handleDelete(row)"
            >
              删除
            </el-button>
          </template>
        </el-table-column>
      </el-table>

      <!-- 分页 -->
      <div class="pagination-wrapper">
        <el-pagination
          v-model:current-page="page"
          v-model:page-size="pageSize"
          :total="total"
          layout="total, prev, pager, next"
          @current-change="handlePageChange"
        />
      </div>
    </el-card>

    <!-- 创建/编辑对话框 -->
    <el-dialog
      v-model="dialogVisible"
      :title="dialogTitle"
      width="500px"
      :close-on-click-modal="false"
    >
      <el-form
        ref="formRef"
        :model="form"
        :rules="rules"
        label-width="100px"
        @keyup.enter="submitForm"
      >
        <template v-if="dialogMode !== 'reset-password'">
          <el-form-item label="用户名" prop="username">
            <el-input v-model="form.username" placeholder="3-50个字符" />
          </el-form-item>

          <el-form-item label="邮箱" prop="email">
            <el-input v-model="form.email" placeholder="user@example.com" />
          </el-form-item>

          <el-form-item label="状态">
            <el-switch v-model="form.is_active" active-text="启用" inactive-text="禁用" />
          </el-form-item>

          <el-form-item label="角色">
            <el-select v-model="form.role">
              <el-option label="一般用户" value="user" />
              <el-option label="超级管理员" value="superadmin" />
            </el-select>
          </el-form-item>
        </template>

        <el-form-item
          :label="dialogMode === 'reset-password' ? '新密码' : '密码'"
          prop="password"
          :rules="[{ validator: passwordRules, trigger: 'blur' }]"
        >
          <el-input
            v-model="form.password"
            type="password"
            show-password
            :placeholder="dialogMode === 'edit' ? '留空则不修改密码' : '至少6个字符'"
          />
        </el-form-item>
      </el-form>

      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="formLoading" @click="submitForm">
          确认
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.users-page {
  max-width: 1200px;
  margin: 0 auto;
}

.page-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 20px;
}

.page-title {
  margin: 0;
  color: #303133;
}

.search-card {
  margin-bottom: 20px;
}

.pagination-wrapper {
  margin-top: 20px;
  display: flex;
  justify-content: center;
}
</style>
