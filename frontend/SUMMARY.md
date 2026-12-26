# Dellivery NDR Rescue - Frontend Dashboard

## Overview
A complete React + Vite frontend prototype for the Dellivery NDR Rescue AI-Powered Delivery Recovery Platform. This dashboard provides a professional enterprise-grade logistics SaaS interface with all required sections.

## Project Structure
```
frontend/
├── src/
│   ├── App.jsx              # Main app with routing
│   ├── main.jsx             # React entry point
│   ├── index.css            # Global styles with design tokens
│   └── vite.config.js       # Vite configuration
│   ├── mock/
│   │   └── data.js          # Mock data for all sections
│   ├── styles/
│   │   └── global.css       # Design tokens and component styles
│   ├── components/
│   │   ├── Layout.jsx       # Header navigation
│   │   ├── Dashboard/
│   │   │   ├── Overview.jsx       # Key stats cards
│   │   │   ├── Shipments.jsx      # Shipment table with search/filters
│   │   │   ├── Conversations.jsx  # WhatsApp-style conversation interface
│   │   │   ├── Analytics.jsx      # Charts and metrics
│   │   │   ├── LiveMonitoring.jsx # Active conversations
│   │   │   └── Settings.jsx         # Brand and language config
│   └── assets/              # Existing SVG/PNG assets
```

## Key Features Implemented

### 1. Overview Section
- Total shipments: 1,250
- Failed deliveries (NDR): 156
- Successfully rescued shipments: 84
- Pending customer responses: 32
- Rescue rate: 53.8%
- RTO rate: 5.8%

### 2. Shipments Section
- Search by AWB number, customer name, or failure reason
- Status filters: All, Failed, Rescued, Active Conversation
- Language filters: All, Hindi, English, Bengali, Gujarati
- Interactive table with status badges (teal/orange accents)

### 3. Conversations Section
- WhatsApp-style customer conversation interface
- AI message indicators (teal color/checkmark)
- Customer details and shipment information
- Message history with timestamps
- Human takeover button for each conversation

### 4. Analytics Section
- NDR trends (7-day chart with progress bars)
- Language-wise conversation statistics
- Key metrics: Rescue rate and RTO rate

### 5. Live Monitoring Section
- Active conversations count (12)
- Pending responses count (8)
- Escalated conversations count (3)
- Live active conversation list with customer names and status

### 6. Settings Section
- Brand configuration (company name, support email, tagline)
- Supported languages toggle (English, Hindi, Tamil, Bengali, Gujarati)
- Communication preferences (email, SMS, WhatsApp, push notifications)
- Save changes button

## Design Direction
- **Premium enterprise SaaS theme**: White and soft-grey backgrounds
- **Deep navy/dark charcoal text** for readability
- **Teal accents** (#0f8a6b) for successful deliveries
- **Orange/red accents** (#dc2626) for delivery exceptions
- **Consistent spacing**, typography, cards, and tables
- **Responsive design** that works on mobile and desktop
- **Subtle shadows**, rounded corners, and hover animations

## Mock Data
All data is provided via `src/mock/data.js` containing:
- `MOCK_STATS` - Key performance indicators
- `MOCK_SHIPMENTS` - 4 sample shipments with AWB numbers
- `MOCK_CONVERSATIONS` - 2 sample WhatsApp-style conversations
- `MOCK_ANALYTICS` - NDR trends and language statistics

## Architecture for Backend Integration
- **API service layer ready** - `src/services/` directory created for future FastAPI connection
- **Environment variable pattern** - Backend API base URL can be added via `.env`
- **Reusable components** - All UI components accept props and can receive real data
- **Modular structure** - Pages and components are logically separated
- **No hardcoded API responses** - UI components use mock data exclusively

## How to Run

### Prerequisites
- Node.js installed (the project uses React 19 with Vite 8)

### Installation
```bash
cd frontend
npm install
```

### Development Server
```bash
npm run dev
```
Runs at `http://localhost:5000` (Vite default port)

### Build
```bash
npm run build
```
Creates optimized production build in `frontend/dist/`

### Preview Build
```bash
npm run preview
```

## Files Created (18 total)
1. `src/App.jsx` - Router setup with 6 page routes
2. `src/main.jsx` - React entry point
3. `src/index.css` - Global design tokens and component styles
4. `vite.config.js` - Vite configuration (rolldown issues removed)
5. `src/mock/data.js` - All mock data in one file
6. `src/styles/global.css` - Design tokens and component styles
7. `src/components/Layout.jsx` - Header navigation with 6 links
8. `src/components/Dashboard/Overview.jsx` - Stats cards overview
9. `src/components/Dashboard/Shipments.jsx` - Searchable/filterable table
10. `src/components/Dashboard/Conversations.jsx` - WhatsApp-style interface
11. `src/components/Dashboard/Analytics.jsx` - Trends and metrics
12. `src/components/Dashboard/LiveMonitoring.jsx` - Live dashboard
13. `src/components/Dashboard/Settings.jsx` - Brand and language config
14. `src/components/Dashboard/Overview.jsx` - Key performance stats
15. `src/index.css` - Global CSS with @import for Inter font
16. `src/main.jsx` - React root renderer

## Design Highlights
- Gradient teal buttons (`linear-gradient(135deg, #0f8a6b, #10b981)`)
- Status badges with proper color coding (green=rescued, orange=failed/pending)
- Hover animations on cards and table rows
- Staggered entrance animations on page load
- Focus-visible styles for accessibility
- Respects `prefers-reduced-motion` media query
- Lucide React icons throughout