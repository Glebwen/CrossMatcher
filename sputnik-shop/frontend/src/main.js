import { createApp } from 'vue'
import { createRouter, createWebHistory } from 'vue-router'

import App from './App.vue'
import Catalog from './Catalog.vue'
import ProductPage from './ProductPage.vue'
import Selection from './Selection.vue'

import './style.css'


const router = createRouter({
    history: createWebHistory(),

    routes: [
        {
            path: '/',
            redirect: '/catalog'
        },
        {
            path: '/catalog',
            name: 'catalog',
            component: Catalog
        },
        {
            path: '/products/:id',
            name: 'product',
            component: ProductPage
        },
        {
            path: '/selection',
            name: 'selection',
            component: Selection
        }
    ],

    scrollBehavior() {
        return { top: 0 }
    }
})


createApp(App)
    .use(router)
    .mount('#app')