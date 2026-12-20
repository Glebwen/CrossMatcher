<script setup>
import { ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import {
    api,
    formatNumber,
    formatPrice,
    productRoute
} from './api.js'

import {
    addToCart,
    cartQuantity
} from './store.js'

import ProductCard from './ProductCard.vue'

const route = useRoute()
const router = useRouter()

const product = ref(null)
const analogs = ref([])

const loading = ref(false)
const analogsLoading = ref(false)

const error = ref('')
const analogsError = ref('')

const characteristics = [
    ['inner_d', 'Внутренний диаметр, мм'],
    ['outer_d', 'Наружный диаметр, мм'],
    ['width', 'Ширина, мм'],
    ['height', 'Высота, мм'],

    ['precision_class', 'Класс точности'],
    ['seal', 'Тип уплотнения'],
    ['cage', 'Тип сепаратора'],
    ['arrangement', 'Схема установки'],
    ['preload', 'Преднатяг'],
    ['rolling_element', 'Материал тел качения'],
    ['contact_angle_deg', 'Угол контакта, °'],

    ['Cr_kN', 'Динамическая радиальная Cr, кН'],
    ['C0r_kN', 'Статическая радиальная C0r, кН'],
    ['Ca_kN', 'Динамическая осевая Ca, кН'],
    ['C0a_kN', 'Статическая осевая C0a, кН'],

    ['speed_grease_rpm', 'Пластичная смазка, об/мин'],
    ['speed_oil_rpm', 'Масло, об/мин'],
    ['speed_oil_air_rpm', 'Масло-воздух, об/мин'],

    ['mass_kg', 'Масса, кг']
]

const fieldLabels = {
    type_id: 'Тип подшипника',
    d: 'Внутренний диаметр',
    D: 'Наружный диаметр',
    B: 'Ширина',
    H: 'Высота',

    precision_class_id: 'Класс точности',
    seal_id: 'Тип уплотнения',
    cage_id: 'Тип сепаратора',
    arrangement_id: 'Схема установки',
    preload_id: 'Преднатяг',
    rolling_element_material_id: 'Материал тел качения',
    contact_angle_deg: 'Угол контакта',

    Cr_kN: 'Динамическая радиальная грузоподъёмность',
    C0r_kN: 'Статическая радиальная грузоподъёмность',
    Ca_kN: 'Динамическая осевая грузоподъёмность',
    C0a_kN: 'Статическая осевая грузоподъёмность',

    speed_grease_rpm: 'Скорость при пластичной смазке',
    speed_oil_rpm: 'Скорость при масляной смазке',
    speed_oil_air_rpm: 'Скорость при смазке масло-воздух',
    speed_rpm: 'Предельная частота вращения',

    mass_kg: 'Масса'
}

const translations = {
    steel: 'Сталь',
    ceramic: 'Керамика',

    OPEN: 'Открытый',

    PHENOLIC: 'Текстолитовый',
    BRASS: 'Латунный',
    STEEL: 'Стальной',
    PA: 'Полиамидный'
}

function characteristicValue(key) {

    const value = product.value?.characteristics?.[key]

    if (value == null || value === '') {
        return '—'
    }

    if (translations[value]) {
        return translations[value]
    }

    if (Number.isFinite(Number(value))) {
        return formatNumber(value)
    }

    return value
}

function comparisonValue(item, side) {

    const label = item[`${side}_label`]

    if (label) return label

    const value = item[side]

    if (value == null) return 'Неизвестно'

    if (item.field.endsWith('_id')) {
        return `ID ${value}`
    }

    if (Number.isFinite(Number(value))) {
        return formatNumber(value)
    }

    return translations[value] || value
}

let requestNumber = 0

async function loadProduct() {

    const currentRequest = ++requestNumber
    const id = route.params.id

    product.value = null
    analogs.value = []

    error.value = ''
    analogsError.value = ''

    loading.value = true
    analogsLoading.value = false

    try {

        const data = await api(`products/${id}/`)

        if (currentRequest !== requestNumber) return

        product.value = data
        const target = productRoute(data)

        if (route.params.slug !== target.params.slug) {
            router.replace({
                ...target,
                query: route.query,
                hash: route.hash
            })
        }

    } catch (e) {

        if (currentRequest === requestNumber) {
            error.value = e.message
        }

        return

    } finally {

        if (currentRequest === requestNumber) {
            loading.value = false
        }
    }

    // Автоматическая загрузка аналогов

    if (currentRequest !== requestNumber) return

    analogsLoading.value = true

    try {

        const data = await api(`products/${id}/analogs/`)

        if (currentRequest !== requestNumber) return

        analogs.value = data.items || []

    } catch (e) {

        if (currentRequest === requestNumber) {
            analogsError.value = e.message
        }

    } finally {

        if (currentRequest === requestNumber) {
            analogsLoading.value = false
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

    <div v-if="loading" class="empty-state">
        Загрузка товара...
    </div>

    <div v-else-if="error" class="error-message">
        {{ error }}
    </div>

    <template v-else-if="product">

        <div class="breadcrumbs">

            <RouterLink :to="{ name: 'catalog' }">
                Каталог
            </RouterLink>

            / {{ product.article }}

        </div>

        <!-- Основная информация -->

        <section class="panel product-detail">

            <div class="detail-image">

                <img
                    v-if="product.image_url"
                    :src="product.image_url"
                    :alt="product.article"
                >

                <div v-else class="image-placeholder">
                    Нет изображения
                </div>

            </div>

            <div class="detail-info">

                <div class="muted">
                    {{ product.manufacturer.code }}
                </div>

                <h1>{{ product.article }}</h1>

                <p>
                    {{ product.bearing_type?.name || 'Подшипник' }}
                </p>

                <div class="detail-price">
                    {{ formatPrice(product.price) }}
                </div>

                <p
                    :class="product.stock > 0
                        ? 'stock-available'
                        : 'stock-unavailable'"
                >
                    {{
                        product.stock > 0
                            ? `В наличии: ${product.stock} шт.`
                            : 'Нет в наличии'
                    }}
                </p>

                <button
                    class="button button-primary"
                    @click="addToCart(product.id)"
                >
                    {{
                        cartQuantity(product.id)
                            ? `В корзине: ${cartQuantity(product.id)}`
                            : 'В корзину'
                    }}
                </button>

            </div>

        </section>

        <!-- Описание -->

        <section
            v-if="product.description"
            class="panel page-section"
        >

            <h2>Описание</h2>

            <p>{{ product.description }}</p>

        </section>

        <!-- Технические характеристики -->

        <section class="panel page-section">

            <h2>Технические характеристики</h2>

            <table class="characteristics-table">

                <tbody>

                    <tr
                        v-for="[key, label] in characteristics"
                        :key="key"
                    >
                        <td>{{ label }}</td>

                        <td>{{ characteristicValue(key) }}</td>
                    </tr>

                </tbody>

            </table>

        </section>

        <!-- Аналоги -->

        <section class="page-section">

            <h2>Аналоги в каталоге</h2>

            <p v-if="analogsLoading" class="muted">
                Выполняется подбор аналогов...
            </p>

            <div v-else-if="analogsError" class="error-message">
                {{ analogsError }}
            </div>

            <div
                v-else-if="!analogs.length"
                class="panel empty-state"
            >
                В каталоге не найдено подходящих аналогов
            </div>

            <template v-else>

                <p class="muted">
                    Найдено товаров: {{ analogs.length }}
                </p>

                <div class="products-grid analogs-grid">

                    <ProductCard
                        v-for="item in analogs"
                        :key="item.product.id"
                        :product="item.product"
                        :status="item.status"
                    >

                        <template #comparison>

                            <details class="analog-comparison">

                                <summary>
                                    Сравнить характеристики
                                </summary>

                                <!-- Различия -->

                                <div
                                    v-if="item.differences?.length"
                                    class="comparison-group comparison-difference"
                                >

                                    <strong>Различия</strong>

                                    <div
                                        v-for="diff in item.differences"
                                        :key="diff.field"
                                        class="comparison-entry"
                                    >

                                        <div>
                                            {{ diff.label || fieldLabels[diff.field] }}
                                        </div>

                                        <div class="comparison-values">

                                            <span>
                                                {{ comparisonValue(diff, 'original') }}
                                            </span>

                                            <span>→</span>

                                            <span>
                                                {{ comparisonValue(diff, 'candidate') }}
                                            </span>

                                        </div>

                                    </div>

                                </div>

                                <!-- Улучшенные характеристики -->

                                <div
                                    v-if="item.improved?.length"
                                    class="comparison-group comparison-improved"
                                >

                                    <strong>Улучшения</strong>

                                    <div
                                        v-for="diff in item.improved"
                                        :key="diff.field"
                                        class="comparison-entry"
                                    >

                                        <div>
                                            {{ diff.label || fieldLabels[diff.field] }}
                                        </div>

                                        <div class="comparison-values">

                                            <span>
                                                {{ comparisonValue(diff, 'original') }}
                                            </span>

                                            <span>→</span>

                                            <span>
                                                {{ comparisonValue(diff, 'candidate') }}
                                            </span>

                                        </div>

                                    </div>

                                </div>

                                <!-- Неизвестные характеристики -->

                                <div
                                    v-if="item.unknown?.length"
                                    class="comparison-group comparison-unknown"
                                >

                                    <strong>Недостаточно данных</strong>

                                    <ul>

                                        <li
                                            v-for="field in item.unknown"
                                            :key="field"
                                        >
                                            {{ fieldLabels[field] || field }}
                                        </li>

                                    </ul>

                                </div>

                                <p
                                    v-if="
                                        !item.differences?.length
                                        && !item.improved?.length
                                        && !item.unknown?.length
                                    "
                                    class="comparison-success"
                                >
                                    По проверенным характеристикам
                                    различий не обнаружено.
                                </p>

                                <p
                                    v-if="item.status === 'conditional'"
                                    class="comparison-note"
                                >
                                    Необходима дополнительная проверка
                                    совместимости.
                                </p>

                            </details>

                        </template>

                    </ProductCard>

                </div>

            </template>

        </section>

    </template>

</template>