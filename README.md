# Mobile Shopping System

A mobile shopping system that lets customers browse products and place orders, and lets employees manage products, stock and orders.

**Kandahar University, Computer Science Faculty, Ministry of Higher Education**
Teacher: Abdul Satar Habibi

## Group Members

- Mohammad Arif (Wafa)
- Obaidullah (Tamim)
- Noor Rahman (Masroor)
- Naseer Ahmad (Rahnama)

## Features

- **Login:** users log in to access the system.
- **Products:** view products with name, price, quantity and description.
- **Customers:** store name, phone number and address; customers place orders.
- **Orders:** store order date, product quantities, total price and order status.
- **Stock:** track available quantities, update stock when products are sold or added.
- **Employees:** manage products, check stock, process customer orders, and store employee information.

## Non-Functional Requirements

- Easy to use
- Accurate information
- Protects users' personal information
- Easy product search
- Efficient for employees

## Development Model: Waterfall

| Phase | Work in this project |
|-------|----------------------|
| 1. Requirements | Analyse login, products, stock, customers, orders and employees |
| 2. Design | ERD, app screens and security design |
| 3. Implementation | Code the User, Product, Stock, Customer, Order and Employee modules |
| 4. Testing | Test login, order placement and stock update |
| 5. Deployment | Release the app to customers and employees |
| 6. Maintenance | Fix bugs and add features |

## Database Design (ERD)

| Entity | Attributes |
|--------|------------|
| User | User_ID (PK), Username, Phone, Password |
| Employee | Employee_ID (PK), Employee_name, E_salary, E_phone |
| Customer | Customer_ID (PK), Customer_name, C_phone, C_address |
| Order | Order_ID (PK), Customer_ID (FK), Employee_ID (FK), Total_amount |
| Product | Product_ID (PK), Product_name, Color, Model, Price |
| Stock | Stock_ID (PK), Product_ID (FK), Quantity |

**Relationships:** Employee handles Order (1:N), Customer submits Order (1:N), Order contains Product (N:M), Product contains Stock (1:N), User registers Customer (1:N), User manages Employee (M:N).

## Documentation

- Waterfall presentation (PDF)
- ERD diagram image

## License

This project is for educational purposes.
