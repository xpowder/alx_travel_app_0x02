import requests
import uuid
from django.conf import settings
from django.core.mail import send_mail
from rest_framework import viewsets, permissions, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError
from .models import Listing, Booking, Payment
from .serializers import ListingSerializer, BookingSerializer, PaymentSerializer
from celery import shared_task


@shared_task
def send_payment_confirmation_email(booking_id):
    """
    Celery task to send payment confirmation email
    """
    try:
        booking = Booking.objects.get(id=booking_id)
        payment = booking.payment
        
        subject = f'Payment Confirmation - Booking #{booking.id}'
        message = f"""
        Dear {booking.guest.get_full_name() or booking.guest.username},

        Your payment has been successfully processed!

        Booking Details:
        - Property: {booking.listing.title}
        - Check-in: {booking.start_date}
        - Check-out: {booking.end_date}
        - Total Amount: ${payment.amount}
        - Transaction ID: {payment.transaction_id}

        Thank you for your booking!

        Best regards,
        ALX Travel Team
        """
        
        send_mail(
            subject,
            message,
            settings.DEFAULT_FROM_EMAIL,
            [booking.guest.email],
            fail_silently=False,
        )
    except Exception as e:
        print(f"Error sending email: {str(e)}")


class ListingViewSet(viewsets.ModelViewSet):
    """
    API endpoint that allows property listings to be viewed or edited.
    Provides full CRUD functionality.
    """
    queryset = Listing.objects.all().order_by('-created_at')
    serializer_class = ListingSerializer
    permission_classes = [permissions.IsAuthenticatedOrReadOnly]

    def perform_create(self, serializer):
        """
        Associate the listing with the user who created it.
        """
        serializer.save(host=self.request.user)


class BookingViewSet(viewsets.ModelViewSet):
    """
    API endpoint that allows bookings to be viewed or created.
    """
    serializer_class = BookingSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        """
        Ensure users can only see their own bookings.
        An admin should be able to see all bookings.
        """
        user = self.request.user
        if user.is_staff or user.is_superuser:
            return Booking.objects.all()
        return Booking.objects.filter(guest=user)

    def create(self, request, *args, **kwargs):
        """
        Create a booking and automatically initiate payment
        """
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        listing = serializer.validated_data['listing']
        start_date = serializer.validated_data['start_date']
        end_date = serializer.validated_data['end_date']
        
        # Calculate number of nights
        num_nights = (end_date - start_date).days
        if num_nights <= 0:
            raise ValidationError("End date must be after start date.")
            
        total_price = listing.price_per_night * num_nights
        
        # Create the booking
        booking = serializer.save(guest=request.user, total_price=total_price)
        
        # Automatically create payment and initiate with Chapa
        payment_url = None
        payment_error = None
        
        try:
            # Create payment object
            payment, created = Payment.objects.get_or_create(
                booking=booking,
                defaults={'amount': booking.total_price, 'status': 'pending'}
            )
            
            # Initiate payment with Chapa
            chapa_secret_key = settings.CHAPA_SECRET_KEY
            if chapa_secret_key:
                try:
                    chapa_url = "https://api.chapa.co/v1/transaction/initialize"
                    headers = {
                        "Authorization": f"Bearer {chapa_secret_key}",
                        "Content-Type": "application/json"
                    }
                    
                    tx_ref = f"alx_travel_{booking.id}_{uuid.uuid4().hex[:8]}"
                    
                    payload = {
                        "amount": str(float(booking.total_price)),
                        "currency": "ETB",
                        "email": booking.guest.email,
                        "first_name": booking.guest.first_name or booking.guest.username,
                        "last_name": booking.guest.last_name or "",
                        "phone_number": "0912345678",
                        "tx_ref": tx_ref,
                        "callback_url": f"{request.build_absolute_uri('/')}api/payments/verify/",
                        "return_url": f"{request.build_absolute_uri('/')}api/payments/verify/",
                        "customization": {
                            "title": "ALX Travel Booking",
                            "description": f"Payment for booking #{booking.id}"
                        }
                    }
                    
                    response = requests.post(chapa_url, json=payload, headers=headers, timeout=30)
                    response.raise_for_status()
                    chapa_data = response.json()
                    
                    if chapa_data.get('status') == 'success':
                        payment.transaction_id = chapa_data.get('data', {}).get('reference', tx_ref)
                        payment.chapa_reference = tx_ref
                        payment.payment_url = chapa_data.get('data', {}).get('checkout_url')
                        payment.status = 'pending'
                        payment.save()
                        payment_url = payment.payment_url
                    else:
                        payment.status = 'failed'
                        payment.save()
                        payment_error = 'Failed to initiate payment with Chapa'
                except Exception as e:
                    payment.status = 'failed'
                    payment.save()
                    payment_error = f'Error initiating payment: {str(e)}'
            else:
                payment_error = 'Chapa API key not configured'
        except Exception as e:
            payment_error = f'Error creating payment: {str(e)}'
        
        # Prepare response
        headers = self.get_success_headers(serializer.data)
        response_data = serializer.data
        response_data['payment_url'] = payment_url
        if payment_error:
            response_data['payment_error'] = payment_error
        
        return Response(response_data, status=status.HTTP_201_CREATED, headers=headers)


class PaymentViewSet(viewsets.ModelViewSet):
    """
    API endpoint for managing payments
    """
    serializer_class = PaymentSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        """
        Users can only see payments for their own bookings
        """
        user = self.request.user
        if user.is_staff or user.is_superuser:
            return Payment.objects.all()
        return Payment.objects.filter(booking__guest=user)

    @action(detail=False, methods=['post'], url_path='initiate')
    def initiate_payment(self, request):
        """
        Initiate a payment with Chapa API
        """
        booking_id = request.data.get('booking_id')
        
        if not booking_id:
            return Response(
                {'error': 'booking_id is required'},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            booking = Booking.objects.get(id=booking_id)
            
            # Check if user owns this booking
            if booking.guest != request.user and not request.user.is_staff:
                return Response(
                    {'error': 'You do not have permission to pay for this booking'},
                    status=status.HTTP_403_FORBIDDEN
                )

            # Check if payment already exists
            payment, created = Payment.objects.get_or_create(
                booking=booking,
                defaults={'amount': booking.total_price, 'status': 'pending'}
            )

            if payment.status == 'completed':
                return Response(
                    {'error': 'Payment already completed'},
                    status=status.HTTP_400_BAD_REQUEST
                )

            # Get Chapa API credentials
            chapa_secret_key = os.getenv('CHAPA_SECRET_KEY')
            if not chapa_secret_key:
                return Response(
                    {'error': 'Chapa API key not configured'},
                    status=status.HTTP_500_INTERNAL_SERVER_ERROR
                )

            # Prepare payment data for Chapa
            chapa_url = "https://api.chapa.co/v1/transaction/initialize"
            headers = {
                "Authorization": f"Bearer {chapa_secret_key}",
                "Content-Type": "application/json"
            }
            
            # Generate a unique reference
            tx_ref = f"alx_travel_{booking.id}_{uuid.uuid4().hex[:8]}"
            
            payload = {
                "amount": str(float(booking.total_price)),
                "currency": "ETB",
                "email": booking.guest.email,
                "first_name": booking.guest.first_name or booking.guest.username,
                "last_name": booking.guest.last_name or "",
                "phone_number": "0912345678",  # Default if not available
                "tx_ref": tx_ref,
                "callback_url": f"{request.build_absolute_uri('/')}api/payments/verify/",
                "return_url": f"{request.build_absolute_uri('/')}api/payments/verify/",
                "customization": {
                    "title": "ALX Travel Booking",
                    "description": f"Payment for booking #{booking.id}"
                }
            }

            # Make request to Chapa API
            try:
                response = requests.post(chapa_url, json=payload, headers=headers, timeout=30)
                response.raise_for_status()
                chapa_data = response.json()

                if chapa_data.get('status') == 'success':
                    # Update payment with Chapa response
                    payment.transaction_id = chapa_data.get('data', {}).get('reference', tx_ref)
                    payment.chapa_reference = tx_ref
                    payment.payment_url = chapa_data.get('data', {}).get('checkout_url')
                    payment.status = 'pending'
                    payment.save()

                    return Response({
                        'message': 'Payment initiated successfully',
                        'payment_url': payment.payment_url,
                        'transaction_id': payment.transaction_id,
                        'status': payment.status
                    }, status=status.HTTP_200_OK)
                else:
                    payment.status = 'failed'
                    payment.save()
                    return Response(
                        {'error': 'Failed to initiate payment', 'details': chapa_data},
                        status=status.HTTP_400_BAD_REQUEST
                    )

            except requests.exceptions.RequestException as e:
                payment.status = 'failed'
                payment.save()
                return Response(
                    {'error': f'Error connecting to Chapa API: {str(e)}'},
                    status=status.HTTP_500_INTERNAL_SERVER_ERROR
                )

        except Booking.DoesNotExist:
            return Response(
                {'error': 'Booking not found'},
                status=status.HTTP_404_NOT_FOUND
            )
        except Exception as e:
            return Response(
                {'error': f'Unexpected error: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

    @action(detail=False, methods=['get', 'post'], url_path='verify')
    def verify_payment(self, request):
        """
        Verify payment status with Chapa API
        """
        transaction_id = request.query_params.get('tx_ref') or request.data.get('tx_ref')
        
        if not transaction_id:
            return Response(
                {'error': 'tx_ref (transaction reference) is required'},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            # Find payment by chapa_reference or transaction_id
            payment = Payment.objects.filter(
                chapa_reference=transaction_id
            ).first() or Payment.objects.filter(
                transaction_id=transaction_id
            ).first()

            if not payment:
                return Response(
                    {'error': 'Payment not found'},
                    status=status.HTTP_404_NOT_FOUND
                )

            # Check if user has permission
            if payment.booking.guest != request.user and not request.user.is_staff:
                return Response(
                    {'error': 'You do not have permission to verify this payment'},
                    status=status.HTTP_403_FORBIDDEN
                )

            # Get Chapa API credentials
            chapa_secret_key = settings.CHAPA_SECRET_KEY
            if not chapa_secret_key:
                return Response(
                    {'error': 'Chapa API key not configured'},
                    status=status.HTTP_500_INTERNAL_SERVER_ERROR
                )

            # Verify with Chapa API
            chapa_url = f"https://api.chapa.co/v1/transaction/verify/{transaction_id}"
            headers = {
                "Authorization": f"Bearer {chapa_secret_key}",
                "Content-Type": "application/json"
            }

            try:
                response = requests.get(chapa_url, headers=headers, timeout=30)
                response.raise_for_status()
                chapa_data = response.json()

                if chapa_data.get('status') == 'success':
                    transaction_data = chapa_data.get('data', {})
                    
                    # Update payment status based on Chapa response
                    if transaction_data.get('status') == 'successful':
                        payment.status = 'completed'
                        payment.transaction_id = transaction_data.get('reference', transaction_id)
                        payment.save()
                        
                        # Update booking status
                        payment.booking.status = 'confirmed'
                        payment.booking.save()
                        
                        # Send confirmation email asynchronously
                        send_payment_confirmation_email.delay(payment.booking.id)
                        
                        return Response({
                            'message': 'Payment verified and completed successfully',
                            'payment': PaymentSerializer(payment).data,
                            'booking_status': payment.booking.status
                        }, status=status.HTTP_200_OK)
                    else:
                        payment.status = 'failed'
                        payment.save()
                        return Response({
                            'message': 'Payment verification failed',
                            'payment': PaymentSerializer(payment).data,
                            'chapa_status': transaction_data.get('status')
                        }, status=status.HTTP_200_OK)
                else:
                    return Response(
                        {'error': 'Failed to verify payment', 'details': chapa_data},
                        status=status.HTTP_400_BAD_REQUEST
                    )

            except requests.exceptions.RequestException as e:
                return Response(
                    {'error': f'Error connecting to Chapa API: {str(e)}'},
                    status=status.HTTP_500_INTERNAL_SERVER_ERROR
                )

        except Exception as e:
            return Response(
                {'error': f'Unexpected error: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

