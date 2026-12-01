<template>
  <nav class="navbar">
    <div class="container navbar-content">
      <div class="navbar-brand">
        <router-link to="/" class="brand-link">
          <h1 class="brand-title">DuoClean Energy</h1>
        </router-link>
      </div>

      <div class="navbar-menu">
        <router-link to="/" class="nav-link">Dashboard</router-link>

        <div v-if="authStore.isAdmin" class="nav-dropdown">
          <button class="nav-link">Admin</button>
          <div class="dropdown-content">
            <router-link to="/admin/users" class="dropdown-link">Users</router-link>
            <router-link to="/admin/devices" class="dropdown-link">Devices</router-link>
          </div>
        </div>

        <div class="nav-user">
          <span class="user-name">{{ authStore.currentUser?.username }}</span>
          <button @click="showPasswordModal = true" class="btn btn-secondary btn-sm">Change Password</button>
          <button @click="handleLogout" class="btn btn-secondary btn-sm">Logout</button>
        </div>
      </div>
    </div>

    <!-- Change Password Modal -->
    <div v-if="showPasswordModal" class="modal" @click.self="closePasswordModal">
      <div class="modal-content">
        <h3>Change Password</h3>

        <div v-if="passwordError" class="error-banner">{{ passwordError }}</div>
        <div v-if="passwordSuccess" class="success-banner">Password changed successfully.</div>

        <form @submit.prevent="submitPasswordChange">
          <div class="form-group">
            <label class="form-label">Current password</label>
            <input v-model="passwordForm.current_password" type="password" class="form-input" required />
          </div>

          <div class="form-group">
            <label class="form-label">New password</label>
            <input v-model="passwordForm.new_password" type="password" class="form-input" required minlength="8" />
          </div>

          <div class="form-group">
            <label class="form-label">Confirm new password</label>
            <input v-model="passwordForm.confirm_password" type="password" class="form-input" required minlength="8" />
          </div>

          <div class="modal-actions">
            <button type="button" @click="closePasswordModal" class="btn btn-secondary">Cancel</button>
            <button type="submit" class="btn btn-primary" :disabled="changingPassword">
              {{ changingPassword ? 'Saving...' : 'Save' }}
            </button>
          </div>
        </form>
      </div>
    </div>
  </nav>
</template>

<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { authAPI } from '@/services/api'

const router = useRouter()
const authStore = useAuthStore()

const showPasswordModal = ref(false)
const changingPassword = ref(false)
const passwordError = ref('')
const passwordSuccess = ref(false)
const passwordForm = ref({
  current_password: '',
  new_password: '',
  confirm_password: '',
})

const handleLogout = () => {
  authStore.logout()
  router.push('/login')
}

const closePasswordModal = () => {
  showPasswordModal.value = false
  passwordError.value = ''
  passwordSuccess.value = false
  passwordForm.value = { current_password: '', new_password: '', confirm_password: '' }
}

const submitPasswordChange = async () => {
  passwordError.value = ''
  passwordSuccess.value = false

  if (passwordForm.value.new_password !== passwordForm.value.confirm_password) {
    passwordError.value = 'New passwords do not match'
    return
  }

  changingPassword.value = true
  try {
    await authAPI.changePassword({
      current_password: passwordForm.value.current_password,
      new_password: passwordForm.value.new_password,
    })
    passwordSuccess.value = true
    passwordForm.value = { current_password: '', new_password: '', confirm_password: '' }
  } catch (err) {
    passwordError.value = err.response?.data?.detail || 'Failed to change password'
  } finally {
    changingPassword.value = false
  }
}
</script>

<style scoped>
.navbar {
  background: white;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.1);
  position: sticky;
  top: 0;
  z-index: 100;
}

.navbar-content {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 16px 20px;
}

.navbar-brand {
  flex-shrink: 0;
}

.brand-link {
  text-decoration: none;
}

.brand-title {
  font-size: 20px;
  font-weight: 700;
  color: #1f2937;
  margin: 0;
}

.navbar-menu {
  display: flex;
  align-items: center;
  gap: 24px;
}

.nav-link {
  color: #374151;
  text-decoration: none;
  font-weight: 500;
  font-size: 14px;
  padding: 8px 12px;
  border-radius: 4px;
  transition: all 0.2s;
  background: none;
  border: none;
  cursor: pointer;
}

.nav-link:hover {
  color: #2563eb;
  background-color: #eff6ff;
}

.nav-dropdown {
  position: relative;
}

.dropdown-content {
  display: none;
  position: absolute;
  top: 100%;
  left: 0;
  background: white;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.1);
  border-radius: 4px;
  min-width: 150px;
  margin-top: 4px;
}

.nav-dropdown:hover .dropdown-content {
  display: block;
}

.dropdown-link {
  display: block;
  padding: 12px 16px;
  color: #374151;
  text-decoration: none;
  font-size: 14px;
  transition: all 0.2s;
}

.dropdown-link:hover {
  background-color: #f3f4f6;
  color: #2563eb;
}

.nav-user {
  display: flex;
  align-items: center;
  gap: 12px;
}

.user-name {
  font-size: 14px;
  color: #6b7280;
  font-weight: 500;
}

.btn-sm {
  padding: 6px 12px;
  font-size: 13px;
}

.modal {
  position: fixed;
  top: 0;
  left: 0;
  width: 100%;
  height: 100%;
  background-color: rgba(0, 0, 0, 0.5);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 1000;
}

.modal-content {
  background: white;
  border-radius: 8px;
  padding: 32px;
  width: 100%;
  max-width: 500px;
  max-height: 90vh;
  overflow-y: auto;
}

.modal-content h3 {
  margin: 0 0 24px 0;
  font-size: 24px;
  color: #1f2937;
}

.modal-actions {
  display: flex;
  gap: 12px;
  justify-content: flex-end;
  margin-top: 24px;
}

.error-banner {
  background-color: #fee2e2;
  color: #991b1b;
  padding: 16px;
  border-radius: 8px;
  margin-bottom: 24px;
}

.success-banner {
  background-color: #d1fae5;
  color: #065f46;
  padding: 16px;
  border-radius: 8px;
  margin-bottom: 24px;
}
</style>
