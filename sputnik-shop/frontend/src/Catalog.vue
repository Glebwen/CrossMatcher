<script setup>
import { ref, reactive, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { api } from './api'
import ProductCard from './ProductCard.vue'


const route = useRoute()
const router = useRouter()

const items = ref([])
const manufacturers = ref([])
const types = ref([])

const total = ref(0)
const page = ref(1)
const pages = ref(1)

const busy = ref(false)
const error = ref('')

let requestId = 0


const filters = reactive({
    search: '',
    manufacturer: '',
    type: '',

    d: '',
    D: '',
    B: '',
    H: '',

    in_stock: false,
    sort: 'article'
})


function readFilters() {
    for (const key of Object.keys(filters)) {

        if (key === 'in_stock') {
            filters[key] = route.query[key] === '1'
        } else {
            filters[key] = route.query[key]
                || (key === 'sort' ? 'article' : '')
        }
    }
}


async function loadProducts() {
    const currentRequest = ++requestId

    busy.value = true
    error.value = ''

    readFilters()

    const params = new URLSearchParams()

    for (const [key, value] of Object.entries(route.query)) {
        if (typeof value === 'string') {
            params.set(key, value)
        }
    }

    try {
        const data = await api(`products/?${params}`)

        if (currentRequest !== requestId) {
            return
        }

        items.value = data.items
        manufacturers.value = data.manufacturers
        types.value = data.types

        total.value = data.total
        page.value = data.page
        pages.value = data.pages

    } catch (e) {
        if (currentRequest === requestId) {
            error.value = e.message
        }
    } finally {
        if (currentRequest === requestId) {
            busy.value = false
        }
    }
}


function applyFilters(targetPage = 1) {
    const query = {
        page: String(targetPage)
    }

    for (const [key, value] of Object.entries(filters)) {

        if (key === 'in_stock') {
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
    router.push({
        name: 'catalog'
    })
}


watch(
    () => route.fullPath,
    () => {
        if (route.name === 'catalog') {
            loadProducts()
        }
    },
    { immediate: true }
)
</script>


<template>

    <div class="breadcrumbs">
        Главная / Каталог
    </div>

    <h1>Каталог подшипников</h1>


    <div class="catalog-layout">

        <!-- Фильтры -->

        <form
            class="panel catalog-filters"
            @submit.prevent="applyFilters(1)"
        >

            <h2>Фильтры</h2>

            <div class="form-field">

                <label for="filter-manufacturer">
                    Производитель
                </label>

                <select
                    id="filter-manufacturer"
                    v-model="filters.manufacturer"
                >

                    <option value="">
                        Все производители
                    </option>

                    <option
                        v-for="item in manufacturers"
                        :key="item.id"
                        :value="String(item.id)"
                    >
                        {{ item.code }}
                    </option>

                </select>

            </div>


            <div class="form-field">

                <label for="filter-type">
                    Тип подшипника
                </label>

                <select
                    id="filter-type"
                    v-model="filters.type"
                >

                    <option value="">
                        Все типы
                    </option>

                    <option
                        v-for="item in types"
                        :key="item.id"
                        :value="String(item.id)"
                    >
                        {{ item.name_ru }}
                    </option>

                </select>

            </div>


            <div
                v-for="field in [
                    { key: 'd', label: 'Внутренний диаметр d, мм' },
                    { key: 'D', label: 'Наружный диаметр D, мм' },
                    { key: 'B', label: 'Ширина B, мм' },
                    { key: 'H', label: 'Высота H, мм' }
                ]"
                :key="field.key"
                class="form-field"
            >

                <label :for="`filter-${field.key}`">
                    {{ field.label }}
                </label>

                <input
                    :id="`filter-${field.key}`"
                    v-model="filters[field.key]"
                    type="number"
                    min="0.0001"
                    step="any"
                >

            </div>


            <label class="checkbox-label">

                <input
                    type="checkbox"
                    v-model="filters.in_stock"
                >

                Только в наличии

            </label>


            <button
                type="submit"
                class="button button-primary"
                :disabled="busy"
            >
                Применить
            </button>

            <button
                type="button"
                class="button button-secondary"
                @click="resetFilters"
            >
                Сбросить
            </button>

        </form>


        <!-- Товары -->

        <section>

            <form
                class="catalog-toolbar"
                @submit.prevent="applyFilters(1)"
            >

                <input
                    v-model="filters.search"
                    placeholder="Поиск по артикулу"
                    aria-label="Поиск в каталоге"
                >

                <button class="button button-primary">
                    Найти
                </button>

                <select
                    v-model="filters.sort"
                    aria-label="Сортировка"
                    @change="applyFilters(1)"
                >

                    <option value="article">
                        По артикулу
                    </option>

                    <option value="price_asc">
                        Сначала дешевле
                    </option>

                    <option value="price_desc">
                        Сначала дороже
                    </option>

                    <option value="stock">
                        По наличию
                    </option>

                </select>

            </form>


            <div class="catalog-count">
                Найдено товаров: {{ total }}
            </div>

            <div v-if="error" class="error-message">
                {{ error }}
            </div>

            <div v-else-if="busy" class="empty-state">
                Загрузка товаров...
            </div>

            <div v-else-if="!items.length" class="panel empty-state">

                <h3>Товары не найдены</h3>

                <p>
                    Попробуйте изменить параметры поиска
                    или воспользоваться подбором аналогов.
                </p>

                <RouterLink
                    to="/selection"
                    class="button button-primary"
                >
                    Подобрать аналог
                </RouterLink>

            </div>


            <div v-else class="products-grid">

                <ProductCard
                    v-for="product in items"
                    :key="product.id"
                    :product="product"
                />

            </div>


            <div v-if="pages > 1" class="pagination">

                <button
                    class="button button-secondary"
                    :disabled="page <= 1"
                    @click="applyFilters(page - 1)"
                >
                    ← Назад
                </button>

                <span>{{ page }} из {{ pages }}</span>

                <button
                    class="button button-secondary"
                    :disabled="page >= pages"
                    @click="applyFilters(page + 1)"
                >
                    Далее →
                </button>

            </div>

        </section>

    </div>

</template>