#!/usr/bin/env python3
"""
Test Database Connection

Quick script to verify database connectivity before running migrations.
"""

import os
import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError


def test_connection(database_url: str = None):
    """Test database connection"""
    
    # Get database URL
    if not database_url:
        database_url = os.getenv('DATABASE_URL')
    
    if not database_url:
        print("❌ DATABASE_URL not set!")
        print("Set it in environment or .env file:")
        print("  export DATABASE_URL='postgresql://user:pass@localhost/novax'")
        return False
    
    # Hide password in output
    safe_url = database_url.replace(database_url.split('@')[0].split(':')[-1], '***')
    print(f"🔗 Testing connection to: {safe_url}")
    print()
    
    try:
        # Create engine
        engine = create_engine(database_url, echo=False)
        
        # Test connection
        with engine.connect() as conn:
            result = conn.execute(text("SELECT version();"))
            version = result.fetchone()[0]
            
            print("✅ Connection successful!")
            print()
            print(f"PostgreSQL version:")
            print(f"  {version}")
            print()
            
            # Check if alembic_version table exists
            result = conn.execute(text("""
                SELECT EXISTS (
                    SELECT FROM information_schema.tables 
                    WHERE table_name = 'alembic_version'
                );
            """))
            has_alembic = result.fetchone()[0]
            
            if has_alembic:
                result = conn.execute(text("SELECT version_num FROM alembic_version;"))
                version_num = result.fetchone()
                if version_num:
                    print(f"📍 Current migration: {version_num[0]}")
                else:
                    print("📍 No migrations applied yet")
            else:
                print("📍 Database is empty (no migrations)")
            
            print()
            return True
            
    except OperationalError as e:
        print("❌ Connection failed!")
        print()
        print(f"Error: {e}")
        print()
        print("Possible issues:")
        print("  1. PostgreSQL not running")
        print("  2. Wrong credentials")
        print("  3. Database doesn't exist")
        print("  4. Firewall blocking connection")
        print()
        return False
    
    except Exception as e:
        print(f"❌ Unexpected error: {e}")
        return False


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Test database connection")
    parser.add_argument("--url", help="Database URL (optional)")
    args = parser.parse_args()
    
    success = test_connection(args.url)
    sys.exit(0 if success else 1)
