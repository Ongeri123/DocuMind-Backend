from flask import Blueprint, request, jsonify, Response
from supabase import create_client
from utils.embedder import embed_chunks
from utils.chat import stream_chat_with_context
from dotenv import load_dotenv
import os
import json

load_dotenv()

chat_bp = Blueprint('chat', __name__)

supabase = create_client(
    os.getenv('SUPABASE_URL'),
    os.getenv('SUPABASE_SERVICE_KEY')
)

@chat_bp.route('/sessions', methods=['POST'])
def create_session():
    data = request.get_json()
    document_id = data.get('document_id')
    user_id = request.headers.get('X-User-Id')

    if not document_id or not user_id:
        return jsonify({'error': 'Missing document_id or user_id'}), 400

    session = supabase.table('chat_sessions').insert({
        'user_id': user_id,
        'document_id': document_id
    }).execute()

    return jsonify({
        'session_id': session.data[0]['id']
    }), 201


@chat_bp.route('/sessions/<session_id>/messages', methods=['GET'])
def get_messages(session_id):
    messages = supabase.table('messages') \
        .select('*') \
        .eq('session_id', session_id) \
        .order('created_at') \
        .execute()

    return jsonify({'messages': messages.data}), 200


@chat_bp.route('/chat', methods=['POST'])
def chat():
    data = request.get_json()

    question = data.get('question')
    document_id = data.get('document_id')
    session_id = data.get('session_id')
    user_id = request.headers.get('X-User-Id')

    if not question or not document_id or not user_id:
        return jsonify({'error': 'Missing question, document_id or user_id'}), 400

    # save user message
    if session_id:
        supabase.table('messages').insert({
            'session_id': session_id,
            'role': 'user',
            'content': question
        }).execute()

    # embed question
    question_embedding = embed_chunks([question])[0]

    # similarity search
    result = supabase.rpc('match_documents', {
        'query_embedding': question_embedding,
        'match_count': 5,
        'user_id': user_id,
        'document_id': document_id
    }).execute()

    if not result.data:
        return jsonify({'answer': 'No relevant content found in this document.'}), 200

    context_chunks = [row['content'] for row in result.data]

    # stream and save assistant answer
    def generate():
        full_answer = []

        for chunk in stream_chat_with_context(question, context_chunks):
            if chunk.startswith('data: ') and '[DONE]' not in chunk:
                try:
                    token_data = json.loads(chunk.replace('data: ', '').strip())
                    full_answer.append(token_data.get('token', ''))
                except:
                    pass
            yield chunk

        # save assistant answer after streaming completes
        if session_id:
            supabase.table('messages').insert({
                'session_id': session_id,
                'role': 'assistant',
                'content': ''.join(full_answer)
            }).execute()

    return Response(
        generate(),
        mimetype='text/event-stream',
        headers={
            'Cache-Control': 'no-cache',
            'X-Accel-Buffering': 'no'
        }
    )
