# Run this inside the mobile-shopping-api folder:  .\setup.ps1
$utf8 = New-Object System.Text.UTF8Encoding($false)
$base = (Get-Location).Path

$path = Join-Path $base 'package.json'
New-Item -ItemType Directory -Force -Path (Split-Path $path) | Out-Null
$content = @'
{
  "name": "mobile-shopping-api",
  "version": "1.0.0",
  "description": "Mobile shopping system backend (Node.js, Express, SQLite) converted from a Flask + Oracle app",
  "main": "src/server.js",
  "license": "MIT",
  "engines": {
    "node": ">=22.13.0"
  },
  "scripts": {
    "start": "node src/server.js",
    "test": "node --test"
  },
  "dependencies": {
    "bcryptjs": "^2.4.3",
    "express": "^4.21.2",
    "jsonwebtoken": "^9.0.2"
  }
}
'@
[System.IO.File]::WriteAllText($path, $content + "`n", $utf8)
Write-Host 'created package.json'

$path = Join-Path $base 'schema.sql'
New-Item -ItemType Directory -Force -Path (Split-Path $path) | Out-Null
$content = @'
PRAGMA foreign_keys = ON;

-- Changes from the original schema:
--   * User.User_Role added (app.py uses ADMIN / EMPLOYEE / CUSTOMER roles)
--   * User.Username is case-insensitive (app.py used UPPER(USERNAME) = UPPER(:u))

CREATE TABLE IF NOT EXISTS User (
    User_ID   INTEGER PRIMARY KEY AUTOINCREMENT,
    Username  TEXT NOT NULL UNIQUE COLLATE NOCASE,
    Phone     TEXT,
    Password  TEXT NOT NULL,
    User_Role TEXT NOT NULL DEFAULT 'CUSTOMER'
              CHECK (User_Role IN ('ADMIN','EMPLOYEE','CUSTOMER'))
);

CREATE TABLE IF NOT EXISTS Customer (
    Customer_ID   INTEGER PRIMARY KEY AUTOINCREMENT,
    User_ID       INTEGER NOT NULL,
    Customer_name TEXT NOT NULL,
    C_phone       TEXT,
    C_address     TEXT,
    FOREIGN KEY (User_ID) REFERENCES User(User_ID)
);

CREATE TABLE IF NOT EXISTS Employee (
    Employee_ID   INTEGER PRIMARY KEY AUTOINCREMENT,
    Employee_name TEXT NOT NULL,
    E_phone       TEXT,
    E_salary      REAL CHECK (E_salary >= 0)
);

CREATE TABLE IF NOT EXISTS Product (
    Product_ID   INTEGER PRIMARY KEY AUTOINCREMENT,
    User_ID      INTEGER NOT NULL,
    Product_name TEXT NOT NULL,
    Color        TEXT,
    Model        TEXT,
    Price        REAL NOT NULL CHECK (Price >= 0),
    FOREIGN KEY (User_ID) REFERENCES User(User_ID)
);

CREATE TABLE IF NOT EXISTS Stock (
    Stock_ID   INTEGER PRIMARY KEY AUTOINCREMENT,
    Product_ID INTEGER NOT NULL UNIQUE,
    Quantity   INTEGER NOT NULL DEFAULT 0 CHECK (Quantity >= 0),
    FOREIGN KEY (Product_ID) REFERENCES Product(Product_ID)
);

CREATE TABLE IF NOT EXISTS Orders (
    Order_ID     INTEGER PRIMARY KEY AUTOINCREMENT,
    Customer_ID  INTEGER NOT NULL,
    Employee_ID  INTEGER,
    Total_amount REAL NOT NULL DEFAULT 0 CHECK (Total_amount >= 0),
    Order_Date   TEXT NOT NULL DEFAULT (datetime('now')),
    Status       TEXT NOT NULL DEFAULT 'Pending'
                 CHECK (Status IN ('Pending','Processing','Delivered','Cancelled')),
    FOREIGN KEY (Customer_ID) REFERENCES Customer(Customer_ID),
    FOREIGN KEY (Employee_ID) REFERENCES Employee(Employee_ID)
);

CREATE TABLE IF NOT EXISTS Order_Item (
    Order_ID   INTEGER NOT NULL,
    Product_ID INTEGER NOT NULL,
    Quantity   INTEGER NOT NULL CHECK (Quantity > 0),
    PRIMARY KEY (Order_ID, Product_ID),
    FOREIGN KEY (Order_ID)   REFERENCES Orders(Order_ID),
    FOREIGN KEY (Product_ID) REFERENCES Product(Product_ID)
);
'@
[System.IO.File]::WriteAllText($path, $content + "`n", $utf8)
Write-Host 'created schema.sql'

$path = Join-Path $base 'README.md'
New-Item -ItemType Directory -Force -Path (Split-Path $path) | Out-Null
$content = @'
# Mobile Shopping API

Backend for the Software Engineering group project (Node.js, Express, SQLite).
Converted from a Flask + Oracle app (`app.py`).

## Run

```bash
npm install
set JWT_SECRET=choose-a-long-random-text      # Windows (use `export` on Mac/Linux)
npm start                                      # http://localhost:3000
npm test                                       # database and order-logic tests
```

Needs Node.js 22.13 or newer (uses the built-in `node:sqlite`).
First start creates `shop.db` and an admin user: `admin` / `admin123` (change it, or set `ADMIN_PASSWORD` before first start).

## Python to Node map

| Flask (`app.py`)                         | Node.js                                   |
|------------------------------------------|-------------------------------------------|
| `db1.get_connection()` + `query()`       | `src/db.js` + `db.prepare(...).all/get/run` |
| `session` login                          | JWT token (`Authorization: Bearer ...`)   |
| `PERMISSIONS`, `view_or_admin`           | `src/middleware.js`                       |
| `friendly_error()` (ORA- codes)          | `friendlyError()` in `src/util.js`        |
| `/login`                                 | `POST /api/auth/login`                    |
| `/dashboard`                             | `GET /api/dashboard`                      |
| `/users` (ADMIN)                         | `/api/users`                              |
| `/product`                               | `/api/products`                           |
| `/customers`                             | `/api/customers`                          |
| `/employees`                             | `/api/employees`                          |
| `/stock`                                 | `/api/stock`                              |
| `/orders`                                | `/api/orders`                             |

Each resource supports `GET /`, `POST /`, `PUT /:id`, `DELETE /:id`; list routes accept `?search=`.

## Behaviour changes

- IDs are generated by SQLite (`AUTOINCREMENT`); clients no longer send them.
- `User.User_Role` column added to the schema (the old app needed it).
- Old Flask password hashes (werkzeug) do not work here. Re-create users, or log in as `admin`.
- New: `POST /api/auth/register` (customer sign-up) and orders with `items` (total calculated, stock reduced).
- Not converted: the HTML pages (`render_template`). A mobile or web front-end calls this API instead.

## Example

```bash
curl -X POST localhost:3000/api/auth/login -H "Content-Type: application/json" \
     -d '{"username":"admin","password":"admin123"}'

curl localhost:3000/api/products -H "Authorization: Bearer <token>"
```

## License

MIT. Dependencies: express (MIT), bcryptjs (MIT), jsonwebtoken (MIT).
'@
[System.IO.File]::WriteAllText($path, $content + "`n", $utf8)
Write-Host 'created README.md'

$path = Join-Path $base 'src/db.js'
New-Item -ItemType Directory -Force -Path (Split-Path $path) | Out-Null
$content = @'
// Replaces db1.py / get_connection(): opens SQLite and creates the tables.
// Uses Node's built-in node:sqlite (Node 22.13+), so no native build step.
const { DatabaseSync } = require('node:sqlite');
const fs = require('fs');
const path = require('path');

function openDb(file = process.env.DB_FILE || path.join(__dirname, '..', 'shop.db')) {
  const db = new DatabaseSync(file);
  db.exec('PRAGMA foreign_keys = ON;');
  db.exec(fs.readFileSync(path.join(__dirname, '..', 'schema.sql'), 'utf8'));
  return db;
}

module.exports = { openDb };
'@
[System.IO.File]::WriteAllText($path, $content + "`n", $utf8)
Write-Host 'created src/db.js'

$path = Join-Path $base 'src/util.js'
New-Item -ItemType Directory -Force -Path (Split-Path $path) | Out-Null
$content = @'
// Input helpers + friendly database errors (replaces friendly_error() in app.py).

class HttpError extends Error {
  constructor(status, message) {
    super(message);
    this.status = status;
  }
}

const bad = (message) => new HttpError(400, message);

function int(value, name) {
  const n = Number(value);
  if (value === undefined || value === null || value === '' || !Number.isInteger(n)) {
    throw bad(`${name} must be a whole number`);
  }
  return n;
}

function num(value, name, { min = 0, optional = false } = {}) {
  if (optional && (value === undefined || value === null || value === '')) return null;
  const n = Number(value);
  if (value === undefined || value === null || value === '' || !Number.isFinite(n)) {
    throw bad(`${name} must be a number`);
  }
  if (n < min) throw bad(`${name} cannot be less than ${min}`);
  return n;
}

function text(value, name, { required = false } = {}) {
  const s = value === undefined || value === null ? '' : String(value).trim();
  if (required && !s) throw bad(`${name} is required`);
  return s || null;
}

function todayISO() {
  const d = new Date();
  return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
}

// Same rule as parse_order_date(): no past dates, but an unchanged old date is allowed.
function parseOrderDate(value, oldDate = null) {
  if (!value) return null;
  const s = String(value).slice(0, 10);
  const parsed = new Date(s);
  if (!/^\d{4}-\d{2}-\d{2}$/.test(s) || Number.isNaN(parsed.getTime()) || parsed.toISOString().slice(0, 10) !== s) {
    throw bad('order_date must look like YYYY-MM-DD');
  }
  if (s < todayISO()) {
    if (oldDate && s === String(oldDate).slice(0, 10)) return s;
    throw bad('Order date cannot be an old date. Choose today or a future date.');
  }
  return s;
}

function friendlyError(err, what = 'record') {
  const msg = String((err && err.message) || err);
  if (msg.includes('UNIQUE constraint failed')) {
    return { status: 409, message: `Duplicate ${what}: this value already exists. Please use a different one.` };
  }
  if (msg.includes('FOREIGN KEY constraint failed')) {
    return {
      status: 409,
      message: 'Related record problem: the referenced ID does not exist, or this record is used in other records.',
    };
  }
  if (msg.includes('NOT NULL constraint failed')) {
    return { status: 400, message: 'A required field is empty. Please fill in all required fields.' };
  }
  if (msg.includes('CHECK constraint failed')) {
    return { status: 400, message: 'One of the values is not allowed (check constraint failed).' };
  }
  return null;
}

module.exports = { HttpError, bad, int, num, text, parseOrderDate, todayISO, friendlyError };
'@
[System.IO.File]::WriteAllText($path, $content + "`n", $utf8)
Write-Host 'created src/util.js'

$path = Join-Path $base 'src/middleware.js'
New-Item -ItemType Directory -Force -Path (Split-Path $path) | Out-Null
$content = @'
// Replaces login_required / permission_required / view_or_admin / admin_required.
const jwt = require('jsonwebtoken');

const SECRET = process.env.JWT_SECRET || 'dev-secret-change-me';
if (!process.env.JWT_SECRET) {
  console.warn('WARNING: JWT_SECRET is not set. Using an insecure development secret.');
}

const PERMISSIONS = {
  ADMIN: ['dashboard', 'product', 'users', 'stock', 'orders', 'employee', 'customer'],
  EMPLOYEE: ['dashboard', 'product', 'stock', 'orders', 'customer', 'employee'],
  CUSTOMER: ['product'],
};
const VALID_ROLES = Object.keys(PERMISSIONS);

function signToken(user) {
  return jwt.sign({ id: user.User_ID, username: user.Username, role: user.User_Role }, SECRET, {
    expiresIn: '8h',
  });
}

// login_required
function authenticate(req, res, next) {
  const header = req.headers.authorization || '';
  const token = header.startsWith('Bearer ') ? header.slice(7) : null;
  if (!token) return res.status(401).json({ error: 'Login required' });
  try {
    req.user = jwt.verify(token, SECRET);
    next();
  } catch {
    res.status(401).json({ error: 'Invalid or expired token' });
  }
}

// view_or_admin(section): GET for roles that have the section, writes only for ADMIN.
function section(name) {
  return (req, res, next) => {
    if (!(PERMISSIONS[req.user.role] || []).includes(name)) {
      return res.status(403).json({ error: 'You do not have permission' });
    }
    if (req.method !== 'GET' && req.user.role !== 'ADMIN') {
      return res.status(403).json({ error: 'View only - only ADMIN can add, edit or delete' });
    }
    next();
  };
}

// admin_required
function adminOnly(req, res, next) {
  if (req.user.role !== 'ADMIN') return res.status(403).json({ error: 'Admin permission required' });
  next();
}

module.exports = { PERMISSIONS, VALID_ROLES, signToken, authenticate, section, adminOnly };
'@
[System.IO.File]::WriteAllText($path, $content + "`n", $utf8)
Write-Host 'created src/middleware.js'

$path = Join-Path $base 'src/app.js'
New-Item -ItemType Directory -Force -Path (Split-Path $path) | Out-Null
$content = @'
const express = require('express');
const { friendlyError } = require('./util');

function createApp(db) {
  const app = express();
  app.use(express.json());

  // Simple CORS so a web front-end can call the API (mobile apps do not need it).
  app.use((req, res, next) => {
    res.set({
      'Access-Control-Allow-Origin': process.env.CORS_ORIGIN || '*',
      'Access-Control-Allow-Headers': 'Content-Type, Authorization',
      'Access-Control-Allow-Methods': 'GET, POST, PUT, DELETE, OPTIONS',
    });
    if (req.method === 'OPTIONS') return res.sendStatus(204);
    next();
  });

  app.get('/api/health', (req, res) => res.json({ status: 'ok' }));

  app.use('/api/auth', require('./routes/auth')(db));
  app.use('/api/dashboard', require('./routes/dashboard')(db));
  app.use('/api/users', require('./routes/users')(db));
  app.use('/api/products', require('./routes/products')(db));
  app.use('/api/customers', require('./routes/customers')(db));
  app.use('/api/employees', require('./routes/employees')(db));
  app.use('/api/stock', require('./routes/stock')(db));
  app.use('/api/orders', require('./routes/orders')(db));

  app.use((req, res) => res.status(404).json({ error: 'Not found' }));

  // Central error handler (replaces the try/except + flash(friendly_error(...)) blocks).
  // eslint-disable-next-line no-unused-vars
  app.use((err, req, res, next) => {
    if (err.status && err.message && !err.type) return res.status(err.status).json({ error: err.message });
    if (err.type === 'entity.parse.failed') return res.status(400).json({ error: 'Invalid JSON body' });
    const friendly = friendlyError(err);
    if (friendly) return res.status(friendly.status).json({ error: friendly.message });
    console.error(err);
    res.status(500).json({ error: 'Server error. Please try again.' });
  });

  return app;
}

module.exports = { createApp };
'@
[System.IO.File]::WriteAllText($path, $content + "`n", $utf8)
Write-Host 'created src/app.js'

$path = Join-Path $base 'src/server.js'
New-Item -ItemType Directory -Force -Path (Split-Path $path) | Out-Null
$content = @'
const bcrypt = require('bcryptjs');
const { openDb } = require('./db');
const { createApp } = require('./app');

const db = openDb();

// First run: create one ADMIN so you can log in.
if (db.prepare('SELECT COUNT(*) AS n FROM User').get().n === 0) {
  const password = process.env.ADMIN_PASSWORD || 'admin123';
  db.prepare("INSERT INTO User (Username, Phone, Password, User_Role) VALUES ('admin', NULL, ?, 'ADMIN')").run(
    bcrypt.hashSync(password, 10)
  );
  console.log('Created first admin user: admin (change the password!)');
}

const port = process.env.PORT || 3000;
createApp(db).listen(port, () => console.log(`API running on http://localhost:${port}`));
'@
[System.IO.File]::WriteAllText($path, $content + "`n", $utf8)
Write-Host 'created src/server.js'

$path = Join-Path $base 'src/services/orders.js'
New-Item -ItemType Directory -Force -Path (Split-Path $path) | Out-Null
$content = @'
// Order logic that touches several tables lives here so it can be tested without Express.
const { HttpError, bad } = require('../util');

const STATUSES = ['Pending', 'Processing', 'Delivered', 'Cancelled'];

function inTransaction(db, fn) {
  db.exec('BEGIN');
  try {
    const result = fn();
    db.exec('COMMIT');
    return result;
  } catch (err) {
    db.exec('ROLLBACK');
    throw err;
  }
}

// order = { customer_id, employee_id, order_date, status, total_amount, items: [{product_id, quantity}] }
// With items: total is calculated from product prices and stock is reduced.
// Without items: total_amount is used as given (same as the old Flask form).
function createOrder(db, order) {
  return inTransaction(db, () => {
    let total = order.total_amount;
    const wanted = new Map();
    for (const it of order.items || []) {
      wanted.set(it.product_id, (wanted.get(it.product_id) || 0) + it.quantity);
    }

    if (wanted.size) {
      total = 0;
      for (const [productId, qty] of wanted) {
        const product = db.prepare('SELECT Price FROM Product WHERE Product_ID = ?').get(productId);
        if (!product) throw bad(`Product ${productId} does not exist`);
        const stock = db.prepare('SELECT Quantity FROM Stock WHERE Product_ID = ?').get(productId);
        if (!stock || stock.Quantity < qty) {
          throw new HttpError(409, `Not enough stock for product ${productId}`);
        }
        total += product.Price * qty;
      }
    }

    const result = db
      .prepare(
        `INSERT INTO Orders (Customer_ID, Employee_ID, Total_amount, Order_Date, Status)
         VALUES (?, ?, ?, COALESCE(?, date('now')), ?)`
      )
      .run(order.customer_id, order.employee_id, total, order.order_date, order.status || 'Pending');
    const orderId = Number(result.lastInsertRowid);

    for (const [productId, qty] of wanted) {
      db.prepare('INSERT INTO Order_Item (Order_ID, Product_ID, Quantity) VALUES (?, ?, ?)').run(orderId, productId, qty);
      db.prepare('UPDATE Stock SET Quantity = Quantity - ? WHERE Product_ID = ?').run(qty, productId);
    }
    return orderId;
  });
}

function deleteOrder(db, orderId) {
  return inTransaction(db, () => {
    db.prepare('DELETE FROM Order_Item WHERE Order_ID = ?').run(orderId);
    return db.prepare('DELETE FROM Orders WHERE Order_ID = ?').run(orderId).changes;
  });
}

module.exports = { STATUSES, createOrder, deleteOrder };
'@
[System.IO.File]::WriteAllText($path, $content + "`n", $utf8)
Write-Host 'created src/services/orders.js'

$path = Join-Path $base 'src/routes/auth.js'
New-Item -ItemType Directory -Force -Path (Split-Path $path) | Out-Null
$content = @'
// /login, /logout in app.py  ->  POST /api/auth/login (token replaces the Flask session)
const express = require('express');
const bcrypt = require('bcryptjs');
const { signToken, authenticate, VALID_ROLES } = require('../middleware');
const { HttpError, text } = require('../util');

module.exports = (db) => {
  const r = express.Router();

  r.post('/login', (req, res) => {
    const username = text(req.body.username, 'username', { required: true });
    const password = String(req.body.password || '');
    const role = req.body.role ? String(req.body.role).toUpperCase() : null;
    if (role && !VALID_ROLES.includes(role)) throw new HttpError(400, 'Please select a valid login type');

    const user = db.prepare('SELECT * FROM User WHERE Username = ?').get(username);
    if (!user || !bcrypt.compareSync(password, user.Password)) {
      throw new HttpError(401, 'Invalid username or password');
    }
    if (role && user.User_Role !== role) {
      throw new HttpError(403, `This account is not a ${role.toLowerCase()} account`);
    }
    res.json({
      token: signToken(user),
      user: { id: user.User_ID, username: user.Username, role: user.User_Role },
    });
  });

  // New for the mobile app: a customer creates their own account.
  r.post('/register', (req, res) => {
    const username = text(req.body.username, 'username', { required: true });
    const password = text(req.body.password, 'password', { required: true });
    if (password.length < 6) throw new HttpError(400, 'Password must be at least 6 characters');
    const name = text(req.body.customer_name, 'customer_name', { required: true });
    const phone = text(req.body.phone, 'phone');
    const address = text(req.body.address, 'address');

    db.exec('BEGIN');
    try {
      const u = db
        .prepare("INSERT INTO User (Username, Phone, Password, User_Role) VALUES (?, ?, ?, 'CUSTOMER')")
        .run(username, phone, bcrypt.hashSync(password, 10));
      db.prepare('INSERT INTO Customer (User_ID, Customer_name, C_phone, C_address) VALUES (?, ?, ?, ?)').run(
        Number(u.lastInsertRowid), name, phone, address
      );
      db.exec('COMMIT');
      res.status(201).json({ message: 'Account created' });
    } catch (err) {
      db.exec('ROLLBACK');
      throw err;
    }
  });

  r.get('/me', authenticate, (req, res) => res.json({ user: req.user }));

  return r;
};
'@
[System.IO.File]::WriteAllText($path, $content + "`n", $utf8)
Write-Host 'created src/routes/auth.js'

$path = Join-Path $base 'src/routes/users.js'
New-Item -ItemType Directory -Force -Path (Split-Path $path) | Out-Null
$content = @'
// /users in app.py (ADMIN only)
const express = require('express');
const bcrypt = require('bcryptjs');
const { authenticate, adminOnly, VALID_ROLES } = require('../middleware');
const { HttpError, text } = require('../util');

const COLS = 'User_ID, Username, Phone, User_Role'; // never return the password hash

function role(value) {
  const r = String(value || '').toUpperCase();
  if (!VALID_ROLES.includes(r)) throw new HttpError(400, 'Invalid user role.');
  return r;
}

module.exports = (db) => {
  const r = express.Router();
  r.use(authenticate, adminOnly);

  r.get('/', (req, res) => {
    const search = `%${String(req.query.search || '').trim()}%`;
    res.json(db.prepare(`SELECT ${COLS} FROM User WHERE Username LIKE ? ORDER BY User_ID`).all(search));
  });

  r.post('/', (req, res) => {
    const username = text(req.body.username, 'username', { required: true });
    const password = text(req.body.password, 'password', { required: true });
    const result = db
      .prepare('INSERT INTO User (Username, Phone, Password, User_Role) VALUES (?, ?, ?, ?)')
      .run(username, text(req.body.phone, 'phone'), bcrypt.hashSync(password, 10), role(req.body.user_role));
    res.status(201).json({ id: Number(result.lastInsertRowid), message: 'User added successfully.' });
  });

  r.put('/:id', (req, res) => {
    const username = text(req.body.username, 'username', { required: true });
    const password = text(req.body.password, 'password');
    const newRole = role(req.body.user_role);
    const result = password
      ? db
          .prepare('UPDATE User SET Username = ?, User_Role = ?, Password = ? WHERE User_ID = ?')
          .run(username, newRole, bcrypt.hashSync(password, 10), req.params.id)
      : db.prepare('UPDATE User SET Username = ?, User_Role = ? WHERE User_ID = ?').run(username, newRole, req.params.id);
    if (!result.changes) throw new HttpError(404, 'User not found');
    res.json({ message: 'User updated successfully.' });
  });

  r.delete('/:id', (req, res) => {
    if (Number(req.params.id) === req.user.id) throw new HttpError(400, 'You cannot delete your own account.');
    const result = db.prepare('DELETE FROM User WHERE User_ID = ?').run(req.params.id);
    if (!result.changes) throw new HttpError(404, 'User not found');
    res.json({ message: 'User deleted successfully.' });
  });

  return r;
};
'@
[System.IO.File]::WriteAllText($path, $content + "`n", $utf8)
Write-Host 'created src/routes/users.js'

$path = Join-Path $base 'src/routes/products.js'
New-Item -ItemType Directory -Force -Path (Split-Path $path) | Out-Null
$content = @'
// /product in app.py: every logged-in role can view, only ADMIN can add/edit/delete.
const express = require('express');
const { authenticate, section } = require('../middleware');
const { HttpError, int, num, text } = require('../util');

const COLS = 'Product_ID, User_ID, Product_name, Color, Model, Price';

module.exports = (db) => {
  const r = express.Router();
  r.use(authenticate, section('product'));

  r.get('/', (req, res) => {
    const s = `%${String(req.query.search || '').trim()}%`;
    res.json(
      db
        .prepare(`SELECT ${COLS} FROM Product WHERE Product_name LIKE ? OR Model LIKE ? ORDER BY Product_ID`)
        .all(s, s)
    );
  });

  r.get('/:id', (req, res) => {
    const row = db.prepare(`SELECT ${COLS} FROM Product WHERE Product_ID = ?`).get(req.params.id);
    if (!row) throw new HttpError(404, 'Product not found');
    res.json(row);
  });

  r.post('/', (req, res) => {
    const b = req.body;
    const userId = b.user_id === undefined ? req.user.id : int(b.user_id, 'user_id');
    const result = db
      .prepare('INSERT INTO Product (User_ID, Product_name, Color, Model, Price) VALUES (?, ?, ?, ?, ?)')
      .run(userId, text(b.product_name, 'product_name', { required: true }), text(b.color), text(b.model), num(b.price, 'price'));
    res.status(201).json({ id: Number(result.lastInsertRowid), message: 'Product added successfully.' });
  });

  r.put('/:id', (req, res) => {
    const b = req.body;
    const result = db
      .prepare('UPDATE Product SET User_ID = ?, Product_name = ?, Color = ?, Model = ?, Price = ? WHERE Product_ID = ?')
      .run(
        int(b.user_id, 'user_id'),
        text(b.product_name, 'product_name', { required: true }),
        text(b.color),
        text(b.model),
        num(b.price, 'price'),
        req.params.id
      );
    if (!result.changes) throw new HttpError(404, 'Product not found');
    res.json({ message: 'Product updated successfully.' });
  });

  r.delete('/:id', (req, res) => {
    const result = db.prepare('DELETE FROM Product WHERE Product_ID = ?').run(req.params.id);
    if (!result.changes) throw new HttpError(404, 'Product not found');
    res.json({ message: 'Product deleted successfully.' });
  });

  return r;
};
'@
[System.IO.File]::WriteAllText($path, $content + "`n", $utf8)
Write-Host 'created src/routes/products.js'

$path = Join-Path $base 'src/routes/customers.js'
New-Item -ItemType Directory -Force -Path (Split-Path $path) | Out-Null
$content = @'
// /customers in app.py
const express = require('express');
const { authenticate, section } = require('../middleware');
const { HttpError, text } = require('../util');

const COLS = 'Customer_ID, User_ID, Customer_name, C_phone, C_address';

module.exports = (db) => {
  const r = express.Router();
  r.use(authenticate, section('customer'));

  r.get('/', (req, res) => {
    const s = `%${String(req.query.search || '').trim()}%`;
    res.json(
      db.prepare(`SELECT ${COLS} FROM Customer WHERE Customer_name LIKE ? OR C_phone LIKE ? ORDER BY Customer_ID`).all(s, s)
    );
  });

  r.post('/', (req, res) => {
    const b = req.body;
    // like app.py: the new customer belongs to the logged-in ADMIN
    const result = db
      .prepare('INSERT INTO Customer (User_ID, Customer_name, C_phone, C_address) VALUES (?, ?, ?, ?)')
      .run(req.user.id, text(b.customer_name, 'customer_name', { required: true }), text(b.phone), text(b.address));
    res.status(201).json({ id: Number(result.lastInsertRowid), message: 'Customer added successfully.' });
  });

  r.put('/:id', (req, res) => {
    const b = req.body;
    const result = db
      .prepare('UPDATE Customer SET Customer_name = ?, C_phone = ?, C_address = ? WHERE Customer_ID = ?')
      .run(text(b.customer_name, 'customer_name', { required: true }), text(b.phone), text(b.address), req.params.id);
    if (!result.changes) throw new HttpError(404, 'Customer not found');
    res.json({ message: 'Customer updated successfully.' });
  });

  r.delete('/:id', (req, res) => {
    const result = db.prepare('DELETE FROM Customer WHERE Customer_ID = ?').run(req.params.id);
    if (!result.changes) throw new HttpError(404, 'Customer not found');
    res.json({ message: 'Customer deleted successfully.' });
  });

  return r;
};
'@
[System.IO.File]::WriteAllText($path, $content + "`n", $utf8)
Write-Host 'created src/routes/customers.js'

$path = Join-Path $base 'src/routes/employees.js'
New-Item -ItemType Directory -Force -Path (Split-Path $path) | Out-Null
$content = @'
// /employees in app.py
const express = require('express');
const { authenticate, section } = require('../middleware');
const { HttpError, num, text } = require('../util');

module.exports = (db) => {
  const r = express.Router();
  r.use(authenticate, section('employee'));

  r.get('/', (req, res) => {
    res.json(db.prepare('SELECT Employee_ID, Employee_name, E_phone, E_salary FROM Employee ORDER BY Employee_ID').all());
  });

  r.post('/', (req, res) => {
    const b = req.body;
    const result = db
      .prepare('INSERT INTO Employee (Employee_name, E_phone, E_salary) VALUES (?, ?, ?)')
      .run(text(b.employee_name, 'employee_name', { required: true }), text(b.e_phone), num(b.e_salary, 'e_salary', { optional: true }));
    res.status(201).json({ id: Number(result.lastInsertRowid), message: 'Employee added' });
  });

  r.put('/:id', (req, res) => {
    const b = req.body;
    const result = db
      .prepare('UPDATE Employee SET Employee_name = ?, E_phone = ?, E_salary = ? WHERE Employee_ID = ?')
      .run(text(b.employee_name, 'employee_name', { required: true }), text(b.e_phone), num(b.e_salary, 'e_salary', { optional: true }), req.params.id);
    if (!result.changes) throw new HttpError(404, 'Employee not found');
    res.json({ message: 'Employee updated' });
  });

  r.delete('/:id', (req, res) => {
    const result = db.prepare('DELETE FROM Employee WHERE Employee_ID = ?').run(req.params.id);
    if (!result.changes) throw new HttpError(404, 'Employee not found');
    res.json({ message: 'Employee deleted' });
  });

  return r;
};
'@
[System.IO.File]::WriteAllText($path, $content + "`n", $utf8)
Write-Host 'created src/routes/employees.js'

$path = Join-Path $base 'src/routes/stock.js'
New-Item -ItemType Directory -Force -Path (Split-Path $path) | Out-Null
$content = @'
// /stock in app.py
const express = require('express');
const { authenticate, section } = require('../middleware');
const { HttpError, int } = require('../util');

module.exports = (db) => {
  const r = express.Router();
  r.use(authenticate, section('stock'));

  r.get('/', (req, res) => {
    const s = `%${String(req.query.search || '').trim()}%`;
    res.json(
      db
        .prepare(
          `SELECT S.Stock_ID, S.Product_ID, P.Product_name, S.Quantity
           FROM Stock S JOIN Product P ON S.Product_ID = P.Product_ID
           WHERE P.Product_name LIKE ? ORDER BY S.Stock_ID`
        )
        .all(s)
    );
  });

  // Same rule as app.py: if the product already has a stock row, add to its quantity.
  r.post('/', (req, res) => {
    const productId = int(req.body.product_id, 'product_id');
    const quantity = int(req.body.quantity, 'quantity');
    if (quantity < 0) throw new HttpError(400, 'Quantity cannot be negative!');

    const existing = db.prepare('SELECT Stock_ID FROM Stock WHERE Product_ID = ?').get(productId);
    if (existing) {
      db.prepare('UPDATE Stock SET Quantity = Quantity + ? WHERE Product_ID = ?').run(quantity, productId);
      return res.json({ id: existing.Stock_ID, message: 'Existing stock quantity updated!' });
    }
    const result = db.prepare('INSERT INTO Stock (Product_ID, Quantity) VALUES (?, ?)').run(productId, quantity);
    res.status(201).json({ id: Number(result.lastInsertRowid), message: 'New stock added successfully!' });
  });

  r.put('/:id', (req, res) => {
    const productId = int(req.body.product_id, 'product_id');
    const quantity = int(req.body.quantity, 'quantity');
    if (quantity < 0) throw new HttpError(400, 'Quantity cannot be negative!');

    const dup = db.prepare('SELECT Stock_ID FROM Stock WHERE Product_ID = ? AND Stock_ID <> ?').get(productId, req.params.id);
    if (dup) throw new HttpError(409, 'This product already has a stock record!');

    const result = db.prepare('UPDATE Stock SET Product_ID = ?, Quantity = ? WHERE Stock_ID = ?').run(productId, quantity, req.params.id);
    if (!result.changes) throw new HttpError(404, 'Stock record not found');
    res.json({ message: 'Stock updated successfully!' });
  });

  r.delete('/:id', (req, res) => {
    const result = db.prepare('DELETE FROM Stock WHERE Stock_ID = ?').run(req.params.id);
    if (!result.changes) throw new HttpError(404, 'Stock record not found');
    res.json({ message: 'Stock deleted successfully!' });
  });

  return r;
};
'@
[System.IO.File]::WriteAllText($path, $content + "`n", $utf8)
Write-Host 'created src/routes/stock.js'

$path = Join-Path $base 'src/routes/orders.js'
New-Item -ItemType Directory -Force -Path (Split-Path $path) | Out-Null
$content = @'
// /orders in app.py
const express = require('express');
const { authenticate, section } = require('../middleware');
const { HttpError, bad, int, num, parseOrderDate } = require('../util');
const { STATUSES, createOrder, deleteOrder } = require('../services/orders');

function status(value) {
  if (value === undefined || value === null || value === '') return 'Pending';
  if (!STATUSES.includes(value)) throw bad(`status must be one of: ${STATUSES.join(', ')}`);
  return value;
}

module.exports = (db) => {
  const r = express.Router();
  r.use(authenticate, section('orders'));

  r.get('/', (req, res) => {
    const s = `%${String(req.query.search || '').trim()}%`;
    res.json(
      db
        .prepare(
          `SELECT O.Order_ID, O.Customer_ID, C.Customer_name, O.Employee_ID, E.Employee_name,
                  O.Total_amount, O.Order_Date, O.Status
           FROM Orders O
           JOIN Customer C ON C.Customer_ID = O.Customer_ID
           LEFT JOIN Employee E ON E.Employee_ID = O.Employee_ID
           WHERE O.Status LIKE ? ORDER BY O.Order_ID`
        )
        .all(s)
    );
  });

  r.get('/:id', (req, res) => {
    const order = db.prepare('SELECT * FROM Orders WHERE Order_ID = ?').get(req.params.id);
    if (!order) throw new HttpError(404, 'Order not found');
    const items = db
      .prepare(
        `SELECT I.Product_ID, P.Product_name, P.Price, I.Quantity
         FROM Order_Item I JOIN Product P ON P.Product_ID = I.Product_ID WHERE I.Order_ID = ?`
      )
      .all(req.params.id);
    res.json({ ...order, items });
  });

  // Body: customer_id, employee_id (optional), order_date (optional), status (optional)
  // plus EITHER total_amount (old way) OR items: [{ product_id, quantity }] (total is calculated).
  r.post('/', (req, res) => {
    const b = req.body;
    const items = (Array.isArray(b.items) ? b.items : []).map((it) => ({
      product_id: int(it.product_id, 'product_id'),
      quantity: int(it.quantity, 'quantity'),
    }));
    if (items.some((it) => it.quantity <= 0)) throw bad('Item quantity must be greater than 0');

    const id = createOrder(db, {
      customer_id: int(b.customer_id, 'customer_id'),
      employee_id: b.employee_id === undefined || b.employee_id === null ? null : int(b.employee_id, 'employee_id'),
      order_date: parseOrderDate(b.order_date),
      status: status(b.status),
      total_amount: items.length ? 0 : num(b.total_amount, 'total_amount'),
      items,
    });
    res.status(201).json({ id, message: 'Order added successfully.' });
  });

  r.put('/:id', (req, res) => {
    const b = req.body;
    const old = db.prepare('SELECT Order_Date FROM Orders WHERE Order_ID = ?').get(req.params.id);
    if (!old) throw new HttpError(404, 'Order not found');

    db.prepare(
      `UPDATE Orders SET Customer_ID = ?, Employee_ID = ?, Total_amount = ?,
              Order_Date = COALESCE(?, Order_Date), Status = ? WHERE Order_ID = ?`
    ).run(
      int(b.customer_id, 'customer_id'),
      b.employee_id === undefined || b.employee_id === null ? null : int(b.employee_id, 'employee_id'),
      num(b.total_amount, 'total_amount'),
      parseOrderDate(b.order_date, old.Order_Date),
      status(b.status),
      req.params.id
    );
    res.json({ message: 'Order updated successfully.' });
  });

  r.delete('/:id', (req, res) => {
    if (!deleteOrder(db, int(req.params.id, 'id'))) throw new HttpError(404, 'Order not found');
    res.json({ message: 'Order deleted successfully.' });
  });

  return r;
};
'@
[System.IO.File]::WriteAllText($path, $content + "`n", $utf8)
Write-Host 'created src/routes/orders.js'

$path = Join-Path $base 'src/routes/dashboard.js'
New-Item -ItemType Directory -Force -Path (Split-Path $path) | Out-Null
$content = @'
// /dashboard in app.py
const express = require('express');
const { authenticate, section } = require('../middleware');

const TABLES = {
  products: 'Product',
  users: 'User',
  customers: 'Customer',
  employees: 'Employee',
  stock: 'Stock',
  orders: 'Orders',
};

module.exports = (db) => {
  const r = express.Router();
  r.use(authenticate, section('dashboard'));

  r.get('/', (req, res) => {
    const counts = {};
    for (const [key, table] of Object.entries(TABLES)) {
      counts[key] = db.prepare(`SELECT COUNT(*) AS n FROM ${table}`).get().n; // table names are fixed above
    }
    res.json(counts);
  });

  return r;
};
'@
[System.IO.File]::WriteAllText($path, $content + "`n", $utf8)
Write-Host 'created src/routes/dashboard.js'

$path = Join-Path $base 'tests/db.test.js'
New-Item -ItemType Directory -Force -Path (Split-Path $path) | Out-Null
$content = @'
// Run with: npm test   (needs no Express or internet: tests schema, rules and order logic)
const test = require('node:test');
const assert = require('node:assert');
const { openDb } = require('../src/db');
const { createOrder, deleteOrder } = require('../src/services/orders');
const { parseOrderDate, friendlyError, todayISO } = require('../src/util');

function freshDb() {
  const db = openDb(':memory:');
  db.prepare("INSERT INTO User (Username, Password, User_Role) VALUES ('admin', 'x', 'ADMIN')").run();
  db.prepare("INSERT INTO Customer (User_ID, Customer_name) VALUES (1, 'Ali')").run();
  db.prepare("INSERT INTO Product (User_ID, Product_name, Model, Price) VALUES (1, 'Phone', 'X1', 100)").run();
  db.prepare('INSERT INTO Stock (Product_ID, Quantity) VALUES (1, 5)').run();
  return db;
}

test('username is unique ignoring case', () => {
  const db = freshDb();
  assert.throws(
    () => db.prepare("INSERT INTO User (Username, Password) VALUES ('ADMIN', 'y')").run(),
    /UNIQUE constraint failed/
  );
});

test('friendlyError maps constraint errors', () => {
  const db = freshDb();
  let err;
  try { db.prepare('INSERT INTO Stock (Product_ID, Quantity) VALUES (1, 1)').run(); } catch (e) { err = e; }
  assert.strictEqual(friendlyError(err, 'stock record').status, 409);
  try { db.prepare('INSERT INTO Product (User_ID, Product_name, Price) VALUES (1, \'a\', -5)').run(); } catch (e) { err = e; }
  assert.strictEqual(friendlyError(err).status, 400);
  try { db.prepare('DELETE FROM User WHERE User_ID = 1').run(); } catch (e) { err = e; }
  assert.strictEqual(friendlyError(err).status, 409);
});

test('order with items calculates total and reduces stock', () => {
  const db = freshDb();
  const id = createOrder(db, {
    customer_id: 1, employee_id: null, order_date: null, status: 'Pending', total_amount: 0,
    items: [{ product_id: 1, quantity: 2 }, { product_id: 1, quantity: 1 }],
  });
  assert.strictEqual(db.prepare('SELECT Total_amount FROM Orders WHERE Order_ID = ?').get(id).Total_amount, 300);
  assert.strictEqual(db.prepare('SELECT Quantity FROM Stock WHERE Product_ID = 1').get().Quantity, 2);
  assert.strictEqual(db.prepare('SELECT Quantity FROM Order_Item WHERE Order_ID = ?').get(id).Quantity, 3);
});

test('order is rejected and rolled back when stock is too low', () => {
  const db = freshDb();
  assert.throws(
    () => createOrder(db, { customer_id: 1, employee_id: null, order_date: null, total_amount: 0, items: [{ product_id: 1, quantity: 6 }] }),
    /Not enough stock/
  );
  assert.strictEqual(db.prepare('SELECT COUNT(*) AS n FROM Orders').get().n, 0);
  assert.strictEqual(db.prepare('SELECT Quantity FROM Stock WHERE Product_ID = 1').get().Quantity, 5);
});

test('order without items uses total_amount; delete removes items too', () => {
  const db = freshDb();
  const manual = createOrder(db, { customer_id: 1, employee_id: null, order_date: '2099-01-01', status: 'Processing', total_amount: 50, items: [] });
  assert.strictEqual(db.prepare('SELECT Total_amount, Order_Date FROM Orders WHERE Order_ID = ?').get(manual).Order_Date, '2099-01-01');
  const withItems = createOrder(db, { customer_id: 1, employee_id: null, order_date: null, total_amount: 0, items: [{ product_id: 1, quantity: 1 }] });
  assert.strictEqual(deleteOrder(db, withItems), 1);
  assert.strictEqual(db.prepare('SELECT COUNT(*) AS n FROM Order_Item').get().n, 0);
});

test('past order dates are rejected unless unchanged', () => {
  assert.throws(() => parseOrderDate('2000-01-01'), /old date/);
  assert.strictEqual(parseOrderDate('2000-01-01', '2000-01-01 10:00:00'), '2000-01-01');
  assert.strictEqual(parseOrderDate(todayISO()), todayISO());
  assert.throws(() => parseOrderDate('2026-13-45'), /YYYY-MM-DD/);
});
'@
[System.IO.File]::WriteAllText($path, $content + "`n", $utf8)
Write-Host 'created tests/db.test.js'

Write-Host 'Done. Now run: npm install  then  npm test'