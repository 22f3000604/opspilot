export type User = {
  id: string
  name: string
  email: string
  role: string
  organization_id: string
}

type Credentials = { email: string; password: string }
type Registration = Credentials & { name: string; organization_name: string; company_url?: string }

async function request<T>(path: string, options: RequestInit): Promise<T> {
  // Vite forwards /api requests to FastAPI during development.
  const response = await fetch('/api/v1/auth/' + path, options)
  if (!response.ok) {
    if (response.status === 409) throw new Error('Email already registered. Try signing in.')
    if (response.status === 401) throw new Error('Invalid email or password.')
    if (response.status === 422) throw new Error('Check your email, website URL and required fields.')
    throw new Error('OpsPilot is unavailable. Please try again.')
  }
  return response.json()
}

function post(data: Credentials): RequestInit {
  return {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  }
}

export function register(data: Registration) {
  return request<User>('register', post(data))
}

export async function login(data: Credentials) {
  const { access_token } = await request<{ access_token: string }>('login', post(data))
  const user = await request<User>('me', {
    headers: { Authorization: 'Bearer ' + access_token },
  })
  return { user, token: access_token }
}
