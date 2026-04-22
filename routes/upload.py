from flask import Blueprint, request, jsonify
from utils.parser import extract_text
from supabase import create_client
from dotenv import load_dotenv
import hashlib
import uuid
import os
from utils.chunker import chunk_text
from utils.embedder import embed_chunks
from utils.auth import require_auth
from utils.pii import mask_pii, detect_pii

load_dotenv()

upload_bp = Blueprint('upload', __name__)

supabase = create_client(
    os.getenv('SUPABASE_URL'),
    os.getenv('SUPABASE_SERVICE_KEY')
)

@upload_bp.route('/upload', methods=['POST'])
@require_auth
def upload_document():
    
    if 'file' not in request.files:
        return jsonify({'error': 'No file provided'}), 400

    file = request.files['file']
    user_id = request.user_id 

    if not user_id:
        return jsonify({'error': 'Missing user id'}), 401

    # 2 — read file bytes
    file_bytes = file.read()
    
    # check file size
    if len(file_bytes) > 25 * 1024 * 1024:
        return jsonify({'error': 'File too large. Maximum size is 25MB.'}), 413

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

    # detect PII in the document and warn the user
    pii_found = detect_pii(text)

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
        'text_length': len(text),
        'chunks': len(chunks),
        'pii_detected': pii_found 
    }), 201
@upload_bp.route('/documents', methods=['GET'])
@require_auth
def get_documents():
    user_id = request.user_id
    if not user_id:
        return jsonify({'error': 'Missing user id'}), 401

    docs = supabase.table('documents') \
        .select('*') \
        .eq('user_id', user_id) \
        .order('created_at', desc=True) \
        .execute()

    return jsonify({'documents': docs.data}), 200


@upload_bp.route('/documents/<document_id>/star', methods=['PATCH'])
@require_auth
def toggle_star(document_id):
    user_id = request.user_id
    data = request.get_json()
    starred = data.get('starred', False)

    supabase.table('documents') \
        .update({'starred': starred}) \
        .eq('id', document_id) \
        .eq('user_id', user_id) \
        .execute()

    return jsonify({'starred': starred}), 200

@upload_bp.route('/documents/<document_id>', methods=['DELETE'])
@require_auth
def delete_document(document_id):
    user_id = request.user_id

    # confirm document belongs to this user
    doc = supabase.table('documents') \
        .select('file_path') \
        .eq('id', document_id) \
        .eq('user_id', user_id) \
        .execute()

    if not doc.data:
        return jsonify({'error': 'Document not found'}), 404

    file_path = doc.data[0]['file_path']

    # 1 — delete chunks
    supabase.table('document_chunks') \
        .delete() \
        .eq('document_id', document_id) \
        .execute()

    # 2 — delete messages first then sessions
    sessions = supabase.table('chat_sessions') \
        .select('id') \
        .eq('document_id', document_id) \
        .execute()

    for session in sessions.data:
        supabase.table('messages') \
            .delete() \
            .eq('session_id', session['id']) \
            .execute()

    supabase.table('chat_sessions') \
        .delete() \
        .eq('document_id', document_id) \
        .execute()

    # 3 — delete file from storage
    supabase.storage.from_('documents').remove([file_path])

    # 4 — delete document record
    supabase.table('documents') \
        .delete() \
        .eq('id', document_id) \
        .eq('user_id', user_id) \
        .execute()

    return jsonify({'message': 'Document deleted'}), 200