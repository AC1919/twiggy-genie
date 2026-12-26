
import { useEffect, useState } from "react";
import {
  UtensilsCrossed,
  ShoppingBag,
  Search,
  MessageCircle,
  MapPin,
  Sparkles,
  ArrowRight,
  Star,
  Clock,
  ChevronDown,
  X,
  Plus,
  Minus,
  Trash2,
  User,
  LogOut,
  Lock,
  Mail,
} from "lucide-react";
import "./App.css";

const API_URL = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";

// Twiggy Genie is an India-focused food-ordering demo. Use Hyderabad as the
// default delivery reference point instead of the developer/tester's device address.
const INDIA_DEMO_LOCATION = {
  lat: 17.385,
  lng: 78.4867,
  source: "india-demo-default",
};

const isLocationInIndia = (lat, lng) =>
  Number.isFinite(lat) &&
  Number.isFinite(lng) &&
  lat >= 6.5 && lat <= 37.5 &&
  lng >= 68.0 && lng <= 98.0;

function App() {
  const [token, setToken] = useState(
    () => localStorage.getItem("twiggy_token") || ""
  );

  const [authMode, setAuthMode] = useState("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [address, setAddress] = useState("");
  const [allergens, setAllergens] = useState("");

  const [city, setCity] = useState("Hyderabad");
  const [budget, setBudget] = useState(500);
  const [diet, setDiet] = useState("veg");
  const [deliveryCoords, setDeliveryCoords] = useState(INDIA_DEMO_LOCATION);
  const [locationLoading, setLocationLoading] = useState(false);
  const [locationStatus, setLocationStatus] = useState("");
  const [cuisineFilter, setCuisineFilter] = useState("");
  const [maxDishPrice, setMaxDishPrice] = useState(500);
  const [minRestaurantRating, setMinRestaurantRating] = useState("");
  const [maxEta, setMaxEta] = useState("");
  const [dietSaving, setDietSaving] = useState(false);

  const [loggedIn, setLoggedIn] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [userProfile, setUserProfile] = useState(null);
  const [chatMessages, setChatMessages] = useState([
  {
    role: "assistant",
    content:
      "Hey! I'm your Twiggy Genie. Tell me what you're craving, your budget, or any food preferences. I can find restaurants and add dishes directly to your cart! 🍕",
  },
]);

const [chatInput, setChatInput] = useState("");
const [chatLoading, setChatLoading] = useState(false);
const [conversationId, setConversationId] = useState(null);
const [chatError, setChatError] = useState("");
  const [restaurants, setRestaurants] = useState([]);
  const [restaurantLoading, setRestaurantLoading] = useState(false);
  const [restaurantError, setRestaurantError] = useState("");

  const [selectedRestaurant, setSelectedRestaurant] = useState(null);
  const [menu, setMenu] = useState([]);
  const [menuLoading, setMenuLoading] = useState(false);
  const [menuError, setMenuError] = useState("");

  const [cart, setCart] = useState(null);
  const [cartOpen, setCartOpen] = useState(false);
  const [cartLoading, setCartLoading] = useState(false);
  const [cartError, setCartError] = useState("");
  const [cartMessage, setCartMessage] = useState("");

  const [orderPreview, setOrderPreview] = useState(null);
  const [orderLoading, setOrderLoading] = useState(false);
  const [orderError, setOrderError] = useState("");
  const [orderSuccess, setOrderSuccess] = useState(null);
  const [confirmHighValue, setConfirmHighValue] = useState(false);

  const [orders, setOrders] = useState([]);
  const [ordersOpen, setOrdersOpen] = useState(false);
  const [ordersLoading, setOrdersLoading] = useState(false);
  const [trackingOrder, setTrackingOrder] = useState(null);

  const authHeaders = (authToken = token) => ({
    Authorization: `Bearer ${authToken}`,
    "Content-Type": "application/json",
  });

  const readResponse = async (response) => {
    const data = await response.json();

    if (!response.ok) {
      throw new Error(
        typeof data.detail === "string"
          ? data.detail
          : "Something went wrong. Please try again."
      );
    }

    return data;
  };

  const fetchCart = async (authToken = token) => {
    setCartLoading(true);
    setCartError("");

    try {
      const response = await fetch(`${API_URL}/api/cart`, {
        headers: authHeaders(authToken),
      });

      const data = await readResponse(response);
      setCart(data);
    } catch (err) {
      setCartError(err.message || "Unable to load cart.");
    } finally {
      setCartLoading(false);
    }
  };

  const fetchRestaurants = async (
    selectedCity = city,
    authToken = token,
    maxPrice = maxDishPrice,
    coordinates = deliveryCoords
  ) => {
    setRestaurantLoading(true);
    setRestaurantError("");
    setRestaurants([]);
    setSelectedRestaurant(null);

    try {
      const params = new URLSearchParams({
        city: selectedCity,
        max_dish_price: String(maxPrice),
      });

      if (cuisineFilter.trim()) params.set("cuisine", cuisineFilter.trim());
      if (minRestaurantRating) {
        params.set("min_restaurant_rating", minRestaurantRating);
      }
      if (maxEta && coordinates) params.set("max_eta", maxEta);
      if (coordinates?.lat != null && coordinates?.lng != null) {
        params.set("delivery_lat", String(coordinates.lat));
        params.set("delivery_lng", String(coordinates.lng));
      }

      const response = await fetch(
        `${API_URL}/api/restaurants?${params.toString()}`,
        { headers: authHeaders(authToken) }
      );

      const data = await readResponse(response);
      setRestaurants(data.restaurants || []);
    } catch (err) {
      setRestaurantError(err.message || "Unable to load restaurants.");
    } finally {
      setRestaurantLoading(false);
    }
  };

  const handleUseCurrentLocation = () => {
    if (!navigator.geolocation) {
      setLocationStatus("Location is not supported by this browser.");
      return;
    }

    setLocationLoading(true);
    setLocationStatus("Waiting for location permission...");
    navigator.geolocation.getCurrentPosition(
      (position) => {
        const latitude = position.coords.latitude;
        const longitude = position.coords.longitude;

        // This demo only serves Indian restaurants. Never use a UK or other
        // overseas device location to calculate delivery distance or ETA.
        if (!isLocationInIndia(latitude, longitude)) {
          setDeliveryCoords(INDIA_DEMO_LOCATION);
          setLocationStatus(
            "Your device is outside India. Using Hyderabad, India for this demo's delivery estimates."
          );
          setLocationLoading(false);
          fetchRestaurants(city, token, maxDishPrice, INDIA_DEMO_LOCATION);
          return;
        }

        const coordinates = {
          lat: latitude,
          lng: longitude,
          source: "device-location-india",
        };
        setDeliveryCoords(coordinates);
        setLocationStatus("Using your current location in India for delivery estimates.");
        setLocationLoading(false);
        fetchRestaurants(city, token, maxDishPrice, coordinates);
      },
      (geoError) => {
        const message = geoError.code === 1
          ? "Location permission was denied. Your saved delivery address is still available."
          : "Could not determine your location. Your saved delivery address is still available.";
        setLocationStatus(message);
        setLocationLoading(false);
      },
      { enableHighAccuracy: false, timeout: 12000, maximumAge: 300000 }
    );
  };

  const handleDietFilterChange = async (nextDiet) => {
    const previousDiet = diet;
    setDiet(nextDiet);
    setDietSaving(true);
    setRestaurantError("");
    try {
      const response = await fetch(`${API_URL}/api/me`, {
        method: "PATCH",
        headers: authHeaders(),
        body: JSON.stringify({
          address: userProfile?.address || address || "",
          diet: nextDiet,
          allergens: userProfile?.allergens || [],
          city: userProfile?.city || city,
          budget: userProfile?.budget || budget,
        }),
      });
      const updatedProfile = await readResponse(response);
      setUserProfile(updatedProfile);
      await fetchRestaurants(city, token, maxDishPrice, deliveryCoords);
    } catch (err) {
      setDiet(previousDiet);
      setRestaurantError(err.message || "Could not update dietary preference.");
    } finally {
      setDietSaving(false);
    }
  };


  const handleContinue = async () => {
    if (!token) return;

    setLoading(true);
    setError("");

    try {
      const response = await fetch(`${API_URL}/api/me`, {
        headers: authHeaders(token),
      });

      const data = await readResponse(response);

      setUserProfile(data);
      setLoggedIn(true);
      setCity(data.city);
      setBudget(data.budget);
      setDiet(data.diet);
      setAddress(data.address || "");
      setEmail(data.email || "");
      setMaxDishPrice(data.budget);

      // Keep the demo anchored in India, regardless of the tester's saved
      // account address (which may be outside India).
      const coordinates = INDIA_DEMO_LOCATION;
      setDeliveryCoords(coordinates);
      setLocationStatus(
        "Using Hyderabad, India as the demo delivery location."
      );

      await Promise.all([
        fetchRestaurants(data.city, token, data.budget, coordinates),
        fetchCart(token),
      ]);
    } catch (err) {
      localStorage.removeItem("twiggy_token");
      setToken("");
      setLoggedIn(false);
      setUserProfile(null);
      setError("Your session has expired. Please log in again.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (token) {
      handleContinue();
    }
    // Restore the existing session once when the application loads.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleAuth = async (event) => {
    event.preventDefault();

    setLoading(true);
    setError("");
    setRestaurantError("");

    try {
      const isSignup = authMode === "signup";

      const endpoint = isSignup
        ? "/api/auth/signup"
        : "/api/auth/login";

      const payload = {
        email: email.trim(),
        password,
      };

      if (isSignup) {
        payload.address = address.trim();
        payload.diet = diet;
        payload.allergens = allergens
          .split(",")
          .map((item) => item.trim())
          .filter(Boolean);
        payload.city = city.trim();
        payload.budget = Number(budget);
      }

      const response = await fetch(`${API_URL}${endpoint}`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify(payload),
      });

      const authData = await readResponse(response);
      const newToken = authData.access_token;

      localStorage.setItem("twiggy_token", newToken);
      setToken(newToken);

      const profileResponse = await fetch(`${API_URL}/api/me`, {
        headers: authHeaders(newToken),
      });

      const profile = await readResponse(profileResponse);

      setUserProfile(profile);
      setLoggedIn(true);
      setCity(profile.city);
      setBudget(profile.budget);
      setDiet(profile.diet);
      setAddress(profile.address || "");
      setEmail(profile.email || "");
      setPassword("");
      setAllergens((profile.allergens || []).join(", "));
      setMaxDishPrice(profile.budget);

      // Do not geocode the account address: Twiggy Genie is an India-focused
      // demo and must not use an overseas login address for delivery ETAs.
      const coordinates = INDIA_DEMO_LOCATION;
      setDeliveryCoords(coordinates);
      setLocationStatus(
        "Using Hyderabad, India as the demo delivery location."
      );

      await Promise.all([
        fetchRestaurants(profile.city, newToken, profile.budget, coordinates),
        fetchCart(newToken),
      ]);
    } catch (err) {
      setError(err.message || "Unable to authenticate. Please try again.");
    } finally {
      setLoading(false);
    }
  };

  const handleLogout = async () => {
    try {
      if (token) {
        await fetch(`${API_URL}/api/auth/logout`, {
          method: "POST",
          headers: authHeaders(token),
        });
      }
    } catch (err) {
      console.error("Logout request failed:", err);
    } finally {
      localStorage.removeItem("twiggy_token");
      setToken("");
      setLoggedIn(false);
      setUserProfile(null);
      setDeliveryCoords(INDIA_DEMO_LOCATION);
      setLocationStatus("");
      setRestaurants([]);
      setCart(null);
      setOrders([]);
      setSelectedRestaurant(null);
      setMenu([]);
      setCartOpen(false);
      setOrdersOpen(false);
      setTrackingOrder(null);
      setOrderPreview(null);
      setOrderSuccess(null);
      setError("");
      setPassword("");
      setAuthMode("login");
      setChatMessages([
  {
    role: "assistant",
    content: "Hey! I'm your Twiggy Genie. What would you like to eat today? 🍕",
  },
]);
setChatInput("");
setConversationId(null);
setChatError("");
    }
  };

  const handleViewMenu = async (restaurant) => {
    setSelectedRestaurant(restaurant);
    setMenu([]);
    setMenuError("");
    setMenuLoading(true);

    try {
      const response = await fetch(
        `${API_URL}/api/restaurants/${encodeURIComponent(
          restaurant.id
        )}/menu?max_price=${budget}`,
        {
          headers: authHeaders(),
        }
      );

      const data = await readResponse(response);
      setSelectedRestaurant((current) => ({
        ...current,
        is_open: data.is_open,
      }));
      setMenu(data.dishes || []);
    } catch (err) {
      setMenuError(err.message || "Unable to load this menu.");
    } finally {
      setMenuLoading(false);
    }
  };

  const handleAddToCart = async (dish) => {
    if (selectedRestaurant?.is_open === false) {
      setCartError("This restaurant is currently closed and cannot accept orders.");
      return;
    }
    setOrderPreview(null);
    setOrderError("");
    setCartError("");
    setCartMessage("");

    try {
      const response = await fetch(`${API_URL}/api/cart/items`, {
        method: "POST",
        headers: authHeaders(),
        body: JSON.stringify({
          dish_id: dish.id,
          quantity: 1,
        }),
      });

      const data = await readResponse(response);

      setCart(data);
      setCartMessage(`${dish.name} added to your cart!`);
    } catch (err) {
      setCartError(err.message || "Unable to add dish to cart.");
      setCartOpen(true);
    }
  };

const handleSendMessage = async (event) => {
  event.preventDefault();

  const message = chatInput.trim();

  if (!message || chatLoading || !token) return;

  setChatInput("");
  setChatError("");
  setChatLoading(true);

  setChatMessages((previous) => [
    ...previous,
    { role: "user", content: message },
  ]);

  try {
    const response = await fetch(`${API_URL}/api/chat`, {
      method: "POST",
      headers: authHeaders(),
      body: JSON.stringify({
        message,
        conversation_id: conversationId,
      }),
    });

    const data = await readResponse(response);

    setConversationId(data.conversation_id);

    setChatMessages((previous) => [
      ...previous,
      {
        role: "assistant",
        content: data.reply || "I'm sorry, I couldn't generate a response.",
      },
    ]);

    // The AI may have added dishes through MCP.
    // Refresh the customer's cart.
    await fetchCart();

  } catch (err) {
    setChatError(
      err.message || "Unable to contact your Genie. Please try again."
    );

    setChatMessages((previous) => [
      ...previous,
      {
        role: "assistant",
        content:
          "Sorry, I encountered a problem. Please try sending your message again.",
      },
    ]);
  } finally {
    setChatLoading(false);
  }
};

  const handleUpdateQuantity = async (item, quantity) => {
    setOrderPreview(null);
    setOrderError("");

    if (quantity < 1) {
      return handleRemoveItem(item.cart_item_id);
    }

    setCartError("");
    setCartMessage("");

    try {
      const response = await fetch(
        `${API_URL}/api/cart/items/${item.cart_item_id}`,
        {
          method: "PATCH",
          headers: authHeaders(),
          body: JSON.stringify({ quantity }),
        }
      );

      const data = await readResponse(response);
      setCart(data);
    } catch (err) {
      setCartError(err.message || "Unable to update quantity.");
    }
  };

  const handleRemoveItem = async (cartItemId) => {
    setOrderPreview(null);
    setOrderError("");
    setCartError("");
    setCartMessage("");

    try {
      const response = await fetch(
        `${API_URL}/api/cart/items/${cartItemId}`,
        {
          method: "DELETE",
          headers: authHeaders(),
        }
      );

      const data = await readResponse(response);
      setCart(data);
    } catch (err) {
      setCartError(err.message || "Unable to remove item.");
    }
  };

  const handleClearCart = async () => {
    setOrderPreview(null);
    setOrderError("");
    setCartError("");
    setCartMessage("");

    try {
      const response = await fetch(`${API_URL}/api/cart`, {
        method: "DELETE",
        headers: authHeaders(),
      });

      const data = await readResponse(response);
      setCart(data);
    } catch (err) {
      setCartError(err.message || "Unable to clear cart.");
    }
  };

  // Reuse the same prep-time + distance-based ETA shown on restaurant cards.
  // The order API currently returns lifecycle/payment details, so preserve this
  // estimate on the frontend when creating and refreshing an order.
  const getEstimatedDeliveryMinutes = (restaurantName) => {
    const target = String(restaurantName || "").trim().toLowerCase();
    if (!target) return selectedRestaurant?.delivery_eta_minutes ?? null;

    const match = restaurants.find(
      (restaurant) =>
        String(restaurant.name || "").trim().toLowerCase() === target
    );

    return (
      match?.delivery_eta_minutes ??
      (selectedRestaurant &&
      String(selectedRestaurant.name || "").trim().toLowerCase() === target
        ? selectedRestaurant.delivery_eta_minutes
        : null)
    );
  };

  const withOrderEta = (order, fallbackEta = null) => ({
    ...order,
    estimated_delivery_minutes:
      order?.estimated_delivery_minutes ??
      order?.delivery_eta_minutes ??
      fallbackEta ??
      getEstimatedDeliveryMinutes(order?.restaurant_name || order?.restaurant),
  });

  const handlePreviewOrder = async () => {
    setOrderLoading(true);
    setOrderError("");
    setOrderSuccess(null);
    setConfirmHighValue(false);

    try {
      const response = await fetch(`${API_URL}/api/orders/preview`, {
        method: "POST",
        headers: authHeaders(),
      });

      const data = await readResponse(response);
      setOrderPreview(
        withOrderEta(data, getEstimatedDeliveryMinutes(data.restaurant))
      );
    } catch (err) {
      setOrderPreview(null);
      setOrderError(err.message || "Unable to preview your order.");
    } finally {
      setOrderLoading(false);
    }
  };

  const handlePlaceOrder = async () => {
    if (!orderPreview?.confirmation_id) {
      setOrderError("Please preview your order again before confirming.");
      return;
    }

    if (
      orderPreview.high_value_confirmation_required &&
      !confirmHighValue
    ) {
      setOrderError(
        "Please confirm that you want to place this order above ₹2,000."
      );
      return;
    }

    setOrderLoading(true);
    setOrderError("");

    try {
      const response = await fetch(`${API_URL}/api/orders/place`, {
        method: "POST",
        headers: authHeaders(),
        body: JSON.stringify({
          confirmation_id: orderPreview.confirmation_id,
          confirm_high_value: confirmHighValue,
        }),
      });

      const data = await readResponse(response);
      const orderWithEta = withOrderEta(
        data,
        orderPreview.estimated_delivery_minutes ??
          getEstimatedDeliveryMinutes(orderPreview.restaurant)
      );
      setOrderSuccess(orderWithEta);
      setOrderPreview(null);
      setConfirmHighValue(false);
      setTrackingOrder(orderWithEta);
      await fetchCart();
    } catch (err) {
      setOrderError(err.message || "Unable to place your order.");
    } finally {
      setOrderLoading(false);
    }
  };

  const handleFetchOrders = async () => {
    setOrdersLoading(true);
    setOrderError("");
    setOrdersOpen(true);

    try {
      const response = await fetch(`${API_URL}/api/orders`, {
        headers: authHeaders(),
      });

      const data = await readResponse(response);
      setOrders(data.orders || []);
    } catch (err) {
      setOrderError(err.message || "Unable to load your order history.");
    } finally {
      setOrdersLoading(false);
    }
  };

  const handleTrackOrder = async (orderId) => {
    setOrderLoading(true);
    setOrderError("");

    try {
      const response = await fetch(
        `${API_URL}/api/orders/${encodeURIComponent(orderId)}`,
        { headers: authHeaders() }
      );

      const data = await readResponse(response);
      setTrackingOrder(withOrderEta(data));
    } catch (err) {
      setOrderError(err.message || "Unable to track this order.");
    } finally {
      setOrderLoading(false);
    }
  };

  const handleSimulateNextStatus = async (orderId) => {
    setOrderLoading(true);
    setOrderError("");
    try {
      const response = await fetch(
        `${API_URL}/api/orders/${encodeURIComponent(orderId)}/simulate-next-status`,
        { method: "POST", headers: authHeaders() }
      );
      const data = await readResponse(response);
      const orderWithEta = withOrderEta(
        data,
        trackingOrder?.estimated_delivery_minutes
      );
      setTrackingOrder(orderWithEta);
      setOrderSuccess(orderWithEta);
      setOrders((previous) => previous.map((order) =>
        order.order_id === data.order_id ? { ...order, ...orderWithEta } : order
      ));
    } catch (err) {
      setOrderError(err.message || "Unable to advance the demo order status.");
    } finally {
      setOrderLoading(false);
    }
  };

  const handleCancelOrder = async (orderId) => {
    const shouldCancel = window.confirm(
      `Are you sure you want to cancel order #${orderId}?`
    );

    if (!shouldCancel) return;

    setOrderLoading(true);
    setOrderError("");

    try {
      const response = await fetch(
        `${API_URL}/api/orders/${encodeURIComponent(orderId)}/cancel`,
        {
          method: "POST",
          headers: authHeaders(),
        }
      );

      const data = await readResponse(response);
      const orderWithEta = withOrderEta(
        data,
        trackingOrder?.estimated_delivery_minutes
      );
      setTrackingOrder(orderWithEta);
      setOrderSuccess(orderWithEta);
      await handleFetchOrders();
    } catch (err) {
      setOrderError(err.message || "Unable to cancel this order.");
    } finally {
      setOrderLoading(false);
    }
  };

  return (
    <div className="app">
      <header className="navbar">
        <div className="brand">
          <div className="brand-icon">
            <UtensilsCrossed size={23} />
          </div>
          <span>
            Twiggy<span className="brand-accent">Genie</span>
          </span>
        </div>

        <div className="nav-links">
          <a href="#home">Home</a>
          <a href="#restaurants">Restaurants</a>
          <a href="#genie-chat">Genie AI</a>
        </div>

        <div className="navbar-actions">
          {loggedIn && (
            <button
              className="secondary-button"
              onClick={handleLogout}
              title="Log out"
            >
              <LogOut size={17} />
              Logout
            </button>
          )}

          <button
            className="cart-button"
            onClick={() => {
              if (loggedIn) {
                setCartOpen(true);
                fetchCart();
              } else {
                document.getElementById("genie")?.scrollIntoView({
                  behavior: "smooth",
                });
              }
            }}
          >
            <ShoppingBag size={18} />
            Cart ({cart?.item_count || 0})
          </button>
        </div>
      </header>

      <main>
        <section className="hero" id="home">
          <div className="hero-content">
            <span className="eyebrow">
              <Sparkles size={15} /> YOUR AI FOOD COMPANION
            </span>

            <h1>
              Cravings meet
              <span> Intelligence.</span>
            </h1>

            <p>
              Discover amazing food, find your favourite restaurants
              and let your personal AI Genie handle your next order.
            </p>

            <div className="hero-actions">
              <a href="#restaurants" className="primary-button">
                Explore food <ArrowRight size={18} />
              </a>

              <a href="#genie-chat" className="secondary-button">
                Meet your Genie
              </a>
            </div>

            <div className="hero-stats">
              <div>
                <strong>120+</strong>
                <span>Restaurants</span>
              </div>
              <div>
                <strong>3,000+</strong>
                <span>Dishes</span>
              </div>
              <div>
                <strong>AI</strong>
                <span>Powered ordering</span>
              </div>
            </div>
          </div>

          <div className="hero-visual">
            <div className="food-orbit">
              <div className="food-circle">🍽️</div>
              <span className="floating-food food-one">🥗</span>
              <span className="floating-food food-two">🍕</span>
              <span className="floating-food food-three">🥞</span>

              <div className="floating-card">
                <Sparkles size={18} />
                <div>
                  <strong>Your Genie is ready!</strong>
                  <span>What are you craving today?</span>
                </div>
              </div>
            </div>
          </div>
        </section>

        <section className="login-section" id="genie">
          <div className="section-heading">
            <span className="eyebrow">
              {loggedIn ? "YOUR ACCOUNT" : "GET STARTED"}
            </span>
            <h2>{loggedIn ? "Welcome to Twiggy Genie" : "Meet your Genie"}</h2>
            <p>
              {loggedIn
                ? "Your personal food preferences and account."
                : "Create an account or log in to start ordering."}
            </p>
          </div>

          <div className="setup-card">
            {loggedIn && userProfile ? (
              <>
                <div className="setup-icon">
                  <User size={25} />
                </div>

                <h3>Your profile</h3>

                <div className="success-message">
                  <strong>Successfully connected!</strong>
                  <p>Welcome, {userProfile.email}.</p>
                  <p>Delivery address: {userProfile.address || "Not provided"}</p>
                  <p>City: {userProfile.city}</p>
                  <p>Diet: {userProfile.diet}</p>
                  <p>
                    Allergens:{" "}
                    {userProfile.allergens?.length
                      ? userProfile.allergens.join(", ")
                      : "None specified"}
                  </p>
                  <p>Default budget: ₹{userProfile.budget}</p>
                </div>

                <button
                  className="secondary-button full-button"
                  onClick={handleLogout}
                >
                  <LogOut size={17} />
                  Log out
                </button>
              </>
            ) : (
              <>
                <div className="setup-icon">
                  <MessageCircle size={25} />
                </div>

                <h3>
                  {authMode === "signup"
                    ? "Create your account"
                    : "Welcome back"}
                </h3>

                <div className="auth-mode-switch">
                  <button
                    type="button"
                    className={authMode === "login" ? "active" : ""}
                    onClick={() => {
                      setAuthMode("login");
                      setError("");
                    }}
                  >
                    Log in
                  </button>

                  <button
                    type="button"
                    className={authMode === "signup" ? "active" : ""}
                    onClick={() => {
                      setAuthMode("signup");
                      setError("");
                    }}
                  >
                    Sign up
                  </button>
                </div>

                <form onSubmit={handleAuth}>
                  <label htmlFor="auth-email">Email address</label>
                  <div className="input-with-icon">
                    <Mail size={18} />
                    <input
                      id="auth-email"
                      type="email"
                      value={email}
                      onChange={(e) => setEmail(e.target.value)}
                      placeholder="you@example.com"
                      autoComplete="email"
                      required
                    />
                  </div>

                  <label htmlFor="auth-password">Password</label>
                  <div className="input-with-icon">
                    <Lock size={18} />
                    <input
                      id="auth-password"
                      type="password"
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      placeholder="Enter your password"
                      autoComplete={
                        authMode === "signup"
                          ? "new-password"
                          : "current-password"
                      }
                      minLength={authMode === "signup" ? 8 : undefined}
                      required
                    />
                  </div>

                  {authMode === "signup" && (
                    <>
                      <label htmlFor="auth-address">Delivery address</label>
                      <div className="input-with-icon">
                        <MapPin size={18} />
                        <input
                          id="auth-address"
                          value={address}
                          onChange={(e) => setAddress(e.target.value)}
                          placeholder="House number, street, area"
                          required
                          minLength={5}
                          maxLength={500}
                        />
                      </div>

                      <label htmlFor="auth-city">Your city</label>
                      <input
                        id="auth-city"
                        value={city}
                        onChange={(e) => setCity(e.target.value)}
                        placeholder="Enter your city"
                        required
                        minLength={2}
                        maxLength={80}
                      />

                      <label htmlFor="auth-diet">Food preference</label>
                      <select
                        id="auth-diet"
                        value={diet}
                        onChange={(e) => setDiet(e.target.value)}
                      >
                        <option value="veg">Vegetarian</option>
                        <option value="jain">Jain</option>
                        <option value="eggetarian">Eggetarian</option>
                        <option value="nonveg">Non-vegetarian</option>
                      </select>

                      <label htmlFor="auth-allergens">
                        Allergens (comma-separated)
                      </label>
                      <input
                        id="auth-allergens"
                        value={allergens}
                        onChange={(e) => setAllergens(e.target.value)}
                        placeholder="e.g. peanuts, dairy"
                      />

                      <label htmlFor="auth-budget">
                        Default budget (₹)
                      </label>
                      <input
                        id="auth-budget"
                        type="number"
                        min="1"
                        max="100000"
                        value={budget}
                        onChange={(e) => setBudget(Number(e.target.value))}
                        required
                      />
                    </>
                  )}

                  <button
                    type="submit"
                    className="primary-button full-button"
                    disabled={
                      loading ||
                      !email.trim() ||
                      !password ||
                      (authMode === "signup" &&
                        (!address.trim() ||
                          !city.trim() ||
                          budget < 1 ||
                          budget > 100000))
                    }
                  >
                    {loading
                      ? "Please wait..."
                      : authMode === "signup"
                        ? "Create account"
                        : "Log in"}
                    {!loading && <ArrowRight size={18} />}
                  </button>
                </form>

                {error && <p className="error-message">{error}</p>}

                <p className="auth-switch-text">
                  {authMode === "signup"
                    ? "Already have an account?"
                    : "New to Twiggy Genie?"}{" "}
                  <button
                    type="button"
                    onClick={() => {
                      setAuthMode(
                        authMode === "signup" ? "login" : "signup"
                      );
                      setError("");
                    }}
                  >
                    {authMode === "signup" ? "Log in" : "Create an account"}
                  </button>
                </p>
              </>
            )}
          </div>
        </section>
        
<section className="genie-chat-section" id="genie-chat">
  <div className="section-heading">
    <span className="eyebrow">
      <Sparkles size={15} /> YOUR PERSONAL AI ASSISTANT
    </span>
    <h2>Talk to your Genie.</h2>
    <p>
      Tell us what you want. Your AI Genie can discover restaurants,
      recommend dishes and add food directly to your cart.
    </p>
  </div>

  <div className="genie-chat-card">
    <div className="genie-chat-header">
      <div className="genie-chat-avatar">
        <Sparkles size={23} />
      </div>

      <div>
        <h3>Twiggy Genie</h3>
        <span>AI food ordering assistant</span>
      </div>

      <div className="genie-online-indicator">
        <span />
        Online
      </div>
    </div>

    {!loggedIn ? (
      <div className="genie-chat-login">
        <Lock size={30} />
        <h3>Log in to chat with your Genie</h3>
        <p>
          Your personal AI assistant needs your account to manage
          your food preferences and shopping cart.
        </p>
        <button
          className="primary-button"
          onClick={() =>
            document.getElementById("genie")?.scrollIntoView({
              behavior: "smooth",
            })
          }
        >
          Log in to continue <ArrowRight size={17} />
        </button>
      </div>
    ) : (
      <>
        <div className="genie-chat-messages">
          {chatMessages.map((message, index) => (
            <div
              key={index}
              className={`genie-message ${
                message.role === "user"
                  ? "genie-user-message"
                  : "genie-assistant-message"
              }`}
            >
              {message.role === "assistant" && (
                <div className="genie-message-avatar">
                  <Sparkles size={15} />
                </div>
              )}

              <div className="genie-message-content">
                {message.content}
              </div>
            </div>
          ))}

          {chatLoading && (
            <div className="genie-message genie-assistant-message">
              <div className="genie-message-avatar">
                <Sparkles size={15} />
              </div>
              <div className="genie-message-content genie-typing">
                <span />
                <span />
                <span />
                Genie is thinking...
              </div>
            </div>
          )}
        </div>

        {chatError && (
          <p className="error-message genie-chat-error">
            {chatError}
          </p>
        )}

        <div className="genie-suggestions">
          <button
            type="button"
            onClick={() =>
              setChatInput("Find me a good biryani within my budget.")
            }
            disabled={chatLoading}
          >
            🍛 Find biryani
          </button>

          <button
            type="button"
            onClick={() =>
              setChatInput("Suggest something vegetarian for me.")
            }
            disabled={chatLoading}
          >
            🥗 Vegetarian food
          </button>

          <button
            type="button"
            onClick={() =>
              setChatInput("Show me popular dishes under ₹200.")
            }
            disabled={chatLoading}
          >
            💰 Budget meals
          </button>
        </div>

        <form
          className="genie-chat-form"
          onSubmit={handleSendMessage}
        >
          <input
            type="text"
            value={chatInput}
            onChange={(event) => setChatInput(event.target.value)}
            placeholder="Tell your Genie what you're craving..."
            maxLength={4000}
            disabled={chatLoading}
          />

          <button
            type="submit"
            className="genie-send-button"
            disabled={!chatInput.trim() || chatLoading}
            aria-label="Send message"
          >
            <ArrowRight size={21} />
          </button>
        </form>

        <div className="genie-chat-footer">
          <span>
            <Lock size={12} /> Your cart is linked to your account
          </span>

          <button
            type="button"
            onClick={() => {
              setCartOpen(true);
              fetchCart();
            }}
          >
            <ShoppingBag size={14} />
            View cart ({cart?.item_count || 0})
          </button>
        </div>
      </>
    )}
  </div>
</section>

        <section className="restaurants-section" id="restaurants">
          <div className="section-heading">
            <span className="eyebrow">DISCOVER GREAT FOOD</span>
            <h2>Restaurants near your cravings.</h2>
            <p>
              Explore restaurants and dishes selected using your preferences.
            </p>
          </div>

          {loggedIn && (
            <>
              <div className="discovery-toolbar">
                <div>
                  <strong>{restaurants.length} restaurants found</strong>
                  <span>
                    {userProfile?.city} · {deliveryCoords ? "Distance-based delivery estimates enabled" : "Delivery location not yet verified"}
                  </span>
                </div>
                <button
                  className="secondary-button"
                  onClick={handleUseCurrentLocation}
                  disabled={locationLoading}
                  type="button"
                >
                  <MapPin size={17} />
                  {locationLoading ? "Locating..." : "Use my current location"}
                </button>
              </div>

              <div className="restaurant-filters">
                <label>
                  Cuisine
                  <input
                    value={cuisineFilter}
                    onChange={(event) => setCuisineFilter(event.target.value)}
                    placeholder="Any cuisine"
                  />
                </label>
                <label>
                  Food preference
                  <select
                    value={diet}
                    onChange={(event) => handleDietFilterChange(event.target.value)}
                    disabled={dietSaving}
                  >
                    <option value="veg">Vegetarian</option>
                    <option value="jain">Jain</option>
                    <option value="eggetarian">Eggetarian</option>
                    <option value="nonveg">Non-vegetarian</option>
                  </select>
                </label>
                <label>
                  Max dish price (₹)
                  <input
                    type="number"
                    min="1"
                    value={maxDishPrice}
                    onChange={(event) => setMaxDishPrice(Math.max(1, Number(event.target.value) || 1))}
                  />
                </label>
                <label>
                  Minimum rating
                  <select
                    value={minRestaurantRating}
                    onChange={(event) => setMinRestaurantRating(event.target.value)}
                  >
                    <option value="">Any rating</option>
                    <option value="3">3.0+</option>
                    <option value="3.5">3.5+</option>
                    <option value="4">4.0+</option>
                    <option value="4.5">4.5+</option>
                  </select>
                </label>
                <label>
                  Max delivery time
                  <select
                    value={maxEta}
                    onChange={(event) => setMaxEta(event.target.value)}
                    disabled={!deliveryCoords}
                    title={!deliveryCoords ? "Set a delivery location to filter by ETA" : ""}
                  >
                    <option value="">Any ETA</option>
                    <option value="30">30 min</option>
                    <option value="45">45 min</option>
                    <option value="60">60 min</option>
                    <option value="90">90 min</option>
                  </select>
                </label>
                <button
                  className="primary-button filter-search-button"
                  onClick={() => fetchRestaurants(userProfile?.city || city, token, maxDishPrice, deliveryCoords)}
                  disabled={restaurantLoading || dietSaving || maxDishPrice < 1}
                >
                  <Search size={17} />
                  {restaurantLoading ? "Searching..." : "Apply filters"}
                </button>
              </div>
              {locationStatus && <p className="location-status">{locationStatus}</p>}
            </>
          )}

          {!loggedIn && (
            <div className="discovery-placeholder">
              <Search size={30} />
              <h3>Your food adventure starts here</h3>
              <p>Log in or create an account above to discover restaurants.</p>
            </div>
          )}

          {restaurantLoading && (
            <div className="discovery-placeholder">
              <div className="loading-spinner" />
              <h3>Finding restaurants...</h3>
              <p>Your Genie is searching for matching food.</p>
            </div>
          )}

          {restaurantError && (
            <p className="error-message">{restaurantError}</p>
          )}

          {loggedIn &&
            !restaurantLoading &&
            !restaurantError &&
            restaurants.length === 0 && (
              <div className="discovery-placeholder">
                <Search size={30} />
                <h3>No matching restaurants found</h3>
                <p>Try increasing your maximum dish price.</p>
              </div>
            )}

          <div className="restaurant-grid">
            {restaurants.map((restaurant) => (
              <article className="restaurant-card" key={restaurant.id}>
                <div className="restaurant-card-top">
                  <div className="restaurant-icon">
                    <UtensilsCrossed size={25} />
                  </div>
                  <span className={`open-label ${restaurant.is_open ? "" : "closed-label"}`}>
                    {restaurant.is_open ? "Open" : "Closed"}
                  </span>
                </div>

                <h3>{restaurant.name}</h3>
                <p className="restaurant-cuisine">{restaurant.cuisine}</p>

                <div className="restaurant-meta">
                  <span>
                    <Star size={15} />
                    {Number(restaurant.rating).toFixed(1)}
                  </span>

                  {restaurant.delivery_eta_minutes != null && (
                    <span>
                      <Clock size={15} />
                      {restaurant.delivery_eta_minutes} min
                    </span>
                  )}

                  {restaurant.distance_km != null && (
                    <span>{restaurant.distance_km} km</span>
                  )}
                </div>

                <div className="matching-dishes">
                  <strong>Matching dishes</strong>

                  {(restaurant.matching_dishes || [])
                    .slice(0, 3)
                    .map((dish) => (
                      <div className="matching-dish" key={dish.id}>
                        <span>{dish.name}</span>
                        <strong>₹{dish.price}</strong>
                      </div>
                    ))}
                </div>

                <button
                  className="primary-button full-button"
                  onClick={() => handleViewMenu(restaurant)}
                  disabled={!restaurant.is_open}
                >
                  View full menu <ChevronDown size={17} />
                </button>
              </article>
            ))}
          </div>

          {selectedRestaurant && (
            <div className="menu-panel">
              <div className="menu-panel-heading">
                <div>
                  <span className="eyebrow">RESTAURANT MENU</span>
                  <h2>{selectedRestaurant.name}</h2>
                  <p>{selectedRestaurant.cuisine}</p>
                  {selectedRestaurant.is_open === false && (
                    <p className="error-message">This restaurant is closed and cannot accept orders.</p>
                  )}
                </div>

                <button
                  className="close-menu-button"
                  onClick={() => setSelectedRestaurant(null)}
                  aria-label="Close menu"
                >
                  <X size={20} />
                </button>
              </div>

              {menuLoading && <p>Loading menu...</p>}
              {menuError && <p className="error-message">{menuError}</p>}

              {!menuLoading && !menuError && menu.length === 0 && (
                <p>No matching dishes available at this restaurant.</p>
              )}

              <div className="menu-dish-list">
                {menu.map((dish) => (
                  <div className="menu-dish" key={dish.id}>
                    <div>
                      <strong>{dish.name}</strong>
                      <span>
                        {dish.veg_type}
                        {dish.jain_friendly ? " · Jain friendly" : ""}
                        {" · "}Spice level {dish.spice_level}
                      </span>
                      <span>Preparation: {dish.prep_minutes} min</span>
                    </div>

                    <div className="menu-dish-actions">
                      <strong>₹{dish.price}</strong>
                      <button
                        className="add-cart-button"
                        onClick={() => handleAddToCart(dish)}
                        disabled={selectedRestaurant.is_open === false}
                      >
                        <Plus size={15} />
                        Add
                      </button>
                    </div>
                  </div>
                ))}
              </div>

              {cartMessage && (
                <p className="cart-success-message">{cartMessage}</p>
              )}

              {cartError && (
                <p className="error-message">{cartError}</p>
              )}
            </div>
          )}
        </section>

        <section className="features-section">
          <div className="section-heading">
            <span className="eyebrow">WHY TWIGGY GENIE?</span>
            <h2>Food ordering, reimagined.</h2>
          </div>

          <div className="feature-grid">
            <div className="feature-card">
              <Search size={25} />
              <h3>Smart discovery</h3>
              <p>
                Find restaurants and dishes that match your preferences.
              </p>
            </div>

            <div className="feature-card">
              <Sparkles size={25} />
              <h3>AI-powered Genie</h3>
              <p>
                Chat naturally and let your AI assistant help you order.
              </p>
            </div>

            <div className="feature-card">
              <ShoppingBag size={25} />
              <h3>Secure ordering</h3>
              <p>
                Review your cart and confirm before placing an order.
              </p>
            </div>
          </div>
        </section>
      </main>

      {cartOpen && (
        <div
          className="cart-overlay"
          onClick={(e) => {
            if (e.target === e.currentTarget) {
              setCartOpen(false);
            }
          }}
        >
          <aside className="cart-panel">
            <div className="cart-panel-heading">
              <div>
                <span className="eyebrow">YOUR ORDER</span>
                <h2>Shopping cart</h2>
              </div>

              <button
                className="close-menu-button"
                onClick={() => setCartOpen(false)}
                aria-label="Close cart"
              >
                <X size={20} />
              </button>
            </div>

            {cartLoading && <p>Loading your cart...</p>}

            {cartError && (
              <p className="error-message">{cartError}</p>
            )}

            {!cartLoading && cart && cart.items.length === 0 && (
              <div className="empty-cart">
                <ShoppingBag size={38} />
                <h3>Your cart is empty</h3>
                <p>Explore restaurants and add your favourite dishes.</p>
              </div>
            )}

            {!cartLoading && cart && cart.items.length > 0 && (
              <>
                <div className="cart-restaurant">
                  <UtensilsCrossed size={17} />
                  <span>Restaurant ID: {cart.restaurant_id}</span>
                </div>

                <div className="cart-items">
                  {cart.items.map((item) => (
                    <div className="cart-item" key={item.cart_item_id}>
                      <div className="cart-item-info">
                        <strong>{item.name}</strong>
                        <span>₹{item.unit_price} each</span>
                        <span>Line total: ₹{item.line_total}</span>
                      </div>

                      <div className="cart-item-controls">
                        <div className="quantity-control">
                          <button
                            onClick={() =>
                              handleUpdateQuantity(item, item.quantity - 1)
                            }
                            aria-label="Decrease quantity"
                          >
                            <Minus size={13} />
                          </button>

                          <strong>{item.quantity}</strong>

                          <button
                            onClick={() =>
                              handleUpdateQuantity(item, item.quantity + 1)
                            }
                            aria-label="Increase quantity"
                          >
                            <Plus size={13} />
                          </button>
                        </div>

                        <button
                          className="remove-item-button"
                          onClick={() =>
                            handleRemoveItem(item.cart_item_id)
                          }
                          aria-label={`Remove ${item.name}`}
                        >
                          <Trash2 size={16} />
                        </button>
                      </div>
                    </div>
                  ))}
                </div>

                <button
                  className="clear-cart-button"
                  onClick={handleClearCart}
                >
                  <Trash2 size={15} />
                  Clear cart
                </button>

                <div className="cart-summary">
                  <div>
                    <span>Total items</span>
                    <strong>{cart.item_count}</strong>
                  </div>

                  <div>
                    <span>Subtotal</span>
                    <strong>₹{cart.subtotal}</strong>
                  </div>

                  <div>
                    <span>Saved budget</span>
                    <strong>₹{cart.budget}</strong>
                  </div>

                  <div>
                    <span>Remaining budget</span>
                    <strong>₹{cart.remaining_budget}</strong>
                  </div>

                  <div className="cart-total">
                    <span>Order total</span>
                    <strong>₹{cart.subtotal}</strong>
                  </div>
                </div>

                {!orderPreview && (
                  <button
                    className="primary-button full-button checkout-preview-button"
                    onClick={handlePreviewOrder}
                    disabled={orderLoading}
                  >
                    {orderLoading ? "Preparing preview..." : "Preview order"}
                    <ArrowRight size={17} />
                  </button>
                )}

                {orderPreview && (
                  <div className="order-preview-card">
                    <span className="eyebrow">REVIEW BEFORE CONFIRMING</span>
                    <h3>Order preview</h3>
                    <p className="order-preview-restaurant">
                      {orderPreview.restaurant}
                    </p>

                    <div className="order-preview-items">
                      {(orderPreview.items || []).map((item) => (
                        <div className="order-preview-item" key={item.dish_id}>
                          <span>
                            {item.name} × {item.quantity}
                          </span>
                          <strong>₹{item.line_total}</strong>
                        </div>
                      ))}
                    </div>

                    <div className="order-preview-total">
                      <span>Subtotal</span>
                      <strong>₹{orderPreview.subtotal}</strong>
                    </div>
                    {orderPreview.estimated_delivery_minutes != null && (
                      <div className="order-status-line order-eta-line">
                        <span>Estimated delivery time</span>
                        <strong>~{orderPreview.estimated_delivery_minutes} min</strong>
                      </div>
                    )}
                    <div className="order-preview-budget">
                      <span>Budget</span>
                      <span>₹{orderPreview.budget}</span>
                    </div>
                    <p className="order-expiry-note">
                      Confirmation expires in {Math.floor(
                        (orderPreview.expires_in_seconds || 300) / 60
                      )} minutes. Any cart change requires a new preview.
                    </p>

                    {orderPreview.high_value_confirmation_required && (
                      <label className="high-value-confirm">
                        <input
                          type="checkbox"
                          checked={confirmHighValue}
                          onChange={(event) =>
                            setConfirmHighValue(event.target.checked)
                          }
                        />
                        I explicitly approve this order above ₹2,000.
                      </label>
                    )}

                    <button
                      className="primary-button full-button"
                      onClick={handlePlaceOrder}
                      disabled={
                        orderLoading ||
                        (orderPreview.high_value_confirmation_required &&
                          !confirmHighValue)
                      }
                    >
                      {orderLoading
                        ? "Placing order..."
                        : "Confirm and place order"}
                    </button>
                    <button
                      className="secondary-button full-button order-back-button"
                      onClick={() => {
                        setOrderPreview(null);
                        setConfirmHighValue(false);
                        setOrderError("");
                      }}
                      disabled={orderLoading}
                    >
                      Back to cart
                    </button>
                  </div>
                )}
              </>
            )}

            {orderError && <p className="error-message">{orderError}</p>}

            {orderSuccess && (
              <div className="order-success-card">
                <div className="order-success-icon">✓</div>
                <span className="eyebrow">ORDER UPDATE</span>
                <h3>
                  {orderSuccess.status === "CANCELLED"
                    ? "Order cancelled"
                    : orderSuccess.status === "PLACED"
                      ? "Order placed successfully!"
                      : "Order status updated"}
                </h3>
                <p>Order #{orderSuccess.order_id}</p>
                <div className="order-status-line">
                  <span>Status</span>
                  <strong>{orderSuccess.status}</strong>
                </div>
                <div className="order-status-line">
                  <span>Total</span>
                  <strong>₹{orderSuccess.total_amount}</strong>
                </div>
                {orderSuccess.estimated_delivery_minutes != null && (
                  <div className="order-status-line order-eta-line">
                    <span>Estimated delivery time</span>
                    <strong>~{orderSuccess.estimated_delivery_minutes} min</strong>
                  </div>
                )}
                <button
                  className="secondary-button full-button"
                  onClick={() => handleTrackOrder(orderSuccess.order_id)}
                  disabled={orderLoading}
                >
                  Refresh order status
                </button>
              </div>
            )}

            {trackingOrder && (
              <div className="order-tracking-card">
                <span className="eyebrow">LIVE ORDER DETAILS</span>
                <h3>Order #{trackingOrder.order_id}</h3>
                <p>{trackingOrder.restaurant_name}</p>
                <div className="order-status-line">
                  <span>Current status</span>
                  <strong>{trackingOrder.status}</strong>
                </div>
                <div className="order-status-line">
                  <span>Order total</span>
                  <strong>₹{trackingOrder.total_amount}</strong>
                </div>
                {trackingOrder.estimated_delivery_minutes != null && (
                  <div className="order-status-line order-eta-line">
                    <span>Estimated delivery time</span>
                    <strong>~{trackingOrder.estimated_delivery_minutes} min</strong>
                  </div>
                )}
                <div className="order-simulator-note">
                  Demo order simulator · advance one lifecycle step at a time
                </div>
                {!["DELIVERED", "CANCELLED"].includes(trackingOrder.status) && (
                  <button
                    className="primary-button full-button simulator-button"
                    onClick={() => handleSimulateNextStatus(trackingOrder.order_id)}
                    disabled={orderLoading}
                  >
                    {orderLoading ? "Updating status..." : `Advance to next status`}
                  </button>
                )}
                {(trackingOrder.status === "PLACED" ||
                  trackingOrder.status === "ACCEPTED") && (
                  <button
                    className="cancel-order-button"
                    onClick={() => handleCancelOrder(trackingOrder.order_id)}
                    disabled={orderLoading}
                  >
                    Cancel this order
                  </button>
                )}
              </div>
            )}

            <button
              className="secondary-button full-button order-history-button"
              onClick={handleFetchOrders}
              disabled={ordersLoading}
            >
              {ordersLoading ? "Loading orders..." : "View order history"}
            </button>

            {ordersOpen && (
              <div className="order-history-card">
                <div className="order-history-heading">
                  <h3>Order history</h3>
                  <button
                    className="close-menu-button"
                    onClick={() => setOrdersOpen(false)}
                    aria-label="Close order history"
                  >
                    <X size={18} />
                  </button>
                </div>

                {ordersLoading && <p>Loading your orders...</p>}
                {!ordersLoading && orders.length === 0 && (
                  <p>You haven't placed any orders yet.</p>
                )}
                {!ordersLoading &&
                  orders.map((order) => (
                    <div className="order-history-item" key={order.order_id}>
                      <div>
                        <strong>Order #{order.order_id}</strong>
                        <span>{order.restaurant_name}</span>
                        <span>
                          {order.status} · ₹{order.total_amount}
                        </span>
                      </div>
                      <button
                        className="add-cart-button"
                        onClick={() => handleTrackOrder(order.order_id)}
                        disabled={orderLoading}
                      >
                        Track
                      </button>
                    </div>
                  ))}
              </div>
            )}
          </aside>
        </div>
      )}

      <footer>
        <div className="brand">
          <UtensilsCrossed size={20} />
          <span>
            Twiggy<span className="brand-accent">Genie</span>
          </span>
        </div>

        <p>Good food. Smart choices. Powered by AI.</p>
      </footer>
    </div>
  );
}

export default App;
