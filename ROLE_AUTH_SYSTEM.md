# 3-Tier Authentication System Documentation

## Overview
KrishiGPT now implements a 3-tier role-based authentication system with three user roles:

1. **👨‍🌾 Farmer (Kisan)** - Regular farmer users
2. **👮 Officer (Kisan Officer)** - Government agricultural officer
3. **👨‍💼 Admin** - System administrator

## Current Status: ALL ROLES HAVE FULL ACCESS
As requested, all roles currently have access to all features. Permission restrictions will be added later.

## Implementation Details

### Backend (Node.js)
- **File**: `backend/src/routes/auth.js`
- **Model**: `backend/src/models/User.js` (already had role field)
- **Changes**:
  - Updated `/register` endpoint to accept `role` parameter
  - Validates role against allowed values: 'farmer', 'officer', 'admin'
  - Returns role in login/register response
  - Default role is 'farmer' if not specified

### Frontend (React)
- **Registration**:
  - Updated `/register` page with radio buttons for role selection
  - Users can select their role during signup
  - Default selection is 'Farmer'

- **Display**:
  - Navbar shows user role with emoji badge
  - Color-coded badges:
    - Green: Farmer
    - Blue: Officer
    - Red: Admin
  - Works on both desktop and mobile views

- **State Management**:
  - Role is stored in authStore (Zustand)
  - Persisted to localStorage
  - Available throughout the app via `useAuthStore()`

## Usage

### Checking User Role
```javascript
import { useAuthStore } from './store/authStore';

function MyComponent() {
  const { user } = useAuthStore();
  console.log(user.role); // 'farmer', 'officer', or 'admin'
}
```

### Future Permission Checks
Use the role permissions utility:
```javascript
import { hasPermission, canAccess, FEATURES } from './utils/rolePermissions';

// Check if user can access a feature
if (canAccess(user.role, FEATURES.USER_MANAGE)) {
  // Show admin panel
}

// Check specific permission
if (hasPermission(user.role, FEATURES.CROP_PLAN_DELETE)) {
  // Show delete button
}
```

## File Structure

```
frontend/
├── src/
│   ├── pages/
│   │   ├── Register.jsx (updated with role selection)
│   │   └── Login.jsx
│   ├── components/
│   │   └── Navbar.jsx (updated to show role badge)
│   ├── store/
│   │   └── authStore.js (persists role)
│   └── utils/
│       └── rolePermissions.js (NEW - permission matrix)

backend/
├── src/
│   ├── routes/
│   │   └── auth.js (updated to handle role)
│   └── models/
│       └── User.js (already has role field)
```

## API Changes

### Register Endpoint
```javascript
POST /api/auth/register
{
  name: string,
  email: string,
  password: string,
  phone: string,
  district: string,
  role: 'farmer' | 'officer' | 'admin' // NEW - optional, defaults to 'farmer'
}
```

### Response
```javascript
{
  success: true,
  token: string,
  user: {
    id: string,
    name: string,
    email: string,
    phone: string,
    district: string,
    role: 'farmer' | 'officer' | 'admin'
  }
}
```

## Adding Permissions Later

When you're ready to restrict features by role, follow these steps:

1. **Update `rolePermissions.js`**:
   - Modify `PERMISSION_MATRIX` to set feature access per role

2. **Add Permission Checks**:
   ```javascript
   import { canAccess, FEATURES } from './utils/rolePermissions';
   
   // Conditionally show UI based on permissions
   {canAccess(user.role, FEATURES.USER_MANAGE) && <AdminPanel />}
   ```

3. **Backend Permission Middleware** (future):
   - Add middleware to check roles before executing sensitive operations
   - Return 403 Forbidden if user lacks permissions

## Current Permission Matrix (All Access)

| Feature | Farmer | Officer | Admin |
|---------|--------|---------|-------|
| Create Chat | ✅ | ✅ | ✅ |
| Delete Chat | ✅ | ✅ | ✅ |
| Share Chat | ✅ | ✅ | ✅ |
| Create Crop Plan | ✅ | ✅ | ✅ |
| Edit Crop Plan | ✅ | ✅ | ✅ |
| Delete Crop Plan | ✅ | ✅ | ✅ |
| Disease Detection | ✅ | ✅ | ✅ |
| Escalate Issues | ✅ | ✅ | ✅ |
| Manage Users | ✅ | ✅ | ✅ |
| Assign Roles | ✅ | ✅ | ✅ |
| Manage Knowledge Base | ✅ | ✅ | ✅ |

*Note: All roles currently have full access as requested. Change values to false to restrict.*

## Testing

1. **Register as different roles**:
   - Sign up as Farmer
   - Sign up as Officer
   - Sign up as Admin

2. **Verify role display**:
   - Check navbar for role badge
   - Verify color-coding is correct

3. **Check persistence**:
   - Refresh page
   - Role should persist in navbar
   - Check localStorage `auth-storage` key

## Next Steps

1. Plan specific restrictions per role
2. Update `PERMISSION_MATRIX` in `rolePermissions.js`
3. Add conditional UI rendering based on `canAccess()`
4. Add backend middleware for permission validation
5. Test permission restrictions
