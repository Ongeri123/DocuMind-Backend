# DocuMind — Backend API

AI-powered document intelligence platform built with Flask and Supabase.

## Tech Stack

- **Framework:** Flask + Gunicorn
- **Database:** Supabase PostgreSQL + pgvector
- **Embeddings:** Gemini gemini-embedding-001
- **LLM:** Groq LLaMA 3.3
- **Auth:** Supabase Auth + JWT ES256
- **Storage:** Supabase Storage
- **Deployment:** Render

## Local Setup

```bash
git clone https://github.com/yourusername/documind-backend.git
cd documind-backend
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
Frontend repo https://github.com/Ongeri123/DocuMind-Frontend.git
```

Create a `.env` file:
SUPABASE_URL=
SUPABASE_SERVICE_KEY=
GEMINI_API_KEY=
GROQ_API_KEY=
SUPABASE_JWT_SECRET=
FLASK_ENV=development

## Supabase Setup

Run this in Supabase SQL editor

```sql
-- Enable pgvector
CREATE EXTENSION IF NOT EXISTS vector;

-- Documents table
CREATE TABLE documents (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
  filename TEXT NOT NULL,
  file_path TEXT NOT NULL,
  doc_hash TEXT,
  starred BOOLEAN DEFAULT FALSE,
  status TEXT DEFAULT 'processing',
  created_at TIMESTAMPTZ DEFAULT NOW(),
  CONSTRAINT documents_doc_hash_user_unique UNIQUE (doc_hash, user_id)
);

-- Document chunks with vector column
CREATE TABLE document_chunks (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  document_id UUID NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
  user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
  content TEXT NOT NULL,
  embedding vector(3072),
  chunk_index INTEGER,
  created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Chat sessions
CREATE TABLE chat_sessions (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
  document_id UUID NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
  created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Messages
CREATE TABLE messages (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  session_id UUID NOT NULL REFERENCES chat_sessions(id) ON DELETE CASCADE,
  role TEXT CHECK (role IN ('user', 'assistant')) NOT NULL,
  content TEXT NOT NULL,
  created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Vector similarity search function
CREATE OR REPLACE FUNCTION match_documents(
  query_embedding vector(3072),
  match_count int,
  user_id uuid,
  document_id uuid
)
RETURNS TABLE(content text, similarity float)
AS $$
  SELECT content, 1 - (embedding <=> query_embedding) AS similarity
  FROM document_chunks
  WHERE document_chunks.user_id = match_documents.user_id
  AND document_chunks.document_id = match_documents.document_id
  ORDER BY embedding <=> query_embedding
  LIMIT match_count;
$$ LANGUAGE sql SECURITY DEFINER;

-- Enable RLS
ALTER TABLE documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE document_chunks ENABLE ROW LEVEL SECURITY;
ALTER TABLE chat_sessions ENABLE ROW LEVEL SECURITY;
ALTER TABLE messages ENABLE ROW LEVEL SECURITY;

-- RLS Policies
CREATE POLICY "users_own_documents" ON documents FOR ALL USING (auth.uid() = user_id);
CREATE POLICY "users_own_chunks" ON document_chunks FOR ALL USING (auth.uid() = user_id);
CREATE POLICY "users_own_sessions" ON chat_sessions FOR ALL USING (auth.uid() = user_id);
CREATE POLICY "users_own_messages" ON messages FOR ALL
USING (session_id IN (SELECT id FROM chat_sessions WHERE user_id = auth.uid()));
```

Run:

```bash
python app.py
```

## API Routes

| Method | Endpoint | Description |
| --- | --- | --- |
| POST | /api/upload | Upload and process PDF |
| GET | /api/documents | List user documents |
| DELETE | /api/documents/:id | Delete document |
| POST | /api/chat | RAG chat with SSE streaming |
| POST | /api/sessions | Create chat session |
| GET | /api/sessions/all | List all sessions |

## Deployment

Hosted on Render. Auto-deploys from GitHub on push to main.

> First request may take ~30 seconds on free tier cold start.

## Demo

[Live API](https://documind-backend-qgrk.onrender.com)
