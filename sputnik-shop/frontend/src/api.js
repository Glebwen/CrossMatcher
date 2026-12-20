function getCookie(name) {
    const cookie = document.cookie
        .split('; ')
        .find(row => row.startsWith(`${name}=`))

    return cookie
        ? decodeURIComponent(cookie.split('=')[1])
        : ''
}


export async function api(path, options = {}) {
    const method = (options.method || 'GET').toUpperCase()

    if (
        !['GET', 'HEAD', 'OPTIONS'].includes(method)
        && !getCookie('sputnik_shop_csrftoken')
    ) {
        await fetch('/api/v1/account/session/', {
            credentials: 'same-origin',
            cache: 'no-store'
        })
    }

    const headers = {
        'Content-Type': 'application/json',
        ...options.headers
    }

    if (!['GET', 'HEAD', 'OPTIONS'].includes(method)) {
        headers['X-CSRFToken'] = getCookie('sputnik_shop_csrftoken')
    }

    const response = await fetch(`/api/v1/${path.replace(/^\/+/, '')}`, {
        ...options,
        method,
        headers,
        credentials: 'same-origin',
        body: options.body && typeof options.body !== 'string'
            ? JSON.stringify(options.body)
            : options.body
    })

    const data = response.status === 204
        ? null
        : await response.json().catch(() => null)

    if (!response.ok) {
        const error = new Error(
            data?.detail || data?.error || `Ошибка ${response.status}`
        )

        error.status = response.status
        error.data = data

        throw error
    }

    return data
}


export function formatNumber(value) {
    if (value === null || value === undefined || value === '') {
        return '—'
    }

    return Number(value).toLocaleString('ru-RU', {
        maximumFractionDigits: 4
    })
}


export function formatPrice(value) {
    if (value === null || value === undefined || value === '') {
        return 'Цена по запросу'
    }

    return Number(value).toLocaleString('ru-RU', {
        style: 'currency',
        currency: 'RUB'
    })
}


export function formatDimensions(data) {
    const values = data?.characteristics || data || {}

    const d = values.inner_d ?? values.d
    const D = values.outer_d ?? values.D
    const B = values.width ?? values.B
    const H = values.height ?? values.H

    if (d == null || D == null) {
        return '—'
    }

    return [d, D, B ?? H]
        .filter(value => value != null)
        .map(formatNumber)
        .join(' × ') + ' мм'
}


export function matchLabel(status) {
    const labels = {
        exact: 'Полный аналог',
        full: 'Полный аналог',
        compatible: 'Совместимый аналог',
        conditional: 'Условный аналог'
    }

    return labels[status] || status || ''
}

export function productSlug(product) {

    const manufacturer = typeof product.manufacturer === 'string'
        ? product.manufacturer
        : product.manufacturer?.code || ''

    return `${manufacturer}-${product.article || ''}`
        .toLowerCase()
        .replace(/[^\p{L}\p{N}]+/gu, '-')
        .replace(/^-+|-+$/g, '')
}


export function productRoute(product) {

    return {
        name: 'product',
        params: {
            id: String(product.id ?? product.product_id),
            slug: productSlug(product) || 'bearing'
        }
    }
}