from flask import Flask
from flask_cors import CORS
from routes.upload import upload_bp
from routes.chat import chat_bp

app = Flask(__name__)
CORS(app,
    origins=["http://localhost:5173", "https://docu-mind-frontend-mu.vercel.app"],
    methods=["GET", "POST", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
    supports_credentials=True
)

app.register_blueprint(upload_bp)
app.register_blueprint(chat_bp)

if __name__ == '__main__':
    app.run(debug=True, port=5000)