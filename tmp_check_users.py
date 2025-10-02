from extensions import mysql
cur = mysql.connection.cursor()
cur.execute('SELECT id, username, email, role_id FROM users WHERE role_id=4 LIMIT 5')
rows = cur.fetchall()
print(rows)
cur.close()
