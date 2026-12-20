<script setup>
import {
    formatDimensions,
    formatPrice,
    matchLabel
} from './api'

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
            :to="`/products/${product.id}`"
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
                :to="`/products/${product.id}`"
                class="product-title"
            >
                {{ product.article }}
            </RouterLink>

            <span class="product-type">
                {{ product.bearing_type?.name || 'Подшипник' }}
            </span>

            <span class="muted">
                {{ formatDimensions(product.characteristics) }}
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
                    :to="`/products/${product.id}`"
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