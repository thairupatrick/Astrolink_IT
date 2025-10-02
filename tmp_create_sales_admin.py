from werkzeug.security import generate_password_hash
import pymysql
pw = 'TestPass123!'
hash_pw = generate_password_hash(pw)
conn = pymysql.connect(host='localhost', user='Patrick', password='27.drbatman', db='astrolinkIT', cursorclass=pymysql.cursors.DictCursor)
with conn.cursor() as cur:
    cur.execute("INSERT INTO users (username, email, password, role_id) VALUES (%s, %s, %s, %s)", ('ci_sales_test', 'ci_sales_test@example.com', hash_pw, 4))
    conn.commit()
    cur.execute('SELECT id, username, email, role_id FROM users WHERE email=%s', ('ci_sales_test@example.com',))
    print(cur.fetchone())
conn.close()
