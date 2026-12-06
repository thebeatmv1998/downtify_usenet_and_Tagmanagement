import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

const fixture = vi.hoisted(() => ({
  api: {
    getCookiesStatus: vi.fn(),
    uploadCookies: vi.fn(),
    deleteCookies: vi.fn(),
    checkCookies: vi.fn(),
  },
}))

vi.mock('/src/model/api', () => ({ default: fixture.api }))

let cookies

const unknown = {
  configured: true,
  refresh_minutes: 15,
  health: { state: 'unknown', checked_at: null },
}

const valid = {
  configured: true,
  refresh_minutes: 15,
  health: { state: 'valid', checked_at: '2026-12-06T10:00:00Z' },
}

beforeEach(async () => {
  vi.useFakeTimers()
  vi.resetModules()
  vi.clearAllMocks()
  fixture.api.getCookiesStatus.mockResolvedValue({ data: unknown })
  const model = await import('../model/cookies')
  cookies = model.useCookiesManager()
})

afterEach(() => {
  vi.clearAllTimers()
  vi.useRealTimers()
})

describe('cookie keep-alive status', () => {
  it('polls after an upload until the background check has a result', async () => {
    fixture.api.uploadCookies.mockResolvedValue({
      data: { ...unknown, warnings: [] },
    })
    fixture.api.getCookiesStatus
      .mockResolvedValueOnce({ data: unknown })
      .mockResolvedValueOnce({ data: valid })

    await cookies.upload(new Blob(['cookie']))

    expect(cookies.status.value.refresh_minutes).toBe(15)
    await vi.advanceTimersByTimeAsync(2000)
    expect(fixture.api.getCookiesStatus).toHaveBeenCalledTimes(1)
    expect(cookies.status.value.health.state).toBe('unknown')

    await vi.advanceTimersByTimeAsync(3000)
    expect(fixture.api.getCookiesStatus).toHaveBeenCalledTimes(2)
    expect(cookies.status.value.health.state).toBe('valid')
  })

  it('stops polling when the file is removed', async () => {
    fixture.api.uploadCookies.mockResolvedValue({
      data: { ...unknown, warnings: [] },
    })
    fixture.api.deleteCookies.mockResolvedValue({
      data: { configured: false, deleted: true, health: { state: 'unknown' } },
    })

    await cookies.upload(new Blob(['cookie']))
    await cookies.remove()
    await vi.advanceTimersByTimeAsync(20000)

    expect(fixture.api.getCookiesStatus).not.toHaveBeenCalled()
    expect(cookies.status.value.configured).toBe(false)
  })

  it('keeps the disabled keep-alive state from the server', async () => {
    fixture.api.getCookiesStatus.mockResolvedValue({
      data: { ...valid, refresh_minutes: 0 },
    })

    await cookies.refresh()

    expect(cookies.status.value.refresh_minutes).toBe(0)
  })
})
