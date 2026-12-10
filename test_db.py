
from app.database.db import get_connection

try:
    with get_connection() as connection:
        print("Successfully connected to PostgreSQL!")

        with connection.cursor() as cursor:
            cursor.execute("SELECT version();")
            result = cursor.fetchone()
            print(result[0])

except Exception as error:
    print("Database connection failed:")
    print(error)
