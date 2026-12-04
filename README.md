# 🧠 Multimodal RAG Application

A full-stack **Multimodal Retrieval-Augmented Generation (RAG)** application that allows users to upload, search, and interact with different types of content, including text documents, PDFs, images, audio, and videos.

The application combines AI-powered embeddings, vector search, and Large Language Models (LLMs) to retrieve relevant information and generate context-aware responses.

## 🌐 Live Demo

🚀 **Try the application here:**

[https://multimodal-rag-app-nu.vercel.app/](https://multimodal-rag-app-nu.vercel.app/)

## ✨ Key Features

- **Multimodal File Upload:** Upload text files, PDFs, images, audio, and video files.
- **AI-Powered Embeddings:** Generate semantic embeddings using Google's Gemini Embedding model.
- **Vector Search:** Store and retrieve embeddings using MongoDB Atlas Vector Search.
- **AI Chat:** Ask questions about uploaded content and receive context-aware responses.
- **Semantic File Search:** Search for relevant content using natural-language queries.
- **Cloud Storage:** Store original uploaded files using AWS S3.
- **File Management:** View and manage uploaded files.
- **Full-Stack Deployment:** React frontend deployed on Vercel and FastAPI backend deployed on Render.

## 🏗️ Technology Stack

| Component | Technology |
|---|---|
| Frontend | React.js |
| Frontend Build Tool | Vite |
| Backend | Python, FastAPI |
| Embedding Model | Google Gemini Embeddings |
| LLM | Anthropic Claude |
| Vector Database | MongoDB Atlas Vector Search |
| Cloud Storage | AWS S3 |
| Frontend Deployment | Vercel |
| Backend Deployment | Render |

## 🔄 Application Workflow

1. **Upload:** The user uploads a supported file through the web interface.
2. **Processing:** The backend processes the uploaded content according to its media type.
3. **Embedding Generation:** Gemini generates vector embeddings for semantic representation.
4. **Vector Storage:** Embeddings and associated metadata are stored in MongoDB Atlas.
5. **File Storage:** Original uploaded files are stored in AWS S3.
6. **Retrieval:** A user's query is converted into an embedding and matched against stored vectors.
7. **Response Generation:** Relevant retrieved context is passed to Anthropic Claude to generate a response.

## 🧩 Architecture

```text
                 USER
                   |
                   v
          React + Vite Frontend
             (Vercel)
                   |
                   v
            FastAPI Backend
              (Render)
                   |
          +--------+--------+
          |        |        |
          v        v        v
       Gemini   MongoDB    AWS S3
     Embeddings  Atlas    File Storage
          |    Vector DB
          |        |
          +----+---+
               |
               v
        Relevant Retrieval
               |
               v
        Anthropic Claude
               |
               v
        Contextual Answer
               |
               v
          React Frontend
```

## 📁 Project Structure

```text
Multimodal-RAG-App/
│
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── config.py
│   │   └── routes/
│   │       ├── upload.py
│   │       ├── files.py
│   │       ├── chat.py
│   │       └── file_search.py
│   │
│   ├── requirements.txt
│   └── .env.example
│
├── frontend/
│   ├── src/
│   │   └── App.jsx
│   ├── package.json
│   ├── vite.config.js
│   └── .env.example
│
├── render.yaml
└── README.md
```

## ⚙️ Local Installation and Setup

### Prerequisites

- Python 3.11
- Node.js and npm
- MongoDB Atlas account
- Google Gemini API key
- Anthropic API key
- AWS account with an S3 bucket

### 1. Clone the Repository

```bash
git clone https://github.com/upendar-duggineni/Multimodal-RAG-App.git

cd Multimodal-RAG-App
```

### 2. Backend Setup

```bash
cd backend

python -m venv venv
```

Activate the virtual environment.

**Windows:**

```bash
venv\Scripts\activate
```

**macOS / Linux:**

```bash
source venv/bin/activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Create a `.env` file using `.env.example` and configure the required environment variables.

### 3. Backend Environment Variables

Configure the following variables in `backend/.env`:

```env
ENVIRONMENT=development

FRONTEND_ORIGINS=http://localhost:5173

GEMINI_API_KEY=your_gemini_api_key
ANTHROPIC_API_KEY=your_anthropic_api_key

MONGODB_URI=your_mongodb_connection_string

AWS_ACCESS_KEY_ID=your_aws_access_key
AWS_SECRET_ACCESS_KEY=your_aws_secret_key
AWS_REGION=ap-south-1
S3_BUCKET=your_s3_bucket_name
```

**Important:** Never commit your `.env` file or expose API keys in the frontend.

### 4. Start the Backend

From the `backend` directory:

```bash
uvicorn app.main:app --reload
```

Backend URL:

```text
http://localhost:8000
```

API documentation:

```text
http://localhost:8000/docs
```

### 5. Frontend Setup

Open another terminal:

```bash
cd frontend

npm install
```

Create a `.env` file using `.env.example`:

```env
VITE_API_BASE_URL=http://localhost:8000
```

Start the frontend:

```bash
npm run dev
```

Frontend URL:

```text
http://localhost:5173
```

## ☁️ Deployment

The application is deployed using the following services:

| Service | Platform |
|---|---|
| Frontend | Vercel |
| Backend | Render |
| Vector Database | MongoDB Atlas |
| File Storage | AWS S3 |

### Deployment Configuration

**Vercel**

- Framework: Vite
- Root Directory: `frontend`
- Build Command: `npm run build`
- Output Directory: `dist`
- Environment Variable: `VITE_API_BASE_URL` (your Render backend URL)

**Render**

- Root Directory: `backend`
- Build Command: `pip install -r requirements.txt`
- Start Command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- Health Check: `/health`

Configure `FRONTEND_ORIGINS` on Render with your deployed Vercel frontend URL.

## 🔐 Security Considerations

- Store API keys and credentials in environment variables.
- Never expose private API keys through frontend environment variables.
- Keep `.env` files out of GitHub.
- Configure CORS to allow only trusted frontend origins.
- Use appropriately restricted AWS IAM permissions for S3 access.

## 🎯 Project Objective

The main objective of this project is to demonstrate how Retrieval-Augmented Generation can be extended beyond traditional text-based applications to support multiple content types.

By combining embeddings, vector databases, cloud storage, and LLM-based generation, this application provides a foundation for building intelligent systems that can search and retrieve information from diverse media.

## 👨‍💻 Author

**Upendar Duggineni**

GitHub: [https://github.com/upendar-duggineni](https://github.com/upendar-duggineni)

---

⭐ If you find this project interesting, consider giving the repository a star!
