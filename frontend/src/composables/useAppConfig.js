/**
 * 用户配置持久化（localStorage）
 * 缓存各视图的路径、文件名格式等用户偏好设置
 */

const CONFIG_KEY = 'phototidy_config'

function loadConfig() {
  try {
    const raw = localStorage.getItem(CONFIG_KEY)
    return raw ? JSON.parse(raw) : {}
  } catch {
    return {}
  }
}

function saveConfig(config) {
  try {
    localStorage.setItem(CONFIG_KEY, JSON.stringify(config))
  } catch {}
}

export function useAppConfig(namespace) {
  function get(key, defaultValue = '') {
    const config = loadConfig()
    const ns = config[namespace]
    if (!ns || !(key in ns)) return defaultValue
    return ns[key]
  }

  function set(key, value) {
    const config = loadConfig()
    if (!config[namespace]) config[namespace] = {}
    config[namespace][key] = value
    saveConfig(config)
  }

  function getAll(defaults = {}) {
    const config = loadConfig()
    return { ...defaults, ...(config[namespace] || {}) }
  }

  return { get, set, getAll }
}
