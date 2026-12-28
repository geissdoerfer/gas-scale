<template>
  <div>
    <NavigationBar />

    <div class="container admin-container">
      <div class="admin-header">
        <h2 class="admin-title">Device Management</h2>
        <div class="header-actions">
          <button @click="showImportModal = true" class="btn btn-secondary">Upload CSV</button>
          <button @click="showCreateModal = true" class="btn btn-primary">+ Create Device</button>
        </div>
      </div>

      <div v-if="error" class="error-banner">
        {{ error }}
      </div>

      <div v-if="loading && !devices.length" class="loading-container">
        <div class="loading"></div>
        <p>Loading devices...</p>
      </div>

      <div v-else-if="devices.length" class="card">
        <table class="data-table">
          <thead>
            <tr>
              <th>Device ID</th>
              <th>Cylinder</th>
              <th>Tare (kg)</th>
              <th>Offset</th>
              <th>Gain</th>
              <th>Status</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="device in devices" :key="device.id">
              <td>{{ device.device_id }}</td>
              <td>{{ device.cylinder_type || 'N/A' }}</td>
              <td>{{ device.tare_kg ?? 'N/A' }}</td>
              <td>{{ device.offset }}</td>
              <td>{{ device.gain }}</td>
              <td>
                <span :class="['device-status', getStatusClass(device)]">{{ getStatus(device) }}</span>
              </td>
              <td>
                <button @click="assignDevice(device)" class="btn-icon" title="Assign to user">👤</button>
                <button @click="editCylinder(device)" class="btn-icon" title="Set cylinder">⛽</button>
                <button @click="calibrateDevice(device)" class="btn-icon" title="Calibration">🎚️</button>
                <button @click="deleteDevice(device)" class="btn-icon" title="Delete">🗑️</button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <!-- Create Device Modal -->
    <div v-if="showCreateModal" class="modal" @click.self="closeModal">
      <div class="modal-content">
        <h3>Create Device</h3>

        <form @submit.prevent="submitDevice">
          <div class="form-group">
            <label class="form-label">Device ID</label>
            <input v-model="deviceForm.device_id" type="text" class="form-input" required />
          </div>

          <div class="form-group">
            <label class="form-label">Pairing secret</label>
            <input v-model="deviceForm.pairing_secret" type="text" class="form-input" required />
          </div>

          <div class="form-row">
            <div class="form-group">
              <label class="form-label">Calibration offset</label>
              <input v-model.number="deviceForm.offset" type="number" step="any" class="form-input" />
            </div>
            <div class="form-group">
              <label class="form-label">Calibration gain</label>
              <input v-model.number="deviceForm.gain" type="number" step="any" class="form-input" />
            </div>
          </div>
          <p class="field-hint">weight = (raw_value + offset) × gain. Leave at 0 / 1 if not calibrated yet — use the calibration action to set it later.</p>

          <div class="modal-actions">
            <button type="button" @click="closeModal" class="btn btn-secondary">Cancel</button>
            <button type="submit" class="btn btn-primary" :disabled="submitting">
              {{ submitting ? 'Saving...' : 'Save' }}
            </button>
          </div>
        </form>
      </div>
    </div>

    <!-- Calibration Modal -->
    <div v-if="calibratingDevice" class="modal" @click.self="closeCalibrationModal">
      <div class="modal-content">
        <h3>Calibrate: {{ calibratingDevice.device_id }}</h3>
        <p class="field-hint">weight (kg) = (raw_value + offset) × gain</p>

        <form @submit.prevent="submitCalibration">
          <div class="form-row">
            <div class="form-group">
              <label class="form-label">Offset</label>
              <input v-model.number="calibrationForm.offset" type="number" step="any" class="form-input" required />
            </div>
            <div class="form-group">
              <label class="form-label">Gain</label>
              <input v-model.number="calibrationForm.gain" type="number" step="any" class="form-input" required />
            </div>
          </div>

          <button type="button" @click="showReferencePanel = true" class="btn-link">
            Calculate from reference readings...
          </button>

          <div class="modal-actions">
            <button type="button" @click="closeCalibrationModal" class="btn btn-secondary">Cancel</button>
            <button type="submit" class="btn btn-primary" :disabled="calibrating">
              {{ calibrating ? 'Saving...' : 'Save' }}
            </button>
          </div>
        </form>
      </div>
    </div>

    <!-- Calculate Offset/Gain from Reference Readings Panel -->
    <div v-if="showReferencePanel" class="modal" @click.self="closeReferencePanel">
      <div class="modal-content">
        <h3>Calculate from reference readings</h3>
        <p class="field-hint">
          Take a reading with nothing on the device, then a reading with a known
          reference weight on it. Offset and gain are derived from these and filled
          into the calibration form - nothing is saved here.
        </p>

        <div v-if="referenceError" class="error-banner">{{ referenceError }}</div>

        <form @submit.prevent="submitReferenceCalculation">
          <div class="form-group">
            <label class="form-label">Zero reading</label>
            <input v-model.number="referenceForm.zero_reading" type="number" step="any" class="form-input" required />
          </div>
          <div class="form-group">
            <label class="form-label">Reference reading</label>
            <input v-model.number="referenceForm.reference_reading" type="number" step="any" class="form-input" required />
          </div>
          <div class="form-group">
            <label class="form-label">Reference weight (kg)</label>
            <input v-model.number="referenceForm.reference_weight" type="number" step="any" class="form-input" required />
          </div>

          <div class="modal-actions">
            <button type="button" @click="closeReferencePanel" class="btn btn-secondary">Cancel</button>
            <button type="submit" class="btn btn-primary" :disabled="calculatingReference">
              {{ calculatingReference ? 'Calculating...' : 'Calculate' }}
            </button>
          </div>
        </form>
      </div>
    </div>

    <!-- Cylinder Modal -->
    <div v-if="settingCylinderDevice" class="modal" @click.self="closeCylinderModal">
      <div class="modal-content">
        <h3>Set Cylinder: {{ settingCylinderDevice.device_id }}</h3>

        <form @submit.prevent="submitCylinder">
          <div class="form-group">
            <label class="form-label">Gas capacity</label>
            <select v-model="cylinderForm.cylinder_type" class="form-input" required>
              <option value="" disabled>Select cylinder...</option>
              <option v-for="type in cylinderTypes" :key="type" :value="type">{{ type }}</option>
            </select>
          </div>

          <div class="form-group">
            <label class="form-label">Tare weight (kg)</label>
            <input v-model.number="cylinderForm.tare_kg" type="number" step="any" min="0.1" max="100" class="form-input" required />
          </div>
          <p class="field-hint">The empty weight, usually stamped on the cylinder. It can differ between cylinders of the same size.</p>

          <div class="modal-actions">
            <button type="button" @click="closeCylinderModal" class="btn btn-secondary">Cancel</button>
            <button type="submit" class="btn btn-primary" :disabled="settingCylinder">
              {{ settingCylinder ? 'Saving...' : 'Save' }}
            </button>
          </div>
        </form>
      </div>
    </div>

    <!-- CSV Import Modal -->
    <div v-if="showImportModal" class="modal" @click.self="closeImportModal">
      <div class="modal-content">
        <h3>Import devices from CSV</h3>

        <p class="field-hint">
          Columns: <code>device_id,secret</code> - the file labels/generate_labels.py writes
          (labels/output/device_secrets.csv). Rows for a device_id or secret that's already
          in use are skipped and reported, not treated as an error.
        </p>

        <form @submit.prevent="submitImport">
          <div class="form-group">
            <input type="file" accept=".csv,text/csv" @change="onImportFileChange" class="form-input" required />
          </div>

          <div v-if="importResult" class="import-summary">
            <p><strong>{{ importResult.created.length }}</strong> device(s) created.</p>
            <ul v-if="importResult.skipped.length" class="import-skipped">
              <li v-for="row in importResult.skipped" :key="row.device_id">
                {{ row.device_id }} - {{ row.reason }}
              </li>
            </ul>
          </div>

          <div class="modal-actions">
            <button type="button" @click="closeImportModal" class="btn btn-secondary">Close</button>
            <button type="submit" class="btn btn-primary" :disabled="importing || !importFile">
              {{ importing ? 'Importing...' : 'Import' }}
            </button>
          </div>
        </form>
      </div>
    </div>

    <!-- Assign Device Modal -->
    <div v-if="assigningDevice" class="modal" @click.self="closeAssignModal">
      <div class="modal-content">
        <h3>Assign Device: {{ assigningDevice.device_id }}</h3>

        <div v-if="!users.length" class="loading-container">
          <div class="loading"></div>
          <p>Loading users...</p>
        </div>

        <div v-else class="user-list">
          <div v-for="user in users" :key="user.id" class="user-item">
            <div>
              <div class="user-name">{{ user.username }}</div>
              <div class="user-email">{{ user.email }}</div>
            </div>
            <button @click="assignToUser(user.id)" class="btn btn-primary btn-sm">Assign</button>
          </div>
        </div>

        <div class="modal-actions">
          <button @click="closeAssignModal" class="btn btn-secondary">Close</button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { devicesAPI, usersAPI } from '@/services/api'
import NavigationBar from '@/components/NavigationBar.vue'

const devices = ref([])
const users = ref([])
const loading = ref(false)
const error = ref('')
const showCreateModal = ref(false)
const assigningDevice = ref(null)
const calibratingDevice = ref(null)
const settingCylinderDevice = ref(null)
const showReferencePanel = ref(false)
const submitting = ref(false)
const calibrating = ref(false)
const settingCylinder = ref(false)
const calculatingReference = ref(false)
const referenceError = ref('')
const showImportModal = ref(false)
const importFile = ref(null)
const importing = ref(false)
const importResult = ref(null)

const cylinderTypes = ['3kg', '5kg', '6kg', '7.5kg', '12.5kg', '50kg', '60kg']

const deviceForm = ref({
  device_id: '',
  pairing_secret: '',
  offset: 0,
  gain: 1,
})

const calibrationForm = ref({
  offset: 0,
  gain: 1,
})

const referenceForm = ref({
  zero_reading: 0,
  reference_reading: 0,
  reference_weight: 0,
})

const cylinderForm = ref({
  cylinder_type: '',
  tare_kg: '',
})

const fetchDevices = async () => {
  loading.value = true
  error.value = ''

  try {
    const response = await devicesAPI.list()
    devices.value = response.data
  } catch (err) {
    error.value = err.response?.data?.detail || 'Failed to load devices'
  } finally {
    loading.value = false
  }
}

const fetchUsers = async () => {
  try {
    const response = await usersAPI.list()
    users.value = response.data
  } catch (err) {
    error.value = err.response?.data?.detail || 'Failed to load users'
  }
}

const getStatus = (device) => {
  if (!device.latest_reading) return 'Unknown'

  const lastUpdate = new Date(device.latest_reading.time)
  const now = new Date()
  const diffMinutes = (now - lastUpdate) / 1000 / 60

  if (diffMinutes < 10) return 'Online'
  if (diffMinutes < 60) return 'Recent'
  return 'Offline'
}

const getStatusClass = (device) => {
  const status = getStatus(device)
  return `status-${status.toLowerCase()}`
}

const deleteDevice = async (device) => {
  if (!confirm(`Delete device "${device.device_id}"?`)) return

  try {
    await devicesAPI.delete(device.device_id)
    await fetchDevices()
  } catch (err) {
    error.value = err.response?.data?.detail || 'Failed to delete device'
  }
}

const assignDevice = async (device) => {
  assigningDevice.value = device
  await fetchUsers()
}

const calibrateDevice = (device) => {
  calibratingDevice.value = device
  calibrationForm.value = { offset: device.offset, gain: device.gain }
}

const closeCalibrationModal = () => {
  calibratingDevice.value = null
}

const submitCalibration = async () => {
  if (calibrationForm.value.gain === 0) {
    error.value = 'Gain must not be zero'
    return
  }

  calibrating.value = true
  error.value = ''

  try {
    await devicesAPI.calibrate(calibratingDevice.value.device_id, {
      offset: calibrationForm.value.offset,
      gain: calibrationForm.value.gain,
    })
    closeCalibrationModal()
    await fetchDevices()
  } catch (err) {
    error.value = err.response?.data?.detail || 'Failed to save calibration'
  } finally {
    calibrating.value = false
  }
}

const closeReferencePanel = () => {
  showReferencePanel.value = false
  referenceError.value = ''
  referenceForm.value = { zero_reading: 0, reference_reading: 0, reference_weight: 0 }
}

const submitReferenceCalculation = async () => {
  if (referenceForm.value.reference_weight === 0) {
    referenceError.value = 'Reference weight must not be zero'
    return
  }
  if (referenceForm.value.reference_reading === referenceForm.value.zero_reading) {
    referenceError.value = 'Reference reading must differ from zero reading'
    return
  }

  calculatingReference.value = true
  referenceError.value = ''

  try {
    const response = await devicesAPI.previewCalibration({
      zero_reading: referenceForm.value.zero_reading,
      reference_reading: referenceForm.value.reference_reading,
      reference_weight: referenceForm.value.reference_weight,
    })
    calibrationForm.value = { offset: response.data.offset, gain: response.data.gain }
    closeReferencePanel()
  } catch (err) {
    referenceError.value = err.response?.data?.detail || 'Failed to calculate calibration'
  } finally {
    calculatingReference.value = false
  }
}

const editCylinder = (device) => {
  settingCylinderDevice.value = device
  cylinderForm.value = { cylinder_type: device.cylinder_type || '', tare_kg: device.tare_kg ?? '' }
}

const closeCylinderModal = () => {
  settingCylinderDevice.value = null
}

const submitCylinder = async () => {
  settingCylinder.value = true
  error.value = ''

  try {
    await devicesAPI.setCylinder(
      settingCylinderDevice.value.device_id,
      cylinderForm.value.cylinder_type,
      cylinderForm.value.tare_kg
    )
    closeCylinderModal()
    await fetchDevices()
  } catch (err) {
    error.value = err.response?.data?.detail || 'Failed to set cylinder'
  } finally {
    settingCylinder.value = false
  }
}

const assignToUser = async (userId) => {
  try {
    await devicesAPI.assign(assigningDevice.value.device_id, userId)
    alert('Device assigned successfully')
    closeAssignModal()
  } catch (err) {
    error.value = err.response?.data?.detail || 'Failed to assign device'
  }
}

const submitDevice = async () => {
  if (deviceForm.value.gain === 0) {
    error.value = 'Gain must not be zero'
    return
  }

  submitting.value = true
  error.value = ''

  try {
    await devicesAPI.create(deviceForm.value)
    closeModal()
    await fetchDevices()
  } catch (err) {
    error.value = err.response?.data?.detail || 'Failed to save device'
  } finally {
    submitting.value = false
  }
}

const closeModal = () => {
  showCreateModal.value = false
  deviceForm.value = {
    device_id: '',
    pairing_secret: '',
    offset: 0,
    gain: 1,
  }
}

const onImportFileChange = (event) => {
  importFile.value = event.target.files[0] || null
}

const submitImport = async () => {
  if (!importFile.value) return

  importing.value = true
  error.value = ''

  try {
    const response = await devicesAPI.bulkImport(importFile.value)
    importResult.value = response.data
    await fetchDevices()
  } catch (err) {
    error.value = err.response?.data?.detail || 'Failed to import devices'
  } finally {
    importing.value = false
  }
}

const closeImportModal = () => {
  showImportModal.value = false
  importFile.value = null
  importResult.value = null
}

const closeAssignModal = () => {
  assigningDevice.value = null
  users.value = []
}

onMounted(() => {
  fetchDevices()
})
</script>

<style scoped>
.admin-container {
  padding: 32px 20px;
}

.admin-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 32px;
}

.header-actions {
  display: flex;
  gap: 12px;
}

.import-summary {
  margin: 16px 0;
  font-size: 14px;
}

.import-skipped {
  max-height: 200px;
  overflow-y: auto;
  margin: 8px 0 0 0;
  padding-left: 20px;
  color: #6b7280;
}

.admin-title {
  font-size: 28px;
  font-weight: 700;
  color: #1f2937;
  margin: 0;
}

.data-table {
  width: 100%;
  border-collapse: collapse;
}

.data-table th {
  text-align: left;
  padding: 12px;
  background-color: #f9fafb;
  color: #6b7280;
  font-weight: 600;
  font-size: 14px;
  border-bottom: 2px solid #e5e7eb;
}

.data-table td {
  padding: 12px;
  border-bottom: 1px solid #e5e7eb;
  color: #374151;
}

.device-status {
  padding: 4px 12px;
  border-radius: 12px;
  font-size: 12px;
  font-weight: 600;
  display: inline-block;
}

.status-online {
  background-color: #d1fae5;
  color: #065f46;
}

.status-recent {
  background-color: #fed7aa;
  color: #92400e;
}

.status-offline {
  background-color: #fee2e2;
  color: #991b1b;
}

.status-unknown {
  background-color: #e5e7eb;
  color: #374151;
}

.btn-icon {
  background: none;
  border: none;
  cursor: pointer;
  font-size: 18px;
  padding: 4px 8px;
  opacity: 0.7;
  transition: opacity 0.2s;
}

.btn-icon:hover {
  opacity: 1;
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

.user-list {
  max-height: 400px;
  overflow-y: auto;
}

.user-item {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 16px;
  border-bottom: 1px solid #e5e7eb;
}

.user-name {
  font-weight: 600;
  color: #1f2937;
  margin-bottom: 4px;
}

.user-email {
  font-size: 14px;
  color: #6b7280;
}

.btn-sm {
  padding: 6px 12px;
  font-size: 13px;
}

.error-banner {
  background-color: #fee2e2;
  color: #991b1b;
  padding: 16px;
  border-radius: 8px;
  margin-bottom: 24px;
}

.loading-container {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 60px;
  color: #6b7280;
}

.form-row {
  display: flex;
  gap: 12px;
}

.form-row .form-group {
  flex: 1;
}

.field-hint {
  font-size: 13px;
  color: #6b7280;
  margin: -8px 0 16px 0;
}

.btn-link {
  background: none;
  border: none;
  color: #2563eb;
  font-size: 13px;
  cursor: pointer;
  padding: 0;
  margin: -8px 0 16px 0;
  display: block;
  text-decoration: underline;
}

.btn-link:hover {
  color: #1d4ed8;
}
</style>
