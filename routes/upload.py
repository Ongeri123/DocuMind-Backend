from flask import Blueprint, request, jsonify
from utils.parser import extract_text
from supabase import create_client
from dotenv import load_dotenv
import hashlib
import uuid
import os
from utils.chunker import chunk_text
from utils.embedder import embed_chunks

load_dotenv()

upload_bp = Blueprint('upload', __name__)

supabase = create_client(
    os.getenv('SUPABASE_URL'),
    os.getenv('SUPABASE_SERVICE_KEY')
)

@upload_bp.route('/upload', methods=['POST'])
def upload_document():
    
    if 'file' not in request.files:
        return jsonify({'error': 'No file provided'}), 400

    file = request.files['file']
    user_id = request.headers.get('X-User-Id')

    if not user_id:
        return jsonify({'error': 'Missing user id'}), 401

    # 2 — read file bytes
    file_bytes = file.read()

    # 3 — check for duplicates via hash
    doc_hash = hashlib.md5(file_bytes).hexdigest()

    existing = supabase.table('documents') \
        .select('id') \
        .eq('doc_hash', doc_hash) \
        .eq('user_id', user_id) \
        .execute()

    if existing.data:
        return jsonify({
            'message': 'Document already processed',
            'document_id': existing.data[0]['id']
        }), 200

    # 4 — upload raw file to Supabase Storage
    file_path = f"{user_id}/{uuid.uuid4()}.pdf"

    supabase.storage.from_('documents').upload(
        file_path,
        file_bytes,
        {'content-type': 'application/pdf'}
    )

    # 5 — extract text
    text = extract_text(file_bytes)

    if not text:
        return jsonify({'error': 'Could not extract text from document'}), 422

    # 6 — save document record to DB
    doc = supabase.table('documents').insert({
        'user_id': user_id,
        'filename': file.filename,
        'file_path': file_path,
        'doc_hash': doc_hash,
        'status': 'extracted'
}).execute()

    document_id = doc.data[0]['id']

    # 5b — chunk the text and embed each chunk
    print("Starting chunking...")
    chunks = chunk_text(text)
    print(f"Text split into {len(chunks)} chunks")

    print("Starting embedding...")
    embeddings = embed_chunks(chunks)
    print(f"Generated {len(embeddings)} embeddings")

    # 5c — store chunks + embeddings in pgvector
    print("Starting chunk storage...")
    for i, (chunk, embedding) in enumerate(zip(chunks, embeddings)):
        print(f"Inserting chunk {i}...")
        supabase.table('document_chunks').insert({
            'document_id': document_id,
            'user_id': user_id,
            'content': chunk,
            'embedding': embedding,
            'chunk_index': i
        }).execute()
        print(f"Chunk {i} inserted")

    print("All chunks stored in pgvector")

    return jsonify({
        'message': 'Document uploaded and text extracted',
        'document_id': document_id,
        'text_length': len(text)
    }), 201
