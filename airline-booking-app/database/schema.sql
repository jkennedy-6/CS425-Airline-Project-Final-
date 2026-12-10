-- AIRPORT
CREATE TABLE AIRPORT (
    iata_code CHAR(3) PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    country VARCHAR(100) NOT NULL,
    state VARCHAR(100),
    CONSTRAINT chk_airport_code
        CHECK (iata_code ~ '^[A-Z]{3}$')
);

-- AIRLINE
CREATE TABLE AIRLINE (
    airline_code CHAR(2) PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    country VARCHAR(100) NOT NULL,
    CONSTRAINT chk_airline_code
        CHECK (airline_code ~ '^[A-Z0-9]{2}$')
);

-- CUSTOMER
CREATE TABLE CUSTOMER (
    email_address VARCHAR(320) PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    home_airport CHAR(3),
    FOREIGN KEY (home_airport)
        REFERENCES AIRPORT(iata_code)
);

-- ADDRESS
CREATE TABLE ADDRESS (
    address_id INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    street VARCHAR(150) NOT NULL,
    city VARCHAR(100) NOT NULL,
    state VARCHAR(100),
    country VARCHAR(100) NOT NULL,
    zip_code VARCHAR(20),
    customer_email VARCHAR(320) NOT NULL,

    FOREIGN KEY (customer_email)
        REFERENCES CUSTOMER(email_address),

    UNIQUE (address_id, customer_email)
);

-- CREDIT CARD
CREATE TABLE CREDIT_CARD (
    card_number VARCHAR(25) PRIMARY KEY,
    card_id INT GENERATED ALWAYS AS IDENTITY UNIQUE,
    cardholder_name VARCHAR(100) NOT NULL,
    expiration_date DATE NOT NULL,
    customer_email VARCHAR(320) NOT NULL,
    billing_address_id INT NOT NULL,

    FOREIGN KEY (customer_email)
        REFERENCES CUSTOMER(email_address),

    FOREIGN KEY (billing_address_id, customer_email)
        REFERENCES ADDRESS(address_id, customer_email),

    UNIQUE (card_number, customer_email)
);

-- FLIGHT
CREATE TABLE FLIGHT (
    airline_code CHAR(2) NOT NULL,
    flight_number VARCHAR(20) NOT NULL,
    flight_date DATE NOT NULL,
    departure_time TIMESTAMP NOT NULL,
    arrival_time TIMESTAMP NOT NULL,

    max_capacity_first INT NOT NULL,
    max_capacity_economy INT NOT NULL,

    price_first DECIMAL(10,2) NOT NULL,
    price_economy DECIMAL(10,2) NOT NULL,

    departure_airport CHAR(3) NOT NULL,
    arrival_airport CHAR(3) NOT NULL,

    PRIMARY KEY (
        airline_code,
        flight_number,
        flight_date
    ),

    FOREIGN KEY (airline_code)
        REFERENCES AIRLINE(airline_code),

    FOREIGN KEY (departure_airport)
        REFERENCES AIRPORT(iata_code),

    FOREIGN KEY (arrival_airport)
        REFERENCES AIRPORT(iata_code),

    CONSTRAINT chk_flight_capacity
        CHECK (
            max_capacity_first >= 0
            AND max_capacity_economy >= 0
        ),

    CONSTRAINT chk_flight_prices
        CHECK (
            price_economy >= 0
            AND price_first > price_economy
        ),

    CONSTRAINT chk_flight_times
        CHECK (arrival_time > departure_time),

    CONSTRAINT chk_flight_airports
        CHECK (departure_airport <> arrival_airport),

    CONSTRAINT chk_flight_date
        CHECK (departure_time::DATE = flight_date)
);

-- BOOKING
CREATE TABLE BOOKING (
    booking_id INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    booking_date DATE NOT NULL DEFAULT CURRENT_DATE,
    customer_email VARCHAR(320) NOT NULL,
    card_number VARCHAR(25) NOT NULL,

    FOREIGN KEY (customer_email)
        REFERENCES CUSTOMER(email_address),

    FOREIGN KEY (card_number, customer_email)
        REFERENCES CREDIT_CARD(card_number, customer_email)
);

-- BOOKING DETAIL
CREATE TABLE BOOKING_DETAIL (
    booking_id INT NOT NULL,
    sequence_number INT NOT NULL,
    seat_class VARCHAR(20) NOT NULL,

    airline_code CHAR(2) NOT NULL,
    flight_number VARCHAR(20) NOT NULL,
    flight_date DATE NOT NULL,

    PRIMARY KEY (
        booking_id,
        sequence_number
    ),

    FOREIGN KEY (booking_id)
        REFERENCES BOOKING(booking_id)
        ON DELETE CASCADE,

    FOREIGN KEY (
        airline_code,
        flight_number,
        flight_date
    )
        REFERENCES FLIGHT(
            airline_code,
            flight_number,
            flight_date
        ),

    CONSTRAINT chk_seat_class
        CHECK (seat_class IN ('Economy', 'First')),

    CONSTRAINT chk_sequence_number
        CHECK (sequence_number > 0),

    CONSTRAINT uq_booking_flight
        UNIQUE (
            booking_id,
            airline_code,
            flight_number,
            flight_date
        )
);

-- INDEXES

CREATE INDEX idx_address_customer
ON ADDRESS(customer_email);

CREATE INDEX idx_creditcard_customer
ON CREDIT_CARD(customer_email);

CREATE INDEX idx_booking_customer
ON BOOKING(customer_email);

CREATE INDEX idx_bookingdetail_flight
ON BOOKING_DETAIL(
    airline_code,
    flight_number,
    flight_date
);

CREATE INDEX idx_flight_date
ON FLIGHT(flight_date);

CREATE INDEX idx_flight_departure
ON FLIGHT(
    departure_airport,
    flight_date
);

CREATE INDEX idx_flight_arrival
ON FLIGHT(arrival_airport);

CREATE INDEX idx_flight_route
ON FLIGHT(
    departure_airport,
    arrival_airport,
    flight_date
);