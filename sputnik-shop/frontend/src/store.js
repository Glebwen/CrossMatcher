import { ref, computed } from 'vue'
import { api } from './api.js'

const CART_KEY = 'sputnik_shop_cart'

function readCart() {
    try {
        const items = JSON.parse(
            localStorage.getItem(CART_KEY) || '[]'
        )

        if (!Array.isArray(items)) return []

        return items.filter(item =>
            Number.isInteger(item.product_id)
            && item.product_id > 0
            && Number.isInteger(item.quantity)
            && item.quantity > 0
            && item.quantity <= 10000
        )

    } catch {
        return []
    }
}

export const cartItems = ref(readCart())
export const customer = ref(null)

export const cartCount = computed(() =>
    cartItems.value.reduce(
        (sum, item) => sum + item.quantity,
        0
    )
)

function saveCart() {
    localStorage.setItem(
        CART_KEY,
        JSON.stringify(cartItems.value)
    )
}

export function cartQuantity(productId) {
    return cartItems.value.find(
        item => item.product_id === productId
    )?.quantity || 0
}

export function addToCart(productId, quantity = 1) {
    const item = cartItems.value.find(
        item => item.product_id === productId
    )

    if (item) {
        item.quantity = Math.min(
            10000, item.quantity + quantity
        )
    } else {
        if (cartItems.value.length >= 100) {
            return false
        }

        cartItems.value.push({
            product_id: productId,
            quantity
        })
    }

    saveCart()
    return true
}

export function updateQuantity(productId, quantity) {
    const item = cartItems.value.find(
        item => item.product_id === productId
    )

    if (!item || !Number.isFinite(Number(quantity))) return

    item.quantity = Math.max(
        1,
        Math.min(10000, Math.trunc(Number(quantity)))
    )

    saveCart()
}

export function removeFromCart(productId) {
    cartItems.value = cartItems.value.filter(
        item => item.product_id !== productId
    )

    saveCart()
}

export function clearCart() {
    cartItems.value = []
    saveCart()
}

export async function loadSession() {
    const data = await api('account/session/')

    customer.value = data.customer

    return customer.value
}

export async function signOut() {
    await api('account/logout/', {
        method: 'POST'
    })

    customer.value = null
}