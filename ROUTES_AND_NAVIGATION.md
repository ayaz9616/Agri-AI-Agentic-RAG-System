# Route & Navigation Mapping - Kishan Seva

## 📍 Application Routes

### Public Routes (No Authentication Required)
- **`/`** - Landing Page (Hero + Features + PlatformModules + Footer)
  - Navbar shows: Home, Features, Dashboard, Get Started/Logout buttons
  - Unauthenticated users can explore and click "Get Started" → `/login`
  - Authenticated users can click "Logout" → clears session and redirects to home

- **`/login`** - User Login Page
  - Shows email & password form
  - On successful login → redirects to `/dashboard` automatically
  - If already authenticated → redirects to `/dashboard` (AuthRoute protection)
  - Link to Register form available

- **`/register`** - User Registration Page
  - Shows name, email, password form
  - On successful registration → redirects to `/login`
  - If already authenticated → redirects to `/dashboard` (AuthRoute protection)
  - Link to Login form available

### Protected Routes (Authentication Required)
- **`/dashboard`** - Main Application Dashboard
  - Shows KrishiDashboard component with all features
  - PrivateRoute protection: redirects unauthenticated users to `/login`
  - Navigation tabs for all 5 features (see below)

---

## 🗺️ Navigation Structure

### Navigation Bar (Global - Appears on All Pages)

#### On Home Page (`/`)
```
[Logo: Kishan Seva] -----  [Home | Features | Dashboard] ----- [Get Started / Logout]
```
- **Logo** → Scrolls to top
- **Home** → Navigate to `/`
- **Features** → Scroll to features section
- **Dashboard** → Navigate to `/login` (if not logged in) or `/dashboard` (if logged in)
- **Get Started** → Navigate to `/login` (if not logged in) or Logout (if logged in)
- **Logout** → Clears auth state and navigates to `/`

#### On Dashboard (`/dashboard`)
```
[Logo: Kishan Seva] -----  [Home] ----- [User Profile] [Logout]
```
- **Logo** → Navigate to home (`/`)
- **Home** → Navigate to `/`
- **User Profile** → Shows user name and logged-in status
- **Logout** → Clears auth state and navigates to `/`

#### Mobile Menu
- Same items as desktop, organized in vertical menu
- Opens with hamburger icon
- Closes when item is selected

---

## 📊 Dashboard Internal Navigation

Inside `/dashboard`, users can navigate between 5 main feature tabs:

### Tab Navigation (Sticky Below Header)
```
[💬 Ask Expert] [🌿 Disease Detection] [📊 Crop Recommender] [🗓️ Crop Planner] [📈 Mandi Prices]
```

#### 1. **💬 Ask Expert** (Chat Tab)
- Chat with AI farming assistant
- File upload support
- Message history stored per thread
- Can escalate to expert

#### 2. **🌿 Crop Disease Detection**
- Upload crop image
- Get disease prediction
- See probability distribution
- Link to ask expert: "💬 Ask about this prediction"

#### 3. **📊 Crop Recommender**
- **Option A**: Upload soil health card (OCR extraction)
- **Option B**: Enter soil parameters manually
- Fetch live weather data for district
- Get crop recommendation
- Link to ask expert: "💬 Ask about growing {crop}"

#### 4. **🗓️ Crop Schedule Planner**
- Create crop plans with all parameters
- Track activities and milestones
- View plan analytics
- Update activity status
- Link to ask expert: context-based suggestions

#### 5. **📈 Mandi Prices**
- Select district, crop, date
- Optional market name
- Get real-time market prices
- View price comparisons

---

## 🎯 User Journey Examples

### First-Time User Journey
```
/ (Home)
  ↓ Click "Get Started"
/login (Login Page)
  ↓ Enter credentials
/dashboard (KrishiDashboard)
  ↓ Can now explore all 5 features
/dashboard?tab=chat (By default)
```

### Returning User Journey
```
/ (Home)
  ↓ Already logged in, click "Dashboard"
/dashboard (KrishiDashboard)
  ↓ Last active tab is shown
[Various tab interactions]
  ↓ Click "Logout"
/ (Back to home, session cleared)
```

### Disease Detection → Ask Expert Flow
```
/dashboard (Tab: Disease Detection)
  ↓ Upload image & analyze
  ↓ See prediction results
  ↓ Click "💬 Ask about this prediction"
/dashboard (Tab: Ask Expert)
  ↓ Question auto-filled in chat
  ↓ Expert responds
```

---

## 🔐 Route Protection Logic

### PrivateRoute Component
- Checks if `token` exists in AuthStore
- If **token exists** → Show component
- If **no token** → Redirect to `/login`

### AuthRoute Component (New)
- Checks if `token` exists in AuthStore
- If **no token** → Show component (login/register)
- If **token exists** → Redirect to `/dashboard`

### Example Protection
```javascript
// Unauthenticated user trying to access /dashboard
GET /dashboard
  ↓ PrivateRoute checks token
  ↓ No token found
  ↓ Redirects to /login

// Authenticated user trying to access /login
GET /login
  ↓ AuthRoute checks token
  ↓ Token found
  ↓ Redirects to /dashboard
```

---

## 📱 Responsive Design

### Desktop (≥768px)
- Full horizontal navbar with all options visible
- Sidebar visible on dashboard
- All tabs visible at once
- Proper spacing and padding

### Mobile (<768px)
- Hamburger menu for navbar
- Collapsible mobile menu
- Tabs scroll horizontally
- Sidebar may collapse (if implemented)
- Touch-friendly button sizes

---

## 🔗 API Integration Points

Each route/feature integrates with:

| Route | Component | Python API | Node API |
|-------|-----------|-----------|----------|
| `/dashboard` (Chat) | ChatTab | `/load_thread`, `/log-feedback` | `/api/chat` |
| `/dashboard` (Disease) | DiseaseDetectionTab | `/api/predict-disease` | - |
| `/dashboard` (Recommender) | CropRecommenderTab | `/api/predict-crop`, `/extract-soil-card` | - |
| `/dashboard` (Planner) | CropPlannerTab | `/create-crop-plan`, `/get-crop-plan` | - |
| `/dashboard` (Mandi) | MandiPricesTab | `/mandi-prices` | - |

---

## 🎛️ State Management

### AuthStore (Zustand)
```javascript
{
  user: { _id, name, email, district },
  token: "jwt_token_string",
  setAuth: (user, token) => {},
  logout: () => {}
}
```

### Local Storage
- **token** - JWT token for API authentication
- Cleared on logout

### Session State
- Active dashboard tab preference
- Chat thread ID
- Form states per feature

---

## 📋 Navigation Checklist

✅ **Implemented:**
- ✅ Main navbar with route navigation
- ✅ Route protection (PrivateRoute, AuthRoute)
- ✅ Redirect unauthenticated users to login
- ✅ Redirect already-logged-in users from login/register to dashboard
- ✅ Dashboard feature tabs (5 total)
- ✅ Navbar adapts for home vs dashboard pages
- ✅ Mobile-responsive hamburger menu
- ✅ Footer shows only on home page
- ✅ Logout functionality with redirect
- ✅ User profile shown on dashboard navbar

🔄 **In Progress:**
- 🔄 Backend endpoints for crop planning
- 🔄 OCR extraction endpoint
- 🔄 Database models for persistence

---

## 🚀 Quick Navigation Links

| Page | URL | Status | Features |
|------|-----|--------|----------|
| Landing | `/` | ✅ Live | Hero, Features, CTA |
| Login | `/login` | ✅ Live | Email/Password auth |
| Register | `/register` | ✅ Live | Signup form |
| Dashboard | `/dashboard` | ✅ Live | Main app hub |
| - Chat | `/dashboard#chat` | ✅ Live | AI assistant |
| - Disease | `/dashboard#disease` | ✅ Live | Image analysis |
| - Crops | `/dashboard#crops` | ✅ Live | Recommendations |
| - Planner | `/dashboard#planner` | ✅ Live | Schedule tracking |
| - Mandi | `/dashboard#prices` | ✅ Live | Market data |
