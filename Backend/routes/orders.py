"""Orders blueprint - single canonical implementation.

Endpoints:
- POST   /api/orders/        : create an order (open)
- GET    /api/orders/        : list orders (admin roles only)
- GET    /api/orders/<id>    : get single order (admin roles only)
- PATCH  /api/orders/<id>    : update order (admin roles only)
"""

from flask import Blueprint, request, jsonify, current_app
from extensions import mysql
from flask_jwt_extended import jwt_required, get_jwt
from MySQLdb.cursors import DictCursor
import json

orders_bp = Blueprint('orders', __name__)


def _get_role_name_from_db(role_id):
    """Return role name for a role_id or empty string if not found."""
    try:
        cur = mysql.connection.cursor(DictCursor)
        cur.execute("SELECT name FROM roles WHERE id=%s", (role_id,))
        row = cur.fetchone()
        cur.close()
        return (row or {}).get('name', '') if row else ''
    except Exception:
        try:
            cur.close()
        except Exception:
            pass
        return ''


def role_allowed(claims):
    """Return True if the role in claims is allowed to manage orders.
    Allowed roles: super_admin, admin, sales_admin, posts_admin, products_admin
    This function logs the resolved role for debugging.
    """
    try:
        role_id = int(claims.get('role_id', 0))
    except Exception:
        current_app.logger.debug('orders.role_allowed: invalid role_id in claims: %r', claims)
        return False

    name = _get_role_name_from_db(role_id)
    current_app.logger.debug('orders.role_allowed: claims=%r resolved_role=%r', claims, name)
    return name in ('super_admin', 'admin', 'sales_admin', 'posts_admin', 'products_admin')


def _parse_items_field(raw_items):
    if raw_items is None:
        return []
    if isinstance(raw_items, list):
        return raw_items
    if isinstance(raw_items, str):
        try:
            return json.loads(raw_items)
        except Exception:
            return []
    return []


@orders_bp.route('/', methods=['POST'])
def create_order():
    data = request.get_json() or {}
    customer_name = data.get('customer_name')
    customer_email = data.get('customer_email')
    shipping_address = data.get('shipping_address')
    items = data.get('items')
    total = data.get('total')

    if not customer_name or not customer_email or not items:
        return jsonify({'error': 'Missing required fields'}), 400

    try:
        cur = mysql.connection.cursor()
        cur.execute(
            "INSERT INTO orders (customer_name, customer_email, shipping_address, items, total) VALUES (%s, %s, %s, %s, %s)",
            (customer_name, customer_email, shipping_address, json.dumps(items), total),
        )
        mysql.connection.commit()
        order_id = cur.lastrowid
        cur.close()
        return jsonify({'message': 'Order created', 'order_id': order_id}), 201
    except Exception as e:
        current_app.logger.exception('Failed to create order')
        return jsonify({'error': 'Failed to create order', 'detail': str(e)}), 500


@orders_bp.route('/', methods=['GET'])
@jwt_required()
def list_orders():
    claims = get_jwt()
    if not role_allowed(claims):
        current_app.logger.debug('orders.list_orders: access denied for claims=%r', claims)
        return jsonify({'error': 'Access denied'}), 403

    try:
        limit = int(request.args.get('limit', 50))
    except Exception:
        limit = 50
    status = request.args.get('status')
    try:
        cur = mysql.connection.cursor(DictCursor)
        if status:
            cur.execute(
                "SELECT id, customer_name, customer_email, shipping_address, items, total, status, created_at FROM orders WHERE status=%s ORDER BY created_at DESC LIMIT %s",
                (status, limit),
            )
        else:
            cur.execute(
                "SELECT id, customer_name, customer_email, shipping_address, items, total, status, created_at FROM orders ORDER BY created_at DESC LIMIT %s",
                (limit,),
            )
        rows = cur.fetchall()
        orders = []
        for obj in rows:
            obj['items'] = _parse_items_field(obj.get('items'))
            orders.append(obj)
        cur.close()
        return jsonify({'orders': orders}), 200
    except Exception as e:
        current_app.logger.exception('Failed to list orders')
        return jsonify({'error': 'Failed to list orders', 'detail': str(e)}), 500


@orders_bp.route('/<int:order_id>', methods=['GET'])
@jwt_required()
def get_order(order_id):
    claims = get_jwt()
    if not role_allowed(claims):
        current_app.logger.debug('orders.get_order: access denied for claims=%r', claims)
        return jsonify({'error': 'Access denied'}), 403
    try:
        cur = mysql.connection.cursor(DictCursor)
        cur.execute(
            "SELECT id, customer_name, customer_email, shipping_address, items, total, status, created_at FROM orders WHERE id=%s",
            (order_id,),
        )
        obj = cur.fetchone()
        if not obj:
            cur.close()
            return jsonify({'error': 'Order not found'}), 404
        obj['items'] = _parse_items_field(obj.get('items'))
        cur.close()
        return jsonify({'order': obj}), 200
    except Exception as e:
        current_app.logger.exception('Failed to get order')
        return jsonify({'error': 'Failed to get order', 'detail': str(e)}), 500


@orders_bp.route('/<int:order_id>', methods=['PATCH'])
@jwt_required()
def update_order(order_id):
    claims = get_jwt()
    if not role_allowed(claims):
        current_app.logger.debug('orders.update_order: access denied for claims=%r', claims)
        return jsonify({'error': 'Access denied'}), 403

    data = request.get_json() or {}
    status = data.get('status')
    customer_name = data.get('customer_name')
    customer_email = data.get('customer_email')
    shipping_address = data.get('shipping_address')

    if not any([status, customer_name, customer_email, shipping_address]):
        return jsonify({'error': 'No fields to update'}), 400

    try:
        cur = mysql.connection.cursor()
        updates = []
        params = []
        if status is not None:
            updates.append('status=%s')
            params.append(status)
        if customer_name is not None:
            updates.append('customer_name=%s')
            params.append(customer_name)
        if customer_email is not None:
            updates.append('customer_email=%s')
            params.append(customer_email)
        if shipping_address is not None:
            updates.append('shipping_address=%s')
            params.append(shipping_address)

        params.append(order_id)
        sql = f"UPDATE orders SET {', '.join(updates)} WHERE id=%s"
        cur.execute(sql, tuple(params))
        mysql.connection.commit()

        cur = mysql.connection.cursor(DictCursor)
        cur.execute(
            "SELECT id, customer_name, customer_email, shipping_address, items, total, status, created_at FROM orders WHERE id=%s",
            (order_id,),
        )
        obj = cur.fetchone()
        if obj:
            obj['items'] = _parse_items_field(obj.get('items'))
        cur.close()
        return jsonify({'message': 'Order updated', 'order': obj}), 200
    except Exception as e:
        current_app.logger.exception('Failed to update order')
        return jsonify({'error': 'Failed to update order', 'detail': str(e)}), 500
"""Clean orders blueprint - single canonical implementation.

Keep this file concise to avoid accidental duplication. Provides endpoints:
POST /api/orders/    - create order (open)
GET  /api/orders/    - list orders (admin roles only)
GET  /api/orders/<id> - get order (admin roles only)
PATCH /api/orders/<id> - update order status/details (admin roles only)
"""

from flask import Blueprint, request, jsonify, current_app
from extensions import mysql
from flask_jwt_extended import jwt_required, get_jwt
"""Clean orders blueprint - single canonical implementation."""

from flask import Blueprint, request, jsonify, current_app
from extensions import mysql
from flask_jwt_extended import jwt_required, get_jwt
from MySQLdb.cursors import DictCursor
import json

orders_bp = Blueprint('orders', __name__)


def role_allowed(claims):
    """Return True if the role in claims is allowed to manage orders.
    Allowed roles: super_admin, admin, sales_admin, posts_admin, products_admin
    """
    try:
        role_id = int(claims.get('role_id', 0))
    except Exception:
        return False

    cur = None
    try:
        cur = mysql.connection.cursor(DictCursor)
        cur.execute("SELECT name FROM roles WHERE id=%s", (role_id,))
        row = cur.fetchone()
        name = row['name'] if row and row.get('name') else ''
        return name in ('super_admin', 'admin', 'sales_admin', 'posts_admin', 'products_admin')
    except Exception:
        current_app.logger.exception('Failed to lookup role for orders auth')
        return False
    finally:
        try:
            if cur:
                cur.close()
        except Exception:
            pass


@orders_bp.route('/', methods=['POST'])
def create_order():
    data = request.get_json() or {}
    customer_name = data.get('customer_name')
    customer_email = data.get('customer_email')
    shipping_address = data.get('shipping_address')
    items = data.get('items')
    total = data.get('total')

    if not customer_name or not customer_email or not items:
        return jsonify({'error': 'Missing required fields'}), 400

    try:
        cur = mysql.connection.cursor()
        cur.execute(
            "INSERT INTO orders (customer_name, customer_email, shipping_address, items, total) VALUES (%s, %s, %s, %s, %s)",
            (customer_name, customer_email, shipping_address, json.dumps(items), total)
        )
        mysql.connection.commit()
        order_id = cur.lastrowid
        cur.close()
        return jsonify({'message': 'Order created', 'order_id': order_id}), 201
    except Exception as e:
        current_app.logger.exception('Failed to create order')
        return jsonify({'error': 'Failed to create order', 'detail': str(e)}), 500


def _parse_items_field(raw_items):
    if raw_items is None:
        return []
    if isinstance(raw_items, list):
        return raw_items
    if isinstance(raw_items, str):
        try:
            return json.loads(raw_items)
        except Exception:
            return []
    return []


@orders_bp.route('/', methods=['GET'])
@jwt_required()
def list_orders():
    claims = get_jwt()
    if not role_allowed(claims):
        return jsonify({'error': 'Access denied'}), 403

    try:
        limit = int(request.args.get('limit', 50))
    except Exception:
        limit = 50
    status = request.args.get('status')
    try:
        cur = mysql.connection.cursor(DictCursor)
        if status:
            cur.execute(
                "SELECT id, customer_name, customer_email, shipping_address, items, total, status, created_at FROM orders WHERE status=%s ORDER BY created_at DESC LIMIT %s",
                (status, limit),
            )
        else:
            cur.execute(
                "SELECT id, customer_name, customer_email, shipping_address, items, total, status, created_at FROM orders ORDER BY created_at DESC LIMIT %s",
                (limit,),
            )
        rows = cur.fetchall()
        orders = []
        for obj in rows:
            obj['items'] = _parse_items_field(obj.get('items'))
            orders.append(obj)
        cur.close()
        return jsonify({'orders': orders})
    except Exception as e:
        current_app.logger.exception('Failed to list orders')
        return jsonify({'error': 'Failed to list orders', 'detail': str(e)}), 500


@orders_bp.route('/<int:order_id>', methods=['GET'])
@jwt_required()
def get_order(order_id):
    claims = get_jwt()
    if not role_allowed(claims):
        return jsonify({'error': 'Access denied'}), 403
    try:
        cur = mysql.connection.cursor(DictCursor)
        cur.execute(
            "SELECT id, customer_name, customer_email, shipping_address, items, total, status, created_at FROM orders WHERE id=%s",
            (order_id,),
        )
        obj = cur.fetchone()
        if not obj:
            cur.close()
            return jsonify({'error': 'Order not found'}), 404
        obj['items'] = _parse_items_field(obj.get('items'))
        cur.close()
        return jsonify({'order': obj})
    except Exception as e:
        current_app.logger.exception('Failed to get order')
        return jsonify({'error': 'Failed to get order', 'detail': str(e)}), 500


@orders_bp.route('/<int:order_id>', methods=['PATCH'])
@jwt_required()
def update_order(order_id):
    claims = get_jwt()
    if not role_allowed(claims):
        return jsonify({'error': 'Access denied'}), 403

    data = request.get_json() or {}
    status = data.get('status')
    customer_name = data.get('customer_name')
    customer_email = data.get('customer_email')
    shipping_address = data.get('shipping_address')

    if not any([status, customer_name, customer_email, shipping_address]):
        return jsonify({'error': 'No fields to update'}), 400

    try:
        cur = mysql.connection.cursor()
        updates = []
        params = []
        if status is not None:
            updates.append('status=%s')
            params.append(status)
        if customer_name is not None:
            updates.append('customer_name=%s')
            params.append(customer_name)
        if customer_email is not None:
            updates.append('customer_email=%s')
            params.append(customer_email)
        if shipping_address is not None:
            updates.append('shipping_address=%s')
            params.append(shipping_address)

        params.append(order_id)
        sql = f"UPDATE orders SET {', '.join(updates)} WHERE id=%s"
        cur.execute(sql, tuple(params))
        mysql.connection.commit()

        cur = mysql.connection.cursor(DictCursor)
        cur.execute(
            "SELECT id, customer_name, customer_email, shipping_address, items, total, status, created_at FROM orders WHERE id=%s",
            (order_id,),
        )
        obj = cur.fetchone()
        if obj:
            obj['items'] = _parse_items_field(obj.get('items'))
        cur.close()
        return jsonify({'message': 'Order updated', 'order': obj})
    except Exception as e:
        current_app.logger.exception('Failed to update order')
        return jsonify({'error': 'Failed to update order', 'detail': str(e)}), 500

def role_allowed(claims):
    """Dev helper: allow any DB role except 'user'."""
    try:
        role_id = int(claims.get('role_id', 0))
    except Exception:
        return False

    cur = None
    try:
        cur = mysql.connection.cursor(DictCursor)
        cur.execute("SELECT name FROM roles WHERE id=%s", (role_id,))
        row = cur.fetchone()
        name = row['name'] if row and row.get('name') else ''
        return name != '' and name != 'user'
    except Exception:
        current_app.logger.exception('Failed to lookup role for orders auth')
        return False
    finally:
        try:
            if cur:
                cur.close()
        except Exception:
            pass


@orders_bp.route('/', methods=['POST'])
def create_order():
    data = request.get_json() or {}
    customer_name = data.get('customer_name')
    customer_email = data.get('customer_email')
    shipping_address = data.get('shipping_address')
    items = data.get('items')
    total = data.get('total')

    if not customer_name or not customer_email or not items:
        return jsonify({'error': 'Missing required fields'}), 400

    try:
        cur = mysql.connection.cursor()
        cur.execute(
            "INSERT INTO orders (customer_name, customer_email, shipping_address, items, total) VALUES (%s, %s, %s, %s, %s)",
            (customer_name, customer_email, shipping_address, json.dumps(items), total)
        )
        mysql.connection.commit()
        order_id = cur.lastrowid
        cur.close()
        return jsonify({'message': 'Order created', 'order_id': order_id}), 201
    except Exception as e:
        current_app.logger.exception('Failed to create order')
        return jsonify({'error': 'Failed to create order', 'detail': str(e)}), 500


@orders_bp.route('/', methods=['GET'])
@jwt_required()
def list_orders():
    claims = get_jwt()
    if not role_allowed(claims):
        return jsonify({'error': 'Access denied'}), 403

    limit = int(request.args.get('limit', 50))
    status = request.args.get('status')
    try:
        cur = mysql.connection.cursor(DictCursor)
        if status:
            cur.execute(
                "SELECT id, customer_name, customer_email, shipping_address, items, total, status, created_at FROM orders WHERE status=%s ORDER BY created_at DESC LIMIT %s",
                (status, limit),
            )
        else:
            cur.execute(
                "SELECT id, customer_name, customer_email, shipping_address, items, total, status, created_at FROM orders ORDER BY created_at DESC LIMIT %s",
                (limit,),
            )
        rows = cur.fetchall()
        orders = []
        for obj in rows:
            try:
                obj['items'] = json.loads(obj.get('items') or '[]')
            except Exception:
                obj['items'] = []
            orders.append(obj)
        cur.close()
        return jsonify({'orders': orders})
    except Exception as e:
        current_app.logger.exception('Failed to list orders')
        return jsonify({'error': 'Failed to list orders', 'detail': str(e)}), 500


@orders_bp.route('/<int:order_id>', methods=['GET'])
@jwt_required()
def get_order(order_id):
    claims = get_jwt()
    if not role_allowed(claims):
        return jsonify({'error': 'Access denied'}), 403
    try:
        cur = mysql.connection.cursor(DictCursor)
        cur.execute(
            "SELECT id, customer_name, customer_email, shipping_address, items, total, status, created_at FROM orders WHERE id=%s",
            (order_id,),
        )
        obj = cur.fetchone()
        if not obj:
            cur.close()
            return jsonify({'error': 'Order not found'}), 404
        try:
            obj['items'] = json.loads(obj.get('items') or '[]')
        except Exception:
            obj['items'] = []
        cur.close()
        return jsonify({'order': obj})
    except Exception as e:
        current_app.logger.exception('Failed to get order')
        return jsonify({'error': 'Failed to get order', 'detail': str(e)}), 500


@orders_bp.route('/<int:order_id>', methods=['PATCH'])
@jwt_required()
def update_order(order_id):
    claims = get_jwt()
    if not role_allowed(claims):
        return jsonify({'error': 'Access denied'}), 403

    data = request.get_json() or {}
    status = data.get('status')
    customer_name = data.get('customer_name')
    customer_email = data.get('customer_email')
    shipping_address = data.get('shipping_address')

    if not any([status, customer_name, customer_email, shipping_address]):
        return jsonify({'error': 'No fields to update'}), 400

    try:
        cur = mysql.connection.cursor()
        updates = []
        params = []
        if status is not None:
            updates.append('status=%s')
            params.append(status)
        if customer_name is not None:
            updates.append('customer_name=%s')
            params.append(customer_name)
        if customer_email is not None:
            updates.append('customer_email=%s')
            params.append(customer_email)
        if shipping_address is not None:
            updates.append('shipping_address=%s')
            params.append(shipping_address)

        params.append(order_id)
        sql = f"UPDATE orders SET {', '.join(updates)} WHERE id=%s"
        cur.execute(sql, tuple(params))
        mysql.connection.commit()

        cur = mysql.connection.cursor(DictCursor)
        cur.execute(
            "SELECT id, customer_name, customer_email, shipping_address, items, total, status, created_at FROM orders WHERE id=%s",
            (order_id,),
        )
        obj = cur.fetchone()
        if obj:
            try:
                obj['items'] = json.loads(obj.get('items') or '[]')
            except Exception:
                obj['items'] = []
        cur.close()
        return jsonify({'message': 'Order updated', 'order': obj})
    except Exception as e:
        current_app.logger.exception('Failed to update order')
        return jsonify({'error': 'Failed to update order', 'detail': str(e)}), 500
from flask import Blueprint, request, jsonify, current_app
from extensions import mysql
from flask_jwt_extended import jwt_required, get_jwt
from MySQLdb.cursors import DictCursor
import json

orders_bp = Blueprint('orders', __name__)


def role_allowed(claims):
    """Return True if the role in claims is allowed to manage orders.
    Dev mode: any DB role that is not 'user' is allowed.
    """
    try:
        role_id = int(claims.get('role_id', 0))
    except Exception:
        return False

    cur = None
    try:
        cur = mysql.connection.cursor(DictCursor)
        cur.execute("SELECT name FROM roles WHERE id=%s", (role_id,))
        row = cur.fetchone()
        name = row['name'] if row and row.get('name') else ''
        return name != '' and name != 'user'
    except Exception:
        current_app.logger.exception('Failed to lookup role for orders auth')
        return False
    finally:
        try:
            if cur:
                cur.close()
        except Exception:
            pass


@orders_bp.route('/', methods=['POST'])
def create_order():
    data = request.get_json() or {}
    customer_name = data.get('customer_name')
    customer_email = data.get('customer_email')
    shipping_address = data.get('shipping_address')
    items = data.get('items')
    total = data.get('total')

    if not customer_name or not customer_email or not items:
        return jsonify({'error': 'Missing required fields'}), 400

    try:
        cur = mysql.connection.cursor()
        cur.execute(
            "INSERT INTO orders (customer_name, customer_email, shipping_address, items, total) VALUES (%s, %s, %s, %s, %s)",
            (customer_name, customer_email, shipping_address, json.dumps(items), total)
        )
        mysql.connection.commit()
        order_id = cur.lastrowid
        cur.close()
        return jsonify({'message': 'Order created', 'order_id': order_id}), 201
    except Exception as e:
        current_app.logger.exception('Failed to create order')
        return jsonify({'error': 'Failed to create order', 'detail': str(e)}), 500


@orders_bp.route('/', methods=['GET'])
@jwt_required()
def list_orders():
    claims = get_jwt()
    if not role_allowed(claims):
        return jsonify({'error': 'Access denied'}), 403

    limit = int(request.args.get('limit', 50))
    status = request.args.get('status')
    try:
        cur = mysql.connection.cursor(DictCursor)
        if status:
            cur.execute(
                "SELECT id, customer_name, customer_email, shipping_address, items, total, status, created_at FROM orders WHERE status=%s ORDER BY created_at DESC LIMIT %s",
                (status, limit),
            )
        else:
            cur.execute(
                "SELECT id, customer_name, customer_email, shipping_address, items, total, status, created_at FROM orders ORDER BY created_at DESC LIMIT %s",
                (limit,),
            )
        rows = cur.fetchall()
        orders = []
        for obj in rows:
            try:
                obj['items'] = json.loads(obj.get('items') or '[]')
            except Exception:
                obj['items'] = []
            orders.append(obj)
        cur.close()
        return jsonify({'orders': orders})
    except Exception as e:
        current_app.logger.exception('Failed to list orders')
        return jsonify({'error': 'Failed to list orders', 'detail': str(e)}), 500


@orders_bp.route('/<int:order_id>', methods=['GET'])
@jwt_required()
def get_order(order_id):
    claims = get_jwt()
    if not role_allowed(claims):
        return jsonify({'error': 'Access denied'}), 403
    try:
        cur = mysql.connection.cursor(DictCursor)
        cur.execute(
            "SELECT id, customer_name, customer_email, shipping_address, items, total, status, created_at FROM orders WHERE id=%s",
            (order_id,),
        )
        obj = cur.fetchone()
        if not obj:
            cur.close()
            return jsonify({'error': 'Order not found'}), 404
        try:
            obj['items'] = json.loads(obj.get('items') or '[]')
        except Exception:
            obj['items'] = []
        cur.close()
        return jsonify({'order': obj})
    except Exception as e:
        current_app.logger.exception('Failed to get order')
        return jsonify({'error': 'Failed to get order', 'detail': str(e)}), 500


@orders_bp.route('/<int:order_id>', methods=['PATCH'])
@jwt_required()
def update_order(order_id):
    claims = get_jwt()
    if not role_allowed(claims):
        return jsonify({'error': 'Access denied'}), 403

    data = request.get_json() or {}
    status = data.get('status')
    customer_name = data.get('customer_name')
    customer_email = data.get('customer_email')
    shipping_address = data.get('shipping_address')

    if not any([status, customer_name, customer_email, shipping_address]):
        return jsonify({'error': 'No fields to update'}), 400

    try:
        cur = mysql.connection.cursor()
        updates = []
        params = []
        if status is not None:
            updates.append('status=%s')
            params.append(status)
        if customer_name is not None:
            updates.append('customer_name=%s')
            params.append(customer_name)
        if customer_email is not None:
            updates.append('customer_email=%s')
            params.append(customer_email)
        if shipping_address is not None:
            updates.append('shipping_address=%s')
            params.append(shipping_address)

        params.append(order_id)
        sql = f"UPDATE orders SET {', '.join(updates)} WHERE id=%s"
        cur.execute(sql, tuple(params))
        mysql.connection.commit()

        cur = mysql.connection.cursor(DictCursor)
        cur.execute(
            "SELECT id, customer_name, customer_email, shipping_address, items, total, status, created_at FROM orders WHERE id=%s",
            (order_id,),
        )
        obj = cur.fetchone()
        if obj:
            try:
                obj['items'] = json.loads(obj.get('items') or '[]')
            except Exception:
                obj['items'] = []
        cur.close()
        return jsonify({'message': 'Order updated', 'order': obj})
    except Exception as e:
        current_app.logger.exception('Failed to update order')
        return jsonify({'error': 'Failed to update order', 'detail': str(e)}), 500

from flask import Blueprint, request, jsonify, current_app
from extensions import mysql
from flask_jwt_extended import jwt_required, get_jwt
from MySQLdb.cursors import DictCursor
import json

orders_bp = Blueprint('orders', __name__)


def role_allowed(claims):
    """Return True if the role in claims is allowed to manage orders.
    This looks up the role name from the DB so new admin roles (sales_admin, posts_admin, products_admin)
    are honored without hard-coding numeric ids.
    """
    try:
        role_id = int(claims.get('role_id', 0))
    except Exception:
        return False
    try:
        cur = mysql.connection.cursor(DictCursor)
        cur.execute("SELECT name FROM roles WHERE id=%s", (role_id,))
        row = cur.fetchone()
        cur.close()
        name = row['name'] if row and row.get('name') else ''
        return name in ('super_admin', 'admin', 'sales_admin', 'posts_admin', 'products_admin')
    except Exception:
        try:
            cur.close()
        except Exception:
            pass
        return False


@orders_bp.route('/', methods=['POST'])
def create_order():
    data = request.get_json() or {}
    customer_name = data.get('customer_name')
    customer_email = data.get('customer_email')
    shipping_address = data.get('shipping_address')
    items = data.get('items')
    total = data.get('total')

    if not customer_name or not customer_email or not items:
        return jsonify({'error': 'Missing required fields'}), 400

    try:
        cur = mysql.connection.cursor()
        cur.execute(
            "INSERT INTO orders (customer_name, customer_email, shipping_address, items, total) VALUES (%s, %s, %s, %s, %s)",
            (customer_name, customer_email, shipping_address, json.dumps(items), total)
        )
        mysql.connection.commit()
        order_id = cur.lastrowid
        cur.close()
        return jsonify({'message': 'Order created', 'order_id': order_id}), 201
    except Exception as e:
        current_app.logger.exception('Failed to create order')
        return jsonify({'error': 'Failed to create order', 'detail': str(e)}), 500


@orders_bp.route('/', methods=['GET'])
@jwt_required()
def list_orders():
    claims = get_jwt()
    if not role_allowed(claims):
        return jsonify({'error': 'Access denied'}), 403

    limit = int(request.args.get('limit', 50))
    status = request.args.get('status')
    try:
        cur = mysql.connection.cursor(DictCursor)
        if status:
            cur.execute(
                "SELECT id, customer_name, customer_email, shipping_address, items, total, status, created_at FROM orders WHERE status=%s ORDER BY created_at DESC LIMIT %s",
                (status, limit),
            )
        else:
            cur.execute(
                "SELECT id, customer_name, customer_email, shipping_address, items, total, status, created_at FROM orders ORDER BY created_at DESC LIMIT %s",
                (limit,),
            )
        rows = cur.fetchall()
        orders = []
        for obj in rows:
            try:
                obj['items'] = json.loads(obj.get('items') or '[]')
            except Exception:
                obj['items'] = []
            orders.append(obj)
        cur.close()
        return jsonify({'orders': orders})
    except Exception as e:
        current_app.logger.exception('Failed to list orders')
        return jsonify({'error': 'Failed to list orders', 'detail': str(e)}), 500


@orders_bp.route('/<int:order_id>', methods=['GET'])
@jwt_required()
def get_order(order_id):
    claims = get_jwt()
    if not role_allowed(claims):
        return jsonify({'error': 'Access denied'}), 403
    try:
        cur = mysql.connection.cursor(DictCursor)
        cur.execute(
            "SELECT id, customer_name, customer_email, shipping_address, items, total, status, created_at FROM orders WHERE id=%s",
            (order_id,),
        )
        obj = cur.fetchone()
        if not obj:
            cur.close()
            return jsonify({'error': 'Order not found'}), 404
        try:
            obj['items'] = json.loads(obj.get('items') or '[]')
        except Exception:
            obj['items'] = []
        cur.close()
        return jsonify({'order': obj})
    except Exception as e:
        current_app.logger.exception('Failed to get order')
        return jsonify({'error': 'Failed to get order', 'detail': str(e)}), 500


@orders_bp.route('/<int:order_id>', methods=['PATCH'])
@jwt_required()
def update_order(order_id):
    claims = get_jwt()
    if not role_allowed(claims):
        return jsonify({'error': 'Access denied'}), 403

    data = request.get_json() or {}
    status = data.get('status')
    customer_name = data.get('customer_name')
    customer_email = data.get('customer_email')
    shipping_address = data.get('shipping_address')

    if not any([status, customer_name, customer_email, shipping_address]):
        return jsonify({'error': 'No fields to update'}), 400

    try:
        cur = mysql.connection.cursor()
        updates = []
        params = []
        if status is not None:
            updates.append('status=%s')
            params.append(status)
        if customer_name is not None:
            updates.append('customer_name=%s')
            params.append(customer_name)
        if customer_email is not None:
            updates.append('customer_email=%s')
            params.append(customer_email)
        if shipping_address is not None:
            updates.append('shipping_address=%s')
            params.append(shipping_address)

        params.append(order_id)
        sql = f"UPDATE orders SET {', '.join(updates)} WHERE id=%s"
        cur.execute(sql, tuple(params))
        mysql.connection.commit()

        cur = mysql.connection.cursor(DictCursor)
        cur.execute(
            "SELECT id, customer_name, customer_email, shipping_address, items, total, status, created_at FROM orders WHERE id=%s",
            (order_id,),
        )
        obj = cur.fetchone()
        if obj:
            try:
                obj['items'] = json.loads(obj.get('items') or '[]')
            except Exception:
                obj['items'] = []
        cur.close()
        return jsonify({'message': 'Order updated', 'order': obj})
    except Exception as e:
        current_app.logger.exception('Failed to update order')
        return jsonify({'error': 'Failed to update order', 'detail': str(e)}), 500
from flask import Blueprint, request, jsonify, current_app
from extensions import mysql
from flask_jwt_extended import jwt_required, get_jwt
from MySQLdb.cursors import DictCursor
import json

orders_bp = Blueprint('orders', __name__)


@orders_bp.route('/', methods=['POST'])
def create_order():
    data = request.get_json() or {}
    customer_name = data.get('customer_name')
    customer_email = data.get('customer_email')
    shipping_address = data.get('shipping_address')
    items = data.get('items')
    total = data.get('total')

    if not customer_name or not customer_email or not items:
        return jsonify({'error': 'Missing required fields'}), 400

    try:
        cur = mysql.connection.cursor()
        cur.execute(
            "INSERT INTO orders (customer_name, customer_email, shipping_address, items, total) VALUES (%s, %s, %s, %s, %s)",
            (customer_name, customer_email, shipping_address, json.dumps(items), total)
        )
        mysql.connection.commit()
        order_id = cur.lastrowid
        cur.close()
        return jsonify({'message': 'Order created', 'order_id': order_id}), 201
    except Exception as e:
        current_app.logger.exception('Failed to create order')
        return jsonify({'error': 'Failed to create order', 'detail': str(e)}), 500


@orders_bp.route('/', methods=['GET'])
@jwt_required()
def list_orders():
    claims = get_jwt()
    if int(claims.get('role_id', 0)) not in (1, 2):
        return jsonify({'error': 'Access denied'}), 403

    limit = int(request.args.get('limit', 50))
    status = request.args.get('status')
    try:
        cur = mysql.connection.cursor(DictCursor)
        if status:
            cur.execute(
                "SELECT id, customer_name, customer_email, shipping_address, items, total, status, created_at FROM orders WHERE status=%s ORDER BY created_at DESC LIMIT %s",
                (status, limit),
            )
        else:
            cur.execute(
                "SELECT id, customer_name, customer_email, shipping_address, items, total, status, created_at FROM orders ORDER BY created_at DESC LIMIT %s",
                (limit,),
            )
        rows = cur.fetchall()
        orders = []
        for obj in rows:
            try:
                obj['items'] = json.loads(obj.get('items') or '[]')
            except Exception:
                obj['items'] = []
            orders.append(obj)
        cur.close()
        return jsonify({'orders': orders})
    except Exception as e:
        current_app.logger.exception('Failed to list orders')
        return jsonify({'error': 'Failed to list orders', 'detail': str(e)}), 500


@orders_bp.route('/<int:order_id>', methods=['GET'])
@jwt_required()
def get_order(order_id):
    claims = get_jwt()
    if int(claims.get('role_id', 0)) not in (1, 2):
        return jsonify({'error': 'Access denied'}), 403
    try:
        cur = mysql.connection.cursor(DictCursor)
        cur.execute(
            "SELECT id, customer_name, customer_email, shipping_address, items, total, status, created_at FROM orders WHERE id=%s",
            (order_id,),
        )
        obj = cur.fetchone()
        if not obj:
            cur.close()
            return jsonify({'error': 'Order not found'}), 404
        try:
            obj['items'] = json.loads(obj.get('items') or '[]')
        except Exception:
            obj['items'] = []
        cur.close()
        return jsonify({'order': obj})
    except Exception as e:
        current_app.logger.exception('Failed to get order')
        return jsonify({'error': 'Failed to get order', 'detail': str(e)}), 500


@orders_bp.route('/<int:order_id>', methods=['PATCH'])
@jwt_required()
def update_order(order_id):
    claims = get_jwt()
    if int(claims.get('role_id', 0)) not in (1, 2):
        return jsonify({'error': 'Access denied'}), 403

    data = request.get_json() or {}
    status = data.get('status')
    customer_name = data.get('customer_name')
    customer_email = data.get('customer_email')
    shipping_address = data.get('shipping_address')

    if not any([status, customer_name, customer_email, shipping_address]):
        return jsonify({'error': 'No fields to update'}), 400

    try:
        cur = mysql.connection.cursor()
        updates = []
        params = []
        if status is not None:
            updates.append('status=%s')
            params.append(status)
        if customer_name is not None:
            updates.append('customer_name=%s')
            params.append(customer_name)
        if customer_email is not None:
            updates.append('customer_email=%s')
            params.append(customer_email)
        if shipping_address is not None:
            updates.append('shipping_address=%s')
            params.append(shipping_address)

        params.append(order_id)
        sql = f"UPDATE orders SET {', '.join(updates)} WHERE id=%s"
        cur.execute(sql, tuple(params))
        mysql.connection.commit()

        cur = mysql.connection.cursor(DictCursor)
        cur.execute(
            "SELECT id, customer_name, customer_email, shipping_address, items, total, status, created_at FROM orders WHERE id=%s",
            (order_id,),
        )
        obj = cur.fetchone()
        if obj:
            try:
                obj['items'] = json.loads(obj.get('items') or '[]')
            except Exception:
                obj['items'] = []
        cur.close()
        return jsonify({'message': 'Order updated', 'order': obj})
    except Exception as e:
        current_app.logger.exception('Failed to update order')
        return jsonify({'error': 'Failed to update order', 'detail': str(e)}), 500
from flask import Blueprint, request, jsonify, current_app
from extensions import mysql
from flask_jwt_extended import jwt_required, get_jwt
from MySQLdb.cursors import DictCursor
from flask import Blueprint, request, jsonify, current_app
from extensions import mysql
from flask_jwt_extended import jwt_required, get_jwt
from MySQLdb.cursors import DictCursor
import json

orders_bp = Blueprint('orders', __name__)


@orders_bp.route('/', methods=['POST'])
def create_order():
    data = request.get_json() or {}
    customer_name = data.get('customer_name')
    customer_email = data.get('customer_email')
    shipping_address = data.get('shipping_address')
    items = data.get('items')
    total = data.get('total')

    if not customer_name or not customer_email or not items:
        return jsonify({'error': 'Missing required fields'}), 400

    try:
        cur = mysql.connection.cursor()
        cur.execute(
            "INSERT INTO orders (customer_name, customer_email, shipping_address, items, total) VALUES (%s, %s, %s, %s, %s)",
            (customer_name, customer_email, shipping_address, json.dumps(items), total)
        )
        mysql.connection.commit()
        order_id = cur.lastrowid
        cur.close()
        return jsonify({'message': 'Order created', 'order_id': order_id}), 201
    except Exception as e:
        current_app.logger.exception('Failed to create order')
        return jsonify({'error': 'Failed to create order', 'detail': str(e)}), 500



@orders_bp.route('/', methods=['GET'])
@jwt_required()
def list_orders():
    claims = get_jwt()
    if int(claims.get('role_id', 0)) not in (1, 2):
        return jsonify({'error': 'Access denied'}), 403

    limit = int(request.args.get('limit', 50))
    status = request.args.get('status')
    try:
        cur = mysql.connection.cursor(DictCursor)
        if status:
            cur.execute(
                "SELECT id, customer_name, customer_email, shipping_address, items, total, status, created_at FROM orders WHERE status=%s ORDER BY created_at DESC LIMIT %s",
                (status, limit)
            )
        else:
            cur.execute(
                "SELECT id, customer_name, customer_email, shipping_address, items, total, status, created_at FROM orders ORDER BY created_at DESC LIMIT %s",
                (limit,)
            )
        rows = cur.fetchall()
        orders = []
        for obj in rows:
            try:
                obj['items'] = json.loads(obj.get('items') or '[]')
            except Exception:
                obj['items'] = []
            orders.append(obj)
        cur.close()
        return jsonify({'orders': orders})
    except Exception as e:
        current_app.logger.exception('Failed to list orders')
        return jsonify({'error': 'Failed to list orders', 'detail': str(e)}), 500



@orders_bp.route('/<int:order_id>', methods=['GET'])
@jwt_required()
def get_order(order_id):
    claims = get_jwt()
    if int(claims.get('role_id', 0)) not in (1, 2):
        return jsonify({'error': 'Access denied'}), 403
    try:
        cur = mysql.connection.cursor(DictCursor)
        cur.execute(
            "SELECT id, customer_name, customer_email, shipping_address, items, total, status, created_at FROM orders WHERE id=%s",
            (order_id,)
        )
        obj = cur.fetchone()
        if not obj:
            cur.close()
            return jsonify({'error': 'Order not found'}), 404
        try:
            obj['items'] = json.loads(obj.get('items') or '[]')
        except Exception:
            obj['items'] = []
        cur.close()
        return jsonify({'order': obj})
    except Exception as e:
        current_app.logger.exception('Failed to get order')
        return jsonify({'error': 'Failed to get order', 'detail': str(e)}), 500



@orders_bp.route('/<int:order_id>', methods=['PATCH'])
@jwt_required()
def update_order(order_id):
    claims = get_jwt()
    if int(claims.get('role_id', 0)) not in (1, 2):
        return jsonify({'error': 'Access denied'}), 403

    data = request.get_json() or {}
    status = data.get('status')
    customer_name = data.get('customer_name')
    customer_email = data.get('customer_email')
    shipping_address = data.get('shipping_address')

    if not any([status, customer_name, customer_email, shipping_address]):
        return jsonify({'error': 'No fields to update'}), 400

    try:
        cur = mysql.connection.cursor()
        updates = []
        params = []
        if status is not None:
            updates.append('status=%s')
            params.append(status)
        if customer_name is not None:
            updates.append('customer_name=%s')
            params.append(customer_name)
        if customer_email is not None:
            updates.append('customer_email=%s')
            params.append(customer_email)
        if shipping_address is not None:
            updates.append('shipping_address=%s')
            params.append(shipping_address)

        params.append(order_id)
        sql = f"UPDATE orders SET {', '.join(updates)} WHERE id=%s"
        cur.execute(sql, tuple(params))
        mysql.connection.commit()

        cur = mysql.connection.cursor(DictCursor)
        cur.execute(
            "SELECT id, customer_name, customer_email, shipping_address, items, total, status, created_at FROM orders WHERE id=%s",
            (order_id,)
        )
        obj = cur.fetchone()
        if obj:
            try:
                obj['items'] = json.loads(obj.get('items') or '[]')
            except Exception:
                obj['items'] = []
        cur.close()
        return jsonify({'message': 'Order updated', 'order': obj})
    except Exception as e:
        current_app.logger.exception('Failed to update order')
        return jsonify({'error': 'Failed to update order', 'detail': str(e)}), 500

                obj['items'] = []
        cur.close()
        return jsonify({'message': 'Order updated', 'order': obj})
    except Exception as e:
        current_app.logger.exception('Failed to update order')
        return jsonify({'error': 'Failed to update order', 'detail': str(e)}), 500

        # return the updated order
        cur = mysql.connection.cursor(DictCursor)
        cur.execute("SELECT id, customer_name, customer_email, shipping_address, items, total, status, created_at FROM orders WHERE id=%s", (order_id,))
        obj = cur.fetchone()
        if obj:
            try:
                obj['items'] = json.loads(obj.get('items') or '[]')
            except Exception:
                obj['items'] = []
        cur.close()
        return jsonify({'message': 'Order updated', 'order': obj})
    except Exception as e:
        current_app.logger.exception('Failed to update order')
        return jsonify({'error': 'Failed to update order', 'detail': str(e)}), 500

                obj['items'] = []
        cur.close()
        return jsonify({'message': 'Order updated', 'order': obj})
    except Exception as e:
        current_app.logger.exception('Failed to update order')
        return jsonify({'error': 'Failed to update order', 'detail': str(e)}), 500
from flask import Blueprint, request, jsonify, current_app
from extensions import mysql
from flask_jwt_extended import jwt_required, get_jwt
from MySQLdb.cursors import DictCursor
import json

orders_bp = Blueprint('orders', __name__)


@orders_bp.route('/', methods=['POST'])
def create_order():
    data = request.get_json() or {}
    customer_name = data.get('customer_name')
    customer_email = data.get('customer_email')
    shipping_address = data.get('shipping_address')
    items = data.get('items')
    total = data.get('total')

    if not customer_name or not customer_email or not items:
        return jsonify({'error': 'Missing required fields'}), 400

        cur.close()
        return jsonify({'orders': orders})
    except Exception as e:
        current_app.logger.exception('Failed to list orders')
        return jsonify({'error': 'Failed to list orders', 'detail': str(e)}), 500


@orders_bp.route('/<int:order_id>', methods=['GET'])
@jwt_required()
def get_order(order_id):
    claims = get_jwt()
    if int(claims.get('role_id', 0)) not in (1, 2):
        return jsonify({'error': 'Access denied'}), 403
    try:
        cur = mysql.connection.cursor(DictCursor)
        cur.execute("SELECT id, customer_name, customer_email, shipping_address, items, total, status, created_at FROM orders WHERE id=%s", (order_id,))
        obj = cur.fetchone()
        if not obj:
            cur.close()
            return jsonify({'error': 'Order not found'}), 404
        try:
            obj['items'] = json.loads(obj.get('items') or '[]')
        except Exception:
            obj['items'] = []
        cur.close()
        return jsonify({'order': obj})
    except Exception as e:
        current_app.logger.exception('Failed to get order')
        return jsonify({'error': 'Failed to get order', 'detail': str(e)}), 500
            cur.execute("SELECT id, customer_name, customer_email, shipping_address, items, total, status, created_at FROM orders WHERE status=%s ORDER BY created_at DESC LIMIT %s", (status, limit))
        else:
            cur.execute("SELECT id, customer_name, customer_email, shipping_address, items, total, status, created_at FROM orders ORDER BY created_at DESC LIMIT %s", (limit,))
        rows = cur.fetchall()
        orders = []
        for obj in rows:
            try:
                obj['items'] = json.loads(obj.get('items') or '[]')
            except Exception:
                obj['items'] = []
            orders.append(obj)
        cur.close()
        return jsonify({'orders': orders})
    except Exception as e:
        current_app.logger.exception('Failed to list orders')
        return jsonify({'error': 'Failed to list orders', 'detail': str(e)}), 500




    @orders_bp.route('/<int:order_id>', methods=['GET'])
    @jwt_required()
    def get_order(order_id):
        claims = get_jwt()
        if int(claims.get('role_id', 0)) not in (1, 2):
            return jsonify({'error': 'Access denied'}), 403
        try:
            cur = mysql.connection.cursor(DictCursor)
            cur.execute("SELECT id, customer_name, customer_email, shipping_address, items, total, status, created_at FROM orders WHERE id=%s", (order_id,))
            obj = cur.fetchone()
            if not obj:
                cur.close()
                return jsonify({'error': 'Order not found'}), 404
            try:
                obj['items'] = json.loads(obj.get('items') or '[]')
            except Exception:
                obj['items'] = []
            cur.close()
            return jsonify({'order': obj})
        except Exception as e:
            current_app.logger.exception('Failed to get order')
            return jsonify({'error': 'Failed to get order', 'detail': str(e)}), 500



@orders_bp.route('/<int:order_id>', methods=['PATCH'])
@jwt_required()
def update_order(order_id):
    # only admin or super_admin
    claims = get_jwt()
    if int(claims.get('role_id', 0)) not in (1, 2):
        return jsonify({'error': 'Access denied'}), 403

    data = request.get_json() or {}
    # accept partial updates for status, customer_name, customer_email, shipping_address
    status = data.get('status')
    customer_name = data.get('customer_name')
    customer_email = data.get('customer_email')
    shipping_address = data.get('shipping_address')

    # At least one field should be provided
    if not any([status, customer_name, customer_email, shipping_address]):
        return jsonify({'error': 'No fields to update'}), 400

    try:
        cur = mysql.connection.cursor()
        # build dynamic update
        updates = []
        params = []
        if status is not None:
            updates.append('status=%s')
            params.append(status)
        if customer_name is not None:
            updates.append('customer_name=%s')
            params.append(customer_name)
        if customer_email is not None:
            updates.append('customer_email=%s')
            params.append(customer_email)
        if shipping_address is not None:
            updates.append('shipping_address=%s')
            params.append(shipping_address)

        params.append(order_id)
        sql = f"UPDATE orders SET {', '.join(updates)} WHERE id=%s"
        cur.execute(sql, tuple(params))
        mysql.connection.commit()
        cur.close()
        return jsonify({'message': 'Order updated'})
    except Exception as e:
        current_app.logger.exception('Failed to update order')
        return jsonify({'error': 'Failed to update order', 'detail': str(e)}), 500
