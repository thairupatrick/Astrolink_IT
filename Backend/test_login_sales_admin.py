import requests

BACKEND = 'http://127.0.0.1:5000'

# credentials of the admin created earlier
email = 'sales_bot@example.com'
password = 'salespass'

r = requests.post(BACKEND + '/api/auth/login', json={'email': email, 'password': password}, timeout=10)
print('status', r.status_code)
print(r.text)
