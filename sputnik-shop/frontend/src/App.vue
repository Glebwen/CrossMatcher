<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { onMounted } from 'vue'
import { cartCount, customer, loadSession } from './store.js'

onMounted(() => {
    loadSession().catch(console.error)
})

const router = useRouter()

const search = ref('')

function searchProducts() {
    router.push({
        name: 'catalog',

        query: {
            search: search.value.trim()
        }
    })
}
</script>


<template>

    <header class="site-header">

        <div class="container header-content">

            <RouterLink to="/" class="brand">
                СПУТНИК
            </RouterLink>

            <form
                class="header-search"
                @submit.prevent="searchProducts"
            >

                <input
                    v-model="search"
                    placeholder="Поиск подшипников по артикулу"
                    aria-label="Поиск подшипников"
                >

                <button class="button button-primary">
                    Найти
                </button>

            </form>

            <nav class="header-nav">

                <RouterLink to="/catalog">
                    Каталог
                </RouterLink>

                <RouterLink to="/selection">
                    Подбор аналогов
                </RouterLink>

                <RouterLink :to="{ name: 'account' }">
                    {{ customer ? 'Личный кабинет' : 'Войти' }}
                </RouterLink>

                <RouterLink :to="{ name: 'cart' }">
                    Корзина ({{ cartCount }})
                </RouterLink>

            </nav>

        </div>

    </header>


    <main class="container main-content">

        <RouterView />

    </main>


    <footer class="site-footer">

        <div class="container footer-content">

            <strong>СПУТНИК</strong>

            <span>Интернет-магазин подшипников</span>

        </div>

    </footer>

</template>