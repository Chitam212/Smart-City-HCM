"""
Import segments_ben_nghe.sql vào SmartTraffic database
Sử dụng Windows Authentication (localhost)
"""

import pyodbc
import sys

def import_sql_file(sql_file: str, server: str, database: str):
    """Import SQL file vào database"""
    
    # Connection string với Windows Authentication
    conn_str = (
        f'DRIVER={{ODBC Driver 17 for SQL Server}};'
        f'SERVER={server};'
        f'DATABASE={database};'
        f'Trusted_Connection=yes;'
        f'TrustServerCertificate=yes;'
    )
    
    print(f'🔌 Kết nối đến database...')
    print(f'   Server: {server}')
    print(f'   Database: {database}')
    print(f'   Auth: Windows Authentication')
    
    try:
        conn = pyodbc.connect(conn_str)
        cursor = conn.cursor()
        print('✅ Kết nối thành công!\n')
        
        # Đọc SQL file
        with open(sql_file, 'r', encoding='utf-8') as f:
            sql_content = f.read()
        
        # Tách các câu lệnh SQL
        statements = sql_content.split(';\n')
        
        total = len([s for s in statements if s.strip() and not s.strip().startswith('--')])
        print(f'📄 Đọc {sql_file}')
        print(f'🔢 Tổng cộng: {total} câu lệnh SQL\n')
        
        # Xác nhận trước khi xóa
        print('⚠️  CẢNH BÁO: Script này sẽ XÓA TOÀN BỘ dữ liệu trong RoadSegment!')
        confirm = input('   Bạn có chắc chắn muốn tiếp tục? (yes/no): ')
        
        if confirm.lower() != 'yes':
            print('❌ Đã hủy!')
            return
        
        print('\n🚀 Bắt đầu import...\n')
        
        # Execute từng statement
        executed = 0
        deleted = 0
        inserted = 0
        
        for statement in statements:
            stmt = statement.strip()
            if not stmt or stmt.startswith('--'):
                continue
            
            try:
                cursor.execute(stmt)
                executed += 1
                
                if 'DELETE' in stmt.upper():
                    rows = cursor.rowcount
                    deleted = rows
                    print(f'🗑️  Đã xóa {rows} dòng cũ')
                elif 'INSERT' in stmt.upper():
                    inserted += 1
                    if inserted % 10 == 0:
                        print(f'   Đã import {inserted} segments...')
                
            except Exception as e:
                print(f'❌ Lỗi: {e}')
                print(f'   Statement: {stmt[:100]}...')
                conn.rollback()
                return
        
        # Commit
        conn.commit()
        print(f'\n✅ Import thành công!')
        print(f'   📊 Đã xóa: {deleted} segments cũ')
        print(f'   📥 Đã thêm: {inserted} segments mới')
        
        # Verify
        cursor.execute('SELECT COUNT(*) FROM RoadSegment')
        count = cursor.fetchone()[0]
        print(f'   ✔️  Tổng trong DB: {count} segments')
        
        # Hiển thị mẫu
        cursor.execute("SELECT TOP 5 id, roadName, length, maximumAllowedSpeed FROM RoadSegment ORDER BY id")
        print('\n📋 Mẫu 5 segments:')
        for row in cursor.fetchall():
            print(f'   • {row[0]}: {row[1]} ({row[2]:.0f}m, {row[3]} km/h)')
        
        cursor.close()
        conn.close()
        
    except pyodbc.Error as e:
        print(f'❌ Lỗi kết nối database: {e}')
        sys.exit(1)


if __name__ == '__main__':
    sql_file = 'segments_ben_nghe.sql'
    server = 'localhost'
    database = 'SmartTrafficDB'  # ✅ Tên đúng từ sys.databases
    
    import_sql_file(sql_file, server, database)
