export type Application = {
  id: string
  name: string
  base_url: string
  is_active: boolean
  created_at: string
}

type Details = Pick<Application, 'name' | 'base_url'>
const root = '/api/v1/applications'

export function applicationApi(token: string) {
  async function request(path: string, method = 'GET', data?: Details, signal?: AbortSignal): Promise<Response> {
    const response = await fetch(root + path, {
      method, signal,
      headers: { Authorization: 'Bearer ' + token, 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    })
    if (response.status === 401) throw new Error('Session expired. Please sign in again.')
    if (response.status === 403) throw new Error('Only organization admins can manage applications.')
    if (response.status === 409) throw new Error("Register a separate application to monitor a different URL.")
    if (response.status === 404) throw new Error('Application no longer available. Refresh the list.')
    if (response.status === 422) throw new Error('Use a name of 2–100 characters and an HTTP(S) URL without credentials, query or fragment.')
    if (!response.ok) throw new Error('Unable to complete the request. Try again.')
    return response
  }

  async function json<T>(response: Response): Promise<T> {
    return response.json()
  }

  return {
    list: (signal: AbortSignal) => request('', 'GET', undefined, signal).then(json<Application[]>),
    get: (id: string) => request('/' + id).then(json<Application>),
    create: (data: Details) => request('', 'POST', data).then(json<Application>),
    update: (id: string, data: Details & { is_active: boolean }) => request('/' + id, 'PATCH', data).then(json<Application>),
    remove: (id: string) => request('/' + id, 'DELETE'),
  }
}
