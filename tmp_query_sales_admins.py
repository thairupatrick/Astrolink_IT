import pymysql
conn = pymysql.connect(host='localhost', user='Patrick', password='27.drbatman', db='astrolinkIT', cursorclass=pymysql.cursors.DictCursor)
with conn.cursor() as cur:
    cur.execute('SELECT id, username, email, role_id FROM users WHERE role_id=4 LIMIT 10')
    rows = cur.fetchall()
print(rows)
conn.close()
