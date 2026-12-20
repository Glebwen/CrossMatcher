import { createApp } from 'vue'
import { createRouter, createWebHistory } from 'vue-router'

import App from './App.vue'
import Catalog from './Catalog.vue'
import ProductPage from './ProductPage.vue'
import Selection from './Selection.vue'
import Cart from './Cart.vue'
import Account from './Account.vue'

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
            path: '/products/:id(\\d+)/:slug?',
            name: 'product',
            component: ProductPage
        },
        {
            path: '/selection',
            name: 'selection',
            component: Selection
        },
        { 
            path: '/cart',
            name: 'cart',
            component: Cart
        },
        {
            path: '/account',
            name: 'account',
            component: Account
        },
    ],

    scrollBehavior() {
        return { top: 0 }
    }
})


createApp(App)
    .use(router)
    .mount('#app')