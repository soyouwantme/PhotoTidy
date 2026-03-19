import { ref, watch, onBeforeUnmount } from 'vue'

/**
 * 当 target 进入视口时触发 callback；sentinel 可在条件渲染中，watch 其挂载后再 observe。
 * @returns { { sentinelRef: Ref<HTMLElement|null> } }
 */
export function useIntersectionObserver(callback, options = {}) {
  const sentinelRef = ref(null)
  const { rootMargin = '200px', threshold = 0 } = options
  let observer = null

  function cleanup() {
    if (observer && sentinelRef.value) {
      observer.unobserve(sentinelRef.value)
      observer = null
    }
  }

  watch(
    sentinelRef,
    (el) => {
      cleanup()
      if (!el) return
      observer = new IntersectionObserver(
        (entries) => {
          const e = entries[0]
          if (e?.isIntersecting && typeof callback === 'function') callback()
        },
        { rootMargin, threshold }
      )
      observer.observe(el)
    },
    { flush: 'post' }
  )

  onBeforeUnmount(cleanup)

  return { sentinelRef }
}
