<script setup>
import { ref, computed, onMounted } from 'vue'
import { api } from './api'

const references = ref([])
const selected = ref('')

const title = ref('')
const fields = ref([])
const items = ref([])

const search = ref('')
const busy = ref(false)
const error = ref('')
const fieldErrors = ref({})

const draft = ref(null)
const editingId = ref(null)

const filteredItems = computed(() => {
    const query = search.value.trim().toLowerCase()

    if (!query) {
        return items.value
    }

    return items.value.filter(item =>
        fields.value.some(field =>
            displayValue(item[field.name])
                .toLowerCase()
                .includes(query)
        )
    )
})

function displayValue(value) {
    if (value === true) return 'Да'
    if (value === false) return 'Нет'
    if (value === null || value === undefined || value === '') {
        return '—'
    }

    return String(value)
}

async function loadReferences() {
    busy.value = true
    error.value = ''

    try {
        references.value = await api('references/')

        if (references.value.length) {
            await selectReference(references.value[0].key)
        }
    } catch (e) {
        error.value = e.message
    } finally {
        busy.value = false
    }
}

async function loadItems() {
    const data = await api(
        `references/${selected.value}/`
    )

    title.value = data.title
    fields.value = data.fields
    items.value = data.items
}

async function selectReference(key) {
    selected.value = key
    search.value = ''
    draft.value = null
    error.value = ''
    fieldErrors.value = {}

    busy.value = true

    try {
        await loadItems()
    } catch (e) {
        error.value = e.message
        title.value = ''
        fields.value = []
        items.value = []
    } finally {
        busy.value = false
    }
}

function createItem() {
    editingId.value = null
    fieldErrors.value = {}
    error.value = ''

    draft.value = {}

    for (const field of fields.value) {
        if (field.type === 'boolean') {
            draft.value[field.name] = field.nullable
                ? null
                : false
        } else {
            draft.value[field.name] = ''
        }
    }
}

function editItem(item) {
    editingId.value = item.id
    fieldErrors.value = {}
    error.value = ''

    draft.value = {}

    for (const field of fields.value) {
        draft.value[field.name] = item[field.name]
    }
}

function closeForm() {
    draft.value = null
    editingId.value = null
    fieldErrors.value = {}
    error.value = ''
}

async function saveItem() {
    busy.value = true
    error.value = ''
    fieldErrors.value = {}

    const body = {}

    for (const field of fields.value) {
        let value = draft.value[field.name]

        if (field.type === 'number' && value === '') {
            value = null
        }

        body[field.name] = value
    }

    const editing = editingId.value !== null

    const url = editing
        ? `references/${selected.value}/${editingId.value}/`
        : `references/${selected.value}/`

    try {
        await api(url, {
            method: editing ? 'PUT' : 'POST',
            body
        })

        closeForm()
        await loadItems()

    } catch (e) {
        error.value = e.message
        fieldErrors.value = e.data?.fields || {}
    } finally {
        busy.value = false
    }
}

async function deleteItem(item) {
    const name = item.code || item.name_en || item.id

    if (!window.confirm(`Удалить запись «${name}»?`)) {
        return
    }

    busy.value = true
    error.value = ''

    try {
        await api(
            `references/${selected.value}/${item.id}/`,
            { method: 'DELETE' }
        )

        await loadItems()

    } catch (e) {
        error.value = e.message
    } finally {
        busy.value = false
    }
}

onMounted(loadReferences)
</script>


<template>

    <div class="reference-layout">

        <!-- Список справочников -->

        <aside class="reference-menu">

            <button
                v-for="reference in references"
                :key="reference.key"
                class="reference-link"
                :class="{ active: selected === reference.key }"
                :disabled="busy"
                @click="selectReference(reference.key)"
            >
                {{ reference.title }}
            </button>

        </aside>


        <!-- Содержимое справочника -->

        <section class="reference-content panel">

            <div class="panel-header">
                <h2>{{ title || 'Справочники' }}</h2>

                <button
                    v-if="!draft && selected"
                    class="button button-primary"
                    :disabled="busy"
                    @click="createItem"
                >
                    + Добавить
                </button>
            </div>

            <div v-if="error" class="error-message">
                {{ error }}
            </div>


            <!-- Форма добавления и редактирования -->

            <form
                v-if="draft"
                class="reference-form"
                @submit.prevent="saveItem"
            >

                <h3>
                    {{
                        editingId !== null
                            ? 'Редактирование записи'
                            : 'Добавление записи'
                    }}
                </h3>

                <div class="form-grid">

                    <div
                        v-for="field in fields"
                        :key="field.name"
                        class="form-field"
                    >

                        <label :for="`field-${field.name}`">
                            {{ field.label }}
                            {{ field.required ? '*' : '' }}
                        </label>

                        <select
                            v-if="field.type === 'boolean'"
                            :id="`field-${field.name}`"
                            v-model="draft[field.name]"
                        >
                            <option
                                v-if="field.nullable"
                                :value="null"
                            >
                                Неизвестно
                            </option>

                            <option :value="true">Да</option>
                            <option :value="false">Нет</option>
                        </select>

                        <input
                            v-else-if="field.type === 'number'"
                            :id="`field-${field.name}`"
                            v-model.number="draft[field.name]"
                            type="number"
                            step="1"
                            :required="field.required"
                        >

                        <input
                            v-else
                            :id="`field-${field.name}`"
                            v-model="draft[field.name]"
                            :required="field.required"
                            :maxlength="field.max_length || undefined"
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


            <!-- Таблица -->

            <template v-else>

                <div class="table-toolbar">

                    <input
                        v-model="search"
                        class="search-input"
                        placeholder="Поиск по справочнику"
                        aria-label="Поиск по справочнику"
                    >

                    <span class="record-count">
                        Записей: {{ filteredItems.length }}
                    </span>

                </div>

                <div class="table-wrapper">

                    <table class="data-table">

                        <thead>
                            <tr>

                                <th
                                    v-for="field in fields"
                                    :key="field.name"
                                >
                                    {{ field.label }}
                                </th>

                                <th class="actions-column">
                                    Действия
                                </th>

                            </tr>
                        </thead>

                        <tbody>

                            <tr
                                v-for="item in filteredItems"
                                :key="item.id"
                            >

                                <td
                                    v-for="field in fields"
                                    :key="field.name"
                                >
                                    {{
                                        displayValue(item[field.name])
                                    }}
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

                            <tr v-if="!filteredItems.length">

                                <td
                                    :colspan="fields.length + 1"
                                    class="empty-state"
                                >
                                    {{
                                        busy
                                            ? 'Загрузка...'
                                            : 'Записи не найдены'
                                    }}
                                </td>

                            </tr>

                        </tbody>

                    </table>

                </div>

            </template>

        </section>

    </div>

</template>