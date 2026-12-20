<script setup>
import {
    formatDimensions,
    formatPrice,
    matchLabel,
    productRoute
} from './api.js'

import { addToCart, cartQuantity } from './store.js'

defineProps({
    product: {
        type: Object,
        required: true
    },

    status: {
        type: String,
        default: null
    }
})
</script>


<template>
    <article class="product-card">

        <RouterLink
            :to="productRoute(product)"
            class="product-image"
        >
            <img
                v-if="product.image_url"
                :src="product.image_url"
                :alt="product.name"
                loading="lazy"
            >

            <span v-else class="image-placeholder">
                Изображение отсутствует
            </span>
        </RouterLink>

        <div class="product-card-content">

            <div
                v-if="status"
                class="match-label"
                :class="`match-${status}`"
            >
                {{ matchLabel(status) }}
            </div>

            <span class="muted">
                {{ product.manufacturer.code }}
            </span>

            <RouterLink
                :to="productRoute(product)"
                class="product-title"
            >
                {{ product.article }}
            </RouterLink>

            <span class="product-name">
                {{ product.name || `Подшипник ${product.article}` }}
            </span>

            <span class="product-type">
                {{ product.bearing_type?.name || 'Подшипник' }}
            </span>

            <span class="muted">
                {{ formatDimensions(product.characteristics) }}
            </span>

            <span class="product-precision">
                Класс точности:
                <strong>
                    {{ product.characteristics?.precision_class || 'Не указан' }}
                </strong>
            </span>

            <div class="product-card-bottom">

                <strong class="product-price">
                    {{ formatPrice(product.price) }}
                </strong>

                <span
                    v-if="product.stock > 0"
                    class="stock-available"
                >
                    В наличии: {{ product.stock }} шт.
                </span>

                <span v-else class="stock-unavailable">
                    Нет в наличии
                </span>

                <RouterLink
                    :to="productRoute(product)"
                    class="button button-secondary"
                >
                    Подробнее
                </RouterLink>

                <button
                    class="button button-primary"
                    @click.stop="addToCart(product.id)"
                >
                    {{ cartQuantity(product.id)
                        ? `В корзине: ${cartQuantity(product.id)}`
                        : 'В корзину' }}
                </button>

                <slot name="comparison"></slot>

            </div>
        </div>
    </article>
</template>