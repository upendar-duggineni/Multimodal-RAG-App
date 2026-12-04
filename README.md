# Multimodal RAG App

[![CI](https://github.com/upendar-duggineni/Multimodal-RAG-App/actions/workflows/ci.yml/badge.svg)](https://github.com/upendar-duggineni/Multimodal-RAG-App/actions/workflows/ci.yml)

A multimodal retrieval-augmented generation application for indexing and searching text, PDFs, images, audio, and video.

## Planned stack

- **Frontend:** React + Vite
- **API:** Python + FastAPI
- **Embeddings:** Google Gemini Embedding 2, configured for 768 dimensions
- **Vector database:** MongoDB Atlas Vector Search (cosine similarity)
- **Original media:** AWS S3
- **Grounded chat:** Anthropic Claude

## Core workflow

1. Upload supported files through the web app.
2. Validate file type, size, duration/page count, and per-type file quota in both frontend and backend.
3. Store the original file in S3 under `rag-demo/<your-name>/<random-id>.<ext>`.
4. Extract and chunk text/PDF content (approximately 500 words per chunk with 50-word overlap); embed image, audio, and video content directly with Gemini Embedding 2.
5. Store 768-dimensional vectors and file metadata in MongoDB Atlas.
6. Retrieve similar content for text queries or an attached-file similarity query.
7. Use Claude to compose answers grounded in retrieved text and return media previews/links for matching files.

## Supported uploads

| Type | Formats | Maximum size | Additional limit |
|---|---|---:|---|
| Text | .txt | 1 MB | 20 files |
| PDF | .pdf | 10 MB | 50 pages; 20 files |
| Image | .png, .jpg, .jpeg, .webp | 5 MB | 20 files |
| Audio | .mp3, .wav | 10 MB | 60 seconds; 20 files |
| Video | .mp4 | 20 MB | 30 seconds; 20 files |

The backend is authoritative for validation. Limits should be checked before upload and clear errors returned when a file is rejected.

## Repository layout

```
frontend/                 React + Vite application
backend/
  app/
    routes/               Upload, search, chat, and file endpoints
    services/             Gemini, MongoDB, S3, Claude integrations
    processors/           Text/PDF and media validation/processing
    utils/                Chunking and shared helpers
    main.py               FastAPI entry point
  requirements.txt
  .env.example
.env.example              Frontend-safe public configuration example
.gitignore
README.md
```

## Configuration

Create a local `backend/.env` from `backend/.env.example`. Never commit real credentials.

Required backend settings will include:

- `GEMINI_API_KEY`
- `ANTHROPIC_API_KEY`
- `MONGODB_URI`
- `MONGODB_DATABASE=rag_assignment`
- `MONGODB_COLLECTION=items`
- `MONGODB_VECTOR_INDEX=vector_index`
- `AWS_ACCESS_KEY_ID`
- `AWS_SECRET_ACCESS_KEY`
- `AWS_REGION`
- `S3_BUCKET`
- `S3_USER_PREFIX=rag-demo/<your-name>/`
- `FRONTEND_ORIGINS`
- `SIMILARITY_THRESHOLD`

Use placeholders only in example files. If a credential was ever pasted into chat, source control, or logs, revoke/rotate it and replace it with a new secret.

## MongoDB Atlas vector index

Create a Vector Search index on the configured collection with:

- Index name: `vector_index`
- Vector field: `embedding`
- Dimensions: `768`
- Similarity: `cosine`

Each stored vector should retain its file ID, filename, media type, S3 URL, chunk index (when applicable), extracted text (when applicable), and creation/expiry timestamps. Tune the score cutoff using relevant and irrelevant test queries; vector scores are not probabilities.

## S3 access and retention

Upload objects using `put_object(Bucket=..., Key=..., Body=..., ContentType=...)`. Do not send an ACL parameter. Public preview URLs require the bucket owner to configure an appropriate bucket policy/public-access settings; an upload-only IAM key cannot configure those settings.

The assignment's upload-only credentials may not have permission to list or delete objects. Configure a bucket lifecycle rule with the bucket administrator to expire objects under `rag-demo/` after 7 days. MongoDB documents should also have an expiry field and TTL index; MongoDB TTL does not delete S3 objects.

## Local development

### Backend

```bash
cd backend
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Set the frontend API base URL to the local FastAPI server (for example, `http://localhost:8000`) using a Vite environment variable. Only non-secret public configuration belongs in frontend environment variables.

## Deployment

- Deploy the FastAPI backend as a Render Web Service.
- Deploy the React/Vite frontend on Vercel.
- Configure MongoDB Atlas network access and the vector index.
- Configure S3 bucket policy and the 7-day lifecycle rule with the bucket administrator.
- Set backend secrets in the Render environment dashboard and the public API base URL in Vercel.
- Configure FastAPI CORS to allow the deployed Vercel origin.

## Acceptance checks

- Upload one valid file of each supported type and confirm each appears in the sidebar.
- Refresh the page and confirm the sidebar is populated from MongoDB.
- Search for a known subject (for example, "cats") and confirm relevant results are returned with suitable media previews.
- Search for an unrelated subject and confirm the score threshold suppresses irrelevant matches.
- Attach an image and verify image-to-image similarity results.
- Confirm oversized, over-duration, over-page-count, unsupported, and over-quota uploads are rejected with clear messages.
- Confirm no secrets are present in tracked files or Git history.

## Project status

Core upload, indexing, library, text-chat, and file-similarity API routes plus the React workspace are now scaffolded. External service credentials, Atlas index creation, integration testing, and deployment configuration still need to be completed.

## API endpoints

- `GET /health` — backend health check
- `GET /api/files` — list indexed files for the sidebar
- `POST /api/upload` — validate, store, embed, and index a file (multipart field: `file`)
- `POST /api/search` — vector search (JSON body: `{"message":"..." }`)
- `POST /api/chat` — retrieve context and generate a grounded Claude answer
- `POST /api/search/file` — attach a supported file and find similar indexed items

## Create the vector index

From the `backend` directory after setting `backend/.env`:

```bash
python -m scripts.create_vector_index
```

If your MongoDB Atlas cluster does not allow index creation through the database user, create a Vector Search index in the Atlas UI with the index name and definition described above. Wait until its status is READY before trying a search.

## Important deployment prerequisites

1. Set all backend secrets in Render's environment settings; do not add them to Vercel or any `VITE_*` variable.
2. Set `FRONTEND_ORIGINS` to the exact deployed Vercel origin (no trailing path).
3. Confirm the MongoDB Atlas network access rule allows the deployed backend and that the vector index is READY.
4. Confirm the S3 bucket policy allows the intended public reads if browser previews are required. The app deliberately does not set object ACLs.
5. Ask the bucket administrator to apply the 7-day S3 lifecycle expiration rule for the `rag-demo/` prefix. The app's MongoDB TTL index handles database records only.
6. In Vercel, set the project root directory to `frontend` and add `VITE_API_BASE_URL` with the deployed Render service URL.

## Current implementation notes

- Text and PDF are split into overlapping 500-word chunks (50-word overlap).
- Image and audio files are embedded as media inputs; video indexing stores each returned segment/frame embedding so matching can find relevant portions.
- Similarity results are filtered by `SIMILARITY_THRESHOLD`; tune this against your own relevant and irrelevant examples.
- Video duration validation uses OpenCV metadata. Verify MP4 decoding works in the deployment environment.
- Scanned PDFs without an extractable text layer currently need OCR support, which is not included yet.
