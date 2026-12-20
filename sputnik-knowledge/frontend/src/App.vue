<script setup>
import { ref, computed, onMounted } from 'vue'
import { api } from './api'
import References from './References.vue'
import Dimensions from './Dimensions.vue'
import Bearings from './Bearings.vue'
import Rules from './Rules.vue'
import MissingArticles from './MissingArticles.vue'
import MatchTest from './MatchTest.vue'
import Journal from './Journal.vue'


const user = ref(null)
const loading = ref(true)
const busy = ref(false)
const error = ref('')

const login = ref('')
const password = ref('')

const statistics = ref(null)
const currentSection = ref('Главная')
const bearingPreset = ref(null)

const sections = [
    { title: 'Главная', ready: true },
    { title: 'Подшипники', ready: true },
    { title: 'Типоразмеры', ready: true },
    { title: 'Правила парсинга', ready: true },
    { title: 'Справочники', ready: true },
    { title: 'Отсутствующие артикулы', ready: true },
    { title: 'Проверка подбора', ready: true },
    { title: 'Журнал действий', ready: true }
]

const cards = computed(() => [
    {
        title: 'Подшипники',
        value: statistics.value?.bearings
    },
    {
        title: 'Типоразмеры',
        value: statistics.value?.dimensions
    },
    {
        title: 'Производители',
        value: statistics.value?.manufacturers
    },
    {
        title: 'Правила парсинга',
        value: statistics.value?.designation_codes
    },
    {
        title: 'Отсутствующие артикулы',
        value: statistics.value?.missing_articles
    }
])

function formatNumber(value) {
    if (value === undefined || value === null) {
        return '—'
    }

    return new Intl.NumberFormat('ru-RU').format(value)
}

async function loadDashboard() {
    statistics.value = await api('dashboard/')
}

async function checkSession() {
    try {
        const data = await api('session/')

        user.value = data.user

        if (user.value) {
            await loadDashboard()
        }
    } catch (e) {
        error.value = e.message
    } finally {
        loading.value = false
    }
}

async function signIn() {
    error.value = ''
    busy.value = true

    try {
        const data = await api('login/', {
            method: 'POST',
            body: {
                login: login.value,
                password: password.value
            }
        })

        user.value = data.user
        password.value = ''

        await loadDashboard()

    } catch (e) {
        error.value = e.message
    } finally {
        busy.value = false
    }
}

async function signOut() {
    error.value = ''

    try {
        await api('logout/', {
            method: 'POST'
        })

        user.value = null
        statistics.value = null
        currentSection.value = 'Главная'
        login.value = ''
        password.value = ''
        bearingPreset.value = null

    } catch (e) {
        error.value = e.message
    }
}

async function openSection(section) {
    if (!section.ready) {
        return
    }

    bearingPreset.value = null
    currentSection.value = section.title
    error.value = ''

    if (section.title === 'Главная') {
        try {
            await loadDashboard()
        } catch (e) {
            error.value = e.message
        }
    }
}

function openBearingFromMissing(data) {
    bearingPreset.value = data

    currentSection.value = 'Подшипники'

    error.value = ''
}

onMounted(checkSession)
</script>

<template>

    <div v-if="loading" class="loading-screen">
        Загрузка...
    </div>

    <div v-else-if="!user" class="login-screen">

        <form class="login-card" @submit.prevent="signIn">

            <div class="login-brand">
                СПУТНИК
            </div>

            <h1>Панель эксперта</h1>

            <p class="login-description">
                Войдите в свою учётную запись
            </p>

            <div v-if="error" class="error-message">
                {{ error }}
            </div>

            <div class="form-field">
                <label for="login">Логин</label>

                <input
                    id="login"
                    v-model="login"
                    autocomplete="username"
                    required
                >
            </div>

            <div class="form-field">
                <label for="password">Пароль</label>

                <input
                    id="password"
                    v-model="password"
                    type="password"
                    autocomplete="current-password"
                    required
                >
            </div>

            <button
                class="button button-primary login-button"
                :disabled="busy"
            >
                {{ busy ? 'Вход...' : 'Войти' }}
            </button>

        </form>

    </div>

    <div v-else class="app-layout">

        <aside class="sidebar">

            <div class="brand">
                СПУТНИК

                <span>Панель эксперта</span>
            </div>

            <nav class="navigation">

                <button
                    v-for="section in sections"
                    :key="section.title"
                    class="nav-item"
                    :class="{ active: currentSection === section.title }"
                    :disabled="!section.ready"
                    @click="openSection(section)"
                >
                    {{ section.title }}
                </button>

            </nav>

            <div class="sidebar-footer">

                <button class="nav-item" @click="signOut">
                    Выйти
                </button>

            </div>

        </aside>

        <div class="workspace">

            <header class="topbar">

                <h1>{{ currentSection }}</h1>

                <div class="user-info">
                    {{ user.full_name || user.login }}
                </div>

            </header>

            <main class="content">

                <div v-if="error" class="error-message">
                    {{ error }}
                </div>

                <template v-if="currentSection === 'Главная'">

                    <h2>База знаний</h2>

                    <div class="statistics-grid">

                        <div
                            v-for="card in cards"
                            :key="card.title"
                            class="stat-card"
                        >

                            <div class="stat-value">
                                {{ formatNumber(card.value) }}
                            </div>

                            <div class="stat-title">
                                {{ card.title }}
                            </div>

                        </div>

                    </div>

                </template>

                <References
                    v-else-if="currentSection === 'Справочники'"
                />
                <Dimensions
                    v-else-if="currentSection === 'Типоразмеры'"
                />
                <Bearings
                    v-else-if="currentSection === 'Подшипники'"
                    :preset="bearingPreset"
                />
                <Rules
                    v-else-if="currentSection === 'Правила парсинга'"
                />
                <MissingArticles
                    v-else-if="currentSection === 'Отсутствующие артикулы'"
                    @create-bearing="openBearingFromMissing"
                />
                <MatchTest
                    v-else-if="currentSection === 'Проверка подбора'"
                />

                <Journal
                    v-else-if="currentSection === 'Журнал действий'"
                />

            </main>

        </div>

    </div>

</template>