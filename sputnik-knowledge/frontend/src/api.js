let csrfToken = ''

export async function api(path, options = {}) {
    const method = options.method || 'GET'

    const headers = {
        'Accept': 'application/json'
    }

    if (options.body !== undefined) {
        headers['Content-Type'] = 'application/json'
    }

    if (!['GET', 'HEAD', 'OPTIONS'].includes(method.toUpperCase())) {
        headers['X-CSRFToken'] = csrfToken
    }

    const response = await fetch(`/api/expert/${path}`, {
        method,
        headers,
        credentials: 'same-origin',

        body: options.body !== undefined
            ? JSON.stringify(options.body)
            : undefined
    })

    const data = response.status === 204
        ? {}
        : await response.json().catch(() => ({}))

    if (data.csrf_token) {
        csrfToken = data.csrf_token
    }

    if (!response.ok) {
        const error = new Error(
            data.error || data.detail || `Ошибка сервера: ${response.status}`
        )

        error.status = response.status
        error.data = data

        throw error
    }

    return data
}