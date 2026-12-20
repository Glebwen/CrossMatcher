<script setup>
import { ref, onMounted } from 'vue'

import { api } from './api'
import ProductCard from './ProductCard.vue'


const article = ref('')
const manufacturer = ref('')

const references = ref({})
const manual = ref({})

const bearingId = ref(null)
const dimensionId = ref(null)

const result = ref(null)
const busy = ref(false)
const error = ref('')


const dimensions = [
    { key: 'd', label: 'Внутренний диаметр d, мм' },
    { key: 'D', label: 'Наружный диаметр D, мм' },
    { key: 'B', label: 'Ширина B, мм' },
    { key: 'H', label: 'Высота H, мм' }
]


const manualNumbers = [
    { key: 'contact_angle_deg', label: 'Угол контакта, °' },

    { key: 'Cr_kN', label: 'Cr, кН' },
    { key: 'C0r_kN', label: 'C0r, кН' },
    { key: 'Ca_kN', label: 'Ca, кН' },
    { key: 'C0a_kN', label: 'C0a, кН' },

    { key: 'speed_grease_rpm', label: 'Смазка, об/мин' },
    { key: 'speed_oil_rpm', label: 'Масло, об/мин' },
    { key: 'speed_oil_air_rpm', label: 'Масло-воздух, об/мин' }
]


function referenceItems(...keys) {
    for (const key of keys) {
        const values = references.value[key]
            || references.value.references?.[key]

        if (Array.isArray(values)) {
            return values
        }
    }

    return []
}


async function loadReferences() {
    try {
        references.value = await api(
            'selection/references/'
        )
    } catch (e) {
        error.value = e.message
    }
}


function clearSelection() {
    bearingId.value = null
    dimensionId.value = null
    result.value = null
}


async function findAnalogs() {
    busy.value = true

    error.value = ''
    result.value = null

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

    const characteristics = {}

    for (const [key, value] of Object.entries(manual.value)) {
        if (value !== '' && value != null) {
            characteristics[key] = value
        }
    }

    if (Object.keys(characteristics).length) {
        body.characteristics = characteristics
    }

    if (!body.article && !body.characteristics) {
        error.value = 'Введите артикул или характеристики подшипника'
        busy.value = false
        return
    }

    try {
        result.value = await api(
            'selection/match/',
            {
                method: 'POST',
                body
            }
        )

    } catch (e) {
        error.value = e.message
    } finally {
        busy.value = false
    }
}


function ambiguityOptions() {
    const options = result.value?.options

    if (Array.isArray(options)) {
        return options
    }

    return [
        ...(options?.bearings || []),
        ...(options?.dimensions || [])
    ]
}


async function chooseOption(option) {
    bearingId.value = option.bearing_id || null

    dimensionId.value = bearingId.value
        ? null
        : option.dimension_id
            || (option.base_number ? option.id : null)

    if (option.manufacturer_id) {
        manufacturer.value = option.manufacturer_id
    }

    if (bearingId.value || dimensionId.value) {
        await findAnalogs()
    }
}


onMounted(loadReferences)
</script>


<template>

    <div class="breadcrumbs">
        Главная / Подбор аналогов
    </div>

    <h1>Подбор аналогов подшипников</h1>


    <form
        class="panel"
        @submit.prevent="findAnalogs"
    >

        <div class="form-grid">

            <div class="form-field">

                <label>Производитель</label>

                <select
                    v-model="manufacturer"
                    @change="clearSelection"
                >

                    <option value="">
                        Не указан
                    </option>

                    <option
                        v-for="item in referenceItems('manufacturers')"
                        :key="item.id"
                        :value="item.id"
                    >
                        {{ item.code }}
                    </option>

                </select>

            </div>


            <div class="form-field">

                <label>Артикул подшипника</label>

                <input
                    v-model="article"
                    placeholder="Например, 100BNR19X"
                    @input="clearSelection"
                >

            </div>

        </div>


        <!-- Ручной ввод характеристик -->

        <details class="advanced-settings">

            <summary>Указать характеристики вручную</summary>

            <div class="form-grid">

                <div class="form-field">

                    <label>Тип подшипника</label>

                    <select v-model="manual.type_id">

                        <option value="">
                            Неизвестно
                        </option>

                        <option
                            v-for="item in referenceItems('bearing_types', 'types')"
                            :key="item.id"
                            :value="item.id"
                        >
                            {{ item.name_ru || item.code }}
                        </option>

                    </select>

                </div>


                <div class="form-field">

                    <label>Класс точности</label>

                    <select v-model="manual.precision_class_id">

                        <option value="">
                            Неизвестно
                        </option>

                        <option
                            v-for="item in referenceItems('precision_classes')"
                            :key="item.id"
                            :value="item.id"
                        >
                            {{ item.code }}
                        </option>

                    </select>

                </div>


                <div
                    v-for="field in [...dimensions, ...manualNumbers]"
                    :key="field.key"
                    class="form-field"
                >

                    <label>{{ field.label }}</label>

                    <input
                        v-model="manual[field.key]"
                        type="number"
                        min="0"
                        :step="field.key.endsWith('_rpm') ? '1' : 'any'"
                    >

                </div>

            </div>

        </details>


        <button
            class="button button-primary"
            :disabled="busy"
        >
            {{
                busy
                    ? 'Выполняется подбор...'
                    : 'Найти аналоги'
            }}
        </button>

    </form>


    <div v-if="error" class="error-message page-section">

        {{ error }}

    </div>


    <!-- Уточнение обозначения -->

    <section
        v-if="ambiguityOptions().length"
        class="panel page-section"
    >

        <h2>Уточните подшипник</h2>

        <div
            v-for="(option, index) in ambiguityOptions()"
            :key="index"
            class="ambiguity-option"
        >

            <span>
                {{ option.manufacturer || '' }}

                {{
                    option.designation
                        || option.base_number
                        || option.label
                }}

                {{
                    option.d != null
                        ? `${option.d} × ${option.D} мм`
                        : ''
                }}
            </span>

            <button
                class="button button-secondary"
                :disabled="busy"
                @click="chooseOption(option)"
            >
                Выбрать
            </button>

        </div>

    </section>


    <!-- Результаты -->

    <section
        v-if="result && !ambiguityOptions().length"
        class="page-section"
    >

        <h2>Результаты подбора</h2>

        <p class="muted section-counter">
            Найдено товаров: {{ result.total }}
        </p>

        <div
            v-if="!result.items.length"
            class="panel empty-state"
        >
            Подходящие товары в каталоге не найдены.
        </div>

        <div v-else class="products-grid">

            <ProductCard
                v-for="item in result.items"
                :key="item.product.id"
                :product="item.product"
                :status="item.status"
            />

        </div>

    </section>

</template>