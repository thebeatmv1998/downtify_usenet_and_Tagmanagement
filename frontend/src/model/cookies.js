import { ref } from 'vue'

import API from '/src/model/api'

// Shape mirrors CookiesStore.status() in downtify/sources/ytdlp/cookies.py.
const status = ref({
  configured: false,
  source: null,
  locked: false,
  path: null,
  size: null,
  updated_at: null,
  // Minutes between keep-alive runs; 0 means disabled.
  refresh_minutes: null,
  // Last keep-alive result (downtify/sources/ytdlp/cookie_refresh.py).
  health: { state: 'unknown' },
})

const loading = ref(false)
const busy = ref(false)
const checking = ref(false)
const error = ref('')
const warnings = ref([])
let healthPollTimer = null

function detailOf(err, fallback) {
  return err?.response?.data?.detail || fallback
}

async function refresh() {
  loading.value = true
  error.value = ''
  try {
    const res = await API.getCookiesStatus()
    status.value = res.data
  } catch (err) {
    error.value = detailOf(err, 'Could not load the cookie status.')
  } finally {
    loading.value = false
  }
}

function stopHealthPoll() {
  if (healthPollTimer) {
    clearTimeout(healthPollTimer)
    healthPollTimer = null
  }
}

// The upload endpoint saves the file and checks it in the background; the
// check can take a few seconds on a slow YouTube connection. Poll until it
// reports a result instead of showing "Not checked yet" indefinitely.
function pollHealth(attempt = 0) {
  stopHealthPoll()
  healthPollTimer = setTimeout(
    async () => {
      healthPollTimer = null
      await refresh()
      if (error.value) return
      const health = status.value.health || {}
      if (
        (!health.checked_at || health.state === 'unknown') &&
        attempt < 15
      ) {
        pollHealth(attempt + 1)
      }
    },
    attempt === 0 ? 2000 : 3000
  )
}

async function upload(file) {
  busy.value = true
  error.value = ''
  warnings.value = []
  try {
    const res = await API.uploadCookies(file)
    const { warnings: uploadWarnings, ...rest } = res.data
    status.value = rest
    warnings.value = uploadWarnings || []
    // The server checks the new file in the background; pick it up.
    pollHealth()
    return true
  } catch (err) {
    error.value = detailOf(err, 'Could not upload the file.')
    return false
  } finally {
    busy.value = false
  }
}

async function remove() {
  busy.value = true
  error.value = ''
  warnings.value = []
  stopHealthPoll()
  try {
    const res = await API.deleteCookies()
    const { deleted: _deleted, ...rest } = res.data
    status.value = rest
    return true
  } catch (err) {
    error.value = detailOf(err, 'Could not delete the file.')
    return false
  } finally {
    busy.value = false
  }
}

async function check() {
  checking.value = true
  error.value = ''
  stopHealthPoll()
  try {
    const res = await API.checkCookies()
    status.value = res.data
  } catch (err) {
    error.value = detailOf(err, 'Could not check the cookies.')
  } finally {
    checking.value = false
  }
}

export function useCookiesManager() {
  return {
    status,
    loading,
    busy,
    checking,
    error,
    warnings,
    refresh,
    upload,
    remove,
    check,
  }
}
