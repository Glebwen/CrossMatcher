<script setup>
import { ref, reactive, watch, onMounted } from 'vue'

import { api, formatPrice } from './api.js'

import {
    cartItems,
    customer,
    updateQuantity,
    removeFromCart,
    clearCart,
    loadSession
} from './store.js'

const quote = ref(null)
const loading = ref(false)
const submitting = ref(false)
const error = ref('')
const confirmation = ref(null)

const form = reactive({
    full_name: '',
    organization: '',
    email: '',
    phone: '',
    delivery_address: '',
    comment: ''
})

let requestNumber = 0

async function refreshCart() {
    const currentRequest = ++requestNumber

    if (!cartItems.value.length) {
        quote.value = null
        loading.value = false
        return
    }

    loading.value = true
    error.value = ''

    try {
        const data = await api('cart/', {
            method: 'POST',
            body: {
                items: cartItems.value
            }
        })

        if (currentRequest === requestNumber) {
            quote.value = data
        }

    } catch (e) {
        if (currentRequest === requestNumber) {
            error.value = e.message
        }

    } finally {
        if (currentRequest === requestNumber) {
            loading.value = false
        }
    }
}

async function submitOrder() {
    submitting.value = true
    error.value = ''

    try {
        confirmation.value = await api('orders/create/', {
            method: 'POST',
            body: {
                ...form,
                items: cartItems.value
            }
        })

        clearCart()

    } catch (e) {
        error.value = e.message

    } finally {
        submitting.value = false
    }
}

onMounted(async () => {
    try {
        await loadSession()

        if (customer.value) {
            form.full_name = customer.value.full_name
            form.organization = customer.value.organization
            form.email = customer.value.email
            form.phone = customer.value.phone
            form.delivery_address = customer.value.address
        }

    } catch (e) {
        error.value = e.message
    }
})

watch(cartItems, refreshCart, {
    deep: true,
    immediate: true
})
</script>

<template>

    <h1>Корзина</h1>

    <div v-if="confirmation" class="panel order-success">

        <h2>Заявка оформлена</h2>

        <p>
            Номер заявки:
            <strong>{{ confirmation.number }}</strong>
        </p>

        <p>
            Сумма:
            <strong>
                {{ formatPrice(confirmation.total_amount) }}
            </strong>
        </p>

        <p class="muted">
            Заявка принята интернет-магазином.
        </p>

        <RouterLink
            :to="{ name: 'catalog' }"
            class="button button-primary"
        >
            Вернуться в каталог
        </RouterLink>

        <RouterLink
            v-if="customer"
            :to="{ name: 'account' }"
            class="button button-secondary"
        >
            Мои заявки
        </RouterLink>

    </div>

    <div v-else-if="!cartItems.length" class="panel empty-state">

        <h2>Корзина пуста</h2>

        <RouterLink
            :to="{ name: 'catalog' }"
            class="button button-primary"
        >
            Перейти в каталог
        </RouterLink>

    </div>

    <template v-else>

        <div v-if="error" class="error-message">
            {{ error }}
        </div>

        <div v-if="loading" class="muted">
            Обновление корзины...
        </div>

        <div v-if="quote" class="cart-layout">

            <section class="panel">

                <div
                    v-for="item in quote.items"
                    :key="item.product.id"
                    class="cart-item"
                >

                    <div class="cart-image">
                        <img
                            v-if="item.product.image_url"
                            :src="item.product.image_url"
                            :alt="item.product.article"
                        >
                    </div>

                    <div class="cart-item-info">

                        <RouterLink
                            :to="{
                                name: 'product',
                                params: { id: item.product.id }
                            }"
                        >
                            <strong>
                                {{ item.product.article }}
                            </strong>
                        </RouterLink>

                        <div class="muted">
                            {{ item.product.manufacturer.code }}
                        </div>

                        <div class="muted">
                            В наличии: {{ item.product.stock }} шт.
                        </div>

                        <div class="muted">
                            {{ formatPrice(item.product.price) }} / шт.
                        </div>

                    </div>

                    <div class="cart-quantity">

                        <button
                            type="button"
                            @click="updateQuantity(
                                item.product.id,
                                item.quantity - 1
                            )"
                        >
                            −
                        </button>

                        <input
                            type="number"
                            min="1"
                            max="10000"
                            :value="item.quantity"
                            @change="updateQuantity(
                                item.product.id,
                                $event.target.value
                            )"
                        >

                        <button
                            type="button"
                            @click="updateQuantity(
                                item.product.id,
                                item.quantity + 1
                            )"
                        >
                            +
                        </button>

                    </div>

                    <strong class="cart-line-total">
                        {{ formatPrice(item.line_total) }}
                    </strong>

                    <button
                        class="text-button danger"
                        @click="removeFromCart(item.product.id)"
                    >
                        Удалить
                    </button>

                </div>

                <div
                    v-for="id in quote.unavailable"
                    :key="id"
                    class="cart-item"
                >
                    Товар недоступен

                    <button
                        class="text-button danger"
                        @click="removeFromCart(id)"
                    >
                        Удалить
                    </button>
                </div>

                <button
                    class="text-button danger"
                    @click="clearCart"
                >
                    Очистить корзину
                </button>

            </section>

            <aside class="panel cart-summary">

                <h2>Оформление заявки</h2>

                <div v-if="!customer" class="muted">
                    Уже зарегистрированы?

                    <RouterLink :to="{ name: 'account' }">
                        Войти
                    </RouterLink>
                </div>

                <form @submit.prevent="submitOrder">

                    <label class="form-field">
                        Ф.И.О. *
                        <input v-model="form.full_name" required maxlength="200">
                    </label>

                    <label class="form-field">
                        Организация
                        <input v-model="form.organization" maxlength="255">
                    </label>

                    <label class="form-field">
                        Email *
                        <input v-model="form.email" type="email" required>
                    </label>

                    <label class="form-field">
                        Телефон *
                        <input v-model="form.phone" type="tel" required maxlength="30">
                    </label>

                    <label class="form-field">
                        Адрес доставки
                        <input v-model="form.delivery_address" maxlength="500">
                    </label>

                    <label class="form-field">
                        Комментарий
                        <textarea v-model="form.comment" rows="3" maxlength="2000"></textarea>
                    </label>

                    <div class="cart-total">
                        <span>Итого:</span>
                        <strong>{{ formatPrice(quote.total) }}</strong>
                    </div>

                    <button
                        type="submit"
                        class="button button-primary"
                        :disabled="
                            submitting
                            || loading
                            || quote.unavailable.length > 0
                        "
                    >
                        {{ submitting ? 'Оформление...' : 'Оформить заявку' }}
                    </button>

                </form>

            </aside>

        </div>

        <button
            v-else-if="!loading"
            class="button button-secondary"
            @click="refreshCart"
        >
            Повторить загрузку
        </button>

    </template>

</template>