# React Frontend

React + Vite + Tailwind CSS frontend for KrishiGPT.

## Features

- Authentication (Login/Register)
- Dashboard with crop overview
- AI Chat Interface
- Crop Management
- Profile Settings
- Responsive Design

## Tech Stack

- React 18
- Vite
- Tailwind CSS
- React Router
- Tanstack Query
- Zustand (State Management)
- Axios

## Setup

```bash
npm install
cp .env.example .env
npm run dev
```

Visit `http://localhost:5173`

## Build

```bash
npm run build
npm run preview
```

## Environment Variables

```env
VITE_API_URL=http://localhost:3000/api
```

## Project Structure

```
src/
├── pages/
│   ├── Login.jsx       # Login page
│   ├── Register.jsx    # Registration page
│   ├── Dashboard.jsx   # Dashboard
│   ├── Chat.jsx        # Chat interface
│   ├── Crops.jsx       # Crop management
│   └── Profile.jsx     # Profile settings
├── components/
│   └── Layout.jsx      # Main layout
├── services/
│   └── api.js          # API client
├── store/
│   └── authStore.js    # Auth state
├── App.jsx
└── main.jsx
```

## Development

```bash
npm run dev     # Start dev server
npm run build   # Build for production
npm run lint    # Lint code
```
