<script setup>
import { ref, onMounted } from 'vue'
import { api } from './api'

const emit = defineEmits(['create-bearing'])

const items = ref([])

const search = ref('')
const selectedStatus = ref('')

const page = ref(1)
const pages = ref(1)
const total = ref(0)

const busy = ref(false)
const error = ref('')


// Форматирование даты

function formatDate(value) {
    if (!value) {
        return '—'
    }

    return new Intl.DateTimeFormat('ru-RU', {
        dateStyle: 'short',
        timeStyle: 'short',
        timeZone: 'Asia/Irkutsk'
    }).format(new Date(value))
}


// Получение обращений

async function loadItems(targetPage = 1) {
    busy.value = true
    error.value = ''

    const params = new URLSearchParams({
        page: targetPage,
        search: search.value,
        status: selectedStatus.value
    })

    try {
        const data = await api(
            `missing-articles/?${params}`
        )

        items.value = data.items

        page.value = data.page
        pages.value = data.pages
        total.value = data.total

    } catch (e) {
        error.value = e.message
    } finally {
        busy.value = false
    }
}


// Сброс фильтров

function resetFilters() {
    search.value = ''
    selectedStatus.value = ''

    loadItems(1)
}


// Переход к добавлению подшипника

function createBearing(item) {
    emit('create-bearing', {
        designation: item.article,
        manufacturer: item.manufacturer
    })
}


// Удаление обращения

async function deleteItem(item) {
    const confirmed = window.confirm(
        `Удалить обращение по артикулу «${item.article}»?`
    )

    if (!confirmed) {
        return
    }

    busy.value = true
    error.value = ''

    try {
        await api(
            `missing-articles/${item.id}/`,
            { method: 'DELETE' }
        )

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
            <h2>Отсутствующие артикулы</h2>
        </div>

        <div v-if="error" class="error-message">
            {{ error }}
        </div>


        <!-- Поиск и фильтрация -->

        <form
            class="filter-bar"
            @submit.prevent="loadItems(1)"
        >

            <input
                v-model="search"
                class="search-input"
                placeholder="Поиск по артикулу или производителю"
                aria-label="Поиск отсутствующих артикулов"
                :disabled="busy"
            >

            <select
                v-model="selectedStatus"
                class="filter-select"
                aria-label="Статус распознавания"
                :disabled="busy"
                @change="loadItems(1)"
            >

                <option value="">
                    Все статусы
                </option>

                <option value="parsed">
                    Распознан
                </option>

                <option value="partial">
                    Частично распознан
                </option>

                <option value="unrecognized">
                    Не распознан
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


        <!-- Таблица обращений -->

        <div class="table-wrapper">

            <table class="data-table">

                <thead>

                    <tr>
                        <th>Артикул</th>
                        <th>Производитель</th>
                        <th>Распознавание</th>
                        <th>Обращений</th>
                        <th>Первое обращение</th>
                        <th>Последнее обращение</th>
                        <th>Действия</th>
                    </tr>

                </thead>

                <tbody>

                    <tr
                        v-for="item in items"
                        :key="item.id"
                    >

                        <td>
                            <strong>{{ item.article }}</strong>
                        </td>

                        <td>
                            {{ item.manufacturer_code || 'Неизвестно' }}
                        </td>

                        <td>

                            <span
                                class="status-label"
                                :class="`status-${item.recognition_status}`"
                            >
                                {{ item.recognition_label }}
                            </span>

                        </td>

                        <td class="hits-column">
                            {{ item.hits }}
                        </td>

                        <td>{{ formatDate(item.first_seen) }}</td>

                        <td>{{ formatDate(item.last_seen) }}</td>

                        <td>

                            <div class="table-actions">

                                <button
                                    class="action-edit"
                                    :disabled="busy"
                                    @click="createBearing(item)"
                                >
                                    Добавить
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

                        <td colspan="7" class="empty-state">
                            {{
                                busy
                                    ? 'Загрузка...'
                                    : 'Отсутствующие артикулы не найдены'
                            }}
                        </td>

                    </tr>

                </tbody>

            </table>

        </div>


        <!-- Пагинация -->

        <div class="pagination">

            <span class="record-count">
                Найдено артикулов: {{ total }}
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

    </section>

</template>