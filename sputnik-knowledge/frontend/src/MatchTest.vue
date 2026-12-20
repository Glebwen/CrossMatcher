<script setup>
import { ref, computed, onMounted } from 'vue'
import { api } from './api'

const article = ref('')
const manufacturer = ref('')

const options = ref({})
const manual = ref({})

const bearingId = ref(null)
const dimensionId = ref(null)

const result = ref(null)

const busy = ref(false)
const error = ref('')
const lastMode = ref('parse')


// Описание характеристик

const fields = [
    {
        name: 'type_id',
        label: 'Тип подшипника',
        reference: 'types'
    },
    { name: 'd', label: 'Внутренний диаметр, мм' },
    { name: 'D', label: 'Наружный диаметр, мм' },
    { name: 'B', label: 'Ширина, мм' },
    { name: 'H', label: 'Высота, мм' },

    {
        name: 'precision_class_id',
        label: 'Класс точности',
        reference: 'precision_class'
    },
    {
        name: 'seal_id',
        label: 'Тип уплотнения',
        reference: 'seal'
    },
    {
        name: 'cage_id',
        label: 'Тип сепаратора',
        reference: 'cage'
    },
    {
        name: 'arrangement_id',
        label: 'Схема установки',
        reference: 'arrangement'
    },
    {
        name: 'preload_id',
        label: 'Преднатяг',
        reference: 'preload'
    },
    {
        name: 'rolling_element_material_id',
        label: 'Материал тел качения',
        reference: 'rolling_element_material'
    },

    { name: 'contact_angle_deg', label: 'Угол контакта, °' },

    { name: 'Cr_kN', label: 'Динамическая радиальная Cr, кН' },
    { name: 'C0r_kN', label: 'Статическая радиальная C0r, кН' },
    { name: 'Ca_kN', label: 'Динамическая осевая Ca, кН' },
    { name: 'C0a_kN', label: 'Статическая осевая C0a, кН' },

    { name: 'speed_grease_rpm', label: 'Пластичная смазка, об/мин', integer: true },
    { name: 'speed_oil_rpm', label: 'Масло, об/мин', integer: true },
    { name: 'speed_oil_air_rpm', label: 'Масло-воздух, об/мин', integer: true },

    { name: 'mass_kg', label: 'Масса, кг' }
]


const statusLabels = {
    exact: 'Найден в базе',
    ambiguous: 'Требуется уточнение',
    parsed: 'Распознан',
    partial: 'Частично распознан',
    unrecognized: 'Не распознан'
}

const matchLabels = {
    exact: 'Полная замена',
    full: 'Полная замена',
    equal: 'Полная замена',
    equivalent: 'Полная замена',
    improved: 'Улучшенная замена',
    better: 'Улучшенная замена',
    conditional: 'Условная замена'
}


// Получение ответа парсера

const parsed = computed(() => {
    if (!result.value) {
        return null
    }

    return result.value.parsed
        || result.value.original
        || result.value.parse
        || result.value
})

const characteristics = computed(() => {
    return result.value?.original?.characteristics
        || parsed.value?.characteristics
        || result.value?.characteristics
        || parsed.value
        || {}
})

const analogs = computed(() => {
    const data = result.value?.analogs
        || result.value?.results
        || result.value?.matches
        || []

    if (Array.isArray(data)) {
        return data
    }

    return Array.isArray(data.items) ? data.items : []
})

const ambiguityOptions = computed(() => {
    const data = parsed.value?.options || []

    if (Array.isArray(data)) {
        return data
    }

    return [
        ...(data.bearings || []),
        ...(data.dimensions || [])
    ]
})


// Форматирование характеристик

function fieldLabel(name) {
    return fields.find(field => field.name === name)?.label || name
}

function formatValue(name, value) {
    if (value === undefined || value === null || value === '') {
        return '—'
    }

    const field = fields.find(item => item.name === name)

    if (field?.reference) {
        const items = options.value[field.reference] || []

        const found = items.find(
            item => String(item.id) === String(value)
        )

        if (found) {
            return found.label
                || `${found.code} — ${found.name_ru}`
        }
    }

    if (typeof value === 'object') {
        return JSON.stringify(value)
    }

    return String(value)
}

function matchLabel(status) {
    return matchLabels[status] || status || '—'
}

function matchColor(status) {
    if (status === 'conditional') {
        return 'status-partial'
    }

    if (['improved', 'better'].includes(status)) {
        return 'status-improved'
    }

    if (matchLabels[status]) {
        return 'status-parsed'
    }

    return ''
}

function formatDetails(value) {
    if (typeof value === 'string') {
        return fieldLabel(value)
    }

    return JSON.stringify(value, null, 2)
}


// Загрузка справочников

async function loadOptions() {
    busy.value = true

    try {
        options.value = await api('test/options/')
    } catch (e) {
        error.value = e.message
    } finally {
        busy.value = false
    }
}


// Сброс выбранного варианта

function clearSelection() {
    bearingId.value = null
    dimensionId.value = null
    result.value = null
}


// Запрос к API

async function run(mode) {
    error.value = ''
    result.value = null
    lastMode.value = mode

    const body = {}

    if (article.value.trim()) {
        body.article = article.value.trim()
    }

    if (manufacturer.value !== '') {
        body.manufacturer_id = manufacturer.value
    }

    if (bearingId.value !== null) {
        body.bearing_id = bearingId.value
    }

    if (dimensionId.value !== null) {
        body.dimension_id = dimensionId.value
    }

    if (mode === 'match') {
        const values = {}

        for (const [key, value] of Object.entries(manual.value)) {
            if (value !== '' && value !== null && value !== undefined) {
                values[key] = value
            }
        }

        if (Object.keys(values).length) {
            body.characteristics = values
        }
    }

    if (mode === 'parse' && !body.article) {
        error.value = 'Введите артикул'
        return
    }

    if (!body.article && !body.characteristics) {
        error.value = 'Введите артикул или характеристики'
        return
    }

    busy.value = true

    try {
        result.value = await api(`test/${mode}/`, {
            method: 'POST',
            body
        })

    } catch (e) {
        error.value = e.message

        if (e.data && Object.keys(e.data).length) {
            result.value = e.data
        }

    } finally {
        busy.value = false
    }
}


// Уточнение варианта распознавания

function optionBearingId(option) {
    return option.bearing_id
        || (option.designation ? option.id : null)
        || null
}

function optionDimensionId(option) {
    return option.dimension_id
        || (option.base_number ? option.id : null)
        || null
}

async function selectOption(option) {
    const bearing = optionBearingId(option)
    const dimension = optionDimensionId(option)

    if (!bearing && !dimension) {
        return
    }

    bearingId.value = bearing
    dimensionId.value = bearing ? null : dimension

    if (option.manufacturer_id) {
        manufacturer.value = option.manufacturer_id
    }

    await run(lastMode.value)
}


// Очистка формы

function reset() {
    article.value = ''
    manufacturer.value = ''
    manual.value = {}

    error.value = ''

    clearSelection()
}

onMounted(loadOptions)
</script>


<template>

    <section class="panel">

        <div class="panel-header">
            <h2>Проверка подбора</h2>
        </div>


        <div class="form-grid">

            <div class="form-field">

                <label for="test-manufacturer">
                    Производитель
                </label>

                <select
                    id="test-manufacturer"
                    v-model="manufacturer"
                    :disabled="busy"
                    @change="clearSelection"
                >

                    <option value="">
                        Не указан
                    </option>

                    <option
                        v-for="item in options.manufacturer || []"
                        :key="item.id"
                        :value="item.id"
                    >
                        {{ item.label }}
                    </option>

                </select>

            </div>


            <div class="form-field">

                <label for="test-article">
                    Артикул
                </label>

                <input
                    id="test-article"
                    v-model="article"
                    placeholder="Например, 100BNR19X"
                    :disabled="busy"
                    @input="clearSelection"
                    @keyup.enter="run('match')"
                >

            </div>

        </div>


        <!-- Ручное уточнение характеристик -->

        <details class="advanced-settings">

            <summary>
                Указать характеристики вручную
            </summary>

            <div class="form-grid">

                <div
                    v-for="field in fields"
                    :key="field.name"
                    class="form-field"
                >

                    <label :for="`manual-${field.name}`">
                        {{ field.label }}
                    </label>

                    <select
                        v-if="field.reference"
                        :id="`manual-${field.name}`"
                        v-model="manual[field.name]"
                        :disabled="busy"
                    >

                        <option value="">
                            Неизвестно
                        </option>

                        <option
                            v-for="item in options[field.reference] || []"
                            :key="item.id"
                            :value="item.id"
                        >
                            {{
                                item.label
                                    || `${item.code} — ${item.name_ru}`
                            }}
                        </option>

                    </select>

                    <input
                        v-else
                        :id="`manual-${field.name}`"
                        v-model="manual[field.name]"
                        type="number"
                        min="0"
                        :step="field.integer ? '1' : 'any'"
                        :disabled="busy"
                    >

                </div>

            </div>

        </details>


        <div class="test-buttons">

            <button
                class="button button-secondary"
                :disabled="busy"
                @click="run('parse')"
            >
                Распознать обозначение
            </button>

            <button
                class="button button-primary"
                :disabled="busy"
                @click="run('match')"
            >
                {{ busy ? 'Обработка...' : 'Найти аналоги' }}
            </button>

            <button
                class="button button-secondary"
                :disabled="busy"
                @click="reset"
            >
                Очистить
            </button>

        </div>

    </section>


    <div
        v-if="error"
        class="error-message result-panel"
    >
        {{ error }}
    </div>


    <!-- Исходный подшипник -->

    <section
        v-if="parsed && !error"
        class="panel result-panel"
    >

        <div class="panel-header">

            <h2>Исходный подшипник</h2>

            <span
                v-if="parsed.status"
                class="status-label"
                :class="`status-${parsed.status}`"
            >
                {{ statusLabels[parsed.status] || parsed.status }}
            </span>

        </div>


        <div class="characteristics-list">

            <div
                v-for="field in fields"
                :key="field.name"
                class="characteristic-item"
            >

                <span>{{ field.label }}</span>

                <strong>
                    {{
                        formatValue(
                            field.name,
                            characteristics[field.name]
                        )
                    }}
                </strong>

            </div>

        </div>


        <div
            v-if="parsed.warnings?.length"
            class="form-notice result-panel"
        >

            <div
                v-for="(warning, index) in parsed.warnings"
                :key="index"
            >
                {{ formatDetails(warning) }}
            </div>

        </div>


        <!-- Неоднозначное распознавание -->

        <div v-if="ambiguityOptions.length">

            <h3 class="form-section-title">
                Уточните подшипник или типоразмер
            </h3>

            <div
                v-for="(option, index) in ambiguityOptions"
                :key="index"
                class="ambiguity-option"
            >

                <span>
                    {{
                        option.label
                            || option.designation
                            || option.base_number
                            || JSON.stringify(option)
                    }}

                    {{ option.manufacturer_code || '' }}

                    {{ option.type_code || '' }}
                </span>

                <button
                    v-if="optionBearingId(option) || optionDimensionId(option)"
                    class="button button-secondary"
                    :disabled="busy"
                    @click="selectOption(option)"
                >
                    Выбрать
                </button>

            </div>

        </div>


        <details
            v-if="parsed.parsed_rules?.length"
            class="advanced-settings"
        >

            <summary>Применённые правила парсинга</summary>

            <pre class="json-output">{{
                JSON.stringify(parsed.parsed_rules, null, 2)
            }}</pre>

        </details>

    </section>


    <!-- Аналоги -->

    <section
        v-if="result && lastMode === 'match' && !error"
        class="panel result-panel"
    >

        <div class="panel-header">

            <h2>Результаты подбора</h2>

            <span class="record-count">
                Найдено: {{ analogs.length }}
            </span>

        </div>

        <div class="table-wrapper">

            <table class="data-table">

                <thead>

                    <tr>
                        <th>Производитель</th>
                        <th>Артикул</th>
                        <th>Результат сравнения</th>
                        <th>Характеристики</th>
                    </tr>

                </thead>

                <tbody>

                    <tr
                        v-for="(item, index) in analogs"
                        :key="item.id || index"
                    >

                        <td>
                            {{ item.manufacturer || item.manufacturer_code || '—' }}
                        </td>

                        <td>
                            <strong>
                                {{ item.designation || item.article }}
                            </strong>
                        </td>

                        <td>
                            <span
                                class="status-label"
                                :class="matchColor(item.status)"
                            >
                                {{ matchLabel(item.status) }}
                            </span>
                        </td>

                        <td>

                            <details>

                                <summary>Сравнить</summary>

                                <div class="comparison-list">

                                    <div
                                        v-for="field in fields"
                                        :key="field.name"
                                        class="comparison-item"
                                    >

                                        <span>{{ field.label }}</span>

                                        <strong>
                                            {{
                                                formatValue(
                                                    field.name,
                                                    characteristics[field.name]
                                                )
                                            }}
                                            →
                                            {{
                                                formatValue(
                                                    field.name,
                                                    item.characteristics?.[field.name]
                                                )
                                            }}
                                        </strong>

                                    </div>

                                </div>

                                <div
                                    v-for="group in [
                                        { key: 'differences', label: 'Различия' },
                                        { key: 'improved', label: 'Улучшения' },
                                        { key: 'unknown', label: 'Неизвестные характеристики' },
                                        { key: 'unspecified', label: 'Не задано у оригинала' }
                                    ]"
                                    :key="group.key"
                                >

                                    <details
                                        v-if="item[group.key]?.length"
                                        class="comparison-details"
                                    >

                                        <summary>{{ group.label }}</summary>

                                        <pre class="json-output">{{
                                            JSON.stringify(item[group.key], null, 2)
                                        }}</pre>

                                    </details>

                                </div>

                            </details>

                        </td>

                    </tr>


                    <tr v-if="!analogs.length">

                        <td colspan="4" class="empty-state">
                            Аналоги не найдены
                        </td>

                    </tr>

                </tbody>

            </table>

        </div>

    </section>


    <!-- Диагностика -->

    <section
        v-if="result"
        class="panel result-panel"
    >

        <details>

            <summary>Полный ответ API</summary>

            <pre class="json-output">{{
                JSON.stringify(result, null, 2)
            }}</pre>

        </details>

    </section>

</template>