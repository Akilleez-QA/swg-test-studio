// One consumer per queue. Push data before notify(), call fail() on terminal
// input errors, and check the result of wait() before reading the queue.
// No synthetic entries, error payloads, retries or deadline extensions.
export function inputSignal() {
  let terminal = false
  let wake
  function finish(result) {
    if (wake) wake(result)
  }
  return Object.freeze({
    notify() { finish('ready') },
    fail() {
      terminal = true
      finish('failed')
    },
    wait(milliseconds) {
      if (wake) throw new Error('Concurrent input wait')
      if (terminal) return Promise.resolve('failed')
      if (!Number.isSafeInteger(milliseconds) || milliseconds > 2147483647)
        throw new RangeError('Invalid wait duration')
      if (milliseconds <= 0) return Promise.resolve('timeout')
      return new Promise(resolve => {
        const timer = setTimeout(() => finish('timeout'), milliseconds)
        wake = result => {
          clearTimeout(timer)
          wake = undefined
          resolve(result)
        }
      })
    }
  })
}
