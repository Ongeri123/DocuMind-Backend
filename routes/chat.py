from flask import Blueprint, request, jsonify, Response
from supabase import create_client
from utils.embedder import embed_chunks
from utils.chat import stream_chat_with_context
from dotenv import load_dotenv
import os

load_dotenv()

chat_bp = Blueprint('chat', __name__)

supabase = create_client(
    os.getenv('SUPABASE_URL'),
    os.getenv('SUPABASE_SERVICE_KEY')
)

@chat_bp.route('/chat', methods=['POST'])
def chat():
    data = request.get_json()

    question = data.get('question')
    document_id = data.get('document_id')
    user_id = request.headers.get('X-User-Id')

    if not question or not document_id or not user_id:
        return jsonify({'error': 'Missing question, document_id or user_id'}), 400

    # 1 — embed the question
    question_embedding = embed_chunks([question])[0]

    # 2 — find most similar chunks in pgvector
    result = supabase.rpc('match_documents', {
        'query_embedding': question_embedding,
        'match_count': 5,
        'user_id': user_id,
        'document_id': document_id
    }).execute()

    if not result.data:
        return jsonify({'answer': 'No relevant content found in this document.'}), 200

    # 3 — extract chunk content
    context_chunks = [row['content'] for row in result.data]

    # 4 — return a streaming SSE response
    # Response() keeps the connection open and streams data as it comes
    # mimetype='text/event-stream' tells the client this is an SSE stream
    return Response(
        stream_chat_with_context(question, context_chunks),
        mimetype='text/event-stream',
        headers={
            'Cache-Control': 'no-cache',
            'X-Accel-Buffering': 'no'  # prevents nginx from buffering the stream
        }
    )