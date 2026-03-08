import pyodbc

print("Available ODBC Drivers:")
for driver in pyodbc.drivers():
    print(f"  - {driver}")

print("\n\nTesting different server names:")

server_names = [
    "localhost\\SQLEXPRESS",
    "(local)\\SQLEXPRESS",
    ".\\SQLEXPRESS",
    "localhost",
    "(local)",
    "."
]

for server in server_names:
    try:
        conn_str = (
            f"DRIVER={{ODBC Driver 18 for SQL Server}};"
            f"SERVER={server};"
            f"DATABASE=SmartTrafficDB;"
            f"Trusted_Connection=yes;"
            f"Encrypt=yes;"
            f"TrustServerCertificate=yes;"
        )
        print(f"\nTrying: {server}")
        conn = pyodbc.connect(conn_str, timeout=5)
        print(f"  ✅ SUCCESS with: {server}")
        cursor = conn.cursor()
        cursor.execute("SELECT @@SERVERNAME, DB_NAME()")
        row = cursor.fetchone()
        print(f"     Server: {row[0]}, Database: {row[1]}")
        conn.close()
        break
    except Exception as e:
        print(f"  ❌ Failed: {str(e)[:100]}")
