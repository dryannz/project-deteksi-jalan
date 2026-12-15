from flask import Flask
from flask_cors import CORS

from app.config import Config
from app.models import db
from app.routes import web
from app.seed import seed_akun, tandai_video_menggantung

app = Flask(__name__,
            template_folder='../templates',
            static_folder='../static')
CORS(app)
app.config.from_object(Config)
db.init_app(app)
app.register_blueprint(web)

with app.app_context():
    db.create_all()
    seed_akun()
    tandai_video_menggantung()

if __name__ == '__main__':
    app.run(debug=True)
