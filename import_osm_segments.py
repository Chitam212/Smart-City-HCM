"""
Import OSM segments vào database Smart Traffic System
Sử dụng dữ liệu từ segments_ben_nghe.json
"""

import json
import sys
import os

# Thêm backend vào path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'smart-traffic-system', 'backend'))

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

# Database connection string (SQL Server)
# Thay đổi thông tin kết nối nếu cần
DATABASE_URL = os.getenv('DATABASE_URL', 'mssql+pyodbc://sa:YourStrong@Passw0rd@localhost:1433/SmartTraffic?driver=ODBC+Driver+17+for+SQL+Server')


def load_segments(json_file: str) -> list:
    """Load segments từ JSON file"""
    with open(json_file, 'r', encoding='utf-8') as f:
        return json.load(f)


def import_to_database(segments: list, db_url: str):
    """Import segments vào database"""
    
    engine = create_engine(db_url)
    Session = sessionmaker(bind=engine)
    session = Session()
    
    try:
        # Xóa segments cũ
        print('🗑️ Xóa dữ liệu cũ...')
        session.execute(text("DELETE FROM RoadSegment WHERE id LIKE 'seg_%' OR id LIKE 'demo_%'"))
        session.commit()
        
        # Insert segments mới
        print(f'📥 Import {len(segments)} segments...')
        
        for seg in segments:
            insert_sql = text("""
                INSERT INTO RoadSegment 
                (id, roadId, roadName, roadClass, startPoint, endPoint, location, 
                 length, totalLaneNumber, maximumAllowedSpeed, status, name)
                VALUES 
                (:id, :roadId, :roadName, :roadClass, :startPoint, :endPoint, :location,
                 :length, :totalLaneNumber, :maximumAllowedSpeed, :status, :name)
            """)
            
            session.execute(insert_sql, {
                'id': seg['id'],
                'roadId': seg['roadId'],
                'roadName': seg['roadName'],
                'roadClass': seg['roadClass'],
                'startPoint': seg['startPoint'],
                'endPoint': seg['endPoint'],
                'location': seg['location'],
                'length': seg['length'],
                'totalLaneNumber': seg['totalLaneNumber'],
                'maximumAllowedSpeed': seg['maximumAllowedSpeed'],
                'status': seg['status'],
                'name': seg['name']
            })
        
        session.commit()
        print(f'✅ Import thành công {len(segments)} segments!')
        
        # Verify
        result = session.execute(text("SELECT COUNT(*) FROM RoadSegment WHERE id LIKE 'seg_%'"))
        count = result.scalar()
        print(f'📊 Số segment trong DB: {count}')
        
    except Exception as e:
        session.rollback()
        print(f'❌ Lỗi: {e}')
        raise
    finally:
        session.close()


def print_sample_segments(segments: list, count: int = 10):
    """In mẫu một số segments"""
    print(f'\n📋 Mẫu {count} segments:')
    print('-' * 80)
    
    for seg in segments[:count]:
        start = json.loads(seg['startPoint'])['coordinates']
        end = json.loads(seg['endPoint'])['coordinates']
        print(f"{seg['id']}")
        print(f"  📍 {seg['roadName']} ({seg['roadClass']})")
        print(f"  📏 {seg['length']:.0f}m | ⚡ {seg['maximumAllowedSpeed']} km/h")
        print(f"  🔵 Start: [{start[1]:.6f}, {start[0]:.6f}]")
        print(f"  🔴 End:   [{end[1]:.6f}, {end[0]:.6f}]")
        print()


if __name__ == '__main__':
    json_file = 'segments_ben_nghe.json'
    
    if not os.path.exists(json_file):
        print(f'❌ Không tìm thấy file {json_file}')
        print('   Chạy parse_osm_to_segments.py trước!')
        sys.exit(1)
    
    segments = load_segments(json_file)
    print(f'📄 Đã load {len(segments)} segments từ {json_file}')
    
    # In mẫu
    print_sample_segments(segments)
    
    # Hỏi xác nhận trước khi import
    if len(sys.argv) > 1 and sys.argv[1] == '--import':
        import_to_database(segments, DATABASE_URL)
    else:
        print('\n⚠️ Để import vào database, chạy:')
        print('   python import_osm_segments.py --import')
        print(f'\n   Database URL: {DATABASE_URL[:50]}...')
