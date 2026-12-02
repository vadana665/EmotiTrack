# EmotiTrack frontend

React 18 + Vite single-page app. Charts use Recharts plus a custom SVG Plutchik wheel.

```bash
cd frontend
cp .env.example .env        # VITE_API_URL=http://localhost:8000
npm install
npm run dev                 # http://localhost:5173
npm run build               # production build in dist/
```

The backend must be running (`cd backend && uvicorn app.main:app --reload`) and its
`CORS_ORIGINS` must include the frontend origin.

## Structure

| Path | Contents |
| --- | --- |
| `src/services/api.js` | Axios client, JWT header interceptor, 401 handling, error-message helper, one function per endpoint |
| `src/context/AuthContext.jsx` | Session state (login, logout, current user, role) |
| `src/hooks/` | `useAsync` (loading/error state), `useHealth` (backend/demo status) |
| `src/components/` | Layout, Sidebar, ProtectedRoute, EmotionBadge, DemoBanner, Disclaimer, CrisisResources, AnalysisResult, SharedInsightView, feedback states |
| `src/charts/` | PlutchikWheel, DistributionChart, TimelineChart, WeeklyChart, ConfidenceBars |
| `src/pages/` | Login, Register, Dashboard, Journal (write), JournalHistory, JournalAnalysis, Trends, Triggers, Chat, SharedInsights, Profile |

## Roles

* **Journal user:** all pages. Sharing page lets the user tick *Emotion trends*,
  *Recurring themes*, *Weekly summary* and *Selected journal entry*, preview, and
  confirm before anything is shared. Shares can be revoked.
* **Therapist:** only *Shared with me* and *Profile*. Each section is labelled
  "AI-generated insight" or "User-written content".

## Security notes

* No API keys exist in the frontend; OpenAI/Pinecone are called only by the backend.
* The JWT is kept in `sessionStorage` (cleared when the tab closes) and sent as a
  Bearer header. For production, consider an httpOnly cookie flow.
* Demo results are always labelled with a "Demo Mode" banner or tag.
