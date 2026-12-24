from flask import Flask, request, jsonify
from flask_cors import CORS
from routes.upload import upload_bp
from routes.chat import chat_bp

app = Flask(__name__)
CORS(app,
    origins=["http://localhost:5173", "https://docu-mind-frontend-mu.vercel.app"],
    methods=["GET", "POST", "DELETE", "PATCH", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization", "x-user-id", "X-User-Id"],
    supports_credentials=True
)

@app.before_request
def handle_preflight():
    if request.method == 'OPTIONS':
        res = jsonify({})
        res.headers['Access-Control-Allow-Origin'] = request.headers.get('Origin', '*')
        res.headers['Access-Control-Allow-Methods'] = 'GET, POST, DELETE, PATCH, OPTIONS'
        res.headers['Access-Control-Allow-Headers'] = 'Content-Type, Authorization, x-user-id, X-User-Id'
        res.headers['Access-Control-Allow-Credentials'] = 'true'
        return res, 200

app.register_blueprint(upload_bp)
app.register_blueprint(chat_bp)

if __name__ == '__main__':
    app.run(debug=True, port=5000)