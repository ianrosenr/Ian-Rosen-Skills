// Calls to the JSON API (app/main.py).
export const refresh = () => fetch('/api/refresh', { method: 'POST' })
