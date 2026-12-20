<script setup>
import { reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { api } from './api.js'
import ProductCard from './ProductCard.vue'

const route = useRoute()
const router = useRouter()

const initialFilters = {
    search: '',

    manufacturer: [],
    type: [],

    d_min: '',
    d_max: '',

    D_min: '',
    D_max: '',

    B_min: '',
    B_max: '',

    H_min: '',
    H_max: '',

    precision_class: [],
    seal: [],
    cage: [],
    arrangement: [],
    preload: [],
    rolling_element: [],
    contact_angle_deg: [],

    min_Cr_kN: '',
    min_C0r_kN: '',
    min_Ca_kN: '',
    min_C0a_kN: '',

    min_speed_grease_rpm: '',
    min_speed_oil_rpm: '',
    min_speed_oil_air_rpm: '',

    max_mass_kg: '',
    min_price: '',
    max_price: '',

    in_stock: false,
    sort: 'availability'
}

const filters = reactive({ ...initialFilters })

const products = ref([])
const manufacturers = ref([])
const types = ref([])
const filterOptions = ref({})

const total = ref(0)
const page = ref(1)
const pages = ref(1)
const pageSize = ref(21)

const loading = ref(false)
const error = ref('')

const dimensions = [
    ['d_min', 'd_max', 'Внутренний диаметр'],
    ['D_min', 'D_max', 'Наружный диаметр'],
    ['B_min', 'B_max', 'Ширина'],
    ['H_min', 'H_max', 'Высота']
]

const characteristics = [
    ['precision_class', 'Класс точности'],
    ['seal', 'Тип уплотнения'],
    ['cage', 'Тип сепаратора'],
    ['arrangement', 'Схема установки'],
    ['preload', 'Преднатяг'],
    ['rolling_element', 'Материал тел качения'],
    ['contact_angle_deg', 'Угол контакта, °']
]

const loads = [
    ['min_Cr_kN', 'Динамическая радиальная Cr'],
    ['min_C0r_kN', 'Статическая радиальная C0r'],
    ['min_Ca_kN', 'Динамическая осевая Ca'],
    ['min_C0a_kN', 'Статическая осевая C0a']
]

const speeds = [
    ['min_speed_grease_rpm', 'Пластичная смазка'],
    ['min_speed_oil_rpm', 'Масло'],
    ['min_speed_oil_air_rpm', 'Масло-воздух']
]

const translations = {
    rolling_element: {
        steel: 'Сталь',
        ceramic: 'Керамика'
    },
    seal: {
        OPEN: 'Открытый',
        '2RS': '2RS — резиновое с двух сторон',
        '2Z': '2Z — металлическое с двух сторон',
        RS: 'RS — резиновое с одной стороны',
        Z: 'Z — металлическое с одной стороны'
    },
    cage: {
        STEEL: 'Стальной',
        BRASS: 'Латунный',
        PHENOLIC: 'Текстолитовый',
        PA: 'Полиамидный',
        PEEK: 'PEEK',
        PPS: 'PPS'
    }
}

function optionLabel(field, value) {
    return translations[field]?.[value] || value
}

let requestNumber = 0

async function loadProducts() {
    const currentRequest = ++requestNumber

    loading.value = true
    error.value = ''

    for (const key of Object.keys(initialFilters)) {
        const value = route.query[key]

        if (Array.isArray(initialFilters[key])) {
            filters[key] = value == null
                ? []
                : Array.isArray(value)
                    ? value.map(String)
                    : [String(value)]

        } else if (key === 'in_stock') {
            filters[key] = value === '1'

        } else {
            filters[key] = String(
                value ?? initialFilters[key]
            )
        }
    }

    const params = new URLSearchParams()

    for (const [key, value] of Object.entries(route.query)) {
        if (Array.isArray(value)) {
            for (const item of value) {
                if (item != null && item !== '') {
                    params.append(key, String(item))
                }
            }

        } else if (value != null && value !== '') {
            params.set(key, String(value))
        }
    }

    try {
        const data = await api(`products/?${params.toString()}`)


        if (currentRequest !== requestNumber) return

        products.value = data.items
        manufacturers.value = data.manufacturers
        types.value = data.types
        filterOptions.value = data.filters || {}

        total.value = data.total
        page.value = data.page
        pages.value = data.pages
        pageSize.value = data.page_size || 21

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

function applyFilters() {
    const query = {}

    for (const [key, value] of Object.entries(filters)) {

        if (Array.isArray(value)) {
            if (value.length) {
                query[key] = value.map(String)
            }

        } else if (key === 'in_stock') {
            if (value) {
                query[key] = '1'
            }

        } else if (value !== '') {
            query[key] = String(value)
        }
    }

    router.push({
        name: 'catalog',
        query
    })
}

function resetFilters() {
    for (const [key, value] of Object.entries(initialFilters)) {
        filters[key] = Array.isArray(value) ? [] : value
    }

    router.push({
        name: 'catalog'
    })
}

function changePage(number) {
    router.push({
        name: 'catalog',
        query: {
            ...route.query,
            page: number
        }
    })
}

watch(() => route.query, loadProducts, { immediate: true })
</script>

<template>
    <h1>Каталог подшипников</h1>

    <div class="catalog-layout">

        <aside class="panel catalog-filters">

            <h2>Фильтры</h2>

            <form @submit.prevent="applyFilters">

                <!-- Тип подшипника -->

                <details class="filter-section">
                    <summary>
                        Тип подшипника

                        <span v-if="filters.type.length" class="filter-count">
                            {{ filters.type.length }}
                        </span>
                    </summary>

                    <div class="filter-options">
                        <label v-for="item in types" :key="item.id" class="filter-option">
                            <input v-model="filters.type" type="checkbox" :value="String(item.id)">
                            <span>{{ item.name }}</span>
                        </label>
                    </div>
                </details>

                <!-- Габариты -->

                <h3>Габариты, мм</h3>

                <div
                    v-for="[minKey, maxKey, label] in dimensions"
                    :key="minKey"
                    class="dimension-filter"
                >

                    <label>{{ label }}</label>

                    <div class="filter-grid">

                        <input
                            v-model="filters[minKey]"
                            type="number"
                            min="0"
                            step="any"
                            placeholder="От"
                            :aria-label="`${label}: от`"
                        >

                        <input
                            v-model="filters[maxKey]"
                            type="number"
                            min="0"
                            step="any"
                            placeholder="До"
                            :aria-label="`${label}: до`"
                        >

                    </div>

                </div>

                <!-- Наличие -->

                <label class="checkbox-label">
                    <input v-model="filters.in_stock" type="checkbox">
                    Только в наличии
                </label>

                <!-- Конструктивные характеристики -->

                <details v-for="[key, label] in characteristics" :key="key" class="filter-section">
                    <summary>
                        {{ label }}

                        <span v-if="filters[key].length" class="filter-count">
                            {{ filters[key].length }}
                        </span>
                    </summary>

                    <div class="filter-options">

                        <label v-for="value in filterOptions[key] || []" :key="value" class="filter-option">
                            <input v-model="filters[key]" type="checkbox" :value="String(value)">

                            <span>
                                {{ optionLabel(key, value) }}
                            </span>
                        </label>

                        <div v-if="!filterOptions[key]?.length" class="muted">
                            Нет значений
                        </div>

                    </div>
                </details>

                <!-- Грузоподъёмность -->

                <details class="filter-section">
                    <summary>Грузоподъёмность</summary>

                    <label v-for="[key, label] in loads" :key="key" class="form-field">
                        {{ label }}, кН

                        <input v-model="filters[key]" type="number" min="0" step="any" placeholder="Не менее">
                    </label>
                </details>

                <!-- Частота вращения -->

                <details class="filter-section">
                    <summary>Частота вращения</summary>

                    <label v-for="[key, label] in speeds" :key="key" class="form-field">
                        {{ label }}, об/мин

                        <input v-model="filters[key]" type="number" min="0" step="1" placeholder="Не менее">
                    </label>
                </details>

                <!-- Масса -->

                <details class="filter-section">
                    <summary>Масса</summary>

                    <label class="form-field">
                        Масса, кг

                        <input v-model="filters.max_mass_kg" type="number" min="0" step="any" placeholder="Не более">
                    </label>
                </details>

                <!-- Производители -->

                <details class="filter-section">
                    <summary>
                        Производитель

                        <span v-if="filters.manufacturer.length" class="filter-count">
                            {{ filters.manufacturer.length }}
                        </span>
                    </summary>

                    <div class="filter-options">
                        <label v-for="item in manufacturers" :key="item.id" class="filter-option">
                            <input v-model="filters.manufacturer" type="checkbox" :value="String(item.id)">

                            <span>{{ item.name }}</span>
                        </label>
                    </div>
                </details>

                <!-- Цена -->

                <h3>Цена, ₽</h3>

                <div class="filter-grid">
                    <input v-model="filters.min_price" type="number" min="0" step="0.01" placeholder="От">

                    <input v-model="filters.max_price" type="number" min="0" step="0.01" placeholder="До">
                </div>

                <!-- Действия -->

                <div class="filter-actions">
                    <button class="button button-primary" type="submit">
                        Применить
                    </button>

                    <button class="button button-secondary" type="button" @click="resetFilters">
                        Сбросить
                    </button>
                </div>

            </form>

        </aside>
        <section>

            <div class="catalog-toolbar">

                <div class="catalog-results">
                    <div class="catalog-count">
                        Найдено: <strong>{{ total.toLocaleString('ru-RU') }}</strong>
                    </div>

                    <span v-if="total > 0 && !loading" class="catalog-range">
                        Показано {{ (page - 1) * pageSize + 1 }}–{{ Math.min(page * pageSize, total) }}
                    </span>
                </div>

                <label class="catalog-sort">
                    <span>Сортировка:</span>

                    <select v-model="filters.sort" @change="applyFilters">
                        <option value="availability">По наличию и артикулу</option>
                        <option value="article">По артикулу</option>
                        <option value="price_asc">Сначала дешевле</option>
                        <option value="price_desc">Сначала дороже</option>
                        <option value="stock">По наличию</option>
                    </select>
                </label>

            </div>

            <div v-if="loading" class="empty-state">
                Загрузка...
            </div>

            <div v-else-if="error" class="error-message">
                {{ error }}
            </div>

            <div v-else-if="products.length === 0" class="empty-state">
                Товары не найдены
            </div>

            <div v-else class="products-grid">
                <ProductCard v-for="product in products" :key="product.id" :product="product" />
            </div>

            <div v-if="pages > 1 && !loading" class="pagination">
                <button class="button button-secondary" :disabled="page <= 1" @click="changePage(page - 1)">
                    Назад
                </button>

                <span>Страница {{ page }} из {{ pages }}</span>

                <button class="button button-secondary" :disabled="page >= pages" @click="changePage(page + 1)">
                    Далее
                </button>
            </div>

        </section>

    </div>
</template>