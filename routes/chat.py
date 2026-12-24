from flask import Blueprint, request, jsonify, Response
from supabase import create_client
from utils.embedder import embed_chunks
from utils.chat import stream_chat_with_context
from utils.auth import require_auth
from utils.pii import mask_pii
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
@require_auth
def create_session():
    data = request.get_json()
    document_id = data.get('document_id')
    user_id = request.user_id

    if not document_id or not user_id:
        return jsonify({'error': 'Missing document_id or user_id'}), 400
    # check if session already exists for this document
    existing = supabase.table('chat_sessions') \
    .select('id') \
    .eq('user_id', user_id) \
    .eq('document_id', document_id) \
    .limit(1) \
    .execute()
    
    if existing.data:
        #reuse existing session
        return jsonify({
            'session_id': existing.data[0]['id']
        }), 200
    # if doesnt exist create new one
    session = supabase.table('chat_sessions').insert({
        'user_id': user_id,
        'document_id': document_id
    }).execute()

    return jsonify({
        'session_id': session.data[0]['id']
    }), 201


@chat_bp.route('/sessions/<session_id>/messages', methods=['GET'])
@require_auth
def get_messages(session_id):
    messages = supabase.table('messages') \
        .select('*') \
        .eq('session_id', session_id) \
        .order('created_at') \
        .execute()

    return jsonify({'messages': messages.data}), 200


@chat_bp.route('/chat', methods=['POST'])
@require_auth
def chat():
    data = request.get_json()

    question = data.get('question')
    document_id = data.get('document_id')
    session_id = data.get('session_id')
    user_id = request.user_id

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

    context_chunks = [mask_pii(row['content']) for row in result.data]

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
@chat_bp.route('/sessions/all', methods=['GET'])
@require_auth
def get_all_sessions():
    user_id = request.user_id
    if not user_id:
        return jsonify({'error': 'Missing user id'}), 401

    sessions = supabase.table('chat_sessions') \
        .select('*, documents(filename)') \
        .eq('user_id', user_id) \
        .order('created_at', desc=True) \
        .execute()

    return jsonify({'sessions': sessions.data}), 200

@chat_bp.route('/sessions/<session_id>', methods=['DELETE'])
@require_auth
def delete_session(session_id):
    user_id = request.user_id

    # confirm session belongs to this user
    session = supabase.table('chat_sessions') \
        .select('id') \
        .eq('id', session_id) \
        .eq('user_id', user_id) \
        .execute()

    if not session.data:
        return jsonify({'error': 'Session not found'}), 404

    # 1 — delete messages first
    supabase.table('messages') \
        .delete() \
        .eq('session_id', session_id) \
        .execute()

    # 2 — delete session
    supabase.table('chat_sessions') \
        .delete() \
        .eq('id', session_id) \
        .eq('user_id', user_id) \
        .execute()

    return jsonify({'message': 'Session deleted'}), 200
@chat_bp.route('/documents/<document_id>/export', methods=['POST'])
@require_auth
def export_document(document_id):
    data = request.get_json()
    export_type = data.get('type', 'masked')
    session_id = data.get('session_id')
    user_id = request.user_id

    # get all chunks ordered by index
    chunks = supabase.table('document_chunks') \
        .select('content, chunk_index') \
        .eq('document_id', document_id) \
        .eq('user_id', user_id) \
        .order('chunk_index') \
        .execute()

    if not chunks.data:
        return jsonify({'error': 'Document not found'}), 404

    full_text = '\n\n'.join([c['content'] for c in chunks.data])

    if export_type == 'full':
        content = full_text

    elif export_type == 'masked':
        from utils.pii import mask_pii
        content = mask_pii(full_text)

    elif export_type == 'summary':
        messages = supabase.table('messages') \
            .select('role, content') \
            .eq('session_id', session_id) \
            .order('created_at') \
            .execute()

        if not messages.data:
            return jsonify({'error': 'No chat history found'}), 404

        content = "CHAT SUMMARY\n" + "="*50 + "\n\n"
        for msg in messages.data:
            prefix = "Q: " if msg['role'] == 'user' else "A: "
            content += prefix + msg['content'] + "\n\n"

    elif export_type == 'insights':
        from groq import Groq
        import os

        client = Groq(api_key=os.getenv('GROQ_API_KEY'))
        response = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[
                {"role": "system", "content": "Extract 5-10 key insights from this document as bullet points. Be specific and factual. No preamble."},
                {"role": "user", "content": full_text[:8000]}
            ],
            temperature=0.2,
            max_tokens=1000
        )
        content = "KEY INSIGHTS\n" + "="*50 + "\n\n" + response.choices[0].message.content

    else:
        return jsonify({'error': 'Invalid export type'}), 400

    return jsonify({
        'content': content,
        'type': export_type
    }), 200