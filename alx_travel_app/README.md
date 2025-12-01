# ALX Travel App - Payment Integration with Chapa API

This project integrates the Chapa Payment Gateway into a Django-based travel booking application. It provides secure payment initiation, verification, and status handling for bookings.

## Features

- **Property Listings**: Create and manage property listings (hotels, apartments, etc.)
- **Booking Management**: Create bookings with automatic price calculation
- **Payment Integration**: Secure payment processing via Chapa API
- **Payment Verification**: Real-time payment status verification
- **Email Notifications**: Automated confirmation emails sent via Celery after successful payments
- **RESTful API**: Full REST API with Swagger documentation

## Prerequisites

- Python 3.8+
- PostgreSQL (or SQLite for development)
- Redis (for Celery task queue)
- Chapa API account (https://developer.chapa.co/)

## Installation

1. **Clone the repository**
   ```bash
   git clone <repository-url>
   cd alx_travel_app_0x02/alx_travel_app
   ```

2. **Create and activate virtual environment**
   ```bash
   python -m venv venv
   # On Windows
   venv\Scripts\activate
   # On Linux/Mac
   source venv/bin/activate
   ```

3. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

4. **Set up environment variables**
   
   Copy `.env.example` to `.env` and fill in your values:
   ```bash
   cp .env.example .env
   ```
   
   Edit `.env` file with your configuration:
   ```env
   SECRET_KEY=your-secret-key-here
   DEBUG=True
   ALLOWED_HOSTS=127.0.0.1,localhost
   
   # Database Configuration
   DB_NAME=alx_travel
   DB_USER=postgres
   DB_PASSWORD=your-db-password
   DB_HOST=localhost
   DB_PORT=5432
   
   # Chapa API Configuration
   CHAPA_SECRET_KEY=your-chapa-secret-key-here
   
   # Celery Configuration
   CELERY_BROKER_URL=redis://localhost:6379/0
   CELERY_RESULT_BACKEND=redis://localhost:6379/0
   ```

5. **Set up Chapa API**
   
   - Create an account at https://developer.chapa.co/
   - Get your API secret key from the dashboard
   - Add it to your `.env` file as `CHAPA_SECRET_KEY`
   - Use the sandbox environment for testing

6. **Run database migrations**
   ```bash
   python manage.py makemigrations
   python manage.py migrate
   ```

7. **Create superuser (optional)**
   ```bash
   python manage.py createsuperuser
   ```

## Running the Application

1. **Start Redis** (required for Celery)
   ```bash
   # On Windows (if installed)
   redis-server
   
   # On Linux/Mac
   redis-server
   ```

2. **Start Celery worker** (in a separate terminal)
   ```bash
   celery -A alx_travel_app worker --loglevel=info
   ```

3. **Start Django development server**
   ```bash
   python manage.py runserver
   ```

4. **Access the application**
   - API: http://127.0.0.1:8000/api/
   - Admin: http://127.0.0.1:8000/admin/
   - Swagger UI: http://127.0.0.1:8000/swagger/
   - ReDoc: http://127.0.0.1:8000/redoc/

## API Endpoints

### Listings
- `GET /api/listings/` - List all properties
- `POST /api/listings/` - Create a new listing (authenticated)
- `GET /api/listings/{id}/` - Get listing details
- `PUT /api/listings/{id}/` - Update listing (authenticated)
- `DELETE /api/listings/{id}/` - Delete listing (authenticated)

### Bookings
- `GET /api/bookings/` - List user's bookings
- `POST /api/bookings/` - Create a new booking (authenticated)
- `GET /api/bookings/{id}/` - Get booking details
- `PUT /api/bookings/{id}/` - Update booking (authenticated)
- `DELETE /api/bookings/{id}/` - Cancel booking (authenticated)

### Payments
- `GET /api/payments/` - List user's payments
- `POST /api/payments/initiate/` - Initiate payment for a booking
- `GET /api/payments/verify/?tx_ref={reference}` - Verify payment status
- `POST /api/payments/verify/` - Verify payment status (POST method)

## Payment Workflow

1. **Create a Booking**
   ```bash
   POST /api/bookings/
   {
     "listing_id": 1,
     "start_date": "2025-12-15",
     "end_date": "2025-12-20"
   }
   ```

2. **Initiate Payment**
   ```bash
   POST /api/payments/initiate/
   {
     "booking_id": 1
   }
   ```
   
   Response includes `payment_url` - redirect user to this URL to complete payment.

3. **Verify Payment**
   
   After user completes payment on Chapa, verify the payment:
   ```bash
   GET /api/payments/verify/?tx_ref=alx_travel_1_abc12345
   ```
   
   Or Chapa will call the callback URL automatically.

4. **Email Confirmation**
   
   Upon successful payment verification, a confirmation email is automatically sent via Celery.

## Testing with Chapa Sandbox

1. Use Chapa's sandbox/test credentials
2. Test card numbers:
   - Success: `5531886652142950`
   - Failure: `4084084084084081`
3. Use any future expiry date and any CVV

## Project Structure

```
alx_travel_app/
├── alx_travel_app/
│   ├── __init__.py
│   ├── settings.py
│   ├── urls.py
│   ├── wsgi.py
│   ├── asgi.py
│   └── celery.py
├── listings/
│   ├── models.py          # Listing, Booking, Payment models
│   ├── views.py           # API views including payment endpoints
│   ├── serializers.py     # DRF serializers
│   ├── urls.py            # URL routing
│   └── admin.py           # Django admin configuration
├── manage.py
├── requirements.txt
├── .env.example
└── README.md
```

## Models

### Listing
- Property information (title, description, address, price_per_night)
- Associated with a host (User)

### Booking
- Links a guest to a listing
- Includes check-in/check-out dates
- Calculates total price automatically
- Status: pending, confirmed, cancelled

### Payment
- One-to-one relationship with Booking
- Stores Chapa transaction details
- Tracks payment status: pending, completed, failed, cancelled
- Stores payment URL and transaction references

## Security Notes

- API keys are stored in environment variables (`.env` file)
- Never commit `.env` file to version control
- Use HTTPS in production
- Validate all payment callbacks from Chapa
- Implement proper authentication and authorization

## Troubleshooting

### Celery not working
- Ensure Redis is running
- Check `CELERY_BROKER_URL` in settings
- Verify Celery worker is running

### Payment initiation fails
- Verify `CHAPA_SECRET_KEY` is set correctly
- Check Chapa API status
- Review network connectivity
- Check API logs for detailed error messages

### Email not sending
- For development, emails are printed to console
- Configure SMTP settings in production
- Ensure Celery worker is running for background email tasks

## License

This project is part of the ALX Backend Specialization program.

## Author

ALX Backend Student

