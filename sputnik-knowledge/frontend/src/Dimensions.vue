<script setup>
import { ref, onMounted } from 'vue'
import { api } from './api'

const items = ref([])
const types = ref([])

const search = ref('')
const selectedType = ref('')

const page = ref(1)
const pages = ref(1)
const total = ref(0)

const busy = ref(false)
const error = ref('')
const fieldErrors = ref({})

const draft = ref(null)
const editingId = ref(null)

const sizeFields = [
    {
        name: 'inner_d',
        label: 'Внутренний диаметр d, мм',
        required: true
    },
    {
        name: 'outer_d',
        label: 'Наружный диаметр D, мм',
        required: true
    },
    {
        name: 'width',
        label: 'Ширина B, мм',
        required: false
    },
    {
        name: 'height',
        label: 'Высота H, мм',
        required: false
    }
]

function formatSize(value) {
    if (value === null || value === undefined || value === '') {
        return '—'
    }

    return new Intl.NumberFormat('ru-RU', {
        maximumFractionDigits: 4,
        useGrouping: false
    }).format(Number(value))
}

async function loadItems(targetPage = 1) {
    busy.value = true
    error.value = ''

    const params = new URLSearchParams({
        page: targetPage,
        search: search.value,
        type: selectedType.value
    })

    try {
        const data = await api(`dimensions/?${params}`)

        items.value = data.items
        types.value = data.types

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
    selectedType.value = ''

    loadItems(1)
}

function createItem() {
    editingId.value = null
    error.value = ''
    fieldErrors.value = {}

    draft.value = {
        type: '',
        base_number: '',
        series: '',
        inner_d: '',
        outer_d: '',
        width: '',
        height: ''
    }
}

function editItem(item) {
    editingId.value = item.id
    error.value = ''
    fieldErrors.value = {}

    draft.value = {
        type: item.type,
        base_number: item.base_number,
        series: item.series ?? '',
        inner_d: item.inner_d,
        outer_d: item.outer_d,
        width: item.width ?? '',
        height: item.height ?? ''
    }
}

function closeForm() {
    draft.value = null
    editingId.value = null

    error.value = ''
    fieldErrors.value = {}
}

async function saveItem() {
    busy.value = true
    error.value = ''
    fieldErrors.value = {}

    const editing = editingId.value !== null

    const path = editing
        ? `dimensions/${editingId.value}/`
        : 'dimensions/'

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

async function deleteItem(item) {
    const confirmed = window.confirm(
        `Удалить типоразмер «${item.base_number}»?`
    )

    if (!confirmed) {
        return
    }

    busy.value = true
    error.value = ''

    try {
        await api(`dimensions/${item.id}/`, {
            method: 'DELETE'
        })

        await loadItems(page.value)

    } catch (e) {
        error.value = e.message
    } finally {
        busy.value = false
    }
}

onMounted(() => loadItems(1))
</script>


<template>

    <section class="panel">

        <div class="panel-header">

            <h2>
                {{
                    draft
                        ? editingId !== null
                            ? 'Редактирование типоразмера'
                            : 'Добавление типоразмера'
                        : 'Типоразмеры'
                }}
            </h2>

            <button
                v-if="!draft"
                class="button button-primary"
                :disabled="busy"
                @click="createItem"
            >
                + Типоразмер
            </button>

        </div>


        <div v-if="error" class="error-message">
            {{ error }}
        </div>


        <!-- Форма типоразмера -->

        <form
            v-if="draft"
            @submit.prevent="saveItem"
        >

            <div
                v-if="editingId !== null"
                class="form-notice"
            >
                Изменение типоразмера применяется ко всем
                подшипникам, которые с ним связаны.
            </div>


            <div class="form-grid">

                <div class="form-field">

                    <label for="dimension-type">
                        Тип подшипника *
                    </label>

                    <select
                        id="dimension-type"
                        v-model="draft.type"
                        required
                    >
                        <option disabled value="">
                            Выберите тип
                        </option>

                        <option
                            v-for="type in types"
                            :key="type.id"
                            :value="type.id"
                        >
                            {{ type.code }} — {{ type.name_ru }}
                        </option>

                    </select>

                    <div
                        v-for="message in fieldErrors.type || []"
                        :key="message"
                        class="field-error"
                    >
                        {{ message }}
                    </div>

                </div>


                <div class="form-field">

                    <label for="dimension-base">
                        Базовое обозначение *
                    </label>

                    <input
                        id="dimension-base"
                        v-model="draft.base_number"
                        maxlength="50"
                        required
                    >

                    <div
                        v-for="message in fieldErrors.base_number || []"
                        :key="message"
                        class="field-error"
                    >
                        {{ message }}
                    </div>

                </div>


                <div class="form-field">

                    <label for="dimension-series">
                        Серия
                    </label>

                    <input
                        id="dimension-series"
                        v-model="draft.series"
                        maxlength="20"
                    >

                    <div
                        v-for="message in fieldErrors.series || []"
                        :key="message"
                        class="field-error"
                    >
                        {{ message }}
                    </div>

                </div>

            </div>


            <h3 class="form-section-title">
                Габариты
            </h3>

            <div class="form-grid">

                <div
                    v-for="field in sizeFields"
                    :key="field.name"
                    class="form-field"
                >

                    <label :for="field.name">
                        {{ field.label }}
                        {{ field.required ? '*' : '' }}
                    </label>

                    <input
                        :id="field.name"
                        v-model="draft[field.name]"
                        type="number"
                        step="0.0001"
                        min="0.0001"
                        :required="field.required"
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

            <div
                v-for="message in fieldErrors.__all__ || []"
                :key="message"
                class="field-error"
            >
                {{ message }}
            </div>


            <div class="form-actions">

                <button
                    class="button button-primary"
                    :disabled="busy"
                    type="submit"
                >
                    {{ busy ? 'Сохранение...' : 'Сохранить' }}
                </button>

                <button
                    class="button button-secondary"
                    :disabled="busy"
                    type="button"
                    @click="closeForm"
                >
                    Отмена
                </button>

            </div>

        </form>


        <!-- Список типоразмеров -->

        <template v-else>

            <form
                class="filter-bar"
                @submit.prevent="loadItems(1)"
            >

                <input
                    v-model="search"
                    class="search-input"
                    placeholder="Обозначение, серия, габариты"
                    aria-label="Поиск типоразмеров"
                    :disabled="busy"
                >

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
                        v-for="type in types"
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
                            <th>Обозначение</th>
                            <th>Серия</th>
                            <th>Тип</th>
                            <th>d, мм</th>
                            <th>D, мм</th>
                            <th>B, мм</th>
                            <th>H, мм</th>
                            <th>Действия</th>
                        </tr>
                    </thead>

                    <tbody>

                        <tr
                            v-for="item in items"
                            :key="item.id"
                        >

                            <td>
                                <strong>
                                    {{ item.base_number }}
                                </strong>
                            </td>

                            <td>{{ item.series || '—' }}</td>

                            <td :title="item.type_name">
                                {{ item.type_code }}
                            </td>

                            <td>{{ formatSize(item.inner_d) }}</td>
                            <td>{{ formatSize(item.outer_d) }}</td>
                            <td>{{ formatSize(item.width) }}</td>
                            <td>{{ formatSize(item.height) }}</td>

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

                            <td colspan="8" class="empty-state">
                                {{
                                    busy
                                        ? 'Загрузка...'
                                        : 'Типоразмеры не найдены'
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