# server.py
from flask import Flask, request, jsonify, render_template, g
import sqlite3
import time
import os
import secrets

DB_PATH = 'locations.db'
VERIFICATION_CODES = {}  # simulación simple: numero -> code
TOKENS = {}  # numero -> token

app = Flask(__name__, template_folder='templates', static_folder='static')

# --- DB util ---
def get_db():
    db = getattr(g, '_database', None)
    if db is None:
        need_init = not os.path.exists(DB_PATH)
        db = g._database = sqlite3.connect(DB_PATH)
        if need_init:
            init_db(db)
    return db

def init_db(db):
    c = db.cursor()
    c.execute('''CREATE TABLE devices (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    phone TEXT UNIQUE,
                    token TEXT,
                    created_at INTEGER
                )''')
    c.execute('''CREATE TABLE locations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    phone TEXT,
                    lat REAL,
                    lon REAL,
                    accuracy REAL,
                    timestamp INTEGER
                )''')
    db.commit()

@app.teardown_appcontext
def close_connection(exception):
    db = getattr(g, '_database', None)
    if db:
        db.close()

# --- API ---
@app.route('/api/request_code', methods=['POST'])
def request_code():
    data = request.json or {}
    phone = data.get('phone')
    if not phone:
        return jsonify({'error':'phone required'}), 400
    code = secrets.token_hex(3)  # código simulado (6 hex chars)
    VERIFICATION_CODES[phone] = code
    # En producción: enviar SMS real. Aquí devolvemos el código para pruebas.
    print(f"[SIMULATED SMS] code for {phone}: {code}")
    return jsonify({'msg':'code sent (simulado)','code':code})

@app.route('/api/verify_code', methods=['POST'])
def verify_code():
    data = request.json or {}
    phone = data.get('phone')
    code = data.get('code')
    if not phone or not code:
        return jsonify({'error':'phone and code required'}), 400
    expected = VERIFICATION_CODES.get(phone)
    if expected != code:
        return jsonify({'error':'invalid code'}), 403
    token = secrets.token_urlsafe(24)
    TOKENS[phone] = token
    db = get_db()
    c = db.cursor()
    c.execute('INSERT OR IGNORE INTO devices (phone, token, created_at) VALUES (?, ?, ?)', (phone, token, int(time.time())))
    c.execute('UPDATE devices SET token = ? WHERE phone = ?', (token, phone))
    db.commit()
    return jsonify({'msg':'verified','token':token})

@app.route('/api/send_location', methods=['POST'])
def send_location():
    data = request.json or {}
    phone = data.get('phone')
    token = data.get('token')
    lat = data.get('lat')
    lon = data.get('lon')
    accuracy = data.get('accuracy', None)
    if not all([phone, token, lat, lon]):
        return jsonify({'error':'phone, token, lat, lon required'}), 400
    expected = TOKENS.get(phone)
    if expected != token:
        return jsonify({'error':'invalid token'}), 403
    db = get_db()
    c = db.cursor()
    c.execute('INSERT INTO locations (phone, lat, lon, accuracy, timestamp) VALUES (?, ?, ?, ?, ?)',
              (phone, float(lat), float(lon), float(accuracy) if accuracy else None, int(time.time())))
    db.commit()
    return jsonify({'msg':'location saved'})

@app.route('/api/last_location/<phone>', methods=['GET'])
def last_location(phone):
    db = get_db()
    c = db.cursor()
    c.execute('SELECT lat, lon, accuracy, timestamp FROM locations WHERE phone = ? ORDER BY timestamp DESC LIMIT 1', (phone,))
    row = c.fetchone()
    if not row:
        return jsonify({'error':'no location'}), 404
    lat, lon, acc, ts = row
    return jsonify({'phone':phone, 'lat':lat, 'lon':lon, 'accuracy':acc, 'timestamp':ts})

# --- Web map ---
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/map/<phone>')
def map_phone(phone):
    return render_template('map_phone.html', phone=phone)

if __name__ == '__main__':
    # crear db si no existe
    if not os.path.exists(DB_PATH):
        conn = sqlite3.connect(DB_PATH)
        init_db(conn)
        conn.close()
    app.run(host='0.0.0.0', port=5000, debug=True)
