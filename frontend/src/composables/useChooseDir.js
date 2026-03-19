export function useChooseDir() {
  function chooseDirectory(title = '选择目录') {
    if (
      window.pywebview?.api &&
      typeof window.pywebview.api.choose_directory === 'function'
    ) {
      const p = window.pywebview.api.choose_directory(title)
      return Promise.resolve(p != null && typeof p.then === 'function' ? p : Promise.resolve(p))
    }
    return Promise.resolve('')
  }
  return { chooseDirectory }
}
