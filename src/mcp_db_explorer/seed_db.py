import asyncio
from pathlib import Path


async def seed_database(db_path: str | Path = "sample_store.db") -> None:
    """Create and populate sample_store.db with realistic data."""
    try:
        import aiosqlite
    except ImportError:
        raise RuntimeError("aiosqlite is required for seeding. Install with: pip install aiosqlite")
    
    db_path = Path(db_path)
    
    async with aiosqlite.connect(str(db_path)) as conn:
        await conn.execute("PRAGMA foreign_keys=ON")
        
        await conn.execute("""
            CREATE TABLE IF NOT EXISTS customers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT UNIQUE NOT NULL,
                phone TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        await conn.execute("""
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                description TEXT,
                price REAL NOT NULL,
                stock INTEGER DEFAULT 0,
                category TEXT
            )
        """)
        
        await conn.execute("""
            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                customer_id INTEGER NOT NULL,
                product_id INTEGER NOT NULL,
                quantity INTEGER NOT NULL,
                order_date TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (customer_id) REFERENCES customers(id),
                FOREIGN KEY (product_id) REFERENCES products(id)
            )
        """)
        
        customer_names = [
            "Alice Johnson", "Bob Smith", "Carol Williams", "David Brown", "Eva Davis",
            "Frank Miller", "Grace Wilson", "Henry Moore", "Ivy Taylor", "Jack Anderson",
            "Karen Thomas", "Leo Jackson", "Mia White", "Noah Harris", "Olivia Martin"
        ]
        
        customer_emails = [f"{name.lower().replace(' ', '')}@example.com" for name in customer_names]
        customer_phones = [f"+1-555-{i:04d}" for i in range(1, 16)]
        
        for i in range(15):
            await conn.execute("""
                INSERT OR IGNORE INTO customers (name, email, phone)
                VALUES (?, ?, ?)
            """, (customer_names[i], customer_emails[i], customer_phones[i]))
        
        product_data = [
            ("Laptop Pro 15", "High-performance laptop with 16GB RAM", 1299.99, 50, "Electronics"),
            ("Wireless Mouse", "Ergonomic wireless mouse", 29.99, 200, "Accessories"),
            ("Mechanical Keyboard", "RGB mechanical keyboard", 89.99, 75, "Accessories"),
            ("USB-C Hub", "7-in-1 USB-C hub with HDMI", 49.99, 150, "Accessories"),
            ("Monitor 27inch", "4K UHD monitor", 349.99, 30, "Electronics"),
            ("Webcam HD", "1080p webcam with microphone", 79.99, 80, "Electronics"),
            ("Desk Lamp LED", "Adjustable LED desk lamp", 34.99, 120, "Office"),
            ("Notebook Set", "Pack of 5 premium notebooks", 19.99, 300, "Stationery"),
            ("Pen Set", "Professional pen set with case", 14.99, 250, "Stationery"),
            ("Phone Stand", "Adjustable aluminum phone stand", 24.99, 180, "Accessories")
        ]
        
        for name, desc, price, stock, category in product_data:
            await conn.execute("""
                INSERT OR IGNORE INTO products (name, description, price, stock, category)
                VALUES (?, ?, ?, ?, ?)
            """, (name, desc, price, stock, category))
        
        for i in range(20):
            customer_id = (i % 15) + 1
            product_id = ((i * 3) % 10) + 1
            quantity = (i % 5) + 1
            
            await conn.execute("""
                INSERT OR IGNORE INTO orders (customer_id, product_id, quantity)
                VALUES (?, ?, ?)
            """, (customer_id, product_id, quantity))
        
        await conn.commit()


def main() -> None:
    """Entry point for seeding the database."""
    import sys
    
    db_path = sys.argv[1] if len(sys.argv) > 1 else "sample_store.db"
    
    print(f"Seeding database at: {db_path}")
    asyncio.run(seed_database(db_path))
    print("Database seeded successfully!")


async def verify_seeded_data(conn) -> None:
    """Verify that all tables have non-zero row counts after seeding."""
    async with conn.execute("SELECT COUNT(*) FROM customers") as cursor:
        customer_count = (await cursor.fetchone())[0]
    
    async with conn.execute("SELECT COUNT(*) FROM products") as cursor:
        product_count = (await cursor.fetchone())[0]
    
    async with conn.execute("SELECT COUNT(*) FROM orders") as cursor:
        order_count = (await cursor.fetchone())[0]
    
    print(f"Verification - customers: {customer_count}, products: {product_count}, orders: {order_count}")
    
    if customer_count == 0 or product_count == 0 or order_count == 0:
        raise RuntimeError("Seeding verification failed: some tables have zero rows")


if __name__ == "__main__":
    main()
