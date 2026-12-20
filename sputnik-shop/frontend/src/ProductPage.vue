<script setup>
import { ref, watch } from 'vue'
import { useRoute } from 'vue-router'

import {
    api,
    formatPrice,
    formatNumber
} from './api'

import { addToCart, cartQuantity } from './store.js'

import ProductCard from './ProductCard.vue'


const route = useRoute()

const product = ref(null)
const analogs = ref(null)

const busy = ref(false)
const analogBusy = ref(false)

const error = ref('')
const analogError = ref('')

let productRequest = 0


const fields = [
    { key: 'inner_d', label: 'Внутренний диаметр d, мм' },
    { key: 'outer_d', label: 'Наружный диаметр D, мм' },
    { key: 'width', label: 'Ширина B, мм' },
    { key: 'height', label: 'Высота H, мм' },

    { key: 'precision_class', label: 'Класс точности' },
    { key: 'seal', label: 'Тип уплотнения' },
    { key: 'cage', label: 'Тип сепаратора' },
    { key: 'arrangement', label: 'Схема установки' },
    { key: 'preload', label: 'Преднатяг' },
    { key: 'contact_angle_deg', label: 'Угол контакта, °' },
    { key: 'rolling_element', label: 'Материал тел качения' },

    { key: 'Cr_kN', label: 'Динамическая радиальная Cr, кН' },
    { key: 'C0r_kN', label: 'Статическая радиальная C0r, кН' },
    { key: 'Ca_kN', label: 'Динамическая осевая Ca, кН' },
    { key: 'C0a_kN', label: 'Статическая осевая C0a, кН' },

    { key: 'speed_grease_rpm', label: 'Пластичная смазка, об/мин' },
    { key: 'speed_oil_rpm', label: 'Масло, об/мин' },
    { key: 'speed_oil_air_rpm', label: 'Масло-воздух, об/мин' },

    { key: 'mass_kg', label: 'Масса, кг' }
]


function displayValue(value) {
    if (value === null || value === undefined || value === '') {
        return '—'
    }

    if (
        typeof value === 'number'
        || /^-?\d+(\.\d+)?$/.test(String(value))
    ) {
        return formatNumber(value)
    }

    return value
}


async function loadProduct() {
    const request = ++productRequest

    busy.value = true

    product.value = null
    analogs.value = null

    error.value = ''
    analogError.value = ''
    analogBusy.value = false

    try {
        const data = await api(
            `products/${route.params.id}/`
        )

        if (request === productRequest) {
            product.value = data
        }

    } catch (e) {
        if (request === productRequest) {
            error.value = e.message
        }

    } finally {
        if (request === productRequest) {
            busy.value = false
        }
    }
}


async function findAnalogs() {
    const request = productRequest

    analogBusy.value = true

    analogError.value = ''
    analogs.value = null

    try {
        const data = await api(
            `products/${product.value.id}/analogs/`
        )

        if (request === productRequest) {
            analogs.value = data
        }

    } catch (e) {
        if (request === productRequest) {
            analogError.value = e.message
        }

    } finally {
        if (request === productRequest) {
            analogBusy.value = false
        }
    }
}


watch(
    () => route.params.id,
    loadProduct,
    { immediate: true }
)
</script>


<template>

    <div v-if="busy" class="empty-state">
        Загрузка товара...
    </div>

    <div v-else-if="error" class="error-message">
        {{ error }}
    </div>

    <template v-else-if="product">

        <div class="breadcrumbs">

            <RouterLink to="/catalog">
                Каталог
            </RouterLink>

            / {{ product.article }}

        </div>


        <section class="panel product-detail">

            <div class="detail-image">

                <img
                    v-if="product.image_url"
                    :src="product.image_url"
                    :alt="product.name"
                >

                <span v-else class="image-placeholder">
                    Изображение отсутствует
                </span>

            </div>


            <div class="detail-info">

                <span class="muted">
                    {{ product.manufacturer.code }}
                </span>

                <h1>{{ product.article }}</h1>

                <p>{{ product.bearing_type?.name || product.name }}</p>

                <strong class="detail-price">
                    {{ formatPrice(product.price) }}
                </strong>

                <span
                    v-if="product.stock > 0"
                    class="stock-available"
                >
                    В наличии: {{ product.stock }} шт.
                </span>

                <span v-else class="stock-unavailable">
                    Нет в наличии
                </span>

                <button
                    class="button button-primary"
                    :disabled="analogBusy"
                    @click="findAnalogs"
                >
                    {{
                        analogBusy
                            ? 'Поиск аналогов...'
                            : 'Подобрать аналоги'
                    }}
                </button>
                <button
                    class="button button-primary"
                    @click="addToCart(product.id)"
                >
                    {{ cartQuantity(product.id)
                        ? `В корзине: ${cartQuantity(product.id)}`
                        : 'В корзину' }}
                </button>

            </div>

        </section>


        <!-- Описание -->

        <section
            v-if="product.description"
            class="panel page-section"
        >

            <h2>Описание</h2>

            <p class="product-description">
                {{ product.description }}
            </p>

        </section>


        <!-- Технические характеристики -->

        <section class="panel page-section">

            <h2>Технические характеристики</h2>

            <table class="characteristics-table">

                <tbody>

                    <tr>
                        <td>Производитель</td>
                        <td>
                            {{ product.manufacturer.name || product.manufacturer.code }}
                        </td>
                    </tr>

                    <tr>
                        <td>Тип подшипника</td>
                        <td>{{ product.bearing_type?.name || '—' }}</td>
                    </tr>

                    <tr
                        v-for="field in fields"
                        :key="field.key"
                    >

                        <td>{{ field.label }}</td>

                        <td>
                            {{
                                displayValue(
                                    product.characteristics[field.key]
                                )
                            }}
                        </td>

                    </tr>

                </tbody>

            </table>

        </section>


        <div v-if="analogError" class="error-message page-section">
            {{ analogError }}
        </div>


        <!-- Результаты подбора -->

        <section
            v-if="analogs"
            class="page-section"
        >

            <h2>Аналоги в каталоге</h2>

            <p class="muted section-counter">
                Найдено товаров: {{ analogs.total }}
            </p>

            <div
                v-if="!analogs.items.length"
                class="panel empty-state"
            >
                В каталоге магазина подходящие аналоги отсутствуют.
            </div>

            <div v-else class="products-grid">

                <ProductCard
                    v-for="item in analogs.items"
                    :key="item.product.id"
                    :product="item.product"
                    :status="item.status"
                />

            </div>

        </section>

    </template>

</template>