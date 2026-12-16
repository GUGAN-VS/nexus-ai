// Decided in the prototype review (12 Dec 2026, docs/PROTOTYPE.md): at least 8 characters.
export const MIN_PASSWORD_LENGTH = 8

export function emailError(email: string): string | null {
  const value = email.trim()
  if (!value) return "Enter an email address."
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value)) return "Enter a valid email address, like name@example.com."
  return null
}

export function newPasswordError(password: string): string | null {
  if (!password) return "Enter a new password."
  if (password.length < MIN_PASSWORD_LENGTH) return `Use at least ${MIN_PASSWORD_LENGTH} characters.`
  return null
}

export function confirmError(password: string, confirm: string): string | null {
  if (!confirm) return "Enter the new password again."
  if (password !== confirm) return "The passwords don't match."
  return null
}
