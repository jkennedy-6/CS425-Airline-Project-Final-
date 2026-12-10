const API_URL = window.location.origin;

let selectedFlights = [];
let outboundSelection = null;
let returnSelection = null;
let roundTripMode = false;
let searchSeatClass = "Economy";
let currentCustomer = "";
let customerCards = [];

const $ = (id) => document.getElementById(id);

async function apiRequest(endpoint, options = {}) {
    const response = await fetch(`${API_URL}${endpoint}`, {
        ...options,
        headers: {
            "Content-Type": "application/json",
            ...options.headers
        }
    });

    const data = await response.json();

    if (!response.ok) {
        throw new Error(data.error || "Request failed");
    }

    return data;
}

function showMessage(id, message, success = true) {
    const element = $(id);
    if (!element) return;

    element.textContent = message;
    element.style.color = success ? "green" : "red";
}

function createElement(tag, text = "", className = "") {
    const element = document.createElement(tag);
    element.textContent = text;
    if (className) element.className = className;
    return element;
}

function createButton(text, handler, className = "button secondary") {
    const button = createElement("button", text, className);
    button.type = "button";
    button.addEventListener("click", handler);
    return button;
}

function formatDate(value) {
    if (!value) return "";
    return new Date(value).toLocaleString();
}

function formatMoney(value) {
    return `$${Number(value).toFixed(2)}`;
}

function formatDuration(value) {
    if (!value) return "";

    if (typeof value === "string") {
        return value;
    }

    if (typeof value === "object") {
        const days = value.days || 0;
        const hours = value.hours || 0;
        const minutes = value.minutes || 0;
        return `${days * 24 + hours}h ${minutes}m`;
    }

    return String(value);
}

function getCustomerEmail() {
    return currentCustomer || $("account-email").value.trim();
}

function setCustomerEmail(email) {
    currentCustomer = email;
    $("account-email").value = email;
    $("bookings-email").value = email;
    $("booking-email").value = email;
}

function scrollToSection(id) {
    $(id).scrollIntoView({ behavior: "smooth" });
}

// Trip type
$("trip-type").addEventListener("change", () => {
    const roundTrip = $("trip-type").value === "round-trip";
    $("return-date-group").hidden = !roundTrip;
    $("return-date").required = roundTrip;
});

// Registration
$("registration-form").addEventListener("submit", async (event) => {
    event.preventDefault();

    const data = {
        name: $("register-name").value.trim(),
        email: $("register-email").value.trim(),
        home_airport: $("home-airport").value || null
    };

    try {
        await apiRequest("/register", {
            method: "POST",
            body: JSON.stringify(data)
        });

        setCustomerEmail(data.email);
        showMessage("registration-message", "Account created successfully.");
        $("registration-form").reset();
        await loadAccount();
    } catch (error) {
        showMessage("registration-message", error.message, false);
    }
});

// Load account
async function loadAccount() {
    const email = $("account-email").value.trim();

    if (!email) {
        alert("Enter your account email.");
        return;
    }

    try {
        const customer = await apiRequest(
            `/customer/${encodeURIComponent(email)}`
        );

        setCustomerEmail(email);

        const container = $("account-information");
        container.replaceChildren();

        container.append(
            createElement("p", `Name: ${customer.name}`),
            createElement("p", `Email: ${customer.email_address}`),
            createElement("p", `Home Airport: ${customer.home_airport || "None"}`)
        );

        await loadAddresses();
        await loadCards();
    } catch (error) {
        alert(error.message);
    }
}

$("load-account").addEventListener("click", loadAccount);

// Load addresses
async function loadAddresses() {
    const email = getCustomerEmail();
    if (!email) return;

    try {
        const addresses = await apiRequest(
            `/addresses/${encodeURIComponent(email)}`
        );

        const container = $("address-list");
        const select = $("billing-address");

        container.replaceChildren();
        select.replaceChildren(new Option("Select billing address", ""));

        if (!addresses.length) {
            container.append(createElement("p", "No addresses saved."));
        }

        addresses.forEach((address) => {
            const card = createElement("div", "", "result-card");

            const description = [
                address.street,
                address.city,
                address.state,
                address.zip_code,
                address.country
            ].filter(Boolean).join(", ");

            card.append(createElement("p", description));

            card.append(
                createButton("Edit", () => editAddress(address)),
                createButton("Delete", () => deleteAddress(address.address_id))
            );

            container.append(card);

            select.add(new Option(description, address.address_id));
        });
    } catch (error) {
        alert(error.message);
    }
}

// Add address
$("address-form").addEventListener("submit", async (event) => {
    event.preventDefault();

    const email = getCustomerEmail();

    if (!email) {
        alert("Load your account first.");
        return;
    }

    const data = {
        street: $("street").value.trim(),
        city: $("city").value.trim(),
        state: $("state").value.trim(),
        country: $("country").value.trim(),
        zip_code: $("zip-code").value.trim(),
        customer_email: email
    };

    try {
        await apiRequest("/address", {
            method: "POST",
            body: JSON.stringify(data)
        });

        $("address-form").reset();
        await loadAddresses();
        alert("Address added successfully.");
    } catch (error) {
        alert(error.message);
    }
});

// Edit address
async function editAddress(address) {
    const street = prompt("Street:", address.street);
    if (street === null) return;

    const city = prompt("City:", address.city);
    if (city === null) return;

    const state = prompt("State:", address.state || "");
    if (state === null) return;

    const country = prompt("Country:", address.country);
    if (country === null) return;

    const zip = prompt("ZIP Code:", address.zip_code || "");
    if (zip === null) return;

    if (!street.trim() || !city.trim() || !country.trim()) {
        alert("Street, city, and country are required.");
        return;
    }

    try {
        await apiRequest(`/address/${address.address_id}`, {
            method: "PUT",
            body: JSON.stringify({
                street,
                city,
                state,
                country,
                zip_code: zip,
                customer_email: getCustomerEmail()
            })
        });

        await loadAddresses();
        alert("Address updated.");
    } catch (error) {
        alert(error.message);
    }
}

// Delete address
async function deleteAddress(addressId) {
    if (!confirm("Delete this address?")) return;

    try {
        await apiRequest(
            `/address/${addressId}?email=${encodeURIComponent(getCustomerEmail())}`,
            { method: "DELETE" }
        );

        await loadAddresses();
        alert("Address deleted.");
    } catch (error) {
        alert(error.message);
    }
}

// Load payment methods
async function loadCards() {
    const email = getCustomerEmail();
    if (!email) return;

    try {
        customerCards = await apiRequest(
            `/cards/${encodeURIComponent(email)}`
        );

        const container = $("payment-list");
        container.replaceChildren();

        if (!customerCards.length) {
            container.append(
                createElement("p", "No payment methods saved.")
            );
        }

        customerCards.forEach((card) => {
            const item = createElement("div", "", "result-card");

            item.append(
                createElement("p", card.cardholder_name),
                createElement("p", `****${card.last_four}`),
                createElement("p", `Expires: ${card.expiration_date}`)
            );

            item.append(
                createButton("Edit", () => editCard(card)),
                createButton("Delete", () => deleteCard(card.card_id))
            );

            container.append(item);
        });

        updateBookingCards();

    } catch (error) {
        alert(error.message);
    }
}

// Edit payment method
async function editCard(card) {
    const name = prompt(
        "Cardholder Name:",
        card.cardholder_name
    );

    if (name === null) return;

    const expiration = prompt(
        "Expiration Date (YYYY-MM-DD):",
        card.expiration_date
    );

    if (expiration === null) return;

    const address = prompt(
        "Billing Address ID:",
        card.billing_address_id
    );

    if (address === null) return;

    if (!name.trim() || !expiration.trim() || !Number(address)) {
        alert("Invalid payment information.");
        return;
    }

    try {
        await apiRequest(`/card/${card.card_id}`, {
            method: "PUT",
            body: JSON.stringify({
                customer_email: getCustomerEmail(),
                cardholder_name: name.trim(),
                expiration_date: expiration,
                billing_address_id: Number(address)
            })
        });

        await loadCards();
        alert("Payment method updated.");

    } catch (error) {
        alert(error.message);
    }
}

// Delete payment method
async function deleteCard(cardId) {
    if (!confirm("Delete this payment method?")) return;

    try {
        await apiRequest(
            `/card/${cardId}?email=${encodeURIComponent(getCustomerEmail())}`,
            { method: "DELETE" }
        );

        await loadCards();
        alert("Payment method deleted.");

    } catch (error) {
        alert(error.message);
    }
}

// Add payment method
$("payment-form").addEventListener("submit", async (event) => {
    event.preventDefault();

    const email = getCustomerEmail();

    if (!email) {
        alert("Load your account first.");
        return;
    }

    const data = {
        card_number: $("card-number").value.trim(),
        cardholder_name: $("cardholder-name").value.trim(),
        expiration_date: $("expiration-date").value,
        customer_email: email,
        billing_address_id: Number($("billing-address").value)
    };

    if (!data.billing_address_id) {
        alert("Select a billing address.");
        return;
    }

    try {
        await apiRequest("/card", {
            method: "POST",
            body: JSON.stringify(data)
        });

        $("payment-form").reset();
        await loadCards();
        alert("Payment method added.");
    } catch (error) {
        alert(error.message);
    }
});

// Booking payment options
function updateBookingCards() {
    const select = $("booking-card");

    select.replaceChildren(
        new Option("Select payment method", "")
    );

    customerCards.forEach((card) => {
        select.add(
            new Option(
                `${card.cardholder_name} (****${card.last_four})`,
                card.card_id
            )
        );
    });
}

// Search flights
$("flight-search-form").addEventListener("submit", async (event) => {
    event.preventDefault();

    const origin = $("origin").value;
    const destination = $("destination").value;
    const departureDate = $("departure-date").value;
    const returnDate = $("return-date").value;

    roundTripMode = $("trip-type").value === "round-trip";
    searchSeatClass = $("seat-class").value;

    outboundSelection = null;
    returnSelection = null;
    selectedFlights = [];

    $("booking-confirmation").hidden = true;

    if (origin === destination) {
        alert("Departure and destination must be different.");
        return;
    }

    if (roundTripMode && returnDate < departureDate) {
        alert("Return date must be on or after departure date.");
        return;
    }

    const container = $("flight-results");
    container.replaceChildren(
        createElement("p", "Searching available connections...")
    );

    function buildParams(from, to, date) {
        const params = new URLSearchParams({
            origin: from,
            destination: to,
            date: date,
            seat_class: searchSeatClass,
            max_connections: $("max-connections").value,
            sort: $("sort").value
        });

        if ($("max-price").value) {
            params.set("max_price", $("max-price").value);
        }

        if ($("max-duration").value) {
            params.set("max_duration", $("max-duration").value);
        }

        return params;
    }

    try {
        const outbound = await apiRequest(
            `/flights?${buildParams(origin, destination, departureDate)}`
        );

        container.replaceChildren();

        container.append(
            createElement("h3", "Outbound Flights")
        );

        displayItineraries(outbound, "outbound");

        if (roundTripMode) {
            const returning = await apiRequest(
                `/flights?${buildParams(destination, origin, returnDate)}`
            );

            container.append(
                createElement("h3", "Return Flights")
            );

            displayItineraries(returning, "return");
        }

        scrollToSection("results");

    } catch (error) {
        container.replaceChildren(
            createElement("p", error.message)
        );
    }
});

// Display itineraries
function displayItineraries(itineraries, direction) {
    const container = $("flight-results");

    if (!itineraries.length) {
        container.append(
            createElement("p", "No matching flights found.")
        );
        return;
    }

    itineraries.forEach((itinerary) => {
        const card = createElement("div", "", "result-card");

        card.append(
            createElement(
                "h3",
                `${itinerary.origin} → ${itinerary.destination}`
            )
        );

        card.append(
            createElement(
                "p",
                itinerary.connections === 0
                    ? "Direct Flight"
                    : `${itinerary.connections} Connection(s)`
            )
        );

        card.append(
            createElement(
                "p",
                `Departure: ${formatDate(itinerary.departure_time)}`
            ),
            createElement(
                "p",
                `Arrival: ${formatDate(itinerary.arrival_time)}`
            ),
            createElement(
                "p",
                `Total Duration: ${itinerary.duration_hours.toFixed(2)} hours`
            ),
            createElement(
                "p",
                `Total Price: ${formatMoney(itinerary.total_price)}`
            ),
            createElement(
                "p",
                `Class: ${itinerary.seat_class}`
            )
        );

        itinerary.flights.forEach((flight, index) => {
            const leg = createElement("div", "", "flight-leg");

            leg.append(
                createElement(
                    "p",
                    `Flight ${index + 1}: ${flight.airline_code} ${flight.flight_number}`
                ),
                createElement(
                    "p",
                    `${flight.departure_airport} → ${flight.arrival_airport}`
                ),
                createElement(
                    "p",
                    `${formatDate(flight.departure_time)} → ${formatDate(flight.arrival_time)}`
                ),
                createElement(
                    "p",
                    `Price: ${formatMoney(flight.price)}`
                )
            );

            card.append(leg);
        });

        card.append(
            createButton(
                direction === "outbound"
                    ? "Select Outbound"
                    : "Select Return",
                () => selectItinerary(itinerary, direction),
                "button primary"
            )
        );

        container.append(card);
    });
}

// Select itinerary
function selectItinerary(itinerary, direction) {
    if (direction === "outbound") {
        outboundSelection = itinerary;
    } else {
        returnSelection = itinerary;
    }

    if (roundTripMode) {
        if (!outboundSelection || !returnSelection) {
            alert(
                direction === "outbound"
                    ? "Outbound selected. Now select a return flight."
                    : "Return selected. Now select an outbound flight."
            );
            return;
        }

        if (
            new Date(returnSelection.departure_time) <=
            new Date(outboundSelection.arrival_time)
        ) {
            alert("Your return flight must depart after your outbound trip arrives.");
            return;
        }
    }

    selectedFlights = [];

    const itineraries = roundTripMode
        ? [outboundSelection, returnSelection]
        : [outboundSelection];

    itineraries.forEach((trip) => {
        trip.flights.forEach((flight) => {
            selectedFlights.push({
                airline_code: flight.airline_code,
                flight_number: flight.flight_number,
                flight_date: flight.flight_date,
                seat_class: trip.seat_class
            });
        });
    });

    const container = $("selected-flight-details");
    container.replaceChildren();

    let totalPrice = 0;

    itineraries.forEach((trip, index) => {
        totalPrice += trip.total_price;

        container.append(
            createElement(
                "h3",
                roundTripMode
                    ? (index === 0 ? "Outbound Trip" : "Return Trip")
                    : "Selected Trip"
            ),
            createElement(
                "p",
                `${trip.origin} → ${trip.destination}`
            ),
            createElement(
                "p",
                `${trip.flights.length} Flight(s)`
            ),
            createElement(
                "p",
                `Price: ${formatMoney(trip.total_price)}`
            )
        );

        trip.flights.forEach((flight) => {
            container.append(
                createElement(
                    "p",
                    `${flight.airline_code} ${flight.flight_number}: ${flight.departure_airport} → ${flight.arrival_airport}`
                )
            );
        });
    });

    container.append(
        createElement(
            "h3",
            `Total Booking Price: ${formatMoney(totalPrice)}`
        )
    );

    $("booking-confirmation").hidden = false;
    $("booking-email").value = getCustomerEmail();

    scrollToSection("booking-confirmation");
}

// Confirm booking
$("booking-form").addEventListener("submit", async (event) => {
    event.preventDefault();

    const email = $("booking-email").value.trim();
    const cardId = Number($("booking-card").value);

    if (!selectedFlights.length) {
        showMessage("booking-message", "Select a flight first.", false);
        return;
    }

    if (!cardId) {
        showMessage("booking-message", "Select a payment method.", false);
        return;
    }

    try {
        const result = await apiRequest("/book", {
            method: "POST",
            body: JSON.stringify({
                customer_email: email,
                card_id: cardId,
                flights: selectedFlights
            })
        });

        showMessage(
            "booking-message",
            `Booking confirmed! Booking ID: ${result.booking_id}`
        );

        selectedFlights = [];
        setCustomerEmail(email);
        await loadBookings();
    } catch (error) {
        showMessage("booking-message", error.message, false);
    }
});

// Cancel flight selection
$("cancel-selection").addEventListener("click", () => {
    selectedFlights = [];
    $("booking-confirmation").hidden = true;
    showMessage("booking-message", "");
});

// Load bookings
async function loadBookings() {
    const email = $("bookings-email").value.trim() || getCustomerEmail();

    if (!email) {
        alert("Enter your account email.");
        return;
    }

    try {
        const bookings = await apiRequest(
            `/bookings/${encodeURIComponent(email)}`
        );

        const container = $("bookings-list");
        container.replaceChildren();

        if (!bookings.length) {
            container.append(createElement("p", "No bookings found."));
            return;
        }

        const grouped = {};

        bookings.forEach((booking) => {
            if (!grouped[booking.booking_id]) {
                grouped[booking.booking_id] = [];
            }

            grouped[booking.booking_id].push(booking);
        });

        Object.entries(grouped).forEach(([bookingId, flights]) => {
            const card = createElement("div", "", "result-card");

            card.append(
                createElement("h3", `Booking #${bookingId}`)
            );

            flights.forEach((flight) => {
                card.append(
                    createElement(
                        "p",
                        `${flight.departure_airport} → ${flight.arrival_airport}`
                    ),
                    createElement(
                        "p",
                        `${flight.airline_code} ${flight.flight_number} | ${flight.seat_class}`
                    ),
                    createElement(
                        "p",
                        `Departure: ${formatDate(flight.departure_time)}`
                    )
                );
            });

            card.append(
                createButton("Cancel Booking", () => {
                    cancelBooking(bookingId, email);
                })
            );

            container.append(card);
        });
    } catch (error) {
        alert(error.message);
    }
}

$("load-bookings").addEventListener("click", loadBookings);

// Cancel booking
async function cancelBooking(bookingId, email) {
    if (!confirm(`Cancel booking #${bookingId}?`)) return;

    try {
        await apiRequest(
            `/booking/${bookingId}?email=${encodeURIComponent(email)}`,
            { method: "DELETE" }
        );

        await loadBookings();
        alert("Booking canceled.");
    } catch (error) {
        alert(error.message);
    }
}

// Default search date
$("departure-date").value = "2026-12-15";