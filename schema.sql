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
