import { useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { ArrowRight, Globe, Building2, Eye, EyeOff, Lock, Mail, UserRound } from 'lucide-react'
import Brand from '../components/Brand'
import { login, register, type User } from '../services/auth'

type Props = {
  registering?: boolean
  onLogin: (session: { user: User; token: string }) => void
  notice?: string
}

export default function Login({ registering = false, onLogin, notice }: Props) {
  const [showPassword, setShowPassword] = useState(false)
  const [message, setMessage] = useState(notice)
  const [pending, setPending] = useState(false)
  const navigate = useNavigate()

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const credentials = {
      email: String(form.get('email')).trim(),
      password: String(form.get('password')),
    }
    setPending(true)
    setMessage('')
    try {
      if (registering) {
        const name = String(form.get('name')).trim()
        const organization_name = String(form.get('organization_name')).trim()
        if (name.length < 2 || organization_name.length < 2) {
          throw new Error('Both names must contain at least two characters.')
        }
        const company_url = String(form.get("company_url")).trim() || undefined
        await register({ ...credentials, name, organization_name, company_url })
        navigate('/login', { replace: true, state: { registered: true } })
      } else {
        onLogin(await login(credentials))
      }
    } catch (error) {
      setMessage(error instanceof Error && !(error instanceof TypeError)
        ? error.message : 'Cannot reach OpsPilot. Check your connection.')
    } finally {
      setPending(false)
    }
  }

  return (
    <main className="login-page">
      <section className="login" aria-labelledby="login-title">
        <Brand />
        <h1 id="login-title">{registering ? 'Create your account' : 'Welcome back'}</h1>
        <p>{registering ? 'Set up your organization in OpsPilot' : 'Sign in to your OpsPilot account'}</p>

        <form onSubmit={handleSubmit}>
          {registering && (
            <>
              <label htmlFor="name">Full name</label>
              <div className="field">
                <UserRound size={18} aria-hidden="true" />
                <input id="name" name="name" autoComplete="name" placeholder="Your name"
                  minLength={2} maxLength={100} required />
              </div>
              <label htmlFor="organization_name">Organization</label>
              <div className="field">
                <Building2 size={18} aria-hidden="true" />
                <input id="organization_name" name="organization_name" autoComplete="organization"
                  placeholder="Company or team name" minLength={2} maxLength={100} required />
              </div>
              <label htmlFor="company_url">Company website (optional)</label>
              <div className="field">
                <Globe size={18} aria-hidden="true" />
                <input id="company_url" name="company_url" type="url" placeholder="https://example.com" maxLength={2048} />
              </div>
            </>
          )}
          <label htmlFor="email">Email address</label>
          <div className="field">
            <Mail size={18} aria-hidden="true" />
            <input id="email" name="email" type="email" autoComplete="username"
              placeholder="you@company.com" maxLength={255} required />
          </div>

          <label htmlFor="password">Password</label>
          <div className="field">
            <Lock size={18} aria-hidden="true" />
            <input id="password" name="password" type={showPassword ? 'text' : 'password'}
              autoComplete={registering ? 'new-password' : 'current-password'}
              placeholder={registering ? 'At least 8 characters' : 'Enter your password'}
              minLength={registering ? 8 : undefined} maxLength={128} required />
            <button className="toggle" type="button"
              aria-label={showPassword ? 'Hide password' : 'Show password'}
              onClick={() => setShowPassword(!showPassword)}>
              {showPassword ? <EyeOff size={18} /> : <Eye size={18} />}
            </button>
          </div>

          <button type="submit" className="sign-in" disabled={pending}>
            {pending ? 'Please wait…' : registering ? 'Create account' : 'Sign in'}
            <ArrowRight size={17} aria-hidden="true" />
          </button>
        </form>
        <p>
          {registering ? 'Already have an account? ' : "Don't have an account? "}
          <Link className="sign-up" to={registering ? '/login' : '/register'}>
            {registering ? 'Sign in' : 'Sign up'}
          </Link>
        </p>
        <p className="notice" role="status">{message}</p>
      </section>
    </main>
  )
}
