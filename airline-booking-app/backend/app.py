from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
import psycopg2
from psycopg2.extras import RealDictCursor
from psycopg2 import IntegrityError
from dotenv import load_dotenv
import os

load_dotenv()

app = Flask(__name__, static_folder="../frontend", static_url_path="")
CORS(app)

def get_connection():
    return psycopg2.connect(
        os.environ["DATABASE_URL"],
        cursor_factory=RealDictCursor
    )

def execute_query(query, params=(), fetch=False, one=False):
    conn = get_connection()
    try:
        with conn:
            with conn.cursor() as cur:
                cur.execute(query, params)
                if one:
                    return cur.fetchone()
                if fetch:
                    return cur.fetchall()
                return None
    finally:
        conn.close()

def error_response(error):
    if isinstance(error, IntegrityError):
        return jsonify({"error": "Invalid or conflicting database information"}), 409
    return jsonify({"error": "Database operation failed"}), 500

@app.route("/")
def home():
    return send_from_directory(app.static_folder, "index.html")

# Register customer
@app.route("/register", methods=["POST"])
def register():
    data = request.get_json(silent=True) or {}

    if not data.get("email") or not data.get("name"):
        return jsonify({"error": "Email and name are required"}), 400

    try:
        execute_query(
            """
            INSERT INTO CUSTOMER (email_address, name, home_airport)
            VALUES (%s, %s, %s)
            """,
            (data["email"], data["name"], data.get("home_airport"))
        )
        return jsonify({"message": "Customer registered"}), 201
    except Exception as e:
        return error_response(e)

# Get customer
@app.route("/customer/<email>", methods=["GET"])
def get_customer(email):
    try:
        customer = execute_query(
            "SELECT * FROM CUSTOMER WHERE email_address = %s",
            (email,),
            one=True
        )

        if not customer:
            return jsonify({"error": "Customer not found"}), 404

        return jsonify(customer)
    except Exception as e:
        return error_response(e)

# Add address
@app.route("/address", methods=["POST"])
def add_address():
    data = request.get_json(silent=True) or {}

    required = ["street", "city", "country", "customer_email"]
    if any(not data.get(field) for field in required):
        return jsonify({"error": "Missing required address information"}), 400

    try:
        address = execute_query(
            """
            INSERT INTO ADDRESS
            (street, city, state, country, zip_code, customer_email)
            VALUES (%s, %s, %s, %s, %s, %s)
            RETURNING address_id
            """,
            (
                data["street"],
                data["city"],
                data.get("state"),
                data["country"],
                data.get("zip_code"),
                data["customer_email"]
            ),
            one=True
        )
        return jsonify(address), 201
    except Exception as e:
        return error_response(e)

# View addresses
@app.route("/addresses/<email>", methods=["GET"])
def get_addresses(email):
    try:
        addresses = execute_query(
            "SELECT * FROM ADDRESS WHERE customer_email = %s",
            (email,),
            fetch=True
        )
        return jsonify(addresses)
    except Exception as e:
        return error_response(e)

# Update address
@app.route("/address/<int:address_id>", methods=["PUT"])
def update_address(address_id):
    data = request.get_json(silent=True) or {}

    if not data.get("customer_email"):
        return jsonify({"error": "Customer email required"}), 400

    try:
        result = execute_query(
            """
            UPDATE ADDRESS
            SET street = COALESCE(%s, street),
                city = COALESCE(%s, city),
                state = COALESCE(%s, state),
                country = COALESCE(%s, country),
                zip_code = COALESCE(%s, zip_code)
            WHERE address_id = %s AND customer_email = %s
            RETURNING address_id
            """,
            (
                data.get("street"),
                data.get("city"),
                data.get("state"),
                data.get("country"),
                data.get("zip_code"),
                address_id,
                data["customer_email"]
            ),
            one=True
        )

        if not result:
            return jsonify({"error": "Address not found"}), 404

        return jsonify({"message": "Address updated"})
    except Exception as e:
        return error_response(e)

# Delete address
@app.route("/address/<int:address_id>", methods=["DELETE"])
def delete_address(address_id):
    email = request.args.get("email")

    if not email:
        return jsonify({"error": "Customer email required"}), 400

    try:
        result = execute_query(
            """
            DELETE FROM ADDRESS
            WHERE address_id = %s AND customer_email = %s
            RETURNING address_id
            """,
            (address_id, email),
            one=True
        )

        if not result:
            return jsonify({"error": "Address not found"}), 404

        return jsonify({"message": "Address deleted"})
    except Exception as e:
        return error_response(e)

# Search direct flights
@app.route("/flights", methods=["GET"])
def search_flights():
    origin = request.args.get("origin")
    destination = request.args.get("destination")
    date = request.args.get("date")
    sort = request.args.get("sort", "price")

    if not origin or not destination or not date:
        return jsonify({"error": "Origin, destination, and date required"}), 400

    order = {
        "price": "price_economy ASC",
        "duration": "duration ASC"
    }.get(sort, "price_economy ASC")

    try:
        flights = execute_query(
            f"""
            SELECT *,
                   arrival_time - departure_time AS duration,
                   max_capacity_economy - (
                       SELECT COUNT(*)
                       FROM BOOKING_DETAIL bd
                       WHERE bd.airline_code = f.airline_code
                       AND bd.flight_number = f.flight_number
                       AND bd.flight_date = f.flight_date
                       AND bd.seat_class = 'Economy'
                   ) AS available_economy,
                   max_capacity_first - (
                       SELECT COUNT(*)
                       FROM BOOKING_DETAIL bd
                       WHERE bd.airline_code = f.airline_code
                       AND bd.flight_number = f.flight_number
                       AND bd.flight_date = f.flight_date
                       AND bd.seat_class = 'First'
                   ) AS available_first
            FROM FLIGHT f
            WHERE departure_airport = %s
            AND arrival_airport = %s
            AND flight_date = %s
            ORDER BY {order}
            """,
            (origin, destination, date),
            fetch=True
        )

        flights = [
            flight for flight in flights
            if flight["available_economy"] > 0
            or flight["available_first"] > 0
        ]

        return jsonify(flights)
    except Exception as e:
        return error_response(e)

# Add credit card
@app.route("/card", methods=["POST"])
def add_card():
    data = request.get_json(silent=True) or {}

    required = [
        "card_number", "cardholder_name",
        "expiration_date", "customer_email",
        "billing_address_id"
    ]

    if any(not data.get(field) for field in required):
        return jsonify({"error": "Missing payment information"}), 400

    try:
        execute_query(
            """
            INSERT INTO CREDIT_CARD
            (card_number, cardholder_name, expiration_date,
             customer_email, billing_address_id)
            VALUES (%s, %s, %s, %s, %s)
            """,
            tuple(data[field] for field in required)
        )
        return jsonify({"message": "Payment method added"}), 201
    except Exception as e:
        return error_response(e)

# View credit cards
@app.route("/cards/<email>", methods=["GET"])
def get_cards(email):
    try:
        cards = execute_query(
            """
            SELECT card_number, cardholder_name,
                   expiration_date, billing_address_id
            FROM CREDIT_CARD
            WHERE customer_email = %s
            """,
            (email,),
            fetch=True
        )

        for card in cards:
            number = card["card_number"]
            card["card_number"] = "****" + number[-4:]

        return jsonify(cards)
    except Exception as e:
        return error_response(e)

# Book flights
@app.route("/book", methods=["POST"])
def book_flight():
    data = request.get_json(silent=True) or {}

    email = data.get("customer_email")
    card = data.get("card_number")
    flights = data.get("flights")

    if not email or not card or not isinstance(flights, list) or not flights:
        return jsonify({"error": "Customer, card, and flights required"}), 400

    conn = None

    try:
        conn = get_connection()

        with conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT 1 FROM CREDIT_CARD
                    WHERE card_number = %s AND customer_email = %s
                    """,
                    (card, email)
                )

                if not cur.fetchone():
                    return jsonify({"error": "Invalid payment method"}), 400

                seen = set()

                for flight in flights:
                    key = (
                        flight["airline_code"],
                        flight["flight_number"],
                        flight["flight_date"]
                    )

                    seat_class = flight["seat_class"]

                    if key in seen or seat_class not in ("Economy", "First"):
                        return jsonify({"error": "Invalid flight selection"}), 400

                    seen.add(key)

                    cur.execute(
                        """
                        SELECT max_capacity_first, max_capacity_economy
                        FROM FLIGHT
                        WHERE airline_code = %s
                        AND flight_number = %s
                        AND flight_date = %s
                        FOR UPDATE
                        """,
                        key
                    )

                    selected = cur.fetchone()

                    if not selected:
                        return jsonify({"error": "Flight not found"}), 404

                    cur.execute(
                        """
                        SELECT COUNT(*) AS booked
                        FROM BOOKING_DETAIL
                        WHERE airline_code = %s
                        AND flight_number = %s
                        AND flight_date = %s
                        AND seat_class = %s
                        """,
                        (*key, seat_class)
                    )

                    booked = cur.fetchone()["booked"]
                    capacity = (
                        selected["max_capacity_first"]
                        if seat_class == "First"
                        else selected["max_capacity_economy"]
                    )

                    if booked >= capacity:
                        return jsonify({"error": "Flight is fully booked"}), 409

                cur.execute(
                    """
                    INSERT INTO BOOKING (customer_email, card_number)
                    VALUES (%s, %s)
                    RETURNING booking_id
                    """,
                    (email, card)
                )

                booking_id = cur.fetchone()["booking_id"]

                for sequence, flight in enumerate(flights, start=1):
                    cur.execute(
                        """
                        INSERT INTO BOOKING_DETAIL
                        (booking_id, sequence_number, seat_class,
                         airline_code, flight_number, flight_date)
                        VALUES (%s, %s, %s, %s, %s, %s)
                        """,
                        (
                            booking_id,
                            sequence,
                            flight["seat_class"],
                            flight["airline_code"],
                            flight["flight_number"],
                            flight["flight_date"]
                        )
                    )

        return jsonify({
            "message": "Booking confirmed",
            "booking_id": booking_id
        }), 201

    except (KeyError, TypeError):
        return jsonify({"error": "Invalid flight information"}), 400
    except Exception as e:
        return error_response(e)
    finally:
        if conn:
            conn.close()

# View bookings
@app.route("/bookings/<email>", methods=["GET"])
def get_bookings(email):
    try:
        bookings = execute_query(
            """
            SELECT b.booking_id, b.booking_date,
                   bd.sequence_number, bd.seat_class,
                   f.airline_code, f.flight_number,
                   f.flight_date, f.departure_airport,
                   f.arrival_airport, f.departure_time,
                   f.arrival_time
            FROM BOOKING b
            JOIN BOOKING_DETAIL bd
                ON b.booking_id = bd.booking_id
            JOIN FLIGHT f
                ON bd.airline_code = f.airline_code
                AND bd.flight_number = f.flight_number
                AND bd.flight_date = f.flight_date
            WHERE b.customer_email = %s
            ORDER BY b.booking_id, bd.sequence_number
            """,
            (email,),
            fetch=True
        )
        return jsonify(bookings)
    except Exception as e:
        return error_response(e)

# Cancel booking
@app.route("/booking/<int:booking_id>", methods=["DELETE"])
def cancel_booking(booking_id):
    email = request.args.get("email")

    if not email:
        return jsonify({"error": "Customer email required"}), 400

    try:
        result = execute_query(
            """
            DELETE FROM BOOKING
            WHERE booking_id = %s AND customer_email = %s
            RETURNING booking_id
            """,
            (booking_id, email),
            one=True
        )

        if not result:
            return jsonify({"error": "Booking not found"}), 404

        return jsonify({"message": "Booking canceled"})
    except Exception as e:
        return error_response(e)

if __name__ == "__main__":
    app.run(debug=False)