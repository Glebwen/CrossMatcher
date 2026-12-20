<script setup>
import { ref, onMounted, onBeforeUnmount } from 'vue'
import { api } from './api'

const props = defineProps({
    preset: {
        type: Object,
        default: null
    }
})

const items = ref([])
const options = ref({})

const search = ref('')
const selectedManufacturer = ref('')
const selectedType = ref('')

const page = ref(1)
const pages = ref(1)
const total = ref(0)

const busy = ref(false)
const error = ref('')
const fieldErrors = ref({})

const draft = ref(null)
const editingId = ref(null)

const dimensionText = ref('')
const dimensionResults = ref([])
const dimensionBusy = ref(false)
const dimensionOpen = ref(false)
const dimensionError = ref('')
const dimensionTotal = ref(0)

let dimensionTimer = null
let dimensionRequest = 0


// Описание полей формы

const groups = [
    {
        title: 'Конструктивные характеристики',
        fields: [
            { name: 'precision_class', label: 'Класс точности', select: true },
            { name: 'seal', label: 'Тип уплотнения', select: true },
            { name: 'cage', label: 'Тип сепаратора', select: true },
            { name: 'arrangement', label: 'Схема установки', select: true },
            { name: 'preload', label: 'Преднатяг', select: true },
            { name: 'contact_angle_deg', label: 'Угол контакта, °', step: 'any', max: 90 }
        ]
    },
    {
        title: 'Материалы',
        fields: [
            {
                name: 'rolling_element_material',
                label: 'Материал тел качения',
                select: true
            }
        ]
    },
    {
        title: 'Грузоподъёмность',
        fields: [
            { name: 'Cr_kN', label: 'Динамическая радиальная Cr, кН', step: 'any' },
            { name: 'C0r_kN', label: 'Статическая радиальная C0r, кН', step: 'any' },
            { name: 'Ca_kN', label: 'Динамическая осевая Ca, кН', step: 'any' },
            { name: 'C0a_kN', label: 'Статическая осевая C0a, кН', step: 'any' }
        ]
    },
    {
        title: 'Предельная частота вращения',
        fields: [
            { name: 'speed_grease_rpm', label: 'Пластичная смазка, об/мин', step: '1' },
            { name: 'speed_oil_rpm', label: 'Масло, об/мин', step: '1' },
            { name: 'speed_oil_air_rpm', label: 'Масло-воздух, об/мин', step: '1' }
        ]
    },
    {
        title: 'Масса',
        fields: [
            { name: 'mass_kg', label: 'Масса, кг', step: 'any' }
        ]
    }
]


// Форматирование габаритов

function formatSize(value) {
    if (value === null || value === undefined || value === '') {
        return '—'
    }

    return new Intl.NumberFormat('ru-RU', {
        maximumFractionDigits: 4,
        useGrouping: false
    }).format(Number(value))
}

function sizeLabel(dimension) {
    if (!dimension) {
        return '—'
    }

    const d = formatSize(dimension.inner_d)
    const D = formatSize(dimension.outer_d)
    const B = formatSize(dimension.width)
    const H = formatSize(dimension.height)

    let text = `${d} × ${D}`

    if (dimension.width != null) {
        text += ` × ${B}`
    }

    if (dimension.height != null) {
        text += ` · H ${H}`
    }

    return text
}

function dimensionLabel(dimension) {
    return [
        dimension.base_number,
        dimension.series,
        dimension.type_code,
        sizeLabel(dimension)
    ].filter(Boolean).join(' · ')
}


// Получение подшипников

async function loadItems(targetPage = 1) {
    busy.value = true
    error.value = ''

    const params = new URLSearchParams({
        page: targetPage,
        search: search.value,
        manufacturer: selectedManufacturer.value,
        type: selectedType.value
    })

    try {
        const data = await api(`bearings/?${params}`)

        items.value = data.items
        options.value = data.options

        page.value = data.page
        pages.value = data.pages
        total.value = data.total

    } catch (e) {
        error.value = e.message
    } finally {
        busy.value = false
    }
}

function resetFilters() {
    search.value = ''
    selectedManufacturer.value = ''
    selectedType.value = ''

    loadItems(1)
}


// Поиск типоразмера

function clearDimensionSearch() {
    clearTimeout(dimensionTimer)

    dimensionRequest++

    dimensionResults.value = []
    dimensionOpen.value = false
    dimensionBusy.value = false
    dimensionError.value = ''
    dimensionTotal.value = 0
}

function searchDimensions(event) {
    dimensionText.value = event.target.value

    draft.value.dimension = ''

    clearDimensionSearch()

    const query = dimensionText.value.trim()

    if (!query) {
        return
    }

    const requestId = dimensionRequest

    dimensionOpen.value = true
    dimensionBusy.value = true

    dimensionTimer = setTimeout(async () => {
        try {
            const params = new URLSearchParams({
                search: query
            })

            const data = await api(`dimensions/?${params}`)

            if (requestId === dimensionRequest) {
                dimensionResults.value = data.items
                dimensionTotal.value = data.total
            }

        } catch (e) {
            if (requestId === dimensionRequest) {
                dimensionError.value = e.message
            }
        } finally {
            if (requestId === dimensionRequest) {
                dimensionBusy.value = false
            }
        }
    }, 250)
}

function selectDimension(dimension) {
    draft.value.dimension = dimension.id

    dimensionText.value = dimensionLabel(dimension)

    clearDimensionSearch()
}


// Создание формы

function createItem() {
    editingId.value = null

    error.value = ''
    fieldErrors.value = {}

    draft.value = {
        manufacturer: '',
        designation: '',
        dimension: ''
    }

    for (const group of groups) {
        for (const field of group.fields) {
            draft.value[field.name] = ''
        }
    }

    dimensionText.value = ''
    clearDimensionSearch()
}


// Редактирование формы

function editItem(item) {
    editingId.value = item.id

    error.value = ''
    fieldErrors.value = {}

    draft.value = {
        manufacturer: item.manufacturer,
        designation: item.designation,
        dimension: item.dimension
    }

    for (const group of groups) {
        for (const field of group.fields) {
            draft.value[field.name] = item[field.name] ?? ''
        }
    }

    clearDimensionSearch()

    dimensionText.value = dimensionLabel(
        item.dimension_info
    )
}

function closeForm() {
    clearDimensionSearch()

    draft.value = null
    editingId.value = null

    dimensionText.value = ''
    error.value = ''
    fieldErrors.value = {}
}


// Сохранение

async function saveItem() {
    error.value = ''
    fieldErrors.value = {}

    if (!draft.value.dimension) {
        error.value = 'Выберите типоразмер из результатов поиска'
        return
    }

    busy.value = true

    const editing = editingId.value !== null

    const path = editing
        ? `bearings/${editingId.value}/`
        : 'bearings/'

    try {
        await api(path, {
            method: editing ? 'PUT' : 'POST',
            body: draft.value
        })

        closeForm()
        await loadItems(editing ? page.value : 1)

    } catch (e) {
        error.value = e.message
        fieldErrors.value = e.data?.fields || {}
    } finally {
        busy.value = false
    }
}


// Удаление

async function deleteItem(item) {
    const confirmed = window.confirm(
        `Удалить подшипник «${item.manufacturer_code} ${item.designation}»?`
    )

    if (!confirmed) {
        return
    }

    busy.value = true
    error.value = ''

    try {
        await api(`bearings/${item.id}/`, {
            method: 'DELETE'
        })

        await loadItems(page.value)

    } catch (e) {
        error.value = e.message
    } finally {
        busy.value = false
    }
}

onMounted(async () => {
    await loadItems(1)

    if (props.preset && !error.value) {
        createItem()

        draft.value.designation = props.preset.designation || ''
        draft.value.manufacturer = props.preset.manufacturer || ''
    }
})
onBeforeUnmount(clearDimensionSearch)

</script>


<template>

    <section class="panel">

        <div class="panel-header">

            <h2>
                {{
                    draft
                        ? editingId !== null
                            ? 'Редактирование подшипника'
                            : 'Добавление подшипника'
                        : 'Подшипники'
                }}
            </h2>

            <button
                v-if="!draft"
                class="button button-primary"
                :disabled="busy"
                @click="createItem"
            >
                + Подшипник
            </button>

        </div>

        <div v-if="error" class="error-message">
            {{ error }}
        </div>


        <!-- Форма подшипника -->

        <form
            v-if="draft"
            @submit.prevent="saveItem"
        >

            <h3 class="form-section-title">
                Основные сведения
            </h3>

            <div class="form-grid">

                <div class="form-field">

                    <label for="bearing-manufacturer">
                        Производитель *
                    </label>

                    <select
                        id="bearing-manufacturer"
                        v-model="draft.manufacturer"
                        required
                    >

                        <option disabled value="">
                            Выберите производителя
                        </option>

                        <option
                            v-for="option in options.manufacturer || []"
                            :key="option.id"
                            :value="option.id"
                        >
                            {{ option.label }}
                        </option>

                    </select>

                    <div
                        v-for="message in fieldErrors.manufacturer || []"
                        :key="message"
                        class="field-error"
                    >
                        {{ message }}
                    </div>

                </div>


                <div class="form-field">

                    <label for="bearing-designation">
                        Артикул *
                    </label>

                    <input
                        id="bearing-designation"
                        v-model="draft.designation"
                        maxlength="150"
                        required
                    >

                    <div
                        v-for="message in fieldErrors.designation || []"
                        :key="message"
                        class="field-error"
                    >
                        {{ message }}
                    </div>

                </div>

            </div>


            <!-- Выбор типоразмера -->

            <h3 class="form-section-title">
                Габариты
            </h3>

            <div class="form-field dimension-picker">

                <label for="bearing-dimension">
                    Типоразмер *
                </label>

                <input
                    id="bearing-dimension"
                    :value="dimensionText"
                    placeholder="Поиск по обозначению, серии, типу или габаритам"
                    autocomplete="off"
                    required
                    @input="searchDimensions"
                >

                <div
                    v-if="dimensionOpen"
                    class="dimension-results"
                >

                    <div
                        v-if="dimensionBusy"
                        class="dimension-result-message"
                    >
                        Поиск...
                    </div>

                    <div
                        v-else-if="dimensionError"
                        class="dimension-result-message field-error"
                    >
                        {{ dimensionError }}
                    </div>

                    <div
                        v-else-if="!dimensionResults.length"
                        class="dimension-result-message"
                    >
                        Типоразмеры не найдены
                    </div>

                    <template v-else>

                        <button
                            v-for="dimension in dimensionResults"
                            :key="dimension.id"
                            type="button"
                            class="dimension-result"
                            @click="selectDimension(dimension)"
                        >
                            {{ dimensionLabel(dimension) }}
                        </button>

                        <div
                            v-if="dimensionTotal > dimensionResults.length"
                            class="dimension-result-message"
                        >
                            Уточните запрос для просмотра остальных результатов
                        </div>

                    </template>

                </div>

                <div
                    v-for="message in fieldErrors.dimension || []"
                    :key="message"
                    class="field-error"
                >
                    {{ message }}
                </div>

            </div>


            <!-- Технические характеристики -->

            <div
                v-for="group in groups"
                :key="group.title"
            >

                <h3 class="form-section-title">
                    {{ group.title }}
                </h3>

                <div class="form-grid">

                    <div
                        v-for="field in group.fields"
                        :key="field.name"
                        class="form-field"
                    >

                        <label :for="field.name">
                            {{ field.label }}
                        </label>

                        <select
                            v-if="field.select"
                            :id="field.name"
                            v-model="draft[field.name]"
                        >

                            <option value="">
                                Неизвестно
                            </option>

                            <option
                                v-for="option in options[field.name] || []"
                                :key="option.id"
                                :value="option.id"
                            >
                                {{ option.label }}
                            </option>

                        </select>

                        <input
                            v-else
                            :id="field.name"
                            v-model="draft[field.name]"
                            type="number"
                            min="0"
                            :step="field.step"
                            :max="field.max"
                        >

                        <div
                            v-for="message in fieldErrors[field.name] || []"
                            :key="message"
                            class="field-error"
                        >
                            {{ message }}
                        </div>

                    </div>

                </div>

            </div>


            <div
                v-for="message in fieldErrors.__all__ || []"
                :key="message"
                class="field-error"
            >
                {{ message }}
            </div>


            <div class="form-actions">

                <button
                    type="submit"
                    class="button button-primary"
                    :disabled="busy"
                >
                    {{ busy ? 'Сохранение...' : 'Сохранить' }}
                </button>

                <button
                    type="button"
                    class="button button-secondary"
                    :disabled="busy"
                    @click="closeForm"
                >
                    Отмена
                </button>

            </div>

        </form>


        <!-- Таблица подшипников -->

        <template v-else>

            <form
                class="filter-bar"
                @submit.prevent="loadItems(1)"
            >

                <input
                    v-model="search"
                    class="search-input"
                    placeholder="Поиск по артикулу"
                    aria-label="Поиск по артикулу"
                    :disabled="busy"
                >

                <select
                    v-model="selectedManufacturer"
                    class="filter-select"
                    aria-label="Производитель"
                    :disabled="busy"
                    @change="loadItems(1)"
                >

                    <option value="">
                        Все производители
                    </option>

                    <option
                        v-for="option in options.manufacturer || []"
                        :key="option.id"
                        :value="option.id"
                    >
                        {{ option.label }}
                    </option>

                </select>


                <select
                    v-model="selectedType"
                    class="filter-select"
                    aria-label="Тип подшипника"
                    :disabled="busy"
                    @change="loadItems(1)"
                >

                    <option value="">
                        Все типы
                    </option>

                    <option
                        v-for="type in options.types || []"
                        :key="type.id"
                        :value="type.id"
                    >
                        {{ type.code }} — {{ type.name_ru }}
                    </option>

                </select>


                <button
                    type="submit"
                    class="button button-primary"
                    :disabled="busy"
                >
                    Найти
                </button>

                <button
                    type="button"
                    class="button button-secondary"
                    :disabled="busy"
                    @click="resetFilters"
                >
                    Сбросить
                </button>

            </form>


            <div class="table-wrapper">

                <table class="data-table">

                    <thead>
                        <tr>
                            <th>Артикул</th>
                            <th>Производитель</th>
                            <th>Тип</th>
                            <th>Габариты, мм</th>
                            <th>Точность</th>
                            <th>Действия</th>
                        </tr>
                    </thead>

                    <tbody>

                        <tr
                            v-for="item in items"
                            :key="item.id"
                        >

                            <td>
                                <strong>{{ item.designation }}</strong>
                            </td>

                            <td>{{ item.manufacturer_code }}</td>

                            <td :title="item.dimension_info.type_name">
                                {{ item.dimension_info.type_code }}
                            </td>

                            <td>
                                {{ sizeLabel(item.dimension_info) }}
                            </td>

                            <td>
                                {{ item.precision_code || '—' }}
                            </td>

                            <td>

                                <div class="table-actions">

                                    <button
                                        class="action-edit"
                                        :disabled="busy"
                                        @click="editItem(item)"
                                    >
                                        Изменить
                                    </button>

                                    <button
                                        class="action-delete"
                                        :disabled="busy"
                                        @click="deleteItem(item)"
                                    >
                                        Удалить
                                    </button>

                                </div>

                            </td>

                        </tr>

                        <tr v-if="!items.length">

                            <td colspan="6" class="empty-state">
                                {{
                                    busy
                                        ? 'Загрузка...'
                                        : 'Подшипники не найдены'
                                }}
                            </td>

                        </tr>

                    </tbody>

                </table>

            </div>


            <!-- Пагинация -->

            <div class="pagination">

                <span class="record-count">
                    Найдено записей: {{ total }}
                </span>

                <div class="pagination-buttons">

                    <button
                        class="button button-secondary"
                        :disabled="page <= 1 || busy"
                        @click="loadItems(1)"
                    >
                        «
                    </button>

                    <button
                        class="button button-secondary"
                        :disabled="page <= 1 || busy"
                        @click="loadItems(page - 1)"
                    >
                        ‹
                    </button>

                    <span>
                        {{ page }} из {{ pages }}
                    </span>

                    <button
                        class="button button-secondary"
                        :disabled="page >= pages || busy"
                        @click="loadItems(page + 1)"
                    >
                        ›
                    </button>

                    <button
                        class="button button-secondary"
                        :disabled="page >= pages || busy"
                        @click="loadItems(pages)"
                    >
                        »
                    </button>

                </div>

            </div>

        </template>

    </section>

</template>