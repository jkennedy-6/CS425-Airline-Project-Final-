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
    app.logger.exception("Database operation failed", exc_info=error)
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

# Search direct and connecting flights
@app.route("/flights", methods=["GET"])
def search_flights():
    from datetime import datetime, timedelta

    origin = request.args.get("origin", "").upper()
    destination = request.args.get("destination", "").upper()
    date = request.args.get("date", "")
    seat_class = request.args.get("seat_class", "Economy")
    sort = request.args.get("sort", "price")

    try:
        max_connections = int(request.args.get("max_connections", 1))
        max_price = float(request.args.get("max_price", "inf"))
        max_duration = float(request.args.get("max_duration", "inf"))
        travel_date = datetime.strptime(date, "%Y-%m-%d").date()
    except (ValueError, TypeError):
        return jsonify({"error": "Invalid search parameters"}), 400

    if not origin or not destination or origin == destination:
        return jsonify({"error": "Invalid airports"}), 400

    if seat_class not in ("Economy", "First"):
        return jsonify({"error": "Invalid seat class"}), 400

    if max_connections < 0 or max_connections > 3:
        return jsonify({"error": "Maximum connections must be 0-3"}), 400

    if max_price < 0 or max_duration <= 0:
        return jsonify({"error": "Invalid price or duration limit"}), 400

    try:
        flights = execute_query(
            """
            SELECT
                f.airline_code,
                f.flight_number,
                f.flight_date,
                f.departure_airport,
                f.arrival_airport,
                f.departure_time,
                f.arrival_time,
                f.price_economy,
                f.price_first,
                f.max_capacity_economy - COUNT(bd.booking_id)
                    FILTER (WHERE bd.seat_class = 'Economy')
                    AS available_economy,
                f.max_capacity_first - COUNT(bd.booking_id)
                    FILTER (WHERE bd.seat_class = 'First')
                    AS available_first
            FROM FLIGHT f
            LEFT JOIN BOOKING_DETAIL bd
                ON f.airline_code = bd.airline_code
                AND f.flight_number = bd.flight_number
                AND f.flight_date = bd.flight_date
            WHERE f.flight_date BETWEEN %s AND %s
            GROUP BY
                f.airline_code,
                f.flight_number,
                f.flight_date
            ORDER BY f.departure_time
            """,
            (travel_date, travel_date + timedelta(days=2)),
            fetch=True
        )

        available_key = (
            "available_first"
            if seat_class == "First"
            else "available_economy"
        )

        price_key = (
            "price_first"
            if seat_class == "First"
            else "price_economy"
        )

        flights = [
            dict(f) for f in flights
            if f[available_key] > 0
        ]

        routes = {}

        for flight in flights:
            airport = flight["departure_airport"]
            routes.setdefault(airport, []).append(flight)

        results = []
        max_legs = max_connections + 1

        def find_connections(
            airport, path, visited, total_price, start_time
        ):
            if len(path) >= max_legs:
                return

            for flight in routes.get(airport, []):
                next_airport = flight["arrival_airport"]

                if next_airport in visited:
                    continue

                if path:
                    layover = (
                        flight["departure_time"]
                        - path[-1]["arrival_time"]
                    ).total_seconds() / 60

                    if layover < 30:
                        continue

                elif flight["flight_date"] != travel_date:
                    continue

                new_price = total_price + float(flight[price_key])

                if new_price > max_price:
                    continue

                departure = (
                    start_time if path
                    else flight["departure_time"]
                )

                duration = (
                    flight["arrival_time"] - departure
                ).total_seconds() / 3600

                if duration > max_duration:
                    continue

                new_path = path + [flight]

                if next_airport == destination:
                    itinerary = {
                        "origin": origin,
                        "destination": destination,
                        "departure_time": departure.isoformat(),
                        "arrival_time": flight["arrival_time"].isoformat(),
                        "duration_hours": round(duration, 2),
                        "connections": len(new_path) - 1,
                        "total_price": round(new_price, 2),
                        "seat_class": seat_class,
                        "flights": []
                    }

                    for leg in new_path:
                        itinerary["flights"].append({
                            "airline_code": leg["airline_code"],
                            "flight_number": leg["flight_number"],
                            "flight_date": leg["flight_date"].isoformat(),
                            "departure_airport": leg["departure_airport"],
                            "arrival_airport": leg["arrival_airport"],
                            "departure_time": leg["departure_time"].isoformat(),
                            "arrival_time": leg["arrival_time"].isoformat(),
                            "price": float(leg[price_key]),
                            "seat_class": seat_class
                        })

                    results.append(itinerary)

                else:
                    find_connections(
                        next_airport,
                        new_path,
                        visited | {next_airport},
                        new_price,
                        departure
                    )

        find_connections(origin, [], {origin}, 0, None)

        if sort == "duration":
            results.sort(
                key=lambda x: (x["duration_hours"], x["total_price"])
            )
        else:
            results.sort(
                key=lambda x: (x["total_price"], x["duration_hours"])
            )

        return jsonify(results)

    except Exception as e:
        return error_response(e)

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

# View payment methods
@app.route("/cards/<email>", methods=["GET"])
def get_cards(email):
    try:
        cards = execute_query(
            """
            SELECT card_id, cardholder_name,
                   expiration_date, billing_address_id,
                   RIGHT(card_number, 4) AS last_four
            FROM CREDIT_CARD
            WHERE customer_email = %s
            ORDER BY card_id
            """,
            (email,),
            fetch=True
        )

        return jsonify(cards)

    except Exception as e:
        return error_response(e)

# Update payment method
@app.route("/card/<int:card_id>", methods=["PUT"])
def update_card(card_id):
    data = request.get_json(silent=True) or {}

    email = data.get("customer_email")

    if not email:
        return jsonify({"error": "Customer email required"}), 400

    try:
        result = execute_query(
            """
            UPDATE CREDIT_CARD
            SET cardholder_name = COALESCE(%s, cardholder_name),
                expiration_date = COALESCE(%s, expiration_date),
                billing_address_id = COALESCE(%s, billing_address_id)
            WHERE card_id = %s
            AND customer_email = %s
            RETURNING card_id
            """,
            (
                data.get("cardholder_name"),
                data.get("expiration_date"),
                data.get("billing_address_id"),
                card_id,
                email
            ),
            one=True
        )

        if not result:
            return jsonify({"error": "Payment method not found"}), 404

        return jsonify({"message": "Payment method updated"})

    except Exception as e:
        return error_response(e)

# Delete payment method
@app.route("/card/<int:card_id>", methods=["DELETE"])
def delete_card(card_id):
    email = request.args.get("email")

    if not email:
        return jsonify({"error": "Customer email required"}), 400

    try:
        result = execute_query(
            """
            DELETE FROM CREDIT_CARD
            WHERE card_id = %s
            AND customer_email = %s
            AND NOT EXISTS (
                SELECT 1
                FROM BOOKING b
                WHERE b.card_number = CREDIT_CARD.card_number
            )
            RETURNING card_id
            """,
            (card_id, email),
            one=True
        )

        if not result:
            return jsonify({
                "error": "Payment method not found or used by an existing booking"
            }), 409

        return jsonify({"message": "Payment method deleted"})

    except Exception as e:
        return error_response(e)

# Book flights
@app.route("/book", methods=["POST"])
def book_flight():
    data = request.get_json(silent=True) or {}

    email = data.get("customer_email")
    card_id = data.get("card_id")
    flights = data.get("flights")

    if not email or not card_id or not isinstance(flights, list) or not flights:
        return jsonify({"error": "Customer, card, and flights required"}), 400

    conn = None

    try:
        conn = get_connection()

        with conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT card_number
                    FROM CREDIT_CARD
                    WHERE card_id = %s AND customer_email = %s
                    """,
                    (card_id, email)
                )

                payment = cur.fetchone()

                if not payment:
                    return jsonify({"error": "Invalid payment method"}), 400

                card = payment["card_number"]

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