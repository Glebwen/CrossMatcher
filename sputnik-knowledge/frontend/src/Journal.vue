<script setup>
import { ref, onMounted } from 'vue'
import { api } from './api'

const items = ref([])
const actions = ref([])

const search = ref('')
const selectedAction = ref('')
const selectedSource = ref('')

const page = ref(1)
const pages = ref(1)
const total = ref(0)

const busy = ref(false)
const error = ref('')


// Форматирование даты

function formatDate(value) {
    return new Intl.DateTimeFormat('ru-RU', {
        dateStyle: 'short',
        timeStyle: 'medium',
        timeZone: 'Asia/Irkutsk'
    }).format(new Date(value))
}


// Цвет действия

function actionColor(action) {
    if (action === 'create') {
        return 'status-parsed'
    }

    if (action === 'update') {
        return 'status-improved'
    }

    if (action === 'delete') {
        return 'status-unrecognized'
    }

    return 'status-neutral'
}


// Получение записей

async function loadItems(targetPage = 1) {
    busy.value = true
    error.value = ''

    const params = new URLSearchParams({
        page: targetPage,
        search: search.value,
        action: selectedAction.value,
        source: selectedSource.value
    })

    try {
        const data = await api(`journal/?${params}`)

        items.value = data.items
        actions.value = data.actions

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
    selectedAction.value = ''
    selectedSource.value = ''

    loadItems(1)
}

onMounted(() => loadItems(1))
</script>


<template>

    <section class="panel">

        <div class="panel-header">

            <h2>Журнал действий</h2>

            <button
                class="button button-secondary"
                :disabled="busy"
                @click="loadItems(page)"
            >
                Обновить
            </button>

        </div>


        <div v-if="error" class="error-message">
            {{ error }}
        </div>


        <!-- Фильтрация -->

        <form
            class="filter-bar"
            @submit.prevent="loadItems(1)"
        >

            <input
                v-model="search"
                class="search-input"
                placeholder="Пользователь, действие, объект"
                aria-label="Поиск по журналу"
                :disabled="busy"
            >

            <select
                v-model="selectedAction"
                class="filter-select"
                aria-label="Действие"
                :disabled="busy"
                @change="loadItems(1)"
            >

                <option value="">
                    Все действия
                </option>

                <option
                    v-for="action in actions"
                    :key="action.value"
                    :value="action.value"
                >
                    {{ action.label }}
                </option>

            </select>


            <select
                v-model="selectedSource"
                class="filter-select"
                aria-label="Источник действия"
                :disabled="busy"
                @change="loadItems(1)"
            >

                <option value="">
                    Все источники
                </option>

                <option value="expert">
                    Технический эксперт
                </option>

                <option value="api">
                    API
                </option>

                <option value="system">
                    Система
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


        <!-- Таблица журнала -->

        <div class="table-wrapper">

            <table class="data-table journal-table">

                <thead>

                    <tr>
                        <th>Дата и время</th>
                        <th>Пользователь</th>
                        <th>Действие</th>
                        <th>Объект</th>
                        <th>IP-адрес</th>
                        <th>Изменения</th>
                    </tr>

                </thead>

                <tbody>

                    <tr
                        v-for="item in items"
                        :key="item.id"
                    >

                        <td class="journal-date">
                            {{ formatDate(item.created_at) }}
                        </td>

                        <td>

                            {{ item.actor }}

                            <div class="record-count">
                                {{
                                    item.source === 'api'
                                        ? 'API'
                                        : item.source === 'expert'
                                            ? 'Эксперт'
                                            : 'Система'
                                }}
                            </div>

                        </td>

                        <td>

                            <span
                                class="status-label"
                                :class="actionColor(item.action)"
                            >
                                {{ item.action_label }}
                            </span>

                        </td>

                        <td>

                            {{ item.object_label || '—' }}

                            <div
                                v-if="item.object_id !== null"
                                class="record-count"
                            >
                                ID: {{ item.object_id }}
                            </div>

                        </td>

                        <td>
                            {{ item.ip_address || '—' }}
                        </td>

                        <td>

                            <details
                                v-if="item.changes && Object.keys(item.changes).length"
                                class="journal-details"
                            >

                                <summary>Просмотр</summary>

                                <template
                                    v-if="
                                        'before' in item.changes
                                        || 'after' in item.changes
                                    "
                                >

                                    <div v-if="item.changes.before">

                                        <strong>До изменения</strong>

                                        <pre class="json-output">{{
                                            JSON.stringify(
                                                item.changes.before,
                                                null,
                                                2
                                            )
                                        }}</pre>

                                    </div>

                                    <div v-if="item.changes.after">

                                        <strong>После изменения</strong>

                                        <pre class="json-output">{{
                                            JSON.stringify(
                                                item.changes.after,
                                                null,
                                                2
                                            )
                                        }}</pre>

                                    </div>

                                </template>

                                <pre
                                    v-else
                                    class="json-output"
                                >{{
                                    JSON.stringify(item.changes, null, 2)
                                }}</pre>

                            </details>

                            <span v-else>—</span>

                        </td>

                    </tr>


                    <tr v-if="!items.length">

                        <td colspan="6" class="empty-state">
                            {{
                                busy
                                    ? 'Загрузка...'
                                    : 'Записи журнала не найдены'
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

    </section>

</template>