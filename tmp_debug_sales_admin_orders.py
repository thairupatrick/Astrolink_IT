import pymysql
import requests
import json
from werkzeug.security import generate_password_hash

# DB credentials (from Backend/config.py)
DB_HOST = 'localhost'
DB_USER = 'Patrick'
DB_PW = '27.drbatman'
DB_NAME = 'astrolinkIT'

USERNAME = 'partoman'
NEW_PW = 'TestPass123!'

# 1) update password for partoman
conn = pymysql.connect(host=DB_HOST, user=DB_USER, password=DB_PW, db=DB_NAME, cursorclass=pymysql.cursors.DictCursor)
with conn.cursor() as cur:
    hashed = generate_password_hash(NEW_PW)
    cur.execute('UPDATE users SET password=%s WHERE username=%s', (hashed, USERNAME))
    conn.commit()
    cur.execute('SELECT id, username, email, role_id FROM users WHERE username=%s', (USERNAME,))
    user = cur.fetchone()
print('DB user row after update:', user)
conn.close()

# 2) login via API
BASE = 'http://127.0.0.1:5000'
if not user:
    print('User not found; aborting')
    raise SystemExit(1)

login_payload = {'email': user['email'], 'password': NEW_PW}
print('Logging in as', login_payload['email'])
r = requests.post(f'{BASE}/api/auth/login', json=login_payload)
print('LOGIN status:', r.status_code)
try:
    print('LOGIN json:', json.dumps(r.json(), indent=2))
except Exception:
    print('LOGIN text:', r.text)

if r.status_code != 200:
    raise SystemExit(1)

token = r.json().get('token')
headers = {'Authorization': f'Bearer {token}'}

# 3) /api/auth/me
r = requests.get(f'{BASE}/api/auth/me', headers=headers)
print('/api/auth/me', r.status_code)
try:
    print(json.dumps(r.json(), indent=2))
except Exception:
    print(r.text)

# 4) /api/orders
r = requests.get(f'{BASE}/api/orders/?limit=50', headers=headers)
print('/api/orders', r.status_code)
try:
    print(json.dumps(r.json(), indent=2))
except Exception:
    print(r.text)
