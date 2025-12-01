from django.contrib import admin
from .models import Listing, Booking, Payment


@admin.register(Listing)
class ListingAdmin(admin.ModelAdmin):
    list_display = ['title', 'host', 'price_per_night', 'created_at']
    list_filter = ['created_at', 'price_per_night']
    search_fields = ['title', 'description', 'address']


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = ['id', 'guest', 'listing', 'start_date', 'end_date', 'total_price', 'status']
    list_filter = ['status', 'created_at']
    search_fields = ['guest__username', 'listing__title']


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ['id', 'booking', 'amount', 'status', 'transaction_id', 'created_at']
    list_filter = ['status', 'created_at']
    search_fields = ['transaction_id', 'chapa_reference', 'booking__id']

