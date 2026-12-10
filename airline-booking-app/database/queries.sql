-- Customer registration
INSERT INTO CUSTOMER (email_address, name, home_airport)
VALUES ('example@email.com', 'John Smith', 'ORD');

-- Find customer
SELECT * FROM CUSTOMER
WHERE email_address = 'example@email.com';

-- Add address
INSERT INTO ADDRESS (street, city, state, country, zip_code, customer_email)
VALUES ('123 Main Street', 'Chicago', 'Illinois', 'USA', '60616', 'example@email.com');

-- View addresses
SELECT * FROM ADDRESS
WHERE customer_email = 'example@email.com';

-- Update address
UPDATE ADDRESS
SET street = '456 State Street', city = 'Chicago', zip_code = '60605'
WHERE address_id = 1 AND customer_email = 'example@email.com';

-- Delete address
DELETE FROM ADDRESS
WHERE address_id = 1 AND customer_email = 'example@email.com';

-- Add credit card
INSERT INTO CREDIT_CARD (card_number, cardholder_name, expiration_date, customer_email, billing_address_id)
VALUES ('4111111111111111', 'John Smith', '2028-12-31', 'example@email.com', 1);

-- View credit cards
SELECT * FROM CREDIT_CARD
WHERE customer_email = 'example@email.com';

-- Update credit card
UPDATE CREDIT_CARD
SET expiration_date = '2029-12-31'
WHERE card_number = '4111111111111111' AND customer_email = 'example@email.com';

-- Delete credit card
DELETE FROM CREDIT_CARD
WHERE card_number = '4111111111111111' AND customer_email = 'example@email.com';

-- Search direct flights
SELECT f.airline_code, a.name AS airline_name, f.flight_number,
f.flight_date, f.departure_airport, f.arrival_airport,
f.departure_time, f.arrival_time, f.price_economy, f.price_first,
f.arrival_time - f.departure_time AS flight_duration
FROM FLIGHT f
JOIN AIRLINE a ON f.airline_code = a.airline_code
WHERE f.departure_airport = 'ORD'
AND f.arrival_airport = 'LAX'
AND f.flight_date = '2026-12-15'
ORDER BY f.price_economy ASC;

-- Check available Economy seats
SELECT f.airline_code, f.flight_number, f.flight_date,
f.max_capacity_economy - COUNT(bd.booking_id) AS available_economy_seats
FROM FLIGHT f
LEFT JOIN BOOKING_DETAIL bd
ON f.airline_code = bd.airline_code
AND f.flight_number = bd.flight_number
AND f.flight_date = bd.flight_date
AND bd.seat_class = 'Economy'
WHERE f.airline_code = 'AA'
AND f.flight_number = '100'
AND f.flight_date = '2026-12-15'
GROUP BY f.airline_code, f.flight_number, f.flight_date, f.max_capacity_economy;

-- Search connecting flights
SELECT f1.airline_code AS first_airline,
f1.flight_number AS first_flight,
f1.departure_airport AS origin,
f1.arrival_airport AS connection_airport,
f2.airline_code AS second_airline,
f2.flight_number AS second_flight,
f2.arrival_airport AS destination,
f1.departure_time, f2.arrival_time,
f1.price_economy + f2.price_economy AS total_economy_price,
f1.price_first + f2.price_first AS total_first_price,
f2.arrival_time - f1.departure_time AS total_duration
FROM FLIGHT f1
JOIN FLIGHT f2 ON f1.arrival_airport = f2.departure_airport
WHERE f1.departure_airport = 'ORD'
AND f2.arrival_airport = 'LAX'
AND f1.flight_date = '2026-12-15'
AND f2.departure_time > f1.arrival_time
AND f1.departure_airport <> f1.arrival_airport
AND f1.departure_airport <> f2.arrival_airport
ORDER BY total_economy_price ASC;

-- Create booking
INSERT INTO BOOKING (customer_email, card_number)
VALUES ('example@email.com', '4111111111111111')
RETURNING booking_id;

-- Add flight to booking
INSERT INTO BOOKING_DETAIL
(booking_id, sequence_number, seat_class, airline_code, flight_number, flight_date)
VALUES (1, 1, 'Economy', 'AA', '100', '2026-12-15');

-- View customer bookings
SELECT b.booking_id, b.booking_date, b.customer_email,
bd.sequence_number, bd.seat_class,
f.airline_code, f.flight_number, f.flight_date,
f.departure_airport, f.arrival_airport,
f.departure_time, f.arrival_time
FROM BOOKING b
JOIN BOOKING_DETAIL bd ON b.booking_id = bd.booking_id
JOIN FLIGHT f ON bd.airline_code = f.airline_code
AND bd.flight_number = f.flight_number
AND bd.flight_date = f.flight_date
WHERE b.customer_email = 'example@email.com'
ORDER BY b.booking_id, bd.sequence_number;

-- Cancel booking
DELETE FROM BOOKING
WHERE booking_id = 1
AND customer_email = 'example@email.com';

-- Sort flights by price
SELECT * FROM FLIGHT
WHERE departure_airport = 'ORD'
AND arrival_airport = 'LAX'
AND flight_date = '2026-12-15'
ORDER BY price_economy ASC;

-- Sort flights by duration
SELECT *, arrival_time - departure_time AS duration
FROM FLIGHT
WHERE departure_airport = 'ORD'
AND arrival_airport = 'LAX'
AND flight_date = '2026-12-15'
ORDER BY duration ASC;