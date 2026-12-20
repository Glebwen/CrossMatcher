<script setup>
import { ref, reactive, onMounted } from 'vue'
import { api, formatPrice, productRoute } from './api.js'

import {
    customer,
    loadSession,
    signOut,
    addToCart,
    cartQuantity
} from './store.js'

const mode = ref('login')

const orders = ref([])
const error = ref('')
const message = ref('')
const loading = ref(true)
const submitting = ref(false)
const reordering = ref(null)
const repeatReport = ref(null)

const authForm = reactive({
    email: '',
    full_name: '',
    password: '',
    password_confirm: ''
})

const profile = reactive({
    full_name: '',
    organization: '',
    phone: '',
    address: ''
})

function fillProfile() {
    if (!customer.value) return

    for (const key of Object.keys(profile)) {
        profile[key] = customer.value[key] || ''
    }
}

async function loadOrders() {
    const data = await api('account/orders/')
    orders.value = data.items
}

async function submitAuth() {
    error.value = ''
    message.value = ''
    submitting.value = true

    try {
        const data = await api(`account/${mode.value}/`, {
            method: 'POST',
            body: authForm
        })

        customer.value = data.customer

        authForm.password = ''
        authForm.password_confirm = ''

        fillProfile()
        await loadOrders()

    } catch (e) {
        error.value = e.message

    } finally {
        submitting.value = false
    }
}

async function saveProfile() {
    error.value = ''
    message.value = ''

    try {
        const data = await api('account/profile/', {
            method: 'POST',
            body: profile
        })

        customer.value = data.customer

        fillProfile()
        message.value = 'Профиль сохранён'

    } catch (e) {
        error.value = e.message
    }
}

async function exit() {
    try {
        await signOut()

        orders.value = []
        mode.value = 'login'
        error.value = ''
        message.value = ''

    } catch (e) {
        error.value = e.message
    }
}

async function repeatOrder(order) {

    reordering.value = order.id
    repeatReport.value = null

    const report = {
        orderId: order.id,
        added: 0,
        messages: [],
        error: ''
    }

    try {

        const data = await api(
            `/account/orders/${order.id}/repeat/`
        )

        for (const item of data.items) {

            const name = `${item.manufacturer} ${item.article}`

            const existing = cartQuantity(item.product_id)

            const quantity = Math.max(
                0,
                Math.min(
                    item.quantity,
                    item.stock - existing,
                    10000 - existing
                )
            )

            if (quantity > 0) {
                addToCart(item.product_id, quantity)
            }

            const added = cartQuantity(item.product_id) - existing

            report.added += added

            if (added < item.requested_quantity) {

                report.messages.push(
                    `${name}: запрошено ${item.requested_quantity} шт., ` +
                    `добавлено ${added} шт. с учётом наличия и содержимого корзины.`
                )
            }

            if (item.price_changed) {

                report.messages.push(
                    `${name}: цена изменилась с ` +
                    `${formatPrice(item.old_price)} на ` +
                    `${formatPrice(item.price)}.`
                )
            }
        }

        for (const item of data.unavailable) {

            report.messages.push(
                `${item.manufacturer} ${item.article}: ${item.reason}.`
            )
        }

    } catch (e) {

        report.error = e.message || 'Не удалось повторить заявку'

    } finally {

        repeatReport.value = report
        reordering.value = null
    }
}

function changeMode(value) {
    mode.value = value
    error.value = ''
    authForm.password = ''
    authForm.password_confirm = ''
}

function formatDate(value) {
    return new Date(value).toLocaleString('ru-RU')
}

onMounted(async () => {
    try {
        await loadSession()

        if (customer.value) {
            fillProfile()
            await loadOrders()
        }

    } catch (e) {
        error.value = e.message

    } finally {
        loading.value = false
    }
})
</script>

<template>

    <h1>Личный кабинет</h1>

    <div v-if="loading" class="empty-state">
        Загрузка...
    </div>

    <template v-else>

        <div v-if="error" class="error-message">
            {{ error }}
        </div>

        <div v-if="message" class="success-message">
            {{ message }}
        </div>

        <!-- Регистрация и вход -->

        <div v-if="!customer" class="panel auth-panel">

            <div class="auth-tabs">

                <button class="button" :class="mode === 'login'
                    ? 'button-primary'
                    : 'button-secondary'" @click="changeMode('login')">
                    Вход
                </button>

                <button class="button" :class="mode === 'register'
                    ? 'button-primary'
                    : 'button-secondary'" @click="changeMode('register')">
                    Регистрация
                </button>

            </div>

            <form @submit.prevent="submitAuth">

                <label v-if="mode === 'register'" class="form-field">
                    Ф.И.О.

                    <input v-model="authForm.full_name" autocomplete="name" maxlength="200" required>
                </label>

                <label class="form-field">
                    Email

                    <input v-model="authForm.email" type="email" autocomplete="email" required>
                </label>

                <label class="form-field">
                    Пароль

                    <input v-model="authForm.password" type="password" :autocomplete="mode === 'login'
                        ? 'current-password'
                        : 'new-password'" maxlength="128" required>
                </label>

                <label v-if="mode === 'register'" class="form-field">
                    Повторите пароль

                    <input v-model="authForm.password_confirm" type="password" autocomplete="new-password"
                        maxlength="128" required>
                </label>

                <button class="button button-primary" type="submit" :disabled="submitting">
                    {{ mode === 'login'
                        ? 'Войти'
                        : 'Зарегистрироваться' }}
                </button>

            </form>

        </div>

        <!-- Кабинет авторизованного пользователя -->

        <template v-else>

            <div class="account-toolbar">

                <strong>{{ customer.email }}</strong>

                <button class="button button-secondary" @click="exit">
                    Выйти
                </button>

            </div>

            <div class="account-layout">

                <section class="panel">

                    <h2>Мои данные</h2>

                    <form @submit.prevent="saveProfile">

                        <label class="form-field">
                            Ф.И.О.
                            <input v-model="profile.full_name" maxlength="200">
                        </label>

                        <label class="form-field">
                            Email
                            <input :value="customer.email" disabled>
                        </label>

                        <label class="form-field">
                            Организация
                            <input v-model="profile.organization" maxlength="255">
                        </label>

                        <label class="form-field">
                            Телефон
                            <input v-model="profile.phone" type="tel" maxlength="30">
                        </label>

                        <label class="form-field">
                            Адрес доставки
                            <input v-model="profile.address" maxlength="500">
                        </label>

                        <button class="button button-primary" type="submit">
                            Сохранить
                        </button>

                    </form>

                </section>

                <section class="panel">

                    <h2>История заявок</h2>

                    <p v-if="!orders.length" class="muted">
                        У вас пока нет заявок.
                    </p>

                    <details v-for="order in orders" :key="order.id" class="order-history">

                        <summary>
                            <strong>{{ order.number }}</strong>

                            <span class="muted">
                                {{ formatDate(order.created_at) }}
                            </span>

                            <span>{{ order.status_label }}</span>
                        </summary>

                        <p>
                            Сумма:
                            <strong>{{ formatPrice(order.total_amount) }}</strong>
                        </p>

                        <table class="characteristics-table order-table">

                            <thead>
                                <tr>
                                    <th>Артикул</th>
                                    <th>Кол-во</th>
                                    <th>Цена за шт.</th>
                                </tr>
                            </thead>

                            <tbody>

                                <tr v-for="item in order.items" :key="item.product_id">
                                    <td>
                                        {{ item.manufacturer }}

                                        <RouterLink :to="productRoute(item)">
                                            {{ item.article }}
                                        </RouterLink>
                                    </td>

                                    <td>{{ item.quantity }}</td>

                                    <td>{{ formatPrice(item.price) }}</td>
                                </tr>

                            </tbody>

                        </table>

                        <div class="repeat-order">

                            <button type="button" class="button button-primary" :disabled="reordering !== null"
                                @click="repeatOrder(order)">
                                {{ reordering === order.id
                                    ? 'Проверка товаров...'
                                    : 'Повторить заявку' }}
                            </button>

                            <div v-if="repeatReport?.orderId === order.id" class="repeat-report">

                                <p v-if="repeatReport.error" class="repeat-warning">
                                    {{ repeatReport.error }}
                                </p>

                                <template v-else>

                                    <strong v-if="repeatReport.added > 0">
                                        Добавлено в корзину: {{ repeatReport.added }} шт.
                                    </strong>

                                    <strong v-else>
                                        Новые товары не добавлены
                                    </strong>

                                    <ul v-if="repeatReport.messages.length">
                                        <li v-for="(message, index) in repeatReport.messages" :key="index">
                                            {{ message }}
                                        </li>
                                    </ul>

                                    <p class="muted">
                                        Цены и остатки проверены по данным каталога.
                                        Окончательное подтверждение производится при обработке заявки.
                                    </p>

                                    <RouterLink to="/cart" class="button button-secondary"
                                        v-if="repeatReport.added > 0">
                                        Перейти в корзину
                                    </RouterLink>

                                </template>

                            </div>

                        </div>

                    </details>

                </section>

            </div>

        </template>

    </template>

</template>