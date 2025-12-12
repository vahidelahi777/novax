"""
Alembic Migration Helper Script

Provides convenient commands for database migrations:
- Create initial migration
- Upgrade database
- Downgrade database
- Show migration history

Usage:
    python scripts/migrate.py init      # Create initial migration
    python scripts/migrate.py upgrade   # Upgrade to latest
    python scripts/migrate.py downgrade # Downgrade one version
    python scripts/migrate.py history   # Show migration history
    python scripts/migrate.py current   # Show current version
"""

import os
import sys
import subprocess
from pathlib import Path
from typing import Optional

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))


def get_alembic_command() -> str:
    """Get the alembic command path"""
    # Check if running in virtual environment
    venv_alembic = Path(__file__).parent.parent / "venv" / "bin" / "alembic"
    if venv_alembic.exists():
        return str(venv_alembic)
    return "alembic"


def run_alembic_command(args: list, env: Optional[dict] = None) -> int:
    """Run alembic command with proper environment"""
    alembic_cmd = get_alembic_command()
    
    # Set working directory to project root
    project_root = Path(__file__).parent.parent
    
    # Merge environment variables
    cmd_env = os.environ.copy()
    if env:
        cmd_env.update(env)
    
    # Run command
    cmd = [alembic_cmd] + args
    print(f"🔧 Running: {' '.join(cmd)}")
    
    result = subprocess.run(
        cmd,
        cwd=project_root,
        env=cmd_env,
        capture_output=False
    )
    
    return result.returncode


def create_initial_migration():
    """Create initial migration from models"""
    print("\n📝 Creating initial migration from models...")
    print("="*60)
    
    # Check if DATABASE_URL is set
    db_url = os.getenv('DATABASE_URL')
    if not db_url:
        print("⚠️  DATABASE_URL not set in environment")
        print("   Using default: postgresql://localhost/novax")
        db_url = "postgresql://localhost/novax"
    
    print(f"Database URL: {db_url}")
    print()
    
    # Create migration
    return run_alembic_command(
        ["revision", "--autogenerate", "-m", "Initial schema with all tables"],
        env={"DATABASE_URL": db_url}
    )


def upgrade_database(revision: str = "head"):
    """Upgrade database to specified revision"""
    print(f"\n⬆️  Upgrading database to: {revision}...")
    print("="*60)
    
    return run_alembic_command(["upgrade", revision])


def downgrade_database(revision: str = "-1"):
    """Downgrade database by specified revision"""
    print(f"\n⬇️  Downgrading database to: {revision}...")
    print("="*60)
    
    return run_alembic_command(["downgrade", revision])


def show_history():
    """Show migration history"""
    print("\n📜 Migration History:")
    print("="*60)
    
    return run_alembic_command(["history", "--verbose"])


def show_current():
    """Show current database version"""
    print("\n📍 Current Database Version:")
    print("="*60)
    
    return run_alembic_command(["current", "--verbose"])


def show_heads():
    """Show head revisions"""
    print("\n🎯 Head Revisions:")
    print("="*60)
    
    return run_alembic_command(["heads", "--verbose"])


def show_branches():
    """Show branch points"""
    print("\n🌿 Branch Points:")
    print("="*60)
    
    return run_alembic_command(["branches", "--verbose"])


def stamp_database(revision: str = "head"):
    """Stamp database with specified revision without running migrations"""
    print(f"\n🏷️  Stamping database with: {revision}...")
    print("="*60)
    print("⚠️  This will mark the database as being at the specified revision")
    print("   without actually running any migrations!")
    
    confirm = input("\nAre you sure? (yes/no): ")
    if confirm.lower() != "yes":
        print("❌ Cancelled")
        return 1
    
    return run_alembic_command(["stamp", revision])


def main():
    """Main entry point"""
    if len(sys.argv) < 2:
        print(__doc__)
        return 1
    
    command = sys.argv[1].lower()
    
    try:
        if command == "init":
            return create_initial_migration()
        
        elif command == "upgrade":
            revision = sys.argv[2] if len(sys.argv) > 2 else "head"
            return upgrade_database(revision)
        
        elif command == "downgrade":
            revision = sys.argv[2] if len(sys.argv) > 2 else "-1"
            return downgrade_database(revision)
        
        elif command == "history":
            return show_history()
        
        elif command == "current":
            return show_current()
        
        elif command == "heads":
            return show_heads()
        
        elif command == "branches":
            return show_branches()
        
        elif command == "stamp":
            revision = sys.argv[2] if len(sys.argv) > 2 else "head"
            return stamp_database(revision)
        
        else:
            print(f"❌ Unknown command: {command}")
            print(__doc__)
            return 1
            
    except KeyboardInterrupt:
        print("\n\n❌ Cancelled by user")
        return 1
    except Exception as e:
        print(f"\n❌ Error: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
