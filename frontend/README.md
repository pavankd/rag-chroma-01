# RAG Assistant UI

Web front end for the RAG backend (`api.py`). Built with Next.js, React and TypeScript.

## Run

Start the API from the project root first (`uv run uvicorn api:create_app --factory --reload`), then:

```bash
npm install
npm run dev     # http://localhost:3000
```

Requests to `/api/*` are proxied to the API. Set `BACKEND_URL` if it does not run on `http://127.0.0.1:8000`.

## Layout

- `app/` — page, layout and global styles
- `components/` — header, sidebar, documents panel, message list, composer
- `hooks/useChat.ts` — chat history, request status, send flow
- `hooks/useDocuments.ts` — document list, upload, indexing, selection
- `lib/api.ts` — typed API client and error handling
- `lib/types.ts` — request and response types (mirror `api.py`)

## Scripts

- `npm run dev` — development server
- `npm run build` / `npm start` — production build and server
- `npm run lint` — ESLint
