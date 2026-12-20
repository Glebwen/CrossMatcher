<script setup>
import { ref, computed, onMounted } from 'vue'
import { api } from './api'

const items = ref([])

const options = ref({
    manufacturers: [],
    targets: [],
    positions: []
})

const search = ref('')
const selectedManufacturer = ref('')
const selectedTarget = ref('')

const busy = ref(false)
const error = ref('')
const fieldErrors = ref({})

const draft = ref(null)
const editingId = ref(null)
const customAngle = ref(false)


// Фильтрация правил

const filteredItems = computed(() => {
    const query = search.value.trim().toLowerCase()

    return items.value.filter(item => {

        if (
            selectedManufacturer.value !== ''
            && item.manufacturer !== selectedManufacturer.value
        ) {
            return false
        }

        if (
            selectedTarget.value
            && item.target_column !== selectedTarget.value
        ) {
            return false
        }

        if (!query) {
            return true
        }

        return [
            item.manufacturer_code,
            item.code,
            item.target_label,
            item.target_value,
            item.meaning_ru
        ].some(value =>
            String(value || '').toLowerCase().includes(query)
        )
    })
})


// Допустимые значения выбранной характеристики

const availableValues = computed(() => {
    if (!draft.value) {
        return []
    }

    const target = options.value.targets.find(
        item => item.key === draft.value.target_column
    )

    return target?.values || []
})


// Получение данных

async function loadItems() {
    busy.value = true
    error.value = ''

    try {
        const data = await api('rules/')

        items.value = data.items
        options.value = data.options

    } catch (e) {
        error.value = e.message
    } finally {
        busy.value = false
    }
}


// Выбор характеристики

function changeTarget(event) {
    draft.value.target_column = event.target.value

    draft.value.target_value = ''
    draft.value.meaning_ru = ''

    customAngle.value = false
}


// Выбор значения и автоматический перевод

function changeValue(event) {
    const value = event.target.value

    if (value === '__new__') {
        customAngle.value = true

        draft.value.target_value = ''
        draft.value.meaning_ru = ''

        return
    }

    customAngle.value = false

    draft.value.target_value = value

    const selected = availableValues.value.find(
        item => item.value === value
    )

    draft.value.meaning_ru = selected?.meaning_ru || ''
}


// Ввод нового угла контакта

function changeAngle(event) {
    const value = event.target.value

    draft.value.target_value = value

    draft.value.meaning_ru = value
        ? `${value}°`
        : ''
}


// Добавление правила

function createItem() {
    editingId.value = null

    error.value = ''
    fieldErrors.value = {}
    customAngle.value = false

    draft.value = {
        manufacturer: '',
        code: '',
        target_column: '',
        target_value: '',
        meaning_ru: '',
        position: 'any',
        is_active: true
    }
}


// Редактирование

function editItem(item) {
    editingId.value = item.id

    error.value = ''
    fieldErrors.value = {}
    customAngle.value = false

    draft.value = {
        manufacturer: item.manufacturer,
        code: item.code,
        target_column: item.target_column,
        target_value: item.target_value,
        meaning_ru: item.meaning_ru,
        position: item.position,
        is_active: item.is_active
    }

    if (item.target_column === 'contact_angle_deg') {
        const existing = availableValues.value.find(
            value => Number(value.value) === Number(item.target_value)
        )

        if (existing) {
            draft.value.target_value = existing.value
        } else {
            customAngle.value = true
        }
    }
}


// Закрытие формы

function closeForm() {
    draft.value = null
    editingId.value = null

    customAngle.value = false
    error.value = ''
    fieldErrors.value = {}
}


// Сохранение

async function saveItem() {
    busy.value = true

    error.value = ''
    fieldErrors.value = {}

    const editing = editingId.value !== null

    const path = editing
        ? `rules/${editingId.value}/`
        : 'rules/'

    try {
        await api(path, {
            method: editing ? 'PUT' : 'POST',

            body: {
                ...draft.value,
                target_value: String(draft.value.target_value)
            }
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


// Удаление

async function deleteItem(item) {
    const confirmed = window.confirm(
        `Удалить правило ${item.manufacturer_code} — ${item.code}?`
    )

    if (!confirmed) {
        return
    }

    busy.value = true
    error.value = ''

    try {
        await api(`rules/${item.id}/`, {
            method: 'DELETE'
        })

        await loadItems()

    } catch (e) {
        error.value = e.message
    } finally {
        busy.value = false
    }
}

async function toggleActive(item, event) {
    const checkbox = event.target
    const active = checkbox.checked

    busy.value = true
    error.value = ''

    try {
        const data = await api(`rules/${item.id}/`, {
            method: 'PATCH',
            body: {
                is_active: active
            }
        })

        item.is_active = data.is_active

    } catch (e) {
        error.value = e.message
        checkbox.checked = item.is_active

    } finally {
        busy.value = false
    }
}


function resetFilters() {
    search.value = ''
    selectedManufacturer.value = ''
    selectedTarget.value = ''
}


onMounted(loadItems)
</script>


<template>

    <section class="panel">

        <div class="panel-header">

            <h2>
                {{
                    draft
                        ? editingId !== null
                            ? 'Редактирование правила'
                            : 'Добавление правила'
                        : 'Правила парсинга'
                }}
            </h2>

            <button
                v-if="!draft"
                class="button button-primary"
                :disabled="busy"
                @click="createItem"
            >
                + Правило
            </button>

        </div>


        <div v-if="error" class="error-message">
            {{ error }}
        </div>


        <!-- Форма правила -->

        <form
            v-if="draft"
            @submit.prevent="saveItem"
        >

            <div class="form-grid">

                <!-- Производитель -->

                <div class="form-field">

                    <label for="rule-manufacturer">
                        Производитель *
                    </label>

                    <select
                        id="rule-manufacturer"
                        v-model="draft.manufacturer"
                        required
                    >

                        <option disabled value="">
                            Выберите производителя
                        </option>

                        <option
                            v-for="manufacturer in options.manufacturers"
                            :key="manufacturer.id"
                            :value="manufacturer.id"
                        >
                            {{ manufacturer.code }}
                            {{
                                manufacturer.name
                                && manufacturer.name !== manufacturer.code
                                    ? ` — ${manufacturer.name}`
                                    : ''
                            }}
                        </option>

                    </select>

                </div>


                <!-- Код -->

                <div class="form-field">

                    <label for="rule-code">
                        Код *
                    </label>

                    <input
                        id="rule-code"
                        v-model="draft.code"
                        maxlength="50"
                        required
                    >

                </div>


                <!-- Характеристика -->

                <div class="form-field">

                    <label for="rule-target">
                        Характеристика *
                    </label>

                    <select
                        id="rule-target"
                        :value="draft.target_column"
                        required
                        @change="changeTarget"
                    >

                        <option disabled value="">
                            Выберите характеристику
                        </option>

                        <option
                            v-for="target in options.targets"
                            :key="target.key"
                            :value="target.key"
                        >
                            {{ target.label }}
                        </option>

                    </select>

                </div>


                <!-- Значение -->

                <div class="form-field">

                    <label for="rule-value">
                        Значение *
                    </label>

                    <select
                        id="rule-value"
                        :value="customAngle ? '__new__' : draft.target_value"
                        :disabled="!draft.target_column"
                        required
                        @change="changeValue"
                    >

                        <option disabled value="">
                            Выберите значение
                        </option>

                        <option
                            v-for="value in availableValues"
                            :key="value.value"
                            :value="value.value"
                        >
                            {{ value.value }} — {{ value.meaning_ru }}
                        </option>

                        <option
                            v-if="draft.target_column === 'contact_angle_deg'"
                            value="__new__"
                        >
                            + Указать другой угол
                        </option>

                    </select>


                    <input
                        v-if="customAngle"
                        :value="draft.target_value"
                        type="number"
                        min="0"
                        max="90"
                        step="0.01"
                        placeholder="Угол контакта, °"
                        aria-label="Новый угол контакта"
                        required
                        @input="changeAngle"
                    >

                </div>

            </div>


            <!-- Перевод значения -->

            <div class="form-field">

                <label for="rule-meaning">
                    Перевод значения на русский *
                </label>

                <input
                    id="rule-meaning"
                    v-model="draft.meaning_ru"
                    maxlength="200"
                    required
                >

            </div>


            <!-- Дополнительные настройки -->

            <details class="advanced-settings">

                <summary>Дополнительные настройки</summary>

                <div class="form-grid">

                    <div class="form-field">

                        <label for="rule-position">
                            Позиция кода
                        </label>

                        <select
                            id="rule-position"
                            v-model="draft.position"
                            required
                        >

                            <option
                                v-for="position in options.positions"
                                :key="position.value"
                                :value="position.value"
                            >
                                {{ position.label }}
                            </option>

                        </select>

                    </div>

                    <div class="form-field">

                        <label>Состояние правила</label>

                        <label class="checkbox-label">

                            <input
                                type="checkbox"
                                v-model="draft.is_active"
                            >

                            Активно

                        </label>

                    </div>

                </div>

            </details>


            <!-- Ошибки валидации -->

            <div
                v-for="(messages, field) in fieldErrors"
                :key="field"
            >

                <div
                    v-for="message in messages"
                    :key="message"
                    class="field-error"
                >
                    {{ message }}
                </div>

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


        <!-- Список правил -->

        <template v-else>

            <div class="filter-bar">

                <input
                    v-model="search"
                    class="search-input"
                    placeholder="Поиск по коду или значению"
                    aria-label="Поиск правил"
                >

                <select
                    v-model="selectedManufacturer"
                    class="filter-select"
                    aria-label="Производитель"
                >

                    <option value="">
                        Все производители
                    </option>

                    <option
                        v-for="manufacturer in options.manufacturers"
                        :key="manufacturer.id"
                        :value="manufacturer.id"
                    >
                        {{ manufacturer.code }}
                    </option>

                </select>


                <select
                    v-model="selectedTarget"
                    class="filter-select"
                    aria-label="Характеристика"
                >

                    <option value="">
                        Все характеристики
                    </option>

                    <option
                        v-for="target in options.targets"
                        :key="target.key"
                        :value="target.key"
                    >
                        {{ target.label }}
                    </option>

                </select>


                <button
                    class="button button-secondary"
                    @click="resetFilters"
                >
                    Сбросить
                </button>

            </div>


            <div class="table-toolbar">

                <span class="record-count">
                    Найдено правил: {{ filteredItems.length }}
                </span>

            </div>


            <div class="table-wrapper">

                <table class="data-table">

                    <thead>

                        <tr>
                            <th>Производитель</th>
                            <th>Код</th>
                            <th>Характеристика</th>
                            <th>Значение</th>
                            <th>Перевод</th>
                            <th class="active-column">Активно</th>
                            <th>Действия</th>
                        </tr>

                    </thead>

                    <tbody>

                        <tr
                            v-for="item in filteredItems"
                            :key="item.id"
                            :class="{ 'inactive-row': !item.is_active }"
                        >

                            <td>{{ item.manufacturer_code }}</td>

                            <td>

                                <strong>{{ item.code }}</strong>

                                <div
                                    v-if="item.position !== 'any'"
                                    class="record-count"
                                >
                                    {{
                                        options.positions.find(
                                            p => p.value === item.position
                                        )?.label || item.position
                                    }}
                                </div>

                            </td>

                            <td>{{ item.target_label }}</td>
                            <td>{{ item.target_value }}</td>
                            <td>{{ item.meaning_ru }}</td>
                            <td class="active-column">
                                <input
                                    type="checkbox"
                                    class="rule-checkbox"
                                    :checked="item.is_active"
                                    :disabled="busy"
                                    :aria-label="`Активность правила ${item.code}`"
                                    @change="toggleActive(item, $event)"
                                >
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

                            <td colspan="7" class="empty-state">
                                {{
                                    busy
                                        ? 'Загрузка...'
                                        : 'Правила не найдены'
                                }}
                            </td>

                        </tr>

                    </tbody>

                </table>

            </div>

        </template>

    </section>

</template>