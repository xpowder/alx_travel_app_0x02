from rest_framework import serializers
from .models import Listing, Booking, Payment
from django.contrib.auth.models import User


class UserSerializer(serializers.ModelSerializer):
    """Serializer for User model"""
    class Meta:
        model = User
        fields = ['id', 'username', 'email', 'first_name', 'last_name']


class ListingSerializer(serializers.ModelSerializer):
    """Serializer for Listing model"""
    host = UserSerializer(read_only=True)

    class Meta:
        model = Listing
        fields = ['id', 'title', 'description', 'address', 'price_per_night', 'host', 'created_at', 'updated_at']
        read_only_fields = ['host', 'created_at', 'updated_at']


class BookingSerializer(serializers.ModelSerializer):
    """Serializer for Booking model"""
    listing = ListingSerializer(read_only=True)
    listing_id = serializers.PrimaryKeyRelatedField(
        queryset=Listing.objects.all(),
        source='listing',
        write_only=True
    )
    guest = UserSerializer(read_only=True)

    class Meta:
        model = Booking
        fields = [
            'id', 'listing', 'listing_id', 'guest', 'start_date', 'end_date',
            'total_price', 'status', 'created_at', 'updated_at'
        ]
        read_only_fields = ['guest', 'total_price', 'status', 'created_at', 'updated_at']


class PaymentSerializer(serializers.ModelSerializer):
    """Serializer for Payment model"""
    booking = BookingSerializer(read_only=True)
    booking_id = serializers.PrimaryKeyRelatedField(
        queryset=Booking.objects.all(),
        source='booking',
        write_only=True
    )

    class Meta:
        model = Payment
        fields = [
            'id', 'booking', 'booking_id', 'transaction_id', 'amount',
            'status', 'chapa_reference', 'payment_url', 'created_at', 'updated_at'
        ]
        read_only_fields = [
            'transaction_id', 'status', 'chapa_reference',
            'payment_url', 'created_at', 'updated_at'
        ]

