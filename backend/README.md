# Node.js Backend

Express.js backend for KrishiGPT handling authentication, database operations, and proxying AI requests.

## Structure

```
src/
├── server.js           # Entry point
├── config/
│   └── database.js     # MongoDB connection
├── models/
│   ├── User.js         # User model
│   ├── Crop.js         # Crop model
│   └── Profile.js      # Profile model
├── routes/
│   ├── auth.js         # Authentication routes
│   ├── users.js        # User management
│   ├── chat.js         # Chat (proxies to AI)
│   ├── crops.js        # Crop management
│   └── profile.js      # Profile management
├── middleware/
│   ├── auth.js         # JWT middleware
│   ├── errorHandler.js # Error handling
│   └── validator.js    # Input validation
└── services/
    └── aiService.js    # AI service client
```

## Setup

```bash
npm install
cp .env.example .env
npm run dev
```

## API Documentation

### Auth
- `POST /api/auth/register` - Register new user
- `POST /api/auth/login` - Login user
- `GET /api/auth/me` - Get current user

### Crops
- `GET /api/crops` - Get all user crops
- `POST /api/crops` - Create new crop
- `PUT /api/crops/:id` - Update crop
- `DELETE /api/crops/:id` - Delete crop

### Chat
- `POST /api/chat` - Send chat message
- `POST /api/chat/analyze-disease` - Analyze disease

### Profile
- `GET /api/profile` - Get user profile
- `PUT /api/profile` - Update profile

## Environment Variables

```env
PORT=3000
MONGODB_URI=mongodb://localhost:27017/krishigpt
JWT_SECRET=your_secret_key
JWT_EXPIRE=7d
AI_SERVICE_URL=http://localhost:8000
```

## Development

```bash
npm run dev    # Development with nodemon
npm start      # Production
npm test       # Run tests
```
